#!/usr/bin/env python3
"""test_threatindicators_once_helper.py — 第 94 轮：ThreatIndicators.m 两处收口对拍

第 94 轮在 src/common/ThreatIndicators.m 做两处等价收口：

A) 4 处 dispatch_once 单例初始化外框（TI_WalletBundleIdentifiers / TI_WalletAgrpPatterns /
   TI_VarCleanRules / TI_IsKnownC2Host）：
       dispatch_once(&once, ^{ ... });
   → 文件内 static 函数（置于 kTI_MediaProcKey 之后、TI_WalletBundleIdentifiers 之前）：
       static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block) {
           dispatch_once(once, block);
       }
   4 处调用改为 `    TIRunOnce(&once, ^{`。

B) TI_Base64URLDecode 内 2 行字符替换（base64url → base64）：
       [t replaceOccurrencesOfString:@"-" withString:@"+" options:0 range:NSMakeRange(0, t.length)];
       [t replaceOccurrencesOfString:@"_" withString:@"/" options:0 range:NSMakeRange(0, t.length)];
   → 文件内 static 函数（紧跟 TIRunOnce 之后）：
       static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to) {
           [t replaceOccurrencesOfString:from withString:to options:0 range:NSMakeRange(0, t.length)];
       }
   两处调用改为：
       TIReplaceAll(t, @"-", @"+");
       TIReplaceAll(t, @"_", @"/");

（`static dispatch_once_t once;` 4 处保留在每个函数体里；dispatch_once 的「只执行一次」语义由
  TIRunOnce 透传同一个 dispatch_once_t 指针，等价不变。）

做七件事：
  1. 两个 helper 形态断言（签名 / 体内 1 行 / file-local static / 参数透传）
  2. 位置序：kTI_MediaProcKey < TIRunOnce < TIReplaceAll < TI_WalletBundleIdentifiers
     < TI_WalletAgrpPatterns < TI_VarCleanRules < TI_Base64URLDecode < TI_DecodeDistributionConfig
     < TI_IsKnownC2Host
  3. 4 处 TIRunOnce 调用点 & 2 处 TIReplaceAll 调用点：整行逐字（缩进 4）；
     四函数体内旧 `dispatch_once(&once, ^{` 清零、`static dispatch_once_t once;` 各 1、
     `return list;` ×2 / `return rules;` ×1 / `containsObject:host.lowercaseString` 保留；
     TI_Base64URLDecode 体内旧 `[t replaceOccurrencesOfString:` 清零、'-' 替换先于 '_' 替换、
     补 '=' 循环与 NSDataBase64DecodingIgnoreUnknownCharacters 保留
  4. 45 项计数对拍（剥注释，基线 0152ed6 与当前双对拍）
  5. 文本重建等价（删两个 helper 注释+定义 + 复原 4 处 dispatch_once + 2 处旧替换行后 == 基线全文）
  6. git 基线 0152ed6（第 93 轮）对拍 + 行数 125 → 135
  7. Linux g++ 探针：抽两个 helper 原文映射成 C++（dispatch_once_t / dispatch_block_t 本地 stub；
     NSMutableString*→std::string* / NSString*→const char* / replaceOccurrencesOfString 语句 →
     ReplaceOccurrences stub），真编译真跑：
       - TIRunOnce：初始化块只执行 1 次（多次调用计数恒 1）、缓存值可见、多次返回同一对象
       - TIReplaceAll + base64url 转换：'-'→'+' / '_'→'/'，补 '=' 至 4 的倍数，
         多输入与基线两行内联语义参考实现逐字一致
       - 4 个 once 单例模式重建：并发式重复调用仍只初始化 1 次

该文件依赖 Foundation / ObjC 运行时，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_threatindicators_once_helper.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/common/ThreatIndicators.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "0152ed6"  # 第 93 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_ONCE = "static void TIRunOnce("
SIG_REPL = "static void TIReplaceAll("
SIG_KEY = "NSString* const kTI_MediaProcKey"
SIG_WALLET = "NSArray<NSString*>* TI_WalletBundleIdentifiers(void) {"
SIG_AGRP = "NSArray<NSString*>* TI_WalletAgrpPatterns(void) {"
SIG_RULES = "NSDictionary<NSString*, NSArray<NSString*>*>* TI_VarCleanRules(void) {"
SIG_B64 = "static NSData* TI_Base64URLDecode(NSString* s) {"
SIG_DEC = "id TI_DecodeDistributionConfig(NSString* d_b64url, NSString* k_b64url) {"
SIG_C2 = "BOOL TI_IsKnownC2Host(NSString* host) {"

ONCE_SIG = "static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block) {"
ONCE_BODY = ["dispatch_once(once, block);"]

REPL_SIG = "static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to) {"
REPL_BODY = [
    "[t replaceOccurrencesOfString:from withString:to options:0 range:NSMakeRange(0, t.length)];",
]

CALL_ONCE = "    TIRunOnce(&once, ^{"
OLD_ONCE = "    dispatch_once(&once, ^{"
CALL_REPL_1 = '    TIReplaceAll(t, @"-", @"+");'
CALL_REPL_2 = '    TIReplaceAll(t, @"_", @"/");'
OLD_REPL_1 = '    [t replaceOccurrencesOfString:@"-" withString:@"+" options:0 range:NSMakeRange(0, t.length)];'
OLD_REPL_2 = '    [t replaceOccurrencesOfString:@"_" withString:@"/" options:0 range:NSMakeRange(0, t.length)];'

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("dispatch_once(&once, ^{", 4, 0),
    ("TIRunOnce(&once, ^{", 0, 4),
    ("TIRunOnce(", 0, 5),
    ("dispatch_once(once, block);", 0, 1),
    ("dispatch_once", 8, 6),
    ("static dispatch_once_t once;", 4, 4),
    ("dispatch_block_t", 0, 1),
    ("replaceOccurrencesOfString:", 2, 1),
    ("TIReplaceAll(", 0, 3),
    ('TIReplaceAll(t, @"-", @"+");', 0, 1),
    ('TIReplaceAll(t, @"_", @"/");', 0, 1),
    ("static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block) {", 0, 1),
    ("static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to) {", 0, 1),
    ("[t replaceOccurrencesOfString:from withString:to options:0 range:NSMakeRange(0, t.length)];", 0, 1),
    ("NSString* const kTI_", 15, 15),
    ("kTI_", 15, 15),
    ("TI_WalletBundleIdentifiers", 1, 1),
    ("TI_WalletAgrpPatterns", 1, 1),
    ("TI_VarCleanRules", 1, 1),
    ("TI_IsKnownC2Host", 1, 1),
    ("TI_Base64URLDecode", 3, 3),
    ("TI_DecodeDistributionConfig", 1, 1),
    ("isKindOfClass:[NSString class]", 2, 2),
    ("NSMutableString", 1, 2),
    ("NSMutableData", 2, 2),
    ("NSSet", 2, 2),
    ("static void ", 0, 2),
    ("return list;", 2, 2),
    ("return rules;", 1, 1),
    ("return obj;", 1, 1),
    ("return nil;", 3, 3),
    ("return NO;", 1, 1),
    ("NSJSONSerialization", 1, 1),
    ("t.length", 3, 2),
    ("while (t.length % 4 != 0)", 1, 1),
    ("options:NSDataBase64DecodingIgnoreUnknownCharacters", 1, 1),
    ("j * 31 + 7", 1, 1),
    ("setWithArray", 1, 1),
    ("containsObject:host.lowercaseString", 1, 1),
    ('@"hwvpn.top"', 2, 2),
    ('@"im.token.app"', 1, 1),
    ('@"%im.token%"', 1, 1),
    ('@"/var/tmp"', 1, 1),
]


def map_once_to_cpp(helper_src):
    """TIRunOnce 原文在 C++ 下合法（dispatch_once_t / dispatch_block_t 由探针头文件 stub 提供）。"""
    return helper_src


def map_repl_to_cpp(helper_src):
    """把 TIReplaceAll 原文映射成 C++：替换语句 → ReplaceOccurrences stub 调用。"""
    b = helper_src
    b = b.replace(REPL_SIG,
                  "static void TIReplaceAll(std::string* t, const char* from, const char* to) {")
    b = b.replace(REPL_BODY[0], "ReplaceOccurrences(t, from, to);")
    for bad in ("NSMutableString", "NSString", "NSMakeRange", "replaceOccurrencesOfString"):
        assert bad not in b, f"helper 映射残留: {bad}"
    return b


def build_probe(once_src, repl_src):
    o = map_once_to_cpp(once_src)
    r = map_repl_to_cpp(repl_src)
    return r'''#include <cstdio>
#include <cstddef>
#include <string>

// ---- dispatch_once stub（C++ 版：未初始化时执行一次 block 并置位）----
typedef long dispatch_once_t;
typedef void (*dispatch_block_t)();
static void dispatch_once(dispatch_once_t* once, dispatch_block_t block) {
    if (*once == 0) { *once = 1; block(); }
}

// ---- NSString replaceOccurrencesOfString:withString:options:0 range:NSMakeRange(0, t.length) stub ----
static void ReplaceOccurrences(std::string* t, const char* from, const char* to) {
    std::string f(from), r(to);
    size_t pos = 0;
    while ((pos = t->find(f, pos)) != std::string::npos) {
        t->replace(pos, f.size(), r);
        pos += r.size();
    }
}

''' + o + r'''

''' + r + r'''

// 基线逐字语义参考实现（两行内联替换，无 helper）
static void ReplaceRef(std::string* t, const char* from, const char* to) {
    ReplaceOccurrences(t, from, to);
}

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

// ---- 4 个 once 单例模式重建（对应源码 4 处）----
static int g_initCount = 0;

static int* OnceWalletIds() {
    static int* list;
    static dispatch_once_t once;
    TIRunOnce(&once, []() {
        g_initCount++;
        static int arr[3] = {1, 2, 3};
        list = arr;
    });
    return list;
}
static int* OnceAgrpPatterns() {
    static int* list;
    static dispatch_once_t once;
    TIRunOnce(&once, []() {
        g_initCount++;
        static int arr[2] = {4, 5};
        list = arr;
    });
    return list;
}
static int* OnceRules() {
    static int* rules;
    static dispatch_once_t once;
    TIRunOnce(&once, []() {
        g_initCount++;
        static int arr[1] = {6};
        rules = arr;
    });
    return rules;
}
static int* OnceC2Set() {
    static int* set;
    static dispatch_once_t once;
    TIRunOnce(&once, []() {
        g_initCount++;
        static int arr[1] = {7};
        set = arr;
    });
    return set;
}

// ---- base64url → base64：helper 版（新）与基线内联版（ref）----
static std::string B64UrlNew(const std::string& s) {
    std::string t = s;
    TIReplaceAll(&t, "-", "+");
    TIReplaceAll(&t, "_", "/");
    while (t.size() % 4 != 0) t += "=";
    return t;
}
static std::string B64UrlRef(const std::string& s) {
    std::string t = s;
    ReplaceRef(&t, "-", "+");
    ReplaceRef(&t, "_", "/");
    while (t.size() % 4 != 0) t += "=";
    return t;
}

int main() {
    // ---- 1. TIRunOnce：4 个 once 单例各调用 3 次，初始化总次数应恰 4 ----
    int* p1 = OnceWalletIds();
    int* p1b = OnceWalletIds();
    int* p1c = OnceWalletIds();
    chk(p1 == p1b && p1b == p1c, "WalletIds 三次调用返回同一对象");
    chk(g_initCount == 1, "WalletIds 初始化应执行 1 次");
    int* p2 = OnceAgrpPatterns(); OnceAgrpPatterns();
    chk(p2 != nullptr && g_initCount == 2, "AgrpPatterns 初始化应恰加 1");
    int* p3 = OnceRules(); OnceRules();
    chk(p3 != nullptr && g_initCount == 3, "Rules 初始化应恰加 1");
    int* p4 = OnceC2Set(); OnceC2Set();
    chk(p4 != nullptr && g_initCount == 4, "C2Set 初始化应恰加 1");
    chk(p1[0] == 1 && p1[2] == 3 && p2[1] == 5 && p3[0] == 6 && p4[0] == 7,
        "block 内赋值应对调用者可见");

    // ---- 2. TIReplaceAll：单点语义 ----
    std::string s = "ab-cd_ef";
    TIReplaceAll(&s, "-", "+");
    chk(s == "ab+cd_ef", "'-' 应替换为 '+'");
    TIReplaceAll(&s, "_", "/");
    chk(s == "ab+cd/ef", "'_' 应替换为 '/'");
    // 多次出现全替换
    std::string m = "--__--xx";
    TIReplaceAll(&m, "-", "+");
    TIReplaceAll(&m, "_", "/");
    chk(m == "++//++xx", "多次出现应全部替换");

    // ---- 3. base64url → base64：helper 版与基线内联版逐字一致 ----
    const char* inputs[] = {
        "a-b_c", "AAAA", "AA", "A", "aGVsbG8td29ybGQ_",
        "-__-", "abc", "abcd", "ab-c", "a_b", "", "a---___b",
    };
    int n = (int)(sizeof(inputs) / sizeof(inputs[0]));
    for (int i = 0; i < n; i++) {
        std::string a = B64UrlNew(inputs[i]);
        std::string b = B64UrlRef(inputs[i]);
        if (a != b) { fails++; printf("FAIL b64url[%d] new=%s ref=%s\n", i, a.c_str(), b.c_str()); }
        if (a.size() % 4 != 0) { fails++; printf("FAIL b64url[%d] pad 长度不是 4 的倍数\n", i); }
    }
    chk(B64UrlNew("a-b_c") == "a+b/c===", "a-b_c 应转 a+b/c===");  // 5 → 补 3 个 = 到 8
    chk(B64UrlNew("AA") == "AA==", "AA 应补两个 =");
    chk(B64UrlNew("AAA") == "AAA=", "AAA 应补一个 =");

    if (fails == 0) printf("threatindicators_once_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/common/ThreatIndicators.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. 两个 helper 形态 ----
    h1 = func_full(src, SIG_ONCE)
    h2 = func_full(src, SIG_REPL)
    check(h1 is not None, "找不到 TIRunOnce 定义")
    check(h2 is not None, "找不到 TIReplaceAll 定义")
    check(ssrc.count("static void TIRunOnce(") == 1,
          f"TIRunOnce 定义应恰 1 处，实际 {ssrc.count('static void TIRunOnce(')}")
    check(ssrc.count("static void TIReplaceAll(") == 1,
          f"TIReplaceAll 定义应恰 1 处，实际 {ssrc.count('static void TIReplaceAll(')}")
    if h1:
        b1 = body_of(src, SIG_ONCE)
        check(norm_lines(b1) == ONCE_BODY, f"TIRunOnce 体内行不符: {norm_lines(b1)}")
        check(ONCE_SIG in h1, "TIRunOnce 签名应为 static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block)")
        check(b1.count("dispatch_once(once, block);") == 1, "TIRunOnce 应透传 once 指针给 dispatch_once")
        check("static" in h1.split("(")[0], "TIRunOnce 应是 file-local static")
    if h2:
        b2 = body_of(src, SIG_REPL)
        check(norm_lines(b2) == REPL_BODY, f"TIReplaceAll 体内行不符: {norm_lines(b2)}")
        check(REPL_SIG in h2, "TIReplaceAll 签名应为 static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to)")
        check("options:0" in b2 and "NSMakeRange(0, t.length)" in b2,
              "TIReplaceAll 应保持 options:0 + 全串 range 语义")
        check("static" in h2.split("(")[0], "TIReplaceAll 应是 file-local static")

    # ---- 2. 位置序 ----
    i_key = src.find(SIG_KEY)
    i_once = src.find(SIG_ONCE)
    i_repl = src.find(SIG_REPL)
    i_wallet = src.find(SIG_WALLET)
    i_agrp = src.find(SIG_AGRP)
    i_rules = src.find(SIG_RULES)
    i_b64 = src.find(SIG_B64)
    i_dec = src.find(SIG_DEC)
    i_c2 = src.find(SIG_C2)
    check(0 <= i_key < i_once < i_repl < i_wallet < i_agrp < i_rules < i_b64 < i_dec < i_c2,
          "位置序应为 kTI_MediaProcKey < TIRunOnce < TIReplaceAll < TI_WalletBundleIdentifiers "
          "< TI_WalletAgrpPatterns < TI_VarCleanRules < TI_Base64URLDecode "
          "< TI_DecodeDistributionConfig < TI_IsKnownC2Host "
          f"({i_key}/{i_once}/{i_repl}/{i_wallet}/{i_agrp}/{i_rules}/{i_b64}/{i_dec}/{i_c2})")

    # ---- 3. 调用点 ----
    lines = src.splitlines()
    occ_once = [l for l in lines if l == CALL_ONCE]
    check(len(occ_once) == 4, f"TIRunOnce 调用行（缩进 4）应恰 4 处，实际 {len(occ_once)}")
    check(src.count("dispatch_once(&once, ^{") == 0, "旧 dispatch_once(&once, ^{ 应清零")

    wb = body_of(src, SIG_WALLET)
    ab = body_of(src, SIG_AGRP)
    rb = body_of(src, SIG_RULES)
    cb = body_of(src, SIG_C2)
    for name, body in (("TI_WalletBundleIdentifiers", wb), ("TI_WalletAgrpPatterns", ab),
                       ("TI_VarCleanRules", rb), ("TI_IsKnownC2Host", cb)):
        check(body is not None, f"找不到 {name} 函数体")
        if body is not None:
            check(body.count(CALL_ONCE) == 1, f"{name} 体内应有 1 处 TIRunOnce 调用")
            check("dispatch_once(&once, ^{" not in body, f"{name} 体内旧 dispatch_once 未清零")
            check("static dispatch_once_t once;" in body, f"{name} 体内应保留 static dispatch_once_t once;")
    if wb is not None:
        check("return list;" in wb, "TI_WalletBundleIdentifiers 应 return list")
    if ab is not None:
        check("return list;" in ab, "TI_WalletAgrpPatterns 应 return list")
    if rb is not None:
        check("return rules;" in rb, "TI_VarCleanRules 应 return rules")
    if cb is not None:
        check("return [set containsObject:host.lowercaseString];" in cb,
              "TI_IsKnownC2Host 应保留 lowercaseString 匹配")

    # TIReplaceAll 两处调用点
    occ_r1 = [l for l in lines if l == CALL_REPL_1]
    occ_r2 = [l for l in lines if l == CALL_REPL_2]
    check(len(occ_r1) == 1, f"TIReplaceAll(t, @\"-\", @\"+\") 应恰 1 处，实际 {len(occ_r1)}")
    check(len(occ_r2) == 1, f"TIReplaceAll(t, @\"_\", @\"/\") 应恰 1 处，实际 {len(occ_r2)}")
    b64b = body_of(src, SIG_B64)
    check(b64b is not None, "找不到 TI_Base64URLDecode 函数体")
    if b64b is not None:
        check("[t replaceOccurrencesOfString:" not in b64b, "TI_Base64URLDecode 旧替换行未清零")
        check(b64b.count(CALL_REPL_1) == 1 and b64b.count(CALL_REPL_2) == 1,
              "TI_Base64URLDecode 应有两条 TIReplaceAll 调用")
        check(b64b.index(CALL_REPL_1) < b64b.index(CALL_REPL_2),
              "ti_Base64URLDecode 内应先 '-'→'+' 后 '_'→'/'（顺序不得颠倒）")
        check('while (t.length % 4 != 0) [t appendString:@"="];' in b64b, "补 '=' 循环应保留")
        check("NSDataBase64DecodingIgnoreUnknownCharacters" in b64b, "base64 解码选项应保留")
        check("isKindOfClass:[NSString class]" in b64b, "字符串类型判定应保留")
        check("NSMutableString" in b64b, "NSMutableString t 应保留")

    # 其他未动面
    check("j * 31 + 7" in src, "TI_DecodeDistributionConfig 的 XOR 循环应保留")
    check("NSJSONSerialization JSONObjectWithData:out options:0 error:&err" in src, "JSON 解析应保留")
    check("setWithArray" in src, "C2 host NSSet 构建应保留")
    check('@"/var/tmp"' in src and '@"/var/mobile/Library/SplashBoard/Snapshots"' in src,
          "VarClean 规则应保留")
    check('@"im.token.app"' in src and '@"%im.token%"' in src, "钱包标识 / agrp 模式应保留")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h1 is not None and h2 is not None:
        hdr_start = src.find("// 第 94 轮：4 处 dispatch_once")
        check(hdr_start > 0, "找不到 helper 头部注释块")
        if hdr_start > 0:
            i_h1 = src.find(SIG_ONCE)
            i_h2 = src.find(SIG_REPL)
            h_end = i_h2 + len(h2)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接两个换行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_ONCE) == 0, "重建后仍含 TIRunOnce 定义")
            check(rebuilt.count(SIG_REPL) == 0, "重建后仍含 TIReplaceAll 定义")
            check(rebuilt.count(CALL_ONCE) == 4, f"重建时 TIRunOnce 调用行应 4 处，实际 {rebuilt.count(CALL_ONCE)}")
            rebuilt = rebuilt.replace(CALL_ONCE, OLD_ONCE)
            check(rebuilt.count(CALL_REPL_1) == 1, "重建时未找到 '-' 替换调用行")
            rebuilt = rebuilt.replace(CALL_REPL_1, OLD_REPL_1, 1)
            check(rebuilt.count(CALL_REPL_2) == 1, "重建时未找到 '_' 替换调用行")
            rebuilt = rebuilt.replace(CALL_REPL_2, OLD_REPL_2, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与 6 处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_ONCE) == 0 and base.count(SIG_REPL) == 0,
              "基线不应已有 TIRunOnce / TIReplaceAll")
        check(base.count("dispatch_once(&once, ^{") == 4, "基线应恰有 4 处 dispatch_once(&once, ^{")
        check(len(base.splitlines()) == 125, f"基线行数应 125，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 135, f"当前行数应 135，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h1 and h2:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "threatindicators_once_probe.cpp"
        probe_bin = SCRATCH / "threatindicators_once_probe"
        probe_cpp.write_text(build_probe(h1, h2), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            out = rr.stdout
            check(rr.returncode == 0 and "threatindicators_once_probe OK" in out,
                  f"探针运行失败: rc={rr.returncode} out={out[:300]} err={rr.stderr[:200]}")
            check("FAIL" not in out, f"探针存在失败断言:\n{out[:400]}")

    print(f"[test_threatindicators_once_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
