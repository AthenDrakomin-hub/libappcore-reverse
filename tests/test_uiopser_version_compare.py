#!/usr/bin/env python3
"""test_uiopser_version_compare.py — 第 82 轮：UIOpserSvc.m 版本尾段比较块收口对拍

第 82 轮把 src/sample/UIOpserSvc.m 里 +[UIOpserSvc version:inStart:end:] 两处
逐字同形的 6 行版本尾段比较块（仅缩进不同：12 空格 = vi > si 分支内，
4 空格 = 末尾 version == start 分支）：

    for (NSUInteger j = 0; j < 3; j++) {
        NSInteger vj = j < v.count ? [v[j] integerValue] : 0;
        NSInteger ej = j < e.count ? [e[j] integerValue] : 0;
        if (vj < ej) return YES;
        if (vj > ej) return NO;
    }
    return YES;

收口为文件内 static 函数（置于 #import <stdlib.h> 之后、#pragma mark - LKBoundHTTP 之前）：

    static BOOL DPCompareVersionToEnd(NSArray<NSString*>* v, NSArray<NSString*>* e) {
        for (NSUInteger j = 0; j < 3; j++) {
            NSInteger vj = j < v.count ? [v[j] integerValue] : 0;
            NSInteger ej = j < e.count ? [e[j] integerValue] : 0;
            if (vj < ej) return YES;
            if (vj > ej) return NO;
        }
        return YES;
    }

两处调用点改为 `return DPCompareVersionToEnd(v, e);`（缩进 12 / 4）。

做六件事：
  1. helper 形态断言（签名 2 参 / 体内 6 行逐行一致 / 3 个 return / 无副作用）
  2. 位置序：#import <stdlib.h> < helper < #pragma mark - LKBoundHTTP < version:inStart:end:
  3. 两处调用点在 version:inStart:end: 体内且旧 6 行清零；外层 for i 循环与
     `if (vi > si) {` / 两条注释保留
  4. 计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 块 + 两处调用换回原 6 行后 == 基线全文）
     + git 基线 0c1e779（第 81 轮）对拍 + 行数 1339 → 1340
  6. Linux g++ 探针：抽 helper 原文，机械语法映射成 C++（NSArray stub），真编译真跑，
     覆盖 v<e / v>e / 相等 / 短数组补 0 / 第三段差异

该文件依赖 UIKit / Objective-C 运行时，Linux 无 ObjC 前端，故主体走源码静态对拍
+ 文本重建等价 + 片段探针模式。

运行: python3 tests/test_uiopser_version_compare.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/UIOpserSvc.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "0c1e779"  # 第 81 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static BOOL DPCompareVersionToEnd("
SIG_METHOD = "+ (BOOL)version:(NSString*)version inStart:(NSString*)start end:(NSString*)end {"

HELPER_LINES = [
    "for (NSUInteger j = 0; j < 3; j++) {",
    "NSInteger vj = j < v.count ? [v[j] integerValue] : 0;",
    "NSInteger ej = j < e.count ? [e[j] integerValue] : 0;",
    "if (vj < ej) return YES;",
    "if (vj > ej) return NO;",
    "}",
    "return YES;",
]

CALL_LINE = "return DPCompareVersionToEnd(v, e);"

# 旧 6 行块（相对缩进：0 = 块基准缩进，1 = 块基准 + 4）
OLD_6_REL = [
    (0, "for (NSUInteger j = 0; j < 3; j++) {"),
    (1, "NSInteger vj = j < v.count ? [v[j] integerValue] : 0;"),
    (1, "NSInteger ej = j < e.count ? [e[j] integerValue] : 0;"),
    (1, "if (vj < ej) return YES;"),
    (1, "if (vj > ej) return NO;"),
    (0, "}"),
    (0, "return YES;"),
]


def old_block(base_indent):
    return "\n" + "".join(" " * (base_indent + 4 * lvl) + l + "\n"
                          for lvl, l in OLD_6_REL)

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("DPCompareVersionToEnd(", 0, 3),
    ("return DPCompareVersionToEnd(v, e);", 0, 2),
    ("for (NSUInteger j = 0; j < 3; j++) {", 2, 1),
    ("NSInteger vj = j < v.count ? [v[j] integerValue] : 0;", 2, 1),
    ("NSInteger ej = j < e.count ? [e[j] integerValue] : 0;", 2, 1),
    ("if (vj < ej) return YES;", 2, 1),
    ("if (vj > ej) return NO;", 2, 1),
    ("for (NSUInteger i = 0; i < 3; i++) {", 1, 1),
    ("NSInteger vi = i < v.count ? [v[i] integerValue] : 0;", 1, 1),
    ("NSInteger si = i < s.count ? [s[i] integerValue] : 0;", 1, 1),
    ("NSInteger ei = i < e.count ? [e[i] integerValue] : 0;", 1, 1),
    ("if (vi < si) return NO;", 1, 1),
    ("if (vi > si) {", 1, 1),
    ('componentsSeparatedByString:@"."', 3, 3),
    ("if (version.length == 0 || start.length == 0 || end.length == 0) return NO;", 1, 1),
    ("#pragma mark - LKBoundHTTP", 1, 1),
    ("return YES;", 18, 16),
    ("return NO;", 37, 36),
]


def build_probe(helper_src):
    # 机械语法映射：ObjC 消息发送 → C++ 方法调用（仅用于探针编译，不改语义）
    body = helper_src
    body = body.replace("static BOOL DPCompareVersionToEnd(NSArray<NSString*>* v, NSArray<NSString*>* e) {",
                        "static bool DPCompareVersionToEnd(const NArray& v, const NArray& e) {")
    body = body.replace("for (NSUInteger j = 0; j < 3; j++) {", "for (unsigned long j = 0; j < 3; j++) {")
    body = body.replace("NSInteger vj = j < v.count ? [v[j] integerValue] : 0;",
                        "long vj = j < v.count() ? v[j].integerValue() : 0;")
    body = body.replace("NSInteger ej = j < e.count ? [e[j] integerValue] : 0;",
                        "long ej = j < e.count() ? e[j].integerValue() : 0;")
    body = body.replace("if (vj < ej) return YES;", "if (vj < ej) return true;")
    body = body.replace("if (vj > ej) return NO;", "if (vj > ej) return false;")
    body = body.replace("return YES;", "return true;")
    return r'''#include <cstdio>
#include <vector>
struct NSString {
    long val;
    long integerValue() const { return val; }
};
struct NArray {
    std::vector<NSString> a;
    size_t count() const { return a.size(); }
    const NSString& operator[](size_t i) const { return a[i]; }
};
''' + body + r'''

static NArray mk(std::vector<long> xs) {
    NArray r;
    for (long x : xs) r.a.push_back(NSString{x});
    return r;
}

int main() {
    int ok = 1;
    struct Case { std::vector<long> v; std::vector<long> e; bool expect; const char* name; };
    std::vector<Case> cases = {
        {{15, 0}, {26, 0}, true,  "15.0 < 26.0 -> YES"},
        {{26, 0}, {15, 0}, false, "26.0 > 15.0 -> NO"},
        {{15, 0}, {15, 0}, true,  "15.0 == 15.0 -> YES"},
        {{15, 0, 1}, {15, 0, 0}, false, "15.0.1 > 15.0.0 -> NO"},
        {{15}, {15, 0}, true, "15 vs 15.0 (short v pads 0) -> YES"},
        {{15, 0}, {15}, true, "15.0 vs 15 (short e pads 0) -> YES"},
        {{15, 0}, {15, 0, 1}, true, "15.0 < 15.0.1 -> YES"},
        {{15, 0, 2}, {15, 0, 1}, false, "15.0.2 > 15.0.1 -> NO"},
        {{}, {1}, true, "empty v -> YES"},
        {{1}, {}, false, "empty e -> NO"},
    };
    for (const auto& c : cases) {
        NArray v = mk(c.v), e = mk(c.e);
        bool got = DPCompareVersionToEnd(v, e);
        if (got != c.expect) { ok = 0; printf("FAIL %s got=%d\n", c.name, (int)got); }
    }
    if (ok) printf("uiopser_version_compare_probe OK\n");
    return ok ? 0 : 1;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/sample/UIOpserSvc.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 DPCompareVersionToEnd 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"DPCompareVersionToEnd 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static BOOL DPCompareVersionToEnd(NSArray<NSString*>* v, NSArray<NSString*>* e) {" in h,
              "helper 签名应含两参 (NSArray<NSString*>* v, NSArray<NSString*>* e)")
        check(hb.count("return ") == 3, f"helper 体内应恰 3 个 return，实际 {hb.count('return ')}")
        check(hb.count("return YES;") == 2, f"helper 体内 return YES; 应 2 处，实际 {hb.count('return YES;')}")
        check(hb.count("return NO;") == 1, f"helper 体内 return NO; 应 1 处，实际 {hb.count('return NO;')}")
        check("j < 3" in hb, "helper 循环上界应为 3")
        check("if (" in hb and "return" in hb, "helper 应保留两处 if 早退")

    # ---- 2. 位置序 ----
    i_import = src.find("#import <stdlib.h>")
    i_helper = src.find(SIG_HELPER)
    i_pragma = src.find("#pragma mark - LKBoundHTTP")
    i_method = src.find(SIG_METHOD)
    check(0 <= i_import < i_helper < i_pragma < i_method,
          f"位置序应为 #import <stdlib.h> < helper < #pragma mark < version:inStart:end:（{i_import}/{i_helper}/{i_pragma}/{i_method}）")

    # ---- 3. 两个调用点 ----
    mbody = body_of(src, SIG_METHOD)
    check(mbody is not None, "找不到 +version:inStart:end: 方法")
    if mbody is not None:
        check(mbody.count(CALL_LINE) == 2,
              f"方法体内 DPCompareVersionToEnd 调用应 2 处，实际 {mbody.count(CALL_LINE)}")
        check(("\n" + " " * 12 + CALL_LINE + "\n") in src,
              "缺少缩进 12 的调用点（vi > si 分支内）")
        check(("\n" + " " * 4 + CALL_LINE + "\n") in src,
              "缺少缩进 4 的调用点（version == start 尾段）")
        for old in ("for (NSUInteger j = 0; j < 3; j++) {",
                    "NSInteger vj = j < v.count ? [v[j] integerValue] : 0;",
                    "NSInteger ej = j < e.count ? [e[j] integerValue] : 0;",
                    "if (vj < ej) return YES;",
                    "if (vj > ej) return NO;"):
            check(old not in mbody, f"方法体内旧 6 行关键字未清零: {old}")
        # 保留段
        for keep in ("if (version.length == 0 || start.length == 0 || end.length == 0) return NO;",
                     'NSArray<NSString*>* v = [version componentsSeparatedByString:@"."];',
                     'NSArray<NSString*>* s = [start componentsSeparatedByString:@"."];',
                     'NSArray<NSString*>* e = [end componentsSeparatedByString:@"."];',
                     "for (NSUInteger i = 0; i < 3; i++) {",
                     "NSInteger vi = i < v.count ? [v[i] integerValue] : 0;",
                     "NSInteger si = i < s.count ? [s[i] integerValue] : 0;",
                     "if (vi < si) return NO;",
                     "if (vi > si) {",
                     "// 已 > start，再比 end",
                     "// version == start：还需满足 <= end"):
            check(keep in mbody, f"方法体保留段缺失: {keep}")
        # 调用顺序：12 缩进调用在 `if (vi > si) {` 之后；4 缩进调用在末尾注释之后
        i12 = mbody.find("\n" + " " * 12 + CALL_LINE)
        i4 = mbody.find("\n" + " " * 4 + CALL_LINE)
        check(0 <= i12 < i4, "两处调用顺序应为 vi>si 分支内先、末尾后")
        check(mbody.find("if (vi > si) {") < i12, "12 缩进调用应在 if (vi > si) { 之后")
        check(mbody.find("// version == start：还需满足 <= end") < i4,
              "4 缩进调用应在 version == start 注释之后")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    base_lines = base.splitlines(keepends=True) if base is not None else None
    if base is not None and h is not None:
        # 5.1 删 helper 块（3 行注释 + 函数 + 其后空行）
        hdr_start = src.find("// 第 82 轮：+version:inStart:end:")
        hdr_end = src.find("\n\n", i_helper)
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0 and hdr_end > 0:
            rebuilt = src[:hdr_start] + src[hdr_end + 2:]
            # 5.2 两处调用换回旧 6 行块
            old_call_12 = "\n" + " " * 12 + CALL_LINE + "\n"
            old_call_4 = "\n" + " " * 4 + CALL_LINE + "\n"
            old_block_12 = old_block(12)
            old_block_4 = old_block(4)
            check(rebuilt.count(old_call_12) == 1, "重建时未找到 12 缩进调用点")
            check(rebuilt.count(old_call_4) == 1, "重建时未找到 4 缩进调用点")
            rebuilt = rebuilt.replace(old_call_12, old_block_12, 1)
            rebuilt = rebuilt.replace(old_call_4, old_block_4, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与两处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 DPCompareVersionToEnd")
        check(len(base.splitlines()) == 1339, f"基线行数应 1339，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 1340, f"当前行数应 1340，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "uiopser_version_compare_probe.cpp"
        probe_bin = SCRATCH / "uiopser_version_compare_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "uiopser_version_compare_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_uiopser_version_compare] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
