#!/usr/bin/env python3
"""test_wallet_extractor_base64.py — 第 68 轮：WalletKeychainExtractor.mm 两处 base64 编码收口对拍

第 68 轮把 src/permissions/WalletKeychainExtractor.mm 里两处同形 base64 编码循环
（SafeText 非可打印分支 / ExtractWithHandle 原始 blob）收口为：
  static std::string Base64Encode(const uint8_t* d, size_t len)

做五件事：
  1. 断言 Base64Encode 形态（b64 表字面量 / reserve / size_t 循环 / 3 字节移位拼 4 字符 /
     尾部 '=' 填充 / return out）
  2. 断言两调用点：SafeText 走 `return Base64Encode((const uint8_t*)s.data(), s.size());`，
     保留可打印分支（printable / 5 个 XML 实体转义 / out.reserve(s.size())）；
     ExtractWithHandle 走 `row.data = Base64Encode((const uint8_t*)blob, (size_t)blen);`，
     保留 `if (blob && blen > 0)` 守卫
  3. 反向断言：两函数体内 b64 表 / b64[ / (v >> 18) / uint32_t v / reserve(((... + 2) / 3) * 4) 清零
  4. 计数与位置：Base64Encode( == 3（1 定义 + 2 调用）、b64 表字面量 == 1、b64[ == 4、
     (v >> 18) == 1、reserve(((len + 2) / 3) * 4) == 1、std::string out; == 2（helper + SafeText 可打印分支）；
     Base64Encode 定义 < SafeText < BuildWalletSQL < ExtractWithHandle
  5. Linux 探针：抽 Base64Encode 原文 + main，已知向量（"" / "M" / "Ma" / "Man" / "Ma" 等 RFC 4648 向量 /
     0x00 / 0xFF / 边界）/ 空指针 + len=0 / 256 字节全字节串（长度 344、首 4 字符 AAEC）/
     48 个 'A' → "QUFB"×16 / 多次调用一致

该文件为 Objective-C++（.mm）且依赖 sqlite3/CommonCrypto，Linux 上无法整体编译，
故主体为源码静态对拍 + 片段探针（helper 只用到 <string>/<cstdint>/<cstring>）。

运行: python3 tests/test_wallet_extractor_base64.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/permissions/WalletKeychainExtractor.mm"
HEADER = ROOT / "include/permissions/WalletKeychainExtractor.h"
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
static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}

static std::string enc(const char* s) {
    return Base64Encode((const uint8_t*)s, strlen(s));
}

int main(void) {
    // ---- 1. RFC 4648 已知向量 ----
    chk(enc("") == "", "空串 → 空串");
    chk(enc("f") == "Zg==", "f → Zg==");
    chk(enc("fo") == "Zm8=", "fo → Zm8=");
    chk(enc("foo") == "Zm9v", "foo → Zm9v");
    chk(enc("foob") == "Zm9vYg==", "foob → Zm9vYg==");
    chk(enc("fooba") == "Zm9vYmE=", "fooba → Zm9vYmE=");
    chk(enc("foobar") == "Zm9vYmFy", "foobar → Zm9vYmFy");
    chk(enc("M") == "TQ==", "M → TQ==");
    chk(enc("Ma") == "TWE=", "Ma → TWE=");
    chk(enc("Man") == "TWFu", "Man → TWFu");

    // ---- 2. 非可打印 / 高位字节（SafeText 走 base64 分支出入）----
    {
        std::string s2("\x01\x02", 2);
        chk(Base64Encode((const uint8_t*)s2.data(), s2.size()) == "AQI=",
            "控制字符 \\x01\\x02 → AQI=");
    }
    {
        uint8_t b[3] = {0x00, 0x01, 0xFF};
        chk(Base64Encode(b, 3) == "AAH/", "00 01 FF → AAH/");
        uint8_t c[1] = {0xFF};
        chk(Base64Encode(c, 1) == "/w==", "FF → /w==");
        uint8_t d2[2] = {0xFF, 0xFE};
        chk(Base64Encode(d2, 2) == "//4=", "FF FE → //4=");
        uint8_t e[1] = {0x00};
        chk(Base64Encode(e, 1) == "AA==", "00 → AA==");
    }

    // ---- 3. len == 0（含 nullptr）：不 deref，返回空串 ----
    {
        chk(Base64Encode(nullptr, 0) == "", "nullptr,0 → 空串");
        chk(enc("") == "", "空串再测一次");
    }

    // ---- 4. 256 字节全字节串：长度 344、首 4 字符 AAEC、末组补齐 ----
    {
        uint8_t all[256];
        for (int i = 0; i < 256; ++i) all[i] = (uint8_t)i;
        std::string r = Base64Encode(all, 256);
        chk(r.size() == 344, "256 字节 → 长度 344（256/3=85 组整 + 1 字节余）");
        chk(r.compare(0, 4, "AAEC") == 0, "全字节串首 4 字符应为 AAEC");
        // 256 = 85*3 + 1，最后一组是单字节 0xFF → v=0xFF0000 → '/' 'w' '=' '='
        chk(r.substr(r.size() - 4) == "/w==", "全字节串末 4 字符应为 /w==");
    }

    // ---- 5. 48 个 'A' → "QUFB" × 16 ----
    {
        std::string a48(48, 'A');
        std::string r = Base64Encode((const uint8_t*)a48.data(), a48.size());
        chk(r.size() == 64, "48 字节 → 长度 64");
        std::string expect;
        for (int i = 0; i < 16; ++i) expect += "QUFB";
        chk(r == expect, "48 个 A → QUFB×16");
    }

    // ---- 6. 多次调用结果一致（纯函数、无静态累加）----
    {
        std::string a = enc("abc");
        std::string b = enc("abc");
        std::string c = enc("abd");
        chk(a == b, "同输入两次结果一致");
        chk(a != c, "不同输入结果不同");
    }

    // ---- 7. 长度取模 3 的三条分支：+1（==）、+2（=）、+0（无填充）----
    {
        std::string s1(1, 'x'), s2(2, 'x'), s3(3, 'x');
        std::string r1 = Base64Encode((const uint8_t*)s1.data(), 1);
        std::string r2 = Base64Encode((const uint8_t*)s2.data(), 2);
        std::string r3 = Base64Encode((const uint8_t*)s3.data(), 3);
        chk(r1.size() == 4 && r1.substr(2) == "==", "余 1 字节 → 2 个 = 填充");
        chk(r2.size() == 4 && r2.substr(3) == "=", "余 2 字节 → 1 个 = 填充");
        chk(r3.size() == 4 && r3.find('=') == std::string::npos, "整 3 字节 → 无填充");
        chk(r1 == "eA==" && r2 == "eHg=" && r3 == "eHh4", "x / xx / xxx → eA== / eHg= / eHh4");
    }

    printf("wallet_extractor_base64_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8")
    code = strip_comments(src)

    # ---------- 0. 前提 ----------
    check(SRC.exists(), "WalletKeychainExtractor.mm 存在")
    check('#import "permissions/WalletKeychainExtractor.h"' in code,
          "仍 import permissions/WalletKeychainExtractor.h")
    check("namespace permissions {" in code, "仍 namespace permissions")
    check("} // namespace permissions" in src, "仍以 } // namespace permissions 收尾")
    if HEADER.exists():
        hdr = HEADER.read_text(encoding="utf-8")
        check("Base64Encode" not in hdr, "Base64Encode 为文件内 static，不应进头文件")

    # ---------- 1. helper 形态 ----------
    hb = func_body(code, "static std::string Base64Encode(const uint8_t* d, size_t len)")
    check(hb is not None, "缺 Base64Encode（第 68 轮）")
    if hb:
        check('static const char* b64 = '
              '"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";' in hb,
              "Base64Encode 缺标准 b64 表（含 +/ 的 64 字符）")
        check("std::string out;" in hb, "Base64Encode 缺 std::string out;")
        check("out.reserve(((len + 2) / 3) * 4);" in hb, "Base64Encode 缺 reserve(((len + 2) / 3) * 4)")
        check("for (size_t i = 0; i < len; i += 3) {" in hb,
              "Base64Encode 循环应为 size_t i += 3")
        check("size_t n = len - i;" in hb, "Base64Encode 缺 size_t n = len - i;")
        check("uint32_t v = (uint32_t)d[i] << 16;" in hb, "Base64Encode 缺 3 字节拼 24 位")
        check("if (n > 1) v |= (uint32_t)d[i + 1] << 8;" in hb, "Base64Encode 缺第 2 字节")
        check("if (n > 2) v |= d[i + 2];" in hb, "Base64Encode 缺第 3 字节")
        check("out += b64[(v >> 18) & 0x3F];" in hb, "Base64Encode 缺第 1 个 6bit 输出")
        check("out += b64[(v >> 12) & 0x3F];" in hb, "Base64Encode 缺第 2 个 6bit 输出")
        check("out += (n > 1) ? b64[(v >> 6) & 0x3F] : '=';" in hb,
              "Base64Encode 缺第 3 个 6bit 输出（余 1 填 =）")
        check("out += (n > 2) ? b64[v & 0x3F] : '=';" in hb,
              "Base64Encode 缺第 4 个 6bit 输出（余 2 填 =）")
        check("return out;" in hb, "Base64Encode 应 return out;")
        check(hb.count("return ") == 1, "Base64Encode 应只有 1 个 return")
        for io in ("fopen", "fwrite", "sqlite3", "printf"):
            check(io not in hb, f"Base64Encode 不应夹 IO/外部调用: {io}")

    # ---------- 2. SafeText 调用点 ----------
    st = func_body(code, "static std::string SafeText(const std::string& s)")
    check(st is not None, "SafeText 存在")
    if st:
        check("return Base64Encode((const uint8_t*)s.data(), s.size());" in st,
              "SafeText 未改为 return Base64Encode((const uint8_t*)s.data(), s.size())")
        check("bool printable = !s.empty();" in st, "SafeText 应保留 printable 判定")
        check("out.reserve(s.size());" in st, "SafeText 可打印分支应保留 reserve(s.size())")
        for ent in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"):
            check(f'"{ent}"' in st, f"SafeText 可打印分支缺实体 {ent}")
        for gone in ("b64", "b64[", "(v >> 18)", "uint32_t v", "for (size_t i = 0", "std::string d"):
            check(gone not in st, f"SafeText 仍残留旧 base64 循环: {gone}")
        # 反向：base64 表字面量不得再出现在 SafeText 内
        check("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/" not in st,
              "SafeText 内不应再有 b64 表字面量")

    # ---------- 3. ExtractWithHandle 调用点 ----------
    eh = func_body(code, "static WalletExtractResult ExtractWithHandle(sqlite3* db)")
    check(eh is not None, "ExtractWithHandle 存在")
    if eh:
        check("row.data = Base64Encode((const uint8_t*)blob, (size_t)blen);" in eh,
              "ExtractWithHandle 未改为 row.data = Base64Encode((const uint8_t*)blob, (size_t)blen)")
        check("if (blob && blen > 0) {" in eh, "ExtractWithHandle 应保留 blob/blen 守卫")
        for gone in ("b64", "b64[", "(v >> 18)", "uint32_t v",
                     "out.reserve(((blen + 2) / 3) * 4)", "row.data = out;"):
            check(gone not in eh, f"ExtractWithHandle 仍残留旧 base64 循环: {gone}")
        check("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/" not in eh,
              "ExtractWithHandle 内不应再有 b64 表字面量")

    # ---------- 4. 计数 ----------
    check(code.count("Base64Encode(") == 3,
          f"Base64Encode( 计数应为 3（1 定义 + 2 调用），实际 {code.count('Base64Encode(')}")
    check(code.count("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/") == 1,
          "b64 表字面量应只剩 1 处（helper 内）")
    check(code.count("b64[") == 4,
          f"b64[ 计数应为 4（仅 helper 内），实际 {code.count('b64[')}")
    check(code.count("(v >> 18)") == 1,
          f"(v >> 18) 计数应为 1，实际 {code.count('(v >> 18)')}")
    check(code.count("out.reserve(((len + 2) / 3) * 4);") == 1,
          "reserve(((len + 2) / 3) * 4) 应只剩 1 处")
    check(code.count("std::string out;") == 2,
          f"std::string out; 应为 2（helper + SafeText 可打印分支），实际 {code.count('std::string out;')}")
    check(code.count("size_t n = len - i;") == 1, "size_t n = len - i; 应只剩 1 处")

    # ---------- 5. 位置序 ----------
    i_h = src.find("static std::string Base64Encode(")
    i_st = src.find("static std::string SafeText(")
    i_sql = src.find("static std::string BuildWalletSQL()")
    i_eh = src.find("static WalletExtractResult ExtractWithHandle(")
    check(0 < i_h < i_st < i_sql < i_eh,
          f"位置应为 Base64Encode < SafeText < BuildWalletSQL < ExtractWithHandle"
          f"（实际 {i_h}/{i_st}/{i_sql}/{i_eh}）")

    # ---------- 6. Linux 探针 ----------
    helper_full = func_full(code, "static std::string Base64Encode(")
    if helper_full:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        probe = SCRATCH / "wallet_extractor_base64_probe.cpp"
        stub_part = PROBE.split("static int fails = 0;")[0]
        main_part = "static int fails = 0;" + PROBE.split("static int fails = 0;")[1]
        probe_src = (
            "#include <cstdint>\n#include <cstdio>\n#include <cstring>\n"
            "#include <cstddef>\n#include <string>\n\n"
            + stub_part + "\n\n" + helper_full + "\n\n" + main_part
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "wallet_extractor_base64_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-600:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-400:]}")
            check("PROBE-FAIL" not in rr.stdout, f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("wallet_extractor_base64_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")
    else:
        check(False, "探针前提不全（Base64Encode 全文抽不出）")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails[:30]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
