#!/usr/bin/env python3
"""test_timewaste_open_service.py — 第 63 轮：TimeWasteExploit 两处 IOServiceOpen 序列收口对拍

第 63 轮把 src/exploit/TimeWasteExploit.cpp 里 tw_init_iosurface / tw_init_ioaccelerator 两处
同形的「service 判空 → IOServiceOpen(...) → IOObjectRelease(service) → return kr == KERN_SUCCESS」
收口为：
  static bool tw_open_service(io_service_t service, mach_port_t* client)

做五件事：
  1. 断言 tw_open_service 签名与体内形态（空 service 直接 false / 调 IOServiceOpen(service,
     mach_task_self(), 0, client) / 无论如何都 IOObjectRelease(service) / return kr == KERN_SUCCESS）
  2. 断言 tw_init_iosurface 只做「匹配 → 转调 &g_iosurface_userclient」；
     tw_init_ioaccelerator 保留 IOAccelerator → AGXAccelerator 回退匹配 + 转调 &g_ioaccelerator_userclient
  3. 反向断言：两函数体内 IOServiceOpen / IOObjectRelease / `kern_return_t kr` 清零
  4. 计数与位置：全文件 IOServiceOpen( == 1、IOObjectRelease( == 1、tw_open_service( == 3；
     helper 在 tw_init_iosurface 之前、且在 g_iosurface_userclient 声明之后
  5. Linux 探针：抽 tw_open_service 原文 + 最小 stub（io_service_t / mach_port_t / IOServiceOpen /
     IOObjectRelease / mach_task_self / IO_OBJECT_NULL / KERN_SUCCESS）真编译真跑：
     service=IO_OBJECT_NULL（不调 open、不调 release）、正常成功（写 client、open 实参逐项、
     release 1 次）、open 返回失败（仍 release 1 次、返回 false）、open→release 调用序

该文件依赖 <mach/mach.h> / <IOKit/IOKitLib.h>，Linux 上无法整体编译，故主体为源码静态对拍 + 片段探针。

运行: python3 tests/test_timewaste_open_service.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/exploit/TimeWasteExploit.cpp"
HEADER = ROOT / "include/exploit/TimeWasteExploit.h"
SCRATCH = ROOT / ".slb-scratch"

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return text


def func_body(src, sig):
    i = src.find(sig)
    if i < 0:
        return None
    j = src.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[j:k + 1]
    return None


def func_full(src, sig):
    i = src.find(sig)
    if i < 0:
        return None
    j = src.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    return None


PROBE = r'''
#define IO_OBJECT_NULL 0
#define KERN_SUCCESS 0
typedef unsigned int mach_port_t;
typedef unsigned int io_service_t;
typedef int kern_return_t;

static int g_open_calls = 0;
static int g_release_calls = 0;
static io_service_t g_last_service = 0;
static mach_port_t g_last_task = 0;
static uint32_t g_last_type = 999;
static mach_port_t g_out_handle = 0x4242;
static kern_return_t g_open_rc = KERN_SUCCESS;
static int g_order[8];
static int g_order_n = 0;

static mach_port_t mach_task_self(void) { return 0x100; }

static kern_return_t IOServiceOpen(io_service_t service, mach_port_t task,
                                   uint32_t type, mach_port_t* conn) {
    ++g_open_calls;
    g_last_service = service;
    g_last_task = task;
    g_last_type = type;
    if (g_order_n < 8) g_order[g_order_n++] = 1;   // 1 = open
    if (conn) *conn = g_out_handle;
    return g_open_rc;
}

static kern_return_t IOObjectRelease(io_service_t obj) {
    (void)obj;
    ++g_release_calls;
    if (g_order_n < 8) g_order[g_order_n++] = 2;   // 2 = release
    return 0;
}

static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}
static void reset(void) {
    g_open_calls = 0; g_release_calls = 0;
    g_last_service = 0; g_last_task = 0; g_last_type = 999;
    g_out_handle = 0x4242; g_open_rc = KERN_SUCCESS;
    g_order_n = 0;
}

int main(void) {
    // ---- 1. service == IO_OBJECT_NULL → false，不 open 不 release ----
    reset();
    {
        mach_port_t client = 0xDEAD;
        bool r = tw_open_service(IO_OBJECT_NULL, &client);
        chk(r == false, "service==IO_OBJECT_NULL 应返回 false");
        chk(g_open_calls == 0, "service 无效不应调 IOServiceOpen");
        chk(g_release_calls == 0, "service 无效不应调 IOObjectRelease");
        chk(client == 0xDEAD, "service 无效时 client 不应被改");
    }

    // ---- 2. 正常成功：open 实参逐项 + client 写入 + release 1 次 + 先 open 后 release ----
    reset();
    {
        mach_port_t client = 0;
        bool r = tw_open_service(0x777, &client);
        chk(r == true, "KERN_SUCCESS 应返回 true");
        chk(g_open_calls == 1, "IOServiceOpen 调 1 次");
        chk(g_release_calls == 1, "IOObjectRelease 调 1 次");
        chk(g_last_service == 0x777, "IOServiceOpen 第 1 参 == service");
        chk(g_last_task == 0x100, "IOServiceOpen 第 2 参 == mach_task_self()");
        chk(g_last_type == 0, "IOServiceOpen 第 3 参 == 0");
        chk(client == 0x4242, "client 被写成 open 输出句柄");
        chk(g_order_n == 2 && g_order[0] == 1 && g_order[1] == 2,
            "调用序应为 open → release");
    }

    // ---- 3. open 失败：仍 release 1 次，返回 false ----
    reset();
    g_open_rc = 5;
    {
        mach_port_t client = 0;
        bool r = tw_open_service(0x888, &client);
        chk(r == false, "IOServiceOpen 失败应返回 false");
        chk(g_open_calls == 1, "失败时 IOServiceOpen 仍调 1 次");
        chk(g_release_calls == 1, "失败时仍 IOObjectRelease 1 次");
        chk(g_order_n == 2 && g_order[0] == 1 && g_order[1] == 2,
            "失败路径调用序仍为 open → release");
    }

    // ---- 4. client 为 nullptr（helper 不校验，直接透传给 IOServiceOpen）----
    reset();
    {
        bool r = tw_open_service(0x999, nullptr);
        chk(r == true, "client=nullptr 时仍返回 true（stub 忽略 conn）");
        chk(g_last_service == 0x999, "client=nullptr 时 service 仍透传");
        chk(g_release_calls == 1, "client=nullptr 时仍 release 1 次");
    }

    // ---- 5. 连续两次调用：每次 1 open + 1 release ----
    reset();
    {
        mach_port_t c1 = 0, c2 = 0;
        tw_open_service(0x111, &c1);
        tw_open_service(0x222, &c2);
        chk(g_open_calls == 2 && g_release_calls == 2, "两次调用：open 2 / release 2");
        chk(g_order_n == 4 && g_order[0] == 1 && g_order[1] == 2 &&
            g_order[2] == 1 && g_order[3] == 2, "两次调用序均为 open → release");
    }

    printf("timewaste_open_service_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = CPP.read_text(encoding="utf-8")
    code = strip_comments(src)

    # ---------- 0. 前提 ----------
    check(CPP.exists(), "TimeWasteExploit.cpp 存在")
    check('#include "exploit/TimeWasteExploit.h"' in code, "仍 include exploit/TimeWasteExploit.h")
    check("namespace exploit {" in code, "仍 namespace exploit")
    check("} // namespace exploit" in src, "仍以 } // namespace exploit 收尾")

    # ---------- 1. helper 形态 ----------
    hb = func_body(code, "static bool tw_open_service(io_service_t service, mach_port_t* client)")
    check(hb is not None, "缺 tw_open_service（第 63 轮）")
    if hb:
        check("if (service == IO_OBJECT_NULL) return false;" in hb,
              "tw_open_service 缺 service==IO_OBJECT_NULL 早退")
        check("kern_return_t kr = IOServiceOpen(service, mach_task_self(), 0, client);" in hb,
              "tw_open_service 未走 IOServiceOpen(service, mach_task_self(), 0, client)")
        check("IOObjectRelease(service);" in hb, "tw_open_service 缺 IOObjectRelease(service)")
        check(hb.count("IOObjectRelease(service);") == 1,
              "tw_open_service 内 IOObjectRelease 应只 1 处")
        check("return kr == KERN_SUCCESS;" in hb, "tw_open_service 应 return kr == KERN_SUCCESS")
        # 顺序：open 行在 release 行之前
        check(hb.find("IOServiceOpen(") < hb.find("IOObjectRelease("),
              "tw_open_service 内 IOServiceOpen 应在 IOObjectRelease 之前")

    # ---------- 2. 两个 init 函数 ----------
    ios_ = func_body(code, "static bool tw_init_iosurface()")
    check(ios_ is not None, "tw_init_iosurface 存在")
    if ios_:
        check('IOServiceMatching("IOSurfaceRoot")' in ios_, "tw_init_iosurface 缺 IOSurfaceRoot 匹配")
        check("return tw_open_service(service, &g_iosurface_userclient);" in ios_,
              "tw_init_iosurface 未转调 tw_open_service(&g_iosurface_userclient)")
        for gone in ("IOServiceOpen", "IOObjectRelease", "kern_return_t", "IO_OBJECT_NULL"):
            check(gone not in ios_, f"tw_init_iosurface 仍残留旧代码: {gone}")

    ioa = func_body(code, "static bool tw_init_ioaccelerator()")
    check(ioa is not None, "tw_init_ioaccelerator 存在")
    if ioa:
        check('IOServiceMatching("IOAccelerator")' in ioa, "tw_init_ioaccelerator 缺 IOAccelerator 匹配")
        check('IOServiceMatching("AGXAccelerator")' in ioa,
              "tw_init_ioaccelerator 应保留 AGXAccelerator 回退匹配")
        check("if (service == IO_OBJECT_NULL) {" in ioa,
              "tw_init_ioaccelerator 应保留回退匹配前的 service 判空")
        check("return tw_open_service(service, &g_ioaccelerator_userclient);" in ioa,
              "tw_init_ioaccelerator 未转调 tw_open_service(&g_ioaccelerator_userclient)")
        for gone in ("IOServiceOpen", "IOObjectRelease", "kern_return_t"):
            check(gone not in ioa, f"tw_init_ioaccelerator 仍残留旧代码: {gone}")

    # ---------- 3. 计数与位置 ----------
    check(code.count("IOServiceOpen(") == 1,
          f"IOServiceOpen( 计数应为 1（仅 helper 内），实际 {code.count('IOServiceOpen(')}")
    check(code.count("IOObjectRelease(") == 1,
          f"IOObjectRelease( 计数应为 1（仅 helper 内），实际 {code.count('IOObjectRelease(')}")
    check(code.count("tw_open_service(") == 3,
          f"tw_open_service( 计数应为 3（1 定义 + 2 调用），实际 {code.count('tw_open_service(')}")
    i_decl = src.find("static mach_port_t g_iosurface_userclient")
    i_helper = src.find("static bool tw_open_service(")
    i_ios = src.find("static bool tw_init_iosurface()")
    i_ioa = src.find("static bool tw_init_ioaccelerator()")
    check(0 < i_decl < i_helper < i_ios < i_ioa,
          f"位置应为 g_iosurface_userclient < tw_open_service < tw_init_iosurface < tw_init_ioaccelerator（实际 {i_decl}/{i_helper}/{i_ios}/{i_ioa}）")

    # ---------- 4. Linux 探针 ----------
    helper_full = func_full(code, "static bool tw_open_service(")
    if helper_full:
        probe = SCRATCH / "timewaste_open_service_probe.cpp"
        SCRATCH.mkdir(parents=True, exist_ok=True)
        probe_src = (
            "#include <cstdint>\n#include <cstdio>\n#include <cstring>\n#include <cstddef>\n\n"
            + PROBE.replace("static int fails = 0;", helper_full + "\n\nstatic int fails = 0;", 1)
        )
        # 把 stub 放前面、helper 放后面：重排为 stub 头 + helper + main
        head, sep, tail = probe_src.partition("static int fails = 0;")
        # 重新组装：头部 stub 定义 → helper → 探针 main
        stub_part = PROBE.split("static int fails = 0;")[0]
        main_part = "static int fails = 0;" + PROBE.split("static int fails = 0;")[1]
        probe_src = (
            "#include <cstdint>\n#include <cstdio>\n#include <cstring>\n#include <cstddef>\n\n"
            + stub_part + "\n\n" + helper_full + "\n\n" + main_part
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "timewaste_open_service_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-600:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-400:]}")
            check("PROBE-FAIL" not in rr.stdout, f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("timewaste_open_service_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")
    else:
        check(False, "探针前提不全（tw_open_service 全文抽不出）")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails[:30]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
