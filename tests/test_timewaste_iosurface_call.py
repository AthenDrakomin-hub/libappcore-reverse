#!/usr/bin/env python3
"""test_timewaste_iosurface_call.py — 第 76 轮：TimeWasteExploit 两处 IOConnectCallMethod 序列收口对拍

第 76 轮把 src/exploit/TimeWasteExploit.cpp 里 tw_iosurface_empty_kalloc 与
tw_iosurface_kmem_alloc_spray 两处逐字同形的 5 行 IOConnectCallMethod 序列收口为：

    static bool tw_iosurface_call(uint32_t selector, const uint64_t* input, uint32_t input_count)

原两处（仅 selector 与 input_count 不同）：

    uint64_t output[4] = {0};
    uint32_t out_count = 4;
    kern_return_t kr = IOConnectCallMethod(
        g_iosurface_userclient, kIOSurfaceSelectorEmptyKalloc,   // / KmemAllocSpray
        input, 2, NULL, 0, output, &out_count, NULL, NULL);       // / input, 4
    return kr == KERN_SUCCESS;

做五件事：
  1. helper 形态断言（签名 / output[4] 零初始化 / out_count=4 / IOConnectCallMethod 十参 /
     return kr == KERN_SUCCESS / 单 return / 无 selector 字面量）
  2. 两个 wrapper 形态断言（保留各自 input 数组；转调
     tw_iosurface_call(kIOSurfaceSelectorEmptyKalloc, input, 2) 与
     tw_iosurface_call(kIOSurfaceSelectorKmemAllocSpray, input, 4)；
     体内 output[4] / out_count / IOConnectCallMethod 清零）
  3. 计数与未动面：IOConnectCallMethod( 3（tw_iosurface_create + helper + remove_property）、
     output[4] = {0} 1、out_count = 4 1、tw_iosurface_call( 3（1 定义 + 2 调用）、
     tw_iosurface_create 的 output[8] / out_count=8 原样、remove_property 原样
  4. 位置序：enum < tw_transpose < tw_iosurface_call < empty_kalloc < kmem_alloc_spray < remove_property
  5. 文本重建等价（helper 体内 selector/input_count 换回字面量后与原始 5 行逐行相等）
     + git 基线 34298e0（第 75 轮，TimeWasteExploit.cpp 改动前：output[4] 2 处 / out_count=4 2 处 /
     无 helper 名）+ Linux 探针（抽 helper + 两 wrapper 原文 + 最小 IOKit stub 真编译真跑）

该文件依赖 <mach/mach.h> / <IOKit/IOKitLib.h>，Linux 上无法整体编译，故主体为源码静态对拍 + 片段探针。

运行: python3 tests/test_timewaste_iosurface_call.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/exploit/TimeWasteExploit.cpp"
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


def body_of_func(src, sig):
    f = func_full(src, sig)
    if f is None:
        return None
    return f.split("{", 1)[1].rsplit("}", 1)[0]


def norm_lines(s):
    return [l.strip() for l in s.strip().splitlines() if l.strip()]


BASE_COMMIT = "34298e0"


def git_base_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


PROBE_STUB = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstddef>

#define KERN_SUCCESS 0
typedef unsigned int mach_port_t;
typedef int kern_return_t;

static mach_port_t g_iosurface_userclient = 0x1234;

enum {
    kIOSurfaceSelectorEmptyKalloc = 22,
    kIOSurfaceSelectorKmemAllocSpray = 23,
};

static int g_calls = 0;
static mach_port_t g_last_conn = 0;
static uint32_t g_last_selector = 0;
static uint32_t g_last_input_cnt = 0;
static uint64_t g_last_input[8] = {0};
static int g_last_input_n = 0;
static int g_saw_input_struct_null = -1;
static size_t g_last_input_struct_cnt = 999;
static int g_saw_output_struct = -1;
static int g_saw_output_struct_cnt_null = -1;
static uint32_t g_output_cnt_seen = 999;
static uint64_t g_output_seen[4] = {0};
static int g_output_was_zero = -1;
static kern_return_t g_rc = KERN_SUCCESS;

static kern_return_t IOConnectCallMethod(
    mach_port_t conn, uint32_t selector,
    const uint64_t* input, uint32_t inputCnt,
    const void* inputStruct, size_t inputStructCnt,
    uint64_t* output, uint32_t* outputCnt,
    void* outputStruct, size_t* outputStructCnt) {
    ++g_calls;
    g_last_conn = conn;
    g_last_selector = selector;
    g_last_input_cnt = inputCnt;
    g_last_input_n = (input && inputCnt <= 8) ? (int)inputCnt : 0;
    for (int i = 0; i < g_last_input_n; i++) g_last_input[i] = input[i];
    g_saw_input_struct_null = (inputStruct == nullptr) ? 1 : 0;
    g_last_input_struct_cnt = inputStructCnt;
    g_output_cnt_seen = outputCnt ? *outputCnt : 0xFFFFFFFFu;
    if (output) {
        g_output_was_zero = 1;
        for (int i = 0; i < 4; i++) {
            g_output_seen[i] = output[i];
            if (output[i] != 0) g_output_was_zero = 0;
        }
    }
    g_saw_output_struct = (outputStruct == nullptr) ? 1 : 0;
    g_saw_output_struct_cnt_null = (outputStructCnt == nullptr) ? 1 : 0;
    return g_rc;
}

static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}

static void reset(void) {
    g_calls = 0; g_last_conn = 0; g_last_selector = 0; g_last_input_cnt = 0;
    for (int i = 0; i < 8; i++) g_last_input[i] = 0;
    g_last_input_n = 0; g_saw_input_struct_null = -1; g_last_input_struct_cnt = 999;
    g_saw_output_struct = -1; g_saw_output_struct_cnt_null = -1;
    g_output_cnt_seen = 999; g_output_was_zero = -1; g_rc = KERN_SUCCESS;
    for (int i = 0; i < 4; i++) g_output_seen[i] = 0;
}
'''


PROBE_MAIN = r'''
int main(void) {
    // ---- 1. 成功：selector/input/inputCnt/outputCnt/十参逐项 ----
    reset();
    {
        uint64_t input[4] = {0xA1, 0xB2, 0, 0};
        bool r = tw_iosurface_call(kIOSurfaceSelectorEmptyKalloc, input, 2);
        chk(r == true, "KERN_SUCCESS 应返回 true");
        chk(g_calls == 1, "应调 1 次 IOConnectCallMethod");
        chk(g_last_conn == 0x1234, "第 1 参 == g_iosurface_userclient");
        chk(g_last_selector == 22, "第 2 参 == selector");
        chk(g_last_input_cnt == 2, "第 4 参 == input_count");
        chk(g_last_input[0] == 0xA1 && g_last_input[1] == 0xB2, "input 前两项透传");
        chk(g_saw_input_struct_null == 1 && g_last_input_struct_cnt == 0,
            "inputStruct 为 NULL、inputStructCnt 为 0");
        chk(g_output_cnt_seen == 4, "outputCnt 初值为 4");
        chk(g_output_was_zero == 1, "output 数组传参前已清零");
        chk(g_saw_output_struct == 1 && g_saw_output_struct_cnt_null == 1,
            "outputStruct / outputStructCnt 均传 NULL");
    }

    // ---- 2. 失败：rc != 0 → false ----
    reset();
    g_rc = 7;
    {
        uint64_t input[6] = {1, 2, 3, 4, 0, 0};
        bool r = tw_iosurface_call(kIOSurfaceSelectorKmemAllocSpray, input, 4);
        chk(r == false, "kr!=0 应返回 false");
        chk(g_last_selector == 23, "第 2 参 == 23");
        chk(g_last_input_cnt == 4, "第 4 参 == 4");
        chk(g_calls == 1, "调用 1 次");
    }

    // ---- 3. wrapper empty_kalloc：selector 22 / inputCnt 2 / input 内容 ----
    reset();
    {
        bool r = tw_iosurface_empty_kalloc(0x2000000, 0x5A5A);
        chk(r == true, "empty_kalloc 成功返回 true");
        chk(g_last_selector == kIOSurfaceSelectorEmptyKalloc, "empty_kalloc selector == 22");
        chk(g_last_input_cnt == 2, "empty_kalloc inputCnt == 2");
        chk(g_last_input[0] == 0x2000000, "empty_kalloc input[0] == size");
        chk(g_last_input[1] == 0x5A5A, "empty_kalloc input[1] == key");
    }

    // ---- 4. wrapper kmem_alloc_spray：selector 23 / inputCnt 4 / input 内容 ----
    reset();
    {
        bool r = tw_iosurface_kmem_alloc_spray(0x3000, 0x4000, 8, 0xBEEF);
        chk(r == true, "kmem_alloc_spray 成功返回 true");
        chk(g_last_selector == kIOSurfaceSelectorKmemAllocSpray, "spray selector == 23");
        chk(g_last_input_cnt == 4, "spray inputCnt == 4");
        chk(g_last_input[0] == 0x3000, "spray input[0] == buffer");
        chk(g_last_input[1] == 0x4000, "spray input[1] == size");
        chk(g_last_input[2] == 8, "spray input[2] == count");
        chk(g_last_input[3] == 0xBEEF, "spray input[3] == key");
    }

    // ---- 5. wrapper 失败路径 ----
    reset();
    g_rc = 3;
    {
        bool r = tw_iosurface_empty_kalloc(100, 7);
        chk(r == false, "empty_kalloc 失败返回 false");
        chk(tw_iosurface_kmem_alloc_spray(1, 1, 1, 1) == false, "spray 失败返回 false");
        chk(g_calls == 2, "两次调用各 1 次 IOConnectCallMethod");
    }

    // ---- 6. 连续两次：每次独立 output 清零 / out_count=4 重置 ----
    reset();
    {
        g_output_cnt_seen = 999;
        tw_iosurface_empty_kalloc(1, 1);
        chk(g_output_cnt_seen == 4 && g_output_was_zero == 1, "第 1 次 outputCnt=4 / output 清零");
        g_output_cnt_seen = 999;
        tw_iosurface_empty_kalloc(2, 2);
        chk(g_output_cnt_seen == 4 && g_output_was_zero == 1, "第 2 次仍 outputCnt=4 / output 清零");
        chk(g_calls == 2, "2 次调用");
    }

    if (fails) { printf("PROBE-FAIL total=%d\n", fails); return 1; }
    printf("timewaste_iosurface_call_probe OK\n");
    return 0;
}
'''


def main():
    raw = CPP.read_text(encoding="utf-8", errors="replace")
    code = strip_comments(raw)

    # ---- 1. helper 形态 ----
    h_sig = "static bool tw_iosurface_call(uint32_t selector, const uint64_t* input, uint32_t input_count)"
    h = func_full(code, h_sig)
    check(h is not None, "找不到 tw_iosurface_call 定义")
    if h:
        check("uint64_t output[4] = {0};" in h, "helper 缺 output[4] 零初始化")
        check("uint32_t out_count = 4;" in h, "helper 缺 out_count = 4")
        check("kern_return_t kr = IOConnectCallMethod(" in h, "helper 缺 IOConnectCallMethod 调用")
        check("g_iosurface_userclient, selector," in h, "helper 缺 g_iosurface_userclient + selector 实参")
        check("input, input_count, NULL, 0, output, &out_count, NULL, NULL);" in h,
              "helper 缺 input/input_count/NULL/0/output/&out_count/NULL/NULL 实参")
        check("return kr == KERN_SUCCESS;" in h, "helper 缺 return kr == KERN_SUCCESS")
        check(h.count("return ") == 1, "helper 应恰 1 个 return")
        check("kIOSurfaceSelector" not in h, "helper 体内不应出现具体 selector 常量")
        check("input_count == 2" not in h and "input_count == 4" not in h,
              "helper 不应按 selector 分支")

    # ---- 2. 两个 wrapper ----
    w1 = body_of_func(code, "static bool tw_iosurface_empty_kalloc(size_t size, uint32_t key)")
    check(w1 is not None, "找不到 tw_iosurface_empty_kalloc")
    if w1:
        check("uint64_t input[4] = {size, key, 0, 0};" in w1, "empty_kalloc 缺 input 数组装配")
        check("return tw_iosurface_call(kIOSurfaceSelectorEmptyKalloc, input, 2);" in w1,
              "empty_kalloc 未转调 tw_iosurface_call(..., 2)")
        for gone in ("output[4]", "out_count", "IOConnectCallMethod", "KERN_SUCCESS"):
            check(gone not in w1, f"empty_kalloc 仍残留旧序列: {gone}")

    w2 = body_of_func(code, "static bool tw_iosurface_kmem_alloc_spray(uint64_t buffer, size_t size,")
    check(w2 is not None, "找不到 tw_iosurface_kmem_alloc_spray")
    if w2:
        check("uint64_t input[6] = {buffer, size, count, key, 0, 0};" in w2,
              "kmem_alloc_spray 缺 input 数组装配")
        check("return tw_iosurface_call(kIOSurfaceSelectorKmemAllocSpray, input, 4);" in w2,
              "kmem_alloc_spray 未转调 tw_iosurface_call(..., 4)")
        for gone in ("output[4]", "out_count", "IOConnectCallMethod", "KERN_SUCCESS"):
            check(gone not in w2, f"kmem_alloc_spray 仍残留旧序列: {gone}")

    # ---- 3. 计数与未动面 ----
    check(code.count("tw_iosurface_call(") == 3,
          f"tw_iosurface_call( 应 3（1 定义 + 2 调用），实际 {code.count('tw_iosurface_call(')}")
    check(code.count("IOConnectCallMethod(") == 3,
          f"IOConnectCallMethod( 应 3（create + helper + remove_property），实际 {code.count('IOConnectCallMethod(')}")
    check(code.count("output[4] = {0}") == 1,
          f"output[4] = {{0}} 应只剩 helper 内 1 处，实际 {code.count('output[4] = {0}')}")
    check(code.count("out_count = 4") == 1,
          f"out_count = 4 应只剩 helper 内 1 处，实际 {code.count('out_count = 4')}")
    check(code.count("output[8] = {0}") == 1, "tw_iosurface_create 的 output[8] 应保留")
    check(code.count("out_count = 8") == 1, "tw_iosurface_create 的 out_count = 8 应保留")
    check(code.count("kIOSurfaceSelectorEmptyKalloc") == 2,
          "EmptyKalloc 应 2 处（enum + wrapper 调用）")
    check(code.count("kIOSurfaceSelectorKmemAllocSpray") == 2,
          "KmemAllocSpray 应 2 处（enum + wrapper 调用）")
    check(code.count("kIOSurfaceSelectorRemoveProperty") == 2,
          "RemoveProperty 应 2 处（enum + remove_property）")
    check(code.count("static void tw_iosurface_remove_property(uint32_t key)") == 1,
          "tw_iosurface_remove_property 应保留")
    check(code.count("static uint32_t tw_transpose(uint32_t val)") == 1, "tw_transpose 应保留")
    check(code.count("static uint32_t tw_iosurface_create(size_t width, size_t height)") == 1,
          "tw_iosurface_create 应保留")

    # ---- 位置序 ----
    i_enum = code.find("kIOSurfaceSelectorCreateSurface")
    i_tr = code.find("static uint32_t tw_transpose(uint32_t val)")
    i_h = code.find("static bool tw_iosurface_call(")
    i_w1 = code.find("static bool tw_iosurface_empty_kalloc(")
    i_w2 = code.find("static bool tw_iosurface_kmem_alloc_spray(")
    i_w3 = code.find("static void tw_iosurface_remove_property(")
    check(0 < i_enum < i_tr < i_h < i_w1 < i_w2 < i_w3,
          f"位置序应为 enum < tw_transpose < tw_iosurface_call < empty_kalloc < "
          f"kmem_alloc_spray < remove_property（{i_enum}/{i_tr}/{i_h}/{i_w1}/{i_w2}/{i_w3}）")

    # ---- 4. 文本重建等价 ----
    ORIG_LINES_1 = [
        "uint64_t output[4] = {0};",
        "uint32_t out_count = 4;",
        "kern_return_t kr = IOConnectCallMethod(",
        "g_iosurface_userclient, kIOSurfaceSelectorEmptyKalloc,",
        "input, 2, NULL, 0, output, &out_count, NULL, NULL);",
        "return kr == KERN_SUCCESS;",
    ]
    ORIG_LINES_2 = [
        "uint64_t output[4] = {0};",
        "uint32_t out_count = 4;",
        "kern_return_t kr = IOConnectCallMethod(",
        "g_iosurface_userclient, kIOSurfaceSelectorKmemAllocSpray,",
        "input, 4, NULL, 0, output, &out_count, NULL, NULL);",
        "return kr == KERN_SUCCESS;",
    ]
    if h:
        body = h.split("{", 1)[1].rsplit("}", 1)[0]
        b1 = body.replace("g_iosurface_userclient, selector,", "g_iosurface_userclient, kIOSurfaceSelectorEmptyKalloc,")
        b1 = b1.replace("input, input_count,", "input, 2,")
        check(norm_lines(b1) == ORIG_LINES_1,
              f"helper 重建为 empty_kalloc 形态后与原始 6 行不一致:\n  {norm_lines(b1)}")
        b2 = body.replace("g_iosurface_userclient, selector,", "g_iosurface_userclient, kIOSurfaceSelectorKmemAllocSpray,")
        b2 = b2.replace("input, input_count,", "input, 4,")
        check(norm_lines(b2) == ORIG_LINES_2,
              f"helper 重建为 kmem_alloc_spray 形态后与原始 6 行不一致:\n  {norm_lines(b2)}")

    # ---- 5. git 基线对拍 ----
    base = git_base_file("src/exploit/TimeWasteExploit.cpp")
    if base is not None:
        check(base.count("output[4] = {0}") == 2,
              f"基线里 output[4] 应 2 处，实际 {base.count('output[4] = {0}')}")
        check(base.count("out_count = 4") == 2,
              f"基线里 out_count = 4 应 2 处，实际 {base.count('out_count = 4')}")
        check("tw_iosurface_call" not in base, "基线不应已有本轮 helper")
        check(code.count("output[4] = {0}") == 1, "当前版本 output[4] 应只剩 1 处")
    else:
        print("SKIP  git 基线不可用")

    # ---- 6. Linux 探针真编译真跑 ----
    h_full = func_full(code, h_sig)
    w1_full = func_full(code, "static bool tw_iosurface_empty_kalloc(")
    w2_full = func_full(code, "static bool tw_iosurface_kmem_alloc_spray(")
    check(h_full is not None and w1_full is not None and w2_full is not None,
          "探针前提不全（helper / wrapper 全文抽不出）")
    if h_full and w1_full and w2_full:
        probe = SCRATCH / "timewaste_iosurface_call_probe.cpp"
        SCRATCH.mkdir(parents=True, exist_ok=True)
        probe_src = (
            PROBE_STUB
            + "\n" + h_full + "\n\n"
            + w1_full + "\n\n"
            + w2_full + "\n\n"
            + PROBE_MAIN
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "timewaste_iosurface_call_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-600:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-400:]}")
            check("PROBE-FAIL" not in rr.stdout, f"探针有 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("timewaste_iosurface_call_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")

    print(f"[test_timewaste_iosurface_call] checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails[:30]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
