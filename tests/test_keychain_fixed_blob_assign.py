#!/usr/bin/env python3
"""test_keychain_fixed_blob_assign.py — 第 81 轮：KeychainServer 两处固定布局字段拷贝收口对拍

第 81 轮把 src/acquisition/KeychainServer.cpp 里 DecryptBlobV5Plus 两处逐字同形的
7 行字段拷贝（仅缩进不同：16 空格 / 8 空格）：

    keyclass = fixed.keyclass;
    wrapped_key = fixed.wrapped_key;
    wrapped_len = fixed.wrapped_len;
    iv = fixed.iv;
    tag = fixed.tag;
    ciphertext = fixed.ciphertext;
    ciphertext_len = fixed.ciphertext_len;

收口为文件内静态 helper（置于 ParseFixedBlobLayout 之后、aes_key_unwrap 之前）：

    static void AssignFixedBlobFields(const BlobFixedLayout& fixed,
                                      uint32_t& keyclass,
                                      const uint8_t*& wrapped_key, size_t& wrapped_len,
                                      const uint8_t*& iv, const uint8_t*& tag,
                                      const uint8_t*& ciphertext, size_t& ciphertext_len) {
        keyclass = fixed.keyclass;
        wrapped_key = fixed.wrapped_key;
        wrapped_len = fixed.wrapped_len;
        iv = fixed.iv;
        tag = fixed.tag;
        ciphertext = fixed.ciphertext;
        ciphertext_len = fixed.ciphertext_len;
    }

两处调用点（版本 7/8 回退分支与版本 5/6 分支）：

    AssignFixedBlobFields(fixed, keyclass, wrapped_key, wrapped_len,
                          iv, tag, ciphertext, ciphertext_len);

做六件事：
  1. helper 形态断言（签名 8 参逐项 / 体内 7 行逐行一致 / void 无 return / 无分支）
  2. 位置序：ParseFixedBlobLayout < helper < aes_key_unwrap
  3. 两处调用点在 DecryptBlobV5Plus 体内（各 1 处，缩进 16 / 8），且旧 7 行在调用点清零
  4. 计数对拍（剥注释，基线与当前双对拍）：七个 `= fixed.<field>;` 各 2 → 1、
     AssignFixedBlobFields( 0 → 3、ParseFixedBlobLayout( 3 → 3、BlobFixedLayout fixed; 2 → 2、
     行数 725 → 732；未动面（tail 四行 / v7 段 / 最终校验）保留
  5. 文本重建等价（删 helper 块 + 两处调用换回原 7 行后 == 基线全文）
     + git 基线 cef3124（第 80 轮）对拍
  6. Linux g++ 探针：抽 struct BlobFixedLayout + helper 原文，真编译真跑，覆盖
     七字段逐一拷贝 / fixed 不被修改 / 第二次调用覆盖旧值

该文件依赖 <CommonCrypto/CommonCrypto.h> / <sqlite3.h> 等，Linux 上可编译性有限，
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_keychain_fixed_blob_assign.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/acquisition/KeychainServer.cpp"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "cef3124"  # 第 80 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


def norm_lines(s):
    return [l.strip() for l in s.strip().splitlines() if l.strip()]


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


def body_of(src, sig):
    f = func_full(src, sig)
    if f is None:
        return None
    return f.split("{", 1)[1].rsplit("}", 1)[0]


def git_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


SIG_HELPER = "static void AssignFixedBlobFields("
SIG_PARSE = "static bool ParseFixedBlobLayout("
SIG_UNWRAP = "static bool aes_key_unwrap("
SIG_V5PLUS = "std::string KeychainServer::DecryptBlobV5Plus("

HELPER_LINES = [
    "keyclass = fixed.keyclass;",
    "wrapped_key = fixed.wrapped_key;",
    "wrapped_len = fixed.wrapped_len;",
    "iv = fixed.iv;",
    "tag = fixed.tag;",
    "ciphertext = fixed.ciphertext;",
    "ciphertext_len = fixed.ciphertext_len;",
]

CALL_LINE_1 = "AssignFixedBlobFields(fixed, keyclass, wrapped_key, wrapped_len,"
CALL_LINE_2 = "iv, tag, ciphertext, ciphertext_len);"

# (计数键, 基线期望, 当前期望)
COUNTS = [
    ("AssignFixedBlobFields(", 0, 3),
    ("keyclass = fixed.keyclass;", 2, 1),
    ("wrapped_key = fixed.wrapped_key;", 2, 1),
    ("wrapped_len = fixed.wrapped_len;", 2, 1),
    ("iv = fixed.iv;", 2, 1),
    ("tag = fixed.tag;", 2, 1),
    ("ciphertext = fixed.ciphertext;", 2, 1),
    ("ciphertext_len = fixed.ciphertext_len;", 2, 1),
    ("ParseFixedBlobLayout(", 3, 3),
    ("BlobFixedLayout fixed;", 2, 2),
    ("LayoutAfterWrappedKey(", 3, 3),
    ("iv = tail.iv;", 1, 1),
    ("ciphertext_len = tail.ciphertext_len;", 1, 1),
]

OLD_BLOCK_16 = "\n".join([" " * 16 + l for l in [
    "keyclass = fixed.keyclass;",
    "wrapped_key = fixed.wrapped_key;",
    "wrapped_len = fixed.wrapped_len;",
    "iv = fixed.iv;",
    "tag = fixed.tag;",
    "ciphertext = fixed.ciphertext;",
    "ciphertext_len = fixed.ciphertext_len;",
]]) + "\n"

OLD_BLOCK_8 = "\n".join([" " * 8 + l for l in [
    "keyclass = fixed.keyclass;",
    "wrapped_key = fixed.wrapped_key;",
    "wrapped_len = fixed.wrapped_len;",
    "iv = fixed.iv;",
    "tag = fixed.tag;",
    "ciphertext = fixed.ciphertext;",
    "ciphertext_len = fixed.ciphertext_len;",
]]) + "\n"

NEW_CALL_16 = (
    " " * 16 + CALL_LINE_1 + "\n" +
    " " * 38 + CALL_LINE_2 + "\n"
)
NEW_CALL_8 = (
    " " * 8 + CALL_LINE_1 + "\n" +
    " " * 30 + CALL_LINE_2 + "\n"
)


def build_probe(struct_src, helper_src):
    return r'''#include <cstdio>
#include <cstdint>
#include <cstddef>
''' + "\n" + struct_src + "\n\n" + helper_src + r'''

int main() {
    int ok = 1;
    BlobFixedLayout fixed;
    fixed.keyclass = 3;
    fixed.wrapped_key = (const uint8_t*)0x11;
    fixed.wrapped_len = 40;
    fixed.iv = (const uint8_t*)0x22;
    fixed.tag = (const uint8_t*)0x33;
    fixed.ciphertext = (const uint8_t*)0x44;
    fixed.ciphertext_len = 123;

    uint32_t kc = 0;
    const uint8_t* wk = nullptr;
    size_t wl = 0;
    const uint8_t* iv = nullptr;
    const uint8_t* tag = nullptr;
    const uint8_t* ct = nullptr;
    size_t ctl = 0;

    AssignFixedBlobFields(fixed, kc, wk, wl, iv, tag, ct, ctl);
    if (kc != 3) { ok = 0; printf("FAIL keyclass\n"); }
    if (wk != (const uint8_t*)0x11) { ok = 0; printf("FAIL wrapped_key\n"); }
    if (wl != 40) { ok = 0; printf("FAIL wrapped_len\n"); }
    if (iv != (const uint8_t*)0x22) { ok = 0; printf("FAIL iv\n"); }
    if (tag != (const uint8_t*)0x33) { ok = 0; printf("FAIL tag\n"); }
    if (ct != (const uint8_t*)0x44) { ok = 0; printf("FAIL ciphertext\n"); }
    if (ctl != 123) { ok = 0; printf("FAIL ciphertext_len\n"); }
    /* fixed 不被修改 */
    if (fixed.keyclass != 3 || fixed.wrapped_len != 40 || fixed.ciphertext_len != 123) {
        ok = 0; printf("FAIL fixed modified\n");
    }

    /* 第二次调用覆盖旧值 */
    fixed.keyclass = 6;
    fixed.wrapped_key = (const uint8_t*)0x55;
    fixed.wrapped_len = 24;
    fixed.iv = (const uint8_t*)0x66;
    fixed.tag = (const uint8_t*)0x77;
    fixed.ciphertext = (const uint8_t*)0x88;
    fixed.ciphertext_len = 456;
    AssignFixedBlobFields(fixed, kc, wk, wl, iv, tag, ct, ctl);
    if (kc != 6 || wk != (const uint8_t*)0x55 || wl != 24 || iv != (const uint8_t*)0x66 ||
        tag != (const uint8_t*)0x77 || ct != (const uint8_t*)0x88 || ctl != 456) {
        ok = 0; printf("FAIL second call\n");
    }

    if (ok) printf("keychain_fixed_blob_assign_probe OK\n");
    return ok ? 0 : 1;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/acquisition/KeychainServer.cpp")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 AssignFixedBlobFields 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"AssignFixedBlobFields 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("return" not in hb, "helper 应为 void，不应有 return")
        check("if (" not in hb, "helper 体内不应有分支")
        check(hb.count("=") == 7, f"helper 应恰 7 次赋值，实际 {hb.count('=')}")
        check("const BlobFixedLayout& fixed" in h, "helper 首参应为 const BlobFixedLayout&")
        for p in ("uint32_t& keyclass", "const uint8_t*& wrapped_key", "size_t& wrapped_len",
                  "const uint8_t*& iv", "const uint8_t*& tag",
                  "const uint8_t*& ciphertext", "size_t& ciphertext_len"):
            check(p in h, f"helper 签名缺形参 {p}")

    # ---- 2. 位置序 ----
    i_parse = src.find(SIG_PARSE)
    i_h = src.find(SIG_HELPER)
    i_unwrap = src.find(SIG_UNWRAP)
    check(0 <= i_parse < i_h < i_unwrap,
          f"位置序应为 ParseFixedBlobLayout < helper < aes_key_unwrap ({i_parse}/{i_h}/{i_unwrap})")

    # ---- 3. 两处调用点 ----
    v5 = body_of(src, SIG_V5PLUS)
    check(v5 is not None, "找不到 DecryptBlobV5Plus 方法")
    if v5:
        check(v5.count(CALL_LINE_1) == 2,
              f"DecryptBlobV5Plus 内 helper 调用应 2 处，实际 {v5.count(CALL_LINE_1)}")
        check(v5.count(CALL_LINE_2) == 2,
              f"DecryptBlobV5Plus 内调用续行应 2 处，实际 {v5.count(CALL_LINE_2)}")
        check("keyclass = fixed.keyclass;" not in v5, "DecryptBlobV5Plus 体内仍残留旧 7 行拷贝")
        check("iv = fixed.iv;" not in v5, "DecryptBlobV5Plus 体内仍残留旧 7 行拷贝 (iv)")
        check("ciphertext_len = fixed.ciphertext_len;" not in v5,
              "DecryptBlobV5Plus 体内仍残留旧 7 行拷贝 (ciphertext_len)")
        # ParseFixedBlobLayout 调用形态保留
        check("if (ParseFixedBlobLayout(data, len, &fixed)) {" in v5,
              "版本 7/8 回退分支的 ParseFixedBlobLayout 调用丢失")
        check('if (!ParseFixedBlobLayout(data, len, &fixed)) return "";' in v5,
              "版本 5/6 分支的 ParseFixedBlobLayout 调用丢失")
        # tail 四行保留
        check("iv = tail.iv;" in v5 and "ciphertext_len = tail.ciphertext_len;" in v5,
              "tail 回退四行丢失")
        # 最终校验保留
        check('if (ciphertext_len == 0 || keyclass == 0 || keyclass > 6) return "";' in v5,
              "最终 ciphertext_len/keyclass 校验丢失")
        # 调用点次序：第一次在 ParseFixedBlobLayout(data, len, &fixed) { 之后；第二次在 !Parse... 之后
        ia = v5.find("if (ParseFixedBlobLayout(data, len, &fixed)) {")
        ib = v5.find(CALL_LINE_1, ia)
        ic = v5.find('if (!ParseFixedBlobLayout(data, len, &fixed)) return "";')
        idd = v5.find(CALL_LINE_1, ic)
        check(0 <= ia < ib < ic < idd, "两处调用点应在各自 ParseFixedBlobLayout 之后")

    # 两处调用点缩进（16 / 8）存在
    check(NEW_CALL_16 in src, "缺 16 空格缩进调用点")
    check(NEW_CALL_8 in src, "缺 8 空格缩进调用点")

    # ---- 4. 计数对拍（剥注释） ----
    for key, exp_base, exp_cur in COUNTS:
        if base is not None:
            check(sbase.count(key) == exp_base,
                  f"基线 {key!r} 应 {exp_base}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == exp_cur,
              f"当前 {key!r} 应 {exp_cur}，实际 {ssrc.count(key)}")

    # 全文件 helper 调用总数
    check(ssrc.count(CALL_LINE_1) == 2, f"全文件 helper 调用行应 2 处，实际 {ssrc.count(CALL_LINE_1)}")

    # ---- 5. 文本重建等价 ----
    if base is not None:
        rebuilt = src

        # (a) 删 helper 注释块 + 函数块 + 尾部空行
        h_start_mark = "// 第 81 轮：DecryptBlobV5Plus 里两处逐字同形的 7 行字段拷贝"
        hs = rebuilt.find(h_start_mark)
        check(hs >= 0, "找不到 helper 注释块")
        if hs >= 0:
            h_end_mark = "    ciphertext_len = fixed.ciphertext_len;\n}\n\n"
            he = rebuilt.find(h_end_mark, hs)
            check(he >= 0, "找不到 helper 结尾")
            if he >= 0:
                rebuilt = rebuilt[:hs] + rebuilt[he + len(h_end_mark):]

        # (b) 两处调用点换回原 7 行（缩进 16 / 8）
        check(NEW_CALL_16 in rebuilt, "重建前缺 16 缩进调用点")
        check(NEW_CALL_8 in rebuilt, "重建前缺 8 缩进调用点")
        rebuilt = rebuilt.replace(NEW_CALL_16, OLD_BLOCK_16)
        rebuilt = rebuilt.replace(NEW_CALL_8, OLD_BLOCK_8)

        check(rebuilt == base, "重建后（删 helper + 调用换回 7 行）应与基线全文逐字相等")

        # 基线里旧块各 2 处
        check(base.count(OLD_BLOCK_16) == 1, f"基线里 16 缩进旧块应 1 处，实际 {base.count(OLD_BLOCK_16)}")
        check(base.count(OLD_BLOCK_8) == 1, f"基线里 8 缩进旧块应 1 处，实际 {base.count(OLD_BLOCK_8)}")
        check(sbase.count("AssignFixedBlobFields") == 0, "基线不应已有本轮 helper 名")

        # 行数
        check(len(base.splitlines()) == 725, f"基线行数应 725，实际 {len(base.splitlines())}")
        check(len(src.splitlines()) == 732, f"当前行数应 732，实际 {len(src.splitlines())}")

    # ---- 6. g++ 探针 ----
    if h:
        i_st = src.find("struct BlobFixedLayout {")
        j_st = src.find("};", i_st)
        st_src = src[i_st:j_st + 2] if i_st >= 0 and j_st > i_st else None
        check(st_src is not None, "找不到 struct BlobFixedLayout 定义")
        if st_src:
            SCRATCH.mkdir(exist_ok=True)
            probe_cpp = SCRATCH / "keychain_fixed_blob_assign_probe.cpp"
            probe_bin = SCRATCH / "keychain_fixed_blob_assign_probe"
            probe_cpp.write_text(build_probe(st_src, h), encoding="utf-8")
            r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                               capture_output=True, text=True)
            check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
            if r.returncode == 0:
                rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
                check(rr.returncode == 0 and "keychain_fixed_blob_assign_probe OK" in rr.stdout,
                      f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_keychain_fixed_blob_assign] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
