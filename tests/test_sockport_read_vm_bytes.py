#!/usr/bin/env python3
"""test_sockport_read_vm_bytes.py — 第 66 轮：SockPortStrategy 两处 mach_vm_read_overwrite 收口对拍

第 66 轮把 src/exploit/SockPortStrategy.cpp 里
  CreateFakePort（循环内 8 字节读验证）与 ReadViaFakePort（成员包装）
两处同形的「mach_vm_size_t out_size = 0; kr = mach_vm_read_overwrite(port, addr, size,
(mach_vm_address_t)out, &out_size); return/if kr == KERN_SUCCESS && out_size == size」
收口为：
  static bool ReadVmBytes(mach_port_t port, uint64_t addr, void* out, size_t size)

做五件事：
  1. 断言 helper 签名与体内形态（5 个实参位置、out_size 初值 0、比较式、返回 bool）
  2. 断言 CreateFakePort 循环体改为 `if (ReadVmBytes(ports[i], kernel_addr, test, 8)) {`；
     ReadViaFakePort 保留 fakeport_ 空判后 `return ReadVmBytes(fakeport_, addr, buf, len);`
  3. 反向断言：两函数体内 mach_vm_read_overwrite( / mach_vm_size_t / kern_return_t 清零
  4. 计数与位置：全文件 mach_vm_read_overwrite( == 1、ReadVmBytes( == 3、mach_vm_size_t out_size == 1；
     build_fake_port < ReadVmBytes < CreateFakePort < ReadViaFakePort
  5. Linux 探针：抽 helper 原文 + mach 最小 stub 真编译真跑：
     成功读满 / kr 失败 / 短读（out_size != size）/ size==0 / 超读 out_size > size /
     实参逐项（port, addr, size, out 指针）透传 / 连续两次各自独立

文件依赖 <mach/mach.h> 等，Linux 上无法整体编译，故主体为源码静态对拍 + 片段探针。

运行: python3 tests/test_sockport_read_vm_bytes.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/exploit/SockPortStrategy.cpp"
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


PROBE_STUB = r'''
typedef unsigned int mach_port_t;
typedef unsigned long long mach_vm_address_t;
typedef unsigned long long mach_vm_size_t;
typedef int kern_return_t;
#define KERN_SUCCESS 0

static int g_calls = 0;
static mach_port_t g_last_port = 0;
static mach_vm_address_t g_last_addr = 0;
static mach_vm_size_t g_last_size = 0;
static mach_vm_address_t g_last_out = 0;
static mach_vm_size_t g_write_out_size = 0;
static int g_write_out_size_flag = 1;   // 1 = 写 *out_size
static kern_return_t g_rc = KERN_SUCCESS;
static uint8_t g_fill_byte = 0xAA;

static kern_return_t mach_vm_read_overwrite(mach_port_t target_task,
                                            mach_vm_address_t address,
                                            mach_vm_size_t size,
                                            mach_vm_address_t data,
                                            mach_vm_size_t* outsize) {
    ++g_calls;
    g_last_port = target_task;
    g_last_addr = address;
    g_last_size = size;
    g_last_out = data;
    if (g_last_out && size > 0 && size < 4096) {
        memset((void*)(uintptr_t)data, g_fill_byte, (size_t)size);
    }
    if (outsize && g_write_out_size_flag) *outsize = g_write_out_size;
    return g_rc;
}
'''


PROBE_MAIN = r'''
static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}
static void reset(void) {
    g_calls = 0; g_last_port = 0; g_last_addr = 0; g_last_size = 0;
    g_last_out = 0; g_write_out_size = 0; g_write_out_size_flag = 1;
    g_rc = KERN_SUCCESS; g_fill_byte = 0xAA;
}

int main(void) {
    // ---- 1. 成功读满：实参逐项透传 + 返回 true ----
    reset();
    {
        uint8_t buf[8] = {0};
        g_write_out_size = 8;
        bool r = ReadVmBytes(0x1234, 0xFFFF000012345678ULL, buf, 8);
        chk(r == true, "kr==KERN_SUCCESS 且 out_size==size 应返回 true");
        chk(g_calls == 1, "mach_vm_read_overwrite 调 1 次");
        chk(g_last_port == 0x1234, "第 1 参 == port");
        chk(g_last_addr == 0xFFFF000012345678ULL, "第 2 参 == addr");
        chk(g_last_size == 8, "第 3 参 == size");
        chk(g_last_out == (mach_vm_address_t)(uintptr_t)buf, "第 4 参 == out 缓冲指针");
        chk(buf[0] == 0xAA && buf[7] == 0xAA, "stub 数据写进 out 缓冲");
    }

    // ---- 2. kr != KERN_SUCCESS：即便 out_size 读满也返回 false ----
    reset();
    {
        uint8_t buf[8] = {0};
        g_rc = 5; g_write_out_size = 8;
        bool r = ReadVmBytes(0x1234, 0x1000, buf, 8);
        chk(r == false, "kr!=KERN_SUCCESS 应返回 false");
        chk(g_calls == 1, "失败路径仍调 1 次");
    }

    // ---- 3. 短读：kr 成功但 out_size != size → false ----
    reset();
    {
        uint8_t buf[8] = {0};
        g_write_out_size = 7;
        bool r = ReadVmBytes(0x1234, 0x1000, buf, 8);
        chk(r == false, "out_size(7) != size(8) 应返回 false");
    }

    // ---- 4. out_size 比 size 大：同样 false（严格 ==）----
    reset();
    {
        uint8_t buf[16] = {0};
        g_write_out_size = 9;
        bool r = ReadVmBytes(0x1234, 0x1000, buf, 8);
        chk(r == false, "out_size(9) > size(8) 应返回 false");
    }

    // ---- 5. size == 0：kr==KERN_SUCCESS 且 out_size==0 → true（&& 语义照原）----
    reset();
    {
        uint8_t buf[1] = {0};
        g_write_out_size = 0;
        bool r = ReadVmBytes(0x1234, 0x1000, buf, 0);
        chk(r == true, "size==0 且 kr==KERN_SUCCESS 时应返回 true");
        chk(g_last_size == 0, "size=0 透传");
    }

    // ---- 6. out_size 未被写（stub 不写 *outsize）：初值 0 != 8 → false ----
    reset();
    {
        uint8_t buf[8] = {0};
        g_write_out_size_flag = 0;
        bool r = ReadVmBytes(0x1234, 0x1000, buf, 8);
        chk(r == false, "out_size 未写（0）!= size(8) 应返回 false");
    }

    // ---- 7. 连续两次各参独立 ----
    reset();
    {
        uint8_t b1[8] = {0}, b2[4] = {0};
        g_write_out_size = 8;
        ReadVmBytes(0x111, 0xAAAA, b1, 8);
        g_write_out_size = 4;
        ReadVmBytes(0x222, 0xBBBB, b2, 4);
        chk(g_calls == 2, "两次调用调 2 次");
        chk(g_last_port == 0x222 && g_last_addr == 0xBBBB && g_last_size == 4,
            "第 2 次实参独立");
        chk(g_last_out == (mach_vm_address_t)(uintptr_t)b2, "第 2 次 out 指针独立");
    }

    printf("sockport_read_vm_bytes_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = CPP.read_text(encoding="utf-8")
    code = strip_comments(src)

    # ---------- 0. 前提 ----------
    check(CPP.exists(), "SockPortStrategy.cpp 存在")
    check('#include "exploit/SockPortStrategy.h"' in code, "仍 include exploit/SockPortStrategy.h")
    check("namespace exploit {" in code, "仍 namespace exploit")
    check("} // namespace exploit" in src, "仍以 } // namespace exploit 收尾")

    # ---------- 1. helper 形态 ----------
    hb = func_body(code, "static bool ReadVmBytes(mach_port_t port, uint64_t addr, void* out, size_t size)")
    check(hb is not None, "缺 ReadVmBytes（第 66 轮）")
    if hb:
        check("mach_vm_size_t out_size = 0;" in hb, "ReadVmBytes 缺 out_size 初值 0")
        check("kern_return_t kr = mach_vm_read_overwrite(" in hb, "ReadVmBytes 缺 mach_vm_read_overwrite 调用")
        check("port," in hb, "ReadVmBytes 第 1 参应为 port")
        check("(mach_vm_address_t)addr," in hb, "ReadVmBytes 第 2 参应为 (mach_vm_address_t)addr")
        check("(mach_vm_size_t)size," in hb, "ReadVmBytes 第 3 参应为 (mach_vm_size_t)size")
        check("(mach_vm_address_t)out," in hb, "ReadVmBytes 第 4 参应为 (mach_vm_address_t)out")
        check("&out_size);" in hb, "ReadVmBytes 缺 &out_size 出参")
        check("return kr == KERN_SUCCESS && out_size == size;" in hb,
              "ReadVmBytes 应 return kr == KERN_SUCCESS && out_size == size")

    # ---------- 2. CreateFakePort 调用点 ----------
    cf = func_body(code, "int SockPortStrategy::CreateFakePort(uint64_t kernel_addr)")
    check(cf is not None, "CreateFakePort 存在")
    if cf:
        check("if (ReadVmBytes(ports[i], kernel_addr, test, 8)) {" in cf,
              "CreateFakePort 未用 ReadVmBytes(ports[i], kernel_addr, test, 8)")
        check("uint8_t test[8] = {0};" in cf, "CreateFakePort 应保留 test[8] 缓冲声明")
        check("uint64_t val = *(uint64_t*)test;" in cf, "CreateFakePort 应保留 val 读取验证")
        for gone in ("mach_vm_read_overwrite(", "mach_vm_size_t", "kern_return_t"):
            check(gone not in cf, f"CreateFakePort 仍残留旧代码: {gone}")

    # ---------- 3. ReadViaFakePort 调用点 ----------
    rf = func_body(code, "bool SockPortStrategy::ReadViaFakePort(uint64_t addr, void* buf, size_t len)")
    check(rf is not None, "ReadViaFakePort 存在")
    if rf:
        check("if (fakeport_ == MACH_PORT_NULL) return false;" in rf,
              "ReadViaFakePort 应保留 fakeport_ 空判")
        check("return ReadVmBytes(fakeport_, addr, buf, len);" in rf,
              "ReadViaFakePort 未 return ReadVmBytes(fakeport_, addr, buf, len)")
        for gone in ("mach_vm_read_overwrite(", "mach_vm_size_t", "kern_return_t"):
            check(gone not in rf, f"ReadViaFakePort 仍残留旧代码: {gone}")

    # ---------- 4. 计数与位置 ----------
    check(code.count("mach_vm_read_overwrite(") == 1,
          f"mach_vm_read_overwrite( 计数应为 1（仅 helper 内），实际 {code.count('mach_vm_read_overwrite(')}")
    check(code.count("ReadVmBytes(") == 3,
          f"ReadVmBytes( 计数应为 3（1 定义 + 2 调用），实际 {code.count('ReadVmBytes(')}")
    check(code.count("mach_vm_size_t out_size") == 1,
          f"mach_vm_size_t out_size 计数应为 1（仅 helper 内），实际 {code.count('mach_vm_size_t out_size')}")
    i_bf = src.find("static bool build_fake_port(")
    i_help = src.find("static bool ReadVmBytes(")
    i_cf = src.find("int SockPortStrategy::CreateFakePort(")
    i_rf = src.find("bool SockPortStrategy::ReadViaFakePort(")
    check(0 < i_bf < i_help < i_cf < i_rf,
          f"位置应为 build_fake_port < ReadVmBytes < CreateFakePort < ReadViaFakePort（实际 {i_bf}/{i_help}/{i_cf}/{i_rf}）")

    # ---------- 5. Linux 探针 ----------
    helper_full = func_full(code, "static bool ReadVmBytes(")
    if helper_full:
        probe = SCRATCH / "sockport_read_vm_bytes_probe.cpp"
        SCRATCH.mkdir(parents=True, exist_ok=True)
        probe_src = (
            "#include <cstdint>\n#include <cstdio>\n#include <cstring>\n#include <cstddef>\n\n"
            + PROBE_STUB + "\n\n" + helper_full + "\n\n" + PROBE_MAIN
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "sockport_read_vm_bytes_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-800:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-400:]}")
            check("PROBE-FAIL" not in rr.stdout, f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("sockport_read_vm_bytes_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")
    else:
        check(False, "探针前提不全（ReadVmBytes 全文抽不出）")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails[:40]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
