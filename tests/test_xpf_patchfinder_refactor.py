#!/usr/bin/env python3
"""test_xpf_patchfinder_refactor.py — 第 62 轮：XpfPatchfinder 两个解析循环收口对拍

第 62 轮把 src/kernel/XpfPatchfinder.cpp 里两处完全相同的循环体收口：
  ResolveOffsetSet（kOffsetItemNames / kXpfFieldCount，输出 resolve_offset_set）
    / ResolveGlobals（kGlobalItemNames / kXpfGlobalCount，输出 resolve_globals）
    → static int ResolveNamesInto(XpfPatchfinder& pf, void* dict,
                                  const char* const* names, int count,
                                  uint64_t* out_values, bool* out_ok, const char* tag)

做五件事：
  1. 断言 ResolveNamesInto 签名与体内形态（count 循环 / names[i] 判空 skip / ResolveItem 命中
     写 out_values[i] 与 out_ok[i] 并 resolved++ / printf 带 tag 与 %d/%d / return resolved）
  2. 断言 ResolveOffsetSet / ResolveGlobals 只留「空指针守卫 + 两条 memset + 一行转调」，
     反向断言原循环体（for / ResolveItem(dict / printf 旧串）已清零
  3. 断言调用实参逐项（kOffsetItemNames / kXpfFieldCount / "resolve_offset_set"；
     kGlobalItemNames / kXpfGlobalCount / "resolve_globals"），且 19 项表 / 14 项表长度对得上
  4. 计数：ResolveNamesInto( == 3（1 定义 + 2 调用）；pf.ResolveItem( == 1；位置在
     XpfPatchfinder::ResolveItem 定义之后、ResolveOffsetSet 之前
  5. Linux 探针：抽 ResolveNamesInto 原文 + 最小 XpfPatchfinder stub 真编译真跑
     （命中/跳过 nullptr/未命中/out 数组写入位置/dict 透传/count=0/全 nullptr/printf tag）

运行: python3 tests/test_xpf_patchfinder_refactor.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/kernel/XpfPatchfinder.cpp"
HEADER = ROOT / "include/kernel/XpfPatchfinder.h"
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


STUB_CLASS = r'''
// 最小 stub：只保留 helper 用到的 ResolveItem
class XpfPatchfinder {
public:
    int calls = 0;
    void* last_dict = nullptr;
    const char* last_name = nullptr;

    bool ResolveItem(void* dict, const char* itemName, uint64_t* outValue) {
        ++calls;
        last_dict = dict;
        last_name = itemName;
        if (!itemName) return false;
        if (strncmp(itemName, "kernel", 6) != 0) return false;   // 只认 kernel* 前缀
        *outValue = 0x1000ULL + (uint64_t)strlen(itemName);
        return true;
    }
};
'''

# 第 101 轮：ResolveNamesInto 在 tag == "resolve_offset_set" 时调 LogOffsetGaps（同 .cpp 内 static helper）。
# 探针只抽 helper 原文，因此这里补一个同签名 stub，并记录入参供探针断言。
GAP_STUB = r'''
static int g_gap_log_calls = 0;
static int g_gap_log_last_count = -1;
static int g_gap_log_last_ok = -1;
static void LogOffsetGaps(int count, const bool* out_ok) {
    ++g_gap_log_calls;
    g_gap_log_last_count = count;
    int ok = 0;
    if (out_ok) for (int i = 0; i < count; i++) if (out_ok[i]) ++ok;
    g_gap_log_last_ok = ok;
}
'''

PROBE = r'''
static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}

int main(void) {
    XpfPatchfinder pf;
    int fake_dict = 0x1234;

    // ---- 1. 混合表：nil / 命中 / 未命中 交替 ----
    {
        const char* names[6] = {
            "a",                          // i=0 未命中（不以 kernel 开头）
            nullptr,                      // i=1 nullptr → skip
            "kernelSymbol.allproc",       // i=2 命中
            "kernelStruct.proc.struct_size", // i=3 命中
            "b",                          // i=4 未命中
            "kernelConstant.pointer_mask" // i=5 命中
        };
        uint64_t vals[6];
        bool oks[6];
        for (int i = 0; i < 6; i++) { vals[i] = 0xDEADULL; oks[i] = true; }
        pf.calls = 0;
        int n = ResolveNamesInto(pf, &fake_dict, names, 6, vals, oks, "resolve_offset_set");
        chk(n == 3, "命中数应为 3");
        chk(pf.calls == 5, "ResolveItem 调用 5 次（nullptr 项 skip 不调）");
        chk(oks[0] == true && vals[0] == 0xDEADULL, "i=0 未命中：out_ok / vals 保持不动（初值 true / 0xDEAD）");
        chk(vals[1] == 0xDEADULL && oks[1] == true, "i=1 nullptr：整项跳过、不动");
        chk(oks[2] == true && vals[2] == 0x1000ULL + strlen("kernelSymbol.allproc"), "i=2 命中值");
        chk(oks[3] == true && vals[3] == 0x1000ULL + strlen("kernelStruct.proc.struct_size"), "i=3 命中值");
        chk(vals[4] == 0xDEADULL, "i=4 未命中：vals 不动");
        chk(oks[5] == true && vals[5] == 0x1000ULL + strlen("kernelConstant.pointer_mask"), "i=5 命中值");
        chk(pf.last_dict == &fake_dict, "dict 透传给 ResolveItem");
        // 第 101 轮：resolve_offset_set 的未解析原因打印只调一次，入参 (count, out_ok) 原样透传
        chk(g_gap_log_calls == 1, "LogOffsetGaps 在 resolve_offset_set 时调 1 次");
        chk(g_gap_log_last_count == 6, "LogOffsetGaps 收到 count=6");
        chk(g_gap_log_last_ok == 6, "LogOffsetGaps 收到 out_ok 里 6 项为 true（case1 初值全 true，helper 只写命中项）");
    }

    // ---- 2. count = 0 → 0，不调 ResolveItem ----
    {
        uint64_t vals[2] = {0xAA, 0xBB};
        bool oks[2] = {true, true};
        pf.calls = 0;
        int n = ResolveNamesInto(pf, &fake_dict, nullptr, 0, vals, oks, "empty");
        chk(n == 0, "count=0 → 0");
        chk(pf.calls == 0, "count=0 不调 ResolveItem");
        chk(vals[0] == 0xAA && vals[1] == 0xBB, "count=0 不动 out 数组");
    }

    // ---- 3. 全 nullptr 表 → 0，不调 ResolveItem ----
    {
        const char* names[3] = {nullptr, nullptr, nullptr};
        uint64_t vals[3] = {7, 8, 9};
        bool oks[3] = {false, false, false};
        pf.calls = 0;
        int n = ResolveNamesInto(pf, &fake_dict, names, 3, vals, oks, "all_null");
        chk(n == 0, "全 nullptr → 0");
        chk(pf.calls == 0, "全 nullptr 不调 ResolveItem");
    }

    // ---- 4. 全命中 ----
    {
        const char* names[2] = {"kernelSymbol.allproc", "kernelSymbol.kernproc"};
        uint64_t vals[2] = {0, 0};
        bool oks[2] = {false, false};
        pf.calls = 0;
        int n = ResolveNamesInto(pf, &fake_dict, names, 2, vals, oks, "resolve_globals");
        chk(n == 2, "全命中 → 2");
        chk(pf.calls == 2, "全命中调 2 次");
        chk(oks[0] && oks[1], "全命中 out_ok 全 true");
    }

    printf("xpf_patchfinder_refactor_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = CPP.read_text(encoding="utf-8")
    code = strip_comments(src)
    hdr = HEADER.read_text(encoding="utf-8")

    # ---------- 0. 前提 ----------
    check(CPP.exists(), "XpfPatchfinder.cpp 存在")
    check('#include "kernel/XpfPatchfinder.h"' in code, "仍 include kernel/XpfPatchfinder.h")
    check("namespace kernel {" in code, "仍 namespace kernel")
    check("} // namespace kernel" in src, "仍以 } // namespace kernel 收尾")

    # ---------- 1. ResolveNamesInto 形态 ----------
    helper = func_full(code, "static int ResolveNamesInto(XpfPatchfinder& pf, void* dict,")
    check(helper is not None, "缺 ResolveNamesInto（第 62 轮）")
    hb = func_body(code, "static int ResolveNamesInto(XpfPatchfinder& pf, void* dict,")
    check(hb is not None, "ResolveNamesInto 函数体存在")
    if hb:
        check("int resolved = 0;" in hb, "ResolveNamesInto 缺 resolved 初值")
        check("for (int i = 0; i < count; i++) {" in hb, "ResolveNamesInto 未按 count 循环")
        check("const char* name = names[i];" in hb, "ResolveNamesInto 未取 names[i]")
        check("if (!name) continue;" in hb, "ResolveNamesInto 未跳过 nullptr 项")
        check("uint64_t v = 0;" in hb, "ResolveNamesInto 缺 v 初值")
        check("if (pf.ResolveItem(dict, name, &v)) {" in hb,
              "ResolveNamesInto 未走 pf.ResolveItem(dict, name, &v)")
        check("out_values[i] = v;" in hb, "ResolveNamesInto 未写 out_values[i]")
        check("out_ok[i] = true;" in hb, "ResolveNamesInto 未写 out_ok[i]")
        check("resolved++;" in hb, "ResolveNamesInto 未累加 resolved")
        check('printf("[*] XpfPatchfinder: %s \\u2192 %d/%d\\n", tag, resolved, count);' in hb
              or 'printf("[*] XpfPatchfinder: %s → %d/%d\\n", tag, resolved, count);' in hb,
              "ResolveNamesInto 的 printf 应带 tag / resolved / count")
        check("return resolved;" in hb, "ResolveNamesInto 缺 return resolved")
        check("memset" not in hb, "ResolveNamesInto 不做 memset（保留在调用点）")
        check("ResolveOffsetSet" not in hb and "ResolveGlobals" not in hb,
              "ResolveNamesInto 不应引用具体字段表/函数名")

    # ---------- 2. 两个调用点 ----------
    os_ = func_body(code, "XpfPatchfinder::ResolveOffsetSet(void* dict, uint64_t* out_values, bool* out_ok)")
    check(os_ is not None, "ResolveOffsetSet 存在")
    if os_:
        check("if (!out_values || !out_ok) return 0;" in os_,
              "ResolveOffsetSet 缺空指针守卫")
        check("memset(out_values, 0, sizeof(uint64_t) * kXpfFieldCount);" in os_,
              "ResolveOffsetSet 缺 out_values 清零")
        check("memset(out_ok, 0, sizeof(bool) * kXpfFieldCount);" in os_,
              "ResolveOffsetSet 缺 out_ok 清零")
        check('return ResolveNamesInto(*this, dict, kOffsetItemNames, (int)kXpfFieldCount,' in os_,
              "ResolveOffsetSet 未转调 ResolveNamesInto（表名/长度实参不对）")
        check('out_values, out_ok, "resolve_offset_set");' in os_,
              "ResolveOffsetSet 转调实参 out_values/out_ok/tag 不对")
        for gone in ("for (int i", "ResolveItem(dict", "resolved", "printf"):
            check(gone not in os_, f"ResolveOffsetSet 仍残留旧循环体: {gone}")

    gl = func_body(code, "XpfPatchfinder::ResolveGlobals(void* dict, uint64_t* out_values, bool* out_ok)")
    check(gl is not None, "ResolveGlobals 存在")
    if gl:
        check("if (!out_values || !out_ok) return 0;" in gl, "ResolveGlobals 缺空指针守卫")
        check("memset(out_values, 0, sizeof(uint64_t) * kXpfGlobalCount);" in gl,
              "ResolveGlobals 缺 out_values 清零")
        check("memset(out_ok, 0, sizeof(bool) * kXpfGlobalCount);" in gl,
              "ResolveGlobals 缺 out_ok 清零")
        check('return ResolveNamesInto(*this, dict, kGlobalItemNames, (int)kXpfGlobalCount,' in gl,
              "ResolveGlobals 未转调 ResolveNamesInto（表名/长度实参不对）")
        check('out_values, out_ok, "resolve_globals");' in gl,
              "ResolveGlobals 转调实参 out_values/out_ok/tag 不对")
        for gone in ("for (int i", "ResolveItem(dict", "resolved", "printf"):
            check(gone not in gl, f"ResolveGlobals 仍残留旧循环体: {gone}")

    # ---------- 3. 表长度 / 枚举 --------------------------------------
    for name, pat in (("kOffsetItemNames[kXpfFieldCount]", r"static const char\* const kOffsetItemNames\[kXpfFieldCount\] = \{"),
                      ("kGlobalItemNames[kXpfGlobalCount]", r"static const char\* const kGlobalItemNames\[kXpfGlobalCount\] = \{")):
        check(re.search(pat, code) is not None, f"{name} 表定义丢失")
    check("kXpfFieldCount" in hdr and "kXpfGlobalCount" in hdr,
          "header 缺 kXpfFieldCount / kXpfGlobalCount 枚举")

    # ---------- 4. 计数与位置 ----------
    check(code.count("ResolveNamesInto(") == 3,
          f"ResolveNamesInto( 计数应为 3（1 定义 + 2 调用），实际 {code.count('ResolveNamesInto(')}")
    check("pf.ResolveItem(dict, name, &v)" in code,
          "helper 应走 pf.ResolveItem(dict, name, &v)")
    check(code.count("ResolveItem(dict") == 1,
          f"剩余 ResolveItem(dict 直调应只有 helper 内 1 处，实际 {code.count('ResolveItem(dict')}")
    check("XpfPatchfinder::ResolveItem(" in code, "ResolveItem 成员定义仍在")
    i_item = src.find("XpfPatchfinder::ResolveItem(")
    i_helper = src.find("static int ResolveNamesInto(")
    i_offset = src.find("XpfPatchfinder::ResolveOffsetSet(")
    i_global = src.find("XpfPatchfinder::ResolveGlobals(")
    check(0 < i_item < i_helper < i_offset < i_global,
          f"位置应为 ResolveItem < ResolveNamesInto < ResolveOffsetSet < ResolveGlobals（实际 {i_item}/{i_helper}/{i_offset}/{i_global}）")

    # ---------- 5. Linux 探针 ----------
    if helper:
        probe = SCRATCH / "xpf_patchfinder_refactor_probe.cpp"
        SCRATCH.mkdir(parents=True, exist_ok=True)
        stub_cls = (STUB_CLASS if 'STUB_CLASS' in globals() else '')
        probe_src = (
            "#include <cstdint>\n#include <cstdio>\n#include <cstring>\n#include <cstddef>\n\n"
            + stub_cls + "\n\n" + GAP_STUB + "\n\n" + helper + "\n\n" + PROBE
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "xpf_patchfinder_refactor_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-600:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-400:]}")
            check("PROBE-FAIL" not in rr.stdout, f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("xpf_patchfinder_refactor_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")
            check("[*] XpfPatchfinder: resolve_offset_set → 3/6" in rr.stdout,
                  "探针 printf 应打印 resolve_offset_set tag 与 3/6")
            check("[*] XpfPatchfinder: resolve_globals → 2/2" in rr.stdout,
                  "探针 printf 应打印 resolve_globals tag 与 2/2")
    else:
        check(False, "探针前提不全，未编译")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails[:30]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
