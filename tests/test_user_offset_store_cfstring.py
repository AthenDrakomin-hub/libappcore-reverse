#!/usr/bin/env python3
"""test_user_offset_store_cfstring.py — 第 78 轮：UserOffsetStore 七处 CFStringCreateWithCString 收口对拍

第 78 轮把 src/kernel/UserOffsetStore.cpp 里六处 Numeric/String 存取函数中逐字同形的
CFString 构造（`CFStringCreateWithCString(kCFAllocatorDefault, full_key,
kCFStringEncodingUTF8);` ×6 + `... value ...` ×1）收口为文件内静态 helper：
    #if defined(__APPLE__)
    static CFStringRef UOSMakeCFString(const char* s) {
        return CFStringCreateWithCString(kCFAllocatorDefault, s, kCFStringEncodingUTF8);
    }
    #endif
（置于 FormatKey 之后、file_get 之前；667 → 670 行，净 +3：新增 10 行（含注释空行）- 7 处各收 1 行）

做六件事：
  1. 断言 helper 签名/体内形态（单 return / 三实参逐项 kCFAllocatorDefault / s / kCFStringEncodingUTF8 /
     返回原调结果），且被 #if defined(__APPLE__) ... #endif 包住
  2. 断言 helper 位置：在 FormatKey 之后、file_get 之前（且全文件仅 1 处定义）
  3. 断言七处调用点：`CFStringRef cfKey = UOSMakeCFString(full_key);` ×6（LoadRaw / SaveRaw /
     RemoveRaw / LoadStringRaw / SaveStringRaw / RemoveStringRaw 各 1）、
     `CFStringRef cfVal = UOSMakeCFString(value);` ×1（SaveStringRaw）；
     剥注释后全文件 `CFStringCreateWithCString(` 只剩 helper 内 1 处
  4. git 基线对拍（固定 BASE_COMMIT=7f10196，不用 HEAD）：基线 `CFStringCreateWithCString(` 7 处、
     无 UOSMakeCFString、行数 667；当前 1 处 / 9 处（1 定义 + 8 引用）/ 670 行
  5. 文本重建等价：去掉 helper 块 + 2 种 CALL 行换回旧 2 行原文后逐字 == 基线
  6. Linux g++ 探针：抽 UOSMakeCFString 原文 + 最小 CF stub（CFStringRef / kCFAllocatorDefault /
     kCFStringEncodingUTF8 / CFStringCreateWithCString 记录实参）真编译真跑，覆盖：
     返回值透传 / 记录到 cStr 指针 / 编码常量 0x08000100 / 第二次调用参数更新 / stub 返回 NULL 时透传 NULL

该文件含 CoreFoundation 依赖（#if defined(__APPLE__) 才编），Linux 可整体编译但不走 CF 分支，
因此测试走「源码静态对拍 + 文本重建 + 基线对拍 + 片段探针真编译」。

运行: python3 tests/test_user_offset_store_cfstring.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/kernel/UserOffsetStore.cpp"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "7f10196"  # 第 77 轮 commit（固定 hash，避免提交本轮后 HEAD 漂移）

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
    return re.sub(r"//[^\n]*", "", text)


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
                return src[i:k + 1]
    return None


def git_base_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"],
                       cwd=ROOT, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


OLD_KEY_BLOCK = (
    "    CFStringRef cfKey = CFStringCreateWithCString(kCFAllocatorDefault, full_key,\n"
    "                                                  kCFStringEncodingUTF8);\n"
)
OLD_VAL_BLOCK = (
    "    CFStringRef cfVal = CFStringCreateWithCString(kCFAllocatorDefault, value,\n"
    "                                                  kCFStringEncodingUTF8);\n"
)
NEW_KEY_LINE = "    CFStringRef cfKey = UOSMakeCFString(full_key);\n"
NEW_VAL_LINE = "    CFStringRef cfVal = UOSMakeCFString(value);\n"

HELPER_BLOCK = (
    "\n#if defined(__APPLE__)\n"
    "// 第 78 轮：CFString 构造收口。LoadRaw / SaveRaw / RemoveRaw / LoadStringRaw /\n"
    "// SaveStringRaw / RemoveStringRaw 七处逐字同形的\n"
    "// `CFStringCreateWithCString(kCFAllocatorDefault, <str>, kCFStringEncodingUTF8)`\n"
    "// （6 处 full_key + 1 处 value）→ UOSMakeCFString(s)。语义逐项不变（原样转调，参数一致）。\n"
    "static CFStringRef UOSMakeCFString(const char* s) {\n"
    "    return CFStringCreateWithCString(kCFAllocatorDefault, s, kCFStringEncodingUTF8);\n"
    "}\n"
    "#endif\n"
)

HELPER_SIG = "static CFStringRef UOSMakeCFString(const char* s)"

SIX_FUNCS = [
    "bool UserOffsetStore::LoadRaw(const char* full_key, uint64_t* out, uint64_t fallback)",
    "bool UserOffsetStore::SaveRaw(const char* full_key, uint64_t value)",
    "bool UserOffsetStore::RemoveRaw(const char* full_key)",
    "bool UserOffsetStore::LoadStringRaw(const char* full_key, char* out, size_t out_size)",
    "bool UserOffsetStore::SaveStringRaw(const char* full_key, const char* value)",
    "bool UserOffsetStore::RemoveStringRaw(const char* full_key)",
]


def main():
    src = SRC.read_text(encoding="utf-8")
    base = git_base_file("src/kernel/UserOffsetStore.cpp")
    check(len(base) > 0, f"取不到基线 {BASE_COMMIT}:src/kernel/UserOffsetStore.cpp")
    if not base:
        print(f"\n[test_user_offset_store_cfstring] checks={checks} fails={len(fails)}")
        return 1

    code_now = strip_comments(src)
    code_base = strip_comments(base)

    # ---- 1. helper 形态 ----
    hb = func_body(src, HELPER_SIG)
    check(hb is not None, f"缺 helper {HELPER_SIG}")
    if hb:
        check("return CFStringCreateWithCString(kCFAllocatorDefault, s, kCFStringEncodingUTF8);" in hb,
              "helper 体内 return 形态与预期不符（应原样转调三实参）")
        check(hb.count("return ") == 1, f"helper 应只有 1 个 return，实测 {hb.count('return ')}")
        check("CFStringCreateWithCString(" in hb, "helper 体内未调 CFStringCreateWithCString")
        check("if (" not in hb, "helper 体内不应有分支（原样转调）")
        check("kCFStringEncodingUTF8" in hb and "kCFAllocatorDefault" in hb,
              "helper 缺 kCFAllocatorDefault / kCFStringEncodingUTF8")
    # 被 #if defined(__APPLE__) ... #endif 包住
    i_def = src.find(HELPER_SIG)
    check(i_def > 0, "找不到 helper 定义位置")
    if i_def > 0:
        i_if = src.rfind("#if defined(__APPLE__)", 0, i_def)
        i_end = src.find("#endif", i_def)
        check(i_if >= 0 and i_end > i_def, "helper 不在 #if defined(__APPLE__) ... #endif 块内")
        if i_end > i_def:
            i_end += len("#endif")  # 切片含 #endif 本身
        # 两标记之间不能有其它 #if / #endif（说明是同一块）
        seg = src[i_if:i_end]
        check(seg.count("#if") == 1 and seg.count("#endif") == 1,
              "helper 所在 #if 块内出现了嵌套 #if/#endif")

    # ---- 2. 位置序：FormatKey < helper < file_get ----
    i_fk = src.find("static void FormatKey(const char* key, char* out, size_t out_size)")
    i_fg = src.find("static bool file_get(const char* path, const char* full_key, uint64_t* out)")
    check(i_fk > 0, "找不到 FormatKey")
    check(i_fg > 0, "找不到 file_get")
    check(i_fk < i_def < i_fg, "helper 应位于 FormatKey 之后、file_get 之前")
    check(src.count(HELPER_SIG) == 1, f"helper 定义应只 1 处，实测 {src.count(HELPER_SIG)}")

    # ---- 3. 七处调用点 ----
    check(code_now.count("CFStringCreateWithCString(") == 1,
          f"剥注释后 CFStringCreateWithCString( 应只剩 helper 内 1 处，实测 "
          f"{code_now.count('CFStringCreateWithCString(')}")
    check(code_now.count("CFStringRef cfKey = UOSMakeCFString(full_key);") == 6,
          f"UOSMakeCFString(full_key) 调用应 6 处，实测 "
          f"{code_now.count('CFStringRef cfKey = UOSMakeCFString(full_key);')}")
    check(code_now.count("CFStringRef cfVal = UOSMakeCFString(value);") == 1,
          f"UOSMakeCFString(value) 调用应 1 处，实测 "
          f"{code_now.count('CFStringRef cfVal = UOSMakeCFString(value);')}")
    check(code_now.count("UOSMakeCFString(") == 1 + 7,
          f"剥注释后 UOSMakeCFString( 应为 1 定义 + 7 调用 = 8，实测 {code_now.count('UOSMakeCFString(')}")
    check(code_now.count("UOSMakeCFString(full_key);") == 6,
          "UOSMakeCFString(full_key) 应 6 处")
    check(code_now.count("UOSMakeCFString(value);") == 1,
          "UOSMakeCFString(value) 应 1 处")

    for sig in SIX_FUNCS:
        b = func_body(src, sig)
        check(b is not None, f"取不到 {sig.split('::')[1].split('(')[0]} 函数体")
        if not b:
            continue
        cb = strip_comments(b)
        n = cb.count("UOSMakeCFString(full_key)")
        check(n == 1, f"{sig.split('::')[1].split('(')[0]} 体内 UOSMakeCFString(full_key) 应 1 处，实测 {n}")
        check("CFStringCreateWithCString(" not in cb,
              f"{sig.split('::')[1].split('(')[0]} 体内仍残留 CFStringCreateWithCString")

    # SaveStringRaw 体内既有 cfKey 又有 cfVal 两处
    ssr = func_body(src, "bool UserOffsetStore::SaveStringRaw(const char* full_key, const char* value)")
    if ssr:
        cssr = strip_comments(ssr)
        check(cssr.count("UOSMakeCFString(value)") == 1, "SaveStringRaw 体内应有 1 处 UOSMakeCFString(value)")
        check(cssr.count("UOSMakeCFString(") == 2,
              f"SaveStringRaw 体内应恰 2 处 UOSMakeCFString（full_key + value），实测 {cssr.count('UOSMakeCFString(')}")
        # 两行顺序：cfKey 在 cfVal 之前
        check(cssr.find("cfKey = UOSMakeCFString(full_key)") < cssr.find("cfVal = UOSMakeCFString(value)"),
              "SaveStringRaw 内 cfKey 应在 cfVal 之前")

    # ---- 4. 基线对拍（固定 hash）----
    check(code_base.count("CFStringCreateWithCString(") == 7,
          f"基线 CFStringCreateWithCString( 应 7 处，实测 {code_base.count('CFStringCreateWithCString(')}")
    check(code_base.count("UOSMakeCFString") == 0,
          f"基线不应有 UOSMakeCFString，实测 {code_base.count('UOSMakeCFString')}")
    check(base.count(OLD_KEY_BLOCK) == 6,
          f"基线 full_key 旧块应 6 处，实测 {base.count(OLD_KEY_BLOCK)}")
    check(base.count(OLD_VAL_BLOCK) == 1,
          f"基线 value 旧块应 1 处，实测 {base.count(OLD_VAL_BLOCK)}")
    check(len(base.splitlines()) == 667, f"基线行数应 667，实测 {len(base.splitlines())}")
    check(len(src.splitlines()) == 670, f"当前行数应 670，实测 {len(src.splitlines())}")
    # #if defined(__APPLE__) / #endif 对数：基线 7 对，本轮新增 helper 的 1 对 → 8 对
    check(src.count("#if defined(__APPLE__)") == base.count("#if defined(__APPLE__)") + 1,
          f"#if defined(__APPLE__) 计数应为基线+1: {src.count('#if defined(__APPLE__)')} vs "
          f"{base.count('#if defined(__APPLE__)')}")
    check(src.count("#endif") == base.count("#endif") + 1,
          f"#endif 计数应为基线+1: {src.count('#endif')} vs {base.count('#endif')}")
    check(base.count("#if defined(__APPLE__)") == 7,
          f"基线 #if defined(__APPLE__) 应 7 对，实测 {base.count('#if defined(__APPLE__)')}")
    check(src.count("#if defined(__APPLE__)") == 8,
          f"#if defined(__APPLE__) 应 8（基线 7 + 新增 helper 1），实测 {src.count('#if defined(__APPLE__)')}")

    # ---- 5. 文本重建等价 ----
    check(src.count(HELPER_BLOCK) == 1,
          f"HELPER_BLOCK 应恰出现 1 次，实测 {src.count(HELPER_BLOCK)}")
    rebuilt = src.replace(HELPER_BLOCK, "")
    rebuilt = rebuilt.replace(NEW_KEY_LINE, OLD_KEY_BLOCK)
    rebuilt = rebuilt.replace(NEW_VAL_LINE, OLD_VAL_BLOCK)
    check(rebuilt == base,
          "文本重建（删 helper 块 + 换回旧 2 行原文）与基线不逐字相等（说明本轮有额外改动）")
    if rebuilt != base:
        a, b = rebuilt.splitlines(), base.splitlines()
        for idx in range(min(len(a), len(b))):
            if a[idx] != b[idx]:
                print(f"  first diff line {idx + 1}:\n    rebuilt: {a[idx]!r}\n    base   : {b[idx]!r}")
                break
        if len(a) != len(b):
            print(f"  line count rebuilt={len(a)} base={len(b)}")

    # ---- 6. Linux g++ 探针 ----
    hb_clean = func_body(src, HELPER_SIG)
    check(hb_clean is not None, "探针抽取 helper 失败")
    if hb_clean:
        SCRATCH.mkdir(exist_ok=True)
        probe = SCRATCH / "user_offset_store_cfstring_probe.cpp"
        probe.write_text(
            "#include <cstdio>\n"
            "#include <cstring>\n"
            "typedef const void* CFStringRef;\n"
            "typedef const void* CFAllocatorRef;\n"
            "typedef unsigned int CFStringEncoding;\n"
            "static const CFAllocatorRef kCFAllocatorDefault = nullptr;\n"
            "enum { kCFStringEncodingUTF8 = 0x08000100 };\n"
            "static int g_calls = 0;\n"
            "static const char* g_last_s = nullptr;\n"
            "static CFStringEncoding g_last_enc = 0;\n"
            "static CFAllocatorRef g_last_alloc = nullptr;\n"
            "static bool g_ret_null = false;\n"
            "static CFStringRef CFStringCreateWithCString(CFAllocatorRef alloc, const char* s,\n"
            "                                             CFStringEncoding enc) {\n"
            "    g_calls++;\n"
            "    g_last_alloc = alloc;\n"
            "    g_last_s = s;\n"
            "    g_last_enc = enc;\n"
            "    return g_ret_null ? nullptr : (CFStringRef)s;\n"
            "}\n"
            + hb_clean + "\n"
            "static int fails = 0;\n"
            "static void chk(bool c, const char* m) { if (!c) { printf(\"FAIL %s\\n\", m); fails++; } }\n"
            "int main() {\n"
            "    CFStringRef r = UOSMakeCFString(\"lara.offset.x\");\n"
            "    chk(g_calls == 1, \"first call count\");\n"
            "    chk(g_last_s != nullptr && strcmp(g_last_s, \"lara.offset.x\") == 0, \"first call cStr\");\n"
            "    chk(g_last_enc == 0x08000100u, \"first call encoding\");\n"
            "    chk(g_last_alloc == kCFAllocatorDefault, \"first call allocator\");\n"
            "    chk(r == (CFStringRef)\"lara.offset.x\", \"return passthrough\");\n"
            "    CFStringRef r2 = UOSMakeCFString(\"value\");\n"
            "    chk(g_calls == 2, \"second call count\");\n"
            "    chk(g_last_s != nullptr && strcmp(g_last_s, \"value\") == 0, \"second call cStr\");\n"
            "    chk(r2 != nullptr && strcmp((const char*)r2, \"value\") == 0, \"second return passthrough\");\n"
            "    g_ret_null = true;\n"
            "    CFStringRef r3 = UOSMakeCFString(\"x\");\n"
            "    chk(g_calls == 3, \"third call count\");\n"
            "    chk(r3 == nullptr, \"NULL passthrough\");\n"
            "    g_ret_null = false;\n"
            "    printf(\"user_offset_store_cfstring_probe %s\\n\", fails ? \"FAIL\" : \"OK\");\n"
            "    return fails ? 1 : 0;\n"
            "}\n", encoding="utf-8")
        exe = SCRATCH / "user_offset_store_cfstring_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            str(probe), "-o", str(exe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode}: {rr.stdout}{rr.stderr}")
            check("user_offset_store_cfstring_probe OK" in rr.stdout,
                  f"探针未输出 OK: {rr.stdout[:200]}")

    print(f"\n[test_user_offset_store_cfstring] checks={checks} fails={len(fails)}")
    if fails:
        for f in fails:
            print("  -", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
