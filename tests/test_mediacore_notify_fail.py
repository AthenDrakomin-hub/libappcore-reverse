#!/usr/bin/env python3
"""test_mediacore_notify_fail.py — 第 92 轮：MediaCore.m PCWebNav 失败通知体收口对拍

第 92 轮把 src/sample/MediaCore.m 的
- (void)webView:didFailNavigation:withError:(NSError*)error
- (void)webView:didFailProvisionalNavigation:withError:(NSError*)error
两处逐字同形的两行回调体（唯一差异是 NSLog 里的标签）：

    if (self.onFail) self.onFail(error);
    NSLog(@"[PCWebNav] didFailNavigation: %@", error);
    ...
    if (self.onFail) self.onFail(error);
    NSLog(@"[PCWebNav] didFailProvisionalNavigation: %@", error);

收口为文件内 static 函数（置于 kPCSplashTapThreshold 之后、#pragma mark - PCLoadingRing 之前）：

    static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag) {
        if (nav.onFail) nav.onFail(error);
        NSLog(@"[PCWebNav] %@: %@", tag, error);
    }

两处调用点改为（缩进 4）：
    PCWebNavNotifyFail(self, error, @"didFailNavigation");
    PCWebNavNotifyFail(self, error, @"didFailProvisionalNavigation");

（调用顺序保持：先 onFail 回调、后 NSLog 打印；onFail 为 nil 时只打日志，
  与收口前完全等价。）

做七件事：
  1. helper 形态断言（签名 / 体内 2 行逐行一致 / 恰 1 个 if + 恰 1 处 NSLog /
     file-local static / 先回调后日志）
  2. 位置序：kPCSplashTapThreshold < helper < #pragma mark - PCLoadingRing
     < @implementation PCLoadingRing < @implementation PCWebNav
     < didFinishNavigation < didFailNavigation < didFailProvisionalNavigation
     < decidePolicyForNavigationAction
  3. 两处调用点：整行逐字（缩进 4）各 1 处；两方法体内旧两行清零、方法体只含一行调用
  4. 50 项计数对拍（剥注释，基线 c169c99 与当前双对拍）
  5. 文本重建等价（删 helper 段 + 两处调用换回基线旧两行后 == 基线全文）
  6. git 基线 c169c99（第 91 轮）对拍 + 行数 302 → 306
  7. Linux g++ 探针：抽 helper 原文映射成 C++（PCWebNav*→NavStub* / NSError*→const void* /
     NSString*→const char* / NSLog→printf），真编译真跑：
       - onFail 非空：回调恰 1 次、收到同一 error 指针、日志在回调之后、标签文本正确
       - onFail 为空：不崩、仍打日志、回调计数不变
       - 与基线逐字语义的参考实现 ref 双向对拍（回调次数 / error 指针 / stdout 文本全等）

该文件依赖 UIKit / WebKit / QuartzCore，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_mediacore_notify_fail.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/MediaCore.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "c169c99"  # 第 91 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static void PCWebNavNotifyFail("
SIG_CONST = "static const NSInteger kPCSplashTapThreshold = 5;"
SIG_PM_RING = "#pragma mark - PCLoadingRing\n"
SIG_IMPL_RING = "@implementation PCLoadingRing\n"
SIG_IMPL_NAV = "@implementation PCWebNav\n"
SIG_FINISH = "- (void)webView:(WKWebView*)webView didFinishNavigation:"
SIG_FAIL = "- (void)webView:(WKWebView*)webView didFailNavigation:"
SIG_PROV = "- (void)webView:(WKWebView*)webView didFailProvisionalNavigation:"
SIG_POLICY = "- (void)webView:(WKWebView*)webView\ndecidePolicyForNavigationAction:"

HELPER_LINES = [
    "if (nav.onFail) nav.onFail(error);",
    'NSLog(@"[PCWebNav] %@: %@", tag, error);',
]

CALL_FAIL = 'PCWebNavNotifyFail(self, error, @"didFailNavigation");'
CALL_PROV = 'PCWebNavNotifyFail(self, error, @"didFailProvisionalNavigation");'

# 基线两处旧两行（用于重建）
OLD_FAIL = ('    if (self.onFail) self.onFail(error);\n'
            '    NSLog(@"[PCWebNav] didFailNavigation: %@", error);')
OLD_PROV = ('    if (self.onFail) self.onFail(error);\n'
            '    NSLog(@"[PCWebNav] didFailProvisionalNavigation: %@", error);')

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("if (self.onFail) self.onFail(error);", 2, 0),
    ("if (nav.onFail) nav.onFail(error);", 0, 1),
    ('NSLog(@"[PCWebNav] didFailNavigation: %@", error);', 1, 0),
    ('NSLog(@"[PCWebNav] didFailProvisionalNavigation: %@", error);', 1, 0),
    ('NSLog(@"[PCWebNav] %@: %@", tag, error);', 0, 1),
    ("PCWebNavNotifyFail(", 0, 3),
    ('PCWebNavNotifyFail(self, error, @"didFailNavigation");', 0, 1),
    ('PCWebNavNotifyFail(self, error, @"didFailProvisionalNavigation");', 0, 1),
    ("static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag) {", 0, 1),
    ("static void PCWebNavNotifyFail(", 0, 1),
    ("NSString* tag", 0, 1),
    ("nav.onFail", 0, 2),
    ("didFailNavigation:", 2, 1),
    ("didFailProvisionalNavigation:", 2, 1),
    ("didFinishNavigation:", 1, 1),
    ("decidePolicyForNavigationAction:", 1, 1),
    ("if (self.onFinish) self.onFinish();", 1, 1),
    ("@implementation", 5, 5),
    ("@end", 7, 7),
    ("#pragma mark - ", 5, 5),
    ("viewDidLoad", 4, 4),
    ("dispatch_once", 2, 2),
    ("dispatch_async(dispatch_get_main_queue(), ^{", 2, 2),
    ("pc_iconTapped:", 2, 2),
    ("kPCSplashTapThreshold", 3, 3),
    ("kPCSplashTapKey", 2, 2),
    ("kPCWinHiddenTag", 2, 2),
    ("if (!window) return NO;", 2, 2),
    ("if (!self.webView) {", 1, 1),
    ("onFail", 4, 2),
    ("onFinish", 2, 2),
    ("NSNotificationCenter", 1, 1),
    ("self.view addSubview:", 3, 3),
    ("CABasicAnimation", 2, 2),
    ("CAShapeLayer", 1, 1),
    ("UIBezierPath", 3, 3),
    ('NSLog(@"', 4, 3),
    ('@"didFailNavigation"', 0, 1),
    ('@"didFailProvisionalNavigation"', 0, 1),
    ("if (self.onFail) self.onFail", 2, 0),
    ("PCWebNav", 4, 7),
    ("PCSplashVC", 3, 3),
    ("PCWebRootVC", 3, 3),
    ("PCHostWindowHider", 5, 5),
    ("PCLoadingRing", 3, 3),
    ("initWithStyle", 1, 1),
    ("initWithFrame", 3, 3),
    ("shared", 3, 3),
    ("setNeedsStatusBarAppearanceUpdate", 1, 1),
    ("webView:", 4, 4),
]


def map_helper_to_cpp(helper_src):
    """把 ObjC helper 原文映射成 C++ 供 g++ 探针真跑。"""
    b = helper_src
    b = b.replace(
        "static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag) {",
        "static void PCWebNavNotifyFail(NavStub* nav, const void* error, const char* tag) {")
    b = b.replace("if (nav.onFail) nav.onFail(error);",
                  "if (nav->onFail) nav->onFail(error);")
    b = b.replace('NSLog(@"[PCWebNav] %@: %@", tag, error);',
                  'printf("[PCWebNav] %s: %p\\n", tag, error);')
    for bad in ("NSLog", "NSString", "NSError", "nav."):
        assert bad not in b, f"helper 映射残留: {bad}"
    return b


def build_probe(helper_src):
    b = map_helper_to_cpp(helper_src)
    return r'''#include <cstdio>
#include <cstddef>
#include <cstring>

struct NavStub {
    void (*onFail)(const void*);
    int cbCount;
    const void* lastErr;
    const char* lastName;
};

static NavStub* g_stub = nullptr;
static int g_order = 0;
static int g_cbOrder = 0;
static int g_logOrder = 0;

static void StubOnFail(const void* e) {
    g_stub->cbCount++;
    g_stub->lastErr = e;
    g_cbOrder = ++g_order;
    printf("CB:%p\n", e);
}

''' + b + r'''

// 基线逐字语义的参考实现（内联两行，标签拼进格式串）
static void NotifyFailRef(NavStub* nav, const void* error, const char* tag) {
    if (nav->onFail) nav->onFail(error);
    printf("[PCWebNav] %s: %p\n", tag, error);
}

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    const void* E1 = (const void*)0x11223344ULL;
    const void* E2 = (const void*)0x55667788ULL;

    // ---- 1. onFail 非空：回调恰 1 次、同一 error 指针、标签文本正确 ----
    NavStub s1;
    s1.onFail = StubOnFail; s1.cbCount = 0; s1.lastErr = nullptr; s1.lastName = nullptr;
    g_stub = &s1;
    printf("=== case1 ===\n");
    PCWebNavNotifyFail(&s1, E1, "didFailNavigation");
    PCWebNavNotifyFail(&s1, E2, "didFailProvisionalNavigation");
    chk(s1.cbCount == 2, "onFail 非空：两次调用应回调 2 次");
    chk(s1.lastErr == E2, "onFail 非空：最后一次 error 指针应为 E2");

    // ---- 2. onFail 为空：不崩、回调计数不变、仍打日志 ----
    NavStub s2;
    s2.onFail = nullptr; s2.cbCount = 0; s2.lastErr = nullptr; s2.lastName = nullptr;
    g_stub = &s2;
    printf("=== case2 ===\n");
    PCWebNavNotifyFail(&s2, E1, "didFailNavigation");
    chk(s2.cbCount == 0, "onFail 为空：不应有回调");
    chk(s2.lastErr == nullptr, "onFail 为空：lastErr 不应被写");

    // ---- 3. 与基线语义参考实现双向对拍（回调次数 / 指针） ----
    NavStub s3; s3.onFail = StubOnFail; s3.cbCount = 0; s3.lastErr = nullptr; s3.lastName = nullptr;
    NavStub s4; s4.onFail = StubOnFail; s4.cbCount = 0; s4.lastErr = nullptr; s4.lastName = nullptr;
    printf("=== case3 ===\n");
    g_stub = &s3; NotifyFailRef(&s3, E1, "didFailNavigation");
    printf("=== case3b ===\n");
    g_stub = &s4; PCWebNavNotifyFail(&s4, E1, "didFailNavigation");
    chk(s3.cbCount == s4.cbCount && s3.cbCount == 1, "ref 与 new 回调次数应一致且为 1");
    chk(s3.lastErr == s4.lastErr && s3.lastErr == E1, "ref 与 new 回调 error 指针应一致");

    // ---- 4. onFail 为空时 ref 与 new 都不回调 ----
    NavStub s5; s5.onFail = nullptr; s5.cbCount = 0; s5.lastErr = nullptr; s5.lastName = nullptr;
    NavStub s6; s6.onFail = nullptr; s6.cbCount = 0; s6.lastErr = nullptr; s6.lastName = nullptr;
    printf("=== case4 ===\n");
    g_stub = &s5; NotifyFailRef(&s5, E2, "didFailProvisionalNavigation");
    printf("=== case4b ===\n");
    g_stub = &s6; PCWebNavNotifyFail(&s6, E2, "didFailProvisionalNavigation");
    chk(s5.cbCount == 0 && s6.cbCount == 0, "onFail 为空：ref / new 均应 0 回调");

    if (fails == 0) printf("mediacore_notify_fail_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/sample/MediaCore.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 PCWebNavNotifyFail 定义")
    check(ssrc.count("static void PCWebNavNotifyFail(") == 1,
          f"PCWebNavNotifyFail 定义应恰 1 处，实际 {ssrc.count('static void PCWebNavNotifyFail(')}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag) {" in h,
              "helper 签名应为 static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag)")
        check(hb.count("if (") == 1, f"helper 体内应恰 1 个 if，实际 {hb.count('if (')}")
        check(hb.count("NSLog(") == 1, f"helper 体内应恰 1 处 NSLog，实际 {hb.count('NSLog(')}")
        check(hb.index("nav.onFail(error)") < hb.index("NSLog("),
              "helper 内应先回调 onFail、后 NSLog（与基线顺序一致）")
        check("if (nav.onFail)" in hb, "helper 应判空 nav.onFail（nil 时只打日志）")
        check("static" in h.split("(")[0], "helper 应是 file-local static")
        check('@"[PCWebNav] %@: %@", tag, error' in hb,
              "helper 日志格式应为 @\"[PCWebNav] %@: %@\"，标签由实参传入")

    # ---- 2. 位置序 ----
    i_const = src.find(SIG_CONST)
    i_helper = src.find(SIG_HELPER)
    i_pm = src.find(SIG_PM_RING)
    i_ring = src.find(SIG_IMPL_RING)
    i_nav = src.find(SIG_IMPL_NAV)
    i_finish = src.find(SIG_FINISH)
    i_fail = src.find(SIG_FAIL)
    i_prov = src.find(SIG_PROV)
    i_policy = src.find(SIG_POLICY)
    check(0 <= i_const < i_helper < i_pm < i_ring < i_nav < i_finish < i_fail < i_prov < i_policy,
          "位置序应为 kPCSplashTapThreshold < helper < #pragma mark - PCLoadingRing "
          "< @implementation PCLoadingRing < @implementation PCWebNav < didFinishNavigation "
          "< didFailNavigation < didFailProvisionalNavigation < decidePolicyForNavigationAction "
          f"({i_const}/{i_helper}/{i_pm}/{i_ring}/{i_nav}/{i_finish}/{i_fail}/{i_prov}/{i_policy})")

    # ---- 3. 两处调用点 ----
    lines = src.splitlines()
    call_fail_lines = [l for l in lines if l.strip() == CALL_FAIL]
    call_prov_lines = [l for l in lines if l.strip() == CALL_PROV]
    check(len(call_fail_lines) == 1, f"调用的 didFailNavigation 行应恰 1 处，实际 {len(call_fail_lines)}")
    check(len(call_prov_lines) == 1, f"调用的 didFailProvisionalNavigation 行应恰 1 处，实际 {len(call_prov_lines)}")
    for l in call_fail_lines + call_prov_lines:
        check(l == "    " + l.strip(), f"调用行缩进应为 4 空格: {l!r}")
    check(src.count(CALL_FAIL) == 1, "CALL_FAIL 计数应 1")
    check(src.count(CALL_PROV) == 1, "CALL_PROV 计数应 1")

    fail_b = body_of(src, SIG_FAIL)
    prov_b = body_of(src, SIG_PROV)
    check(fail_b is not None, "找不到 didFailNavigation 方法体")
    check(prov_b is not None, "找不到 didFailProvisionalNavigation 方法体")
    if fail_b is not None:
        check(norm_lines(fail_b) == [CALL_FAIL],
              f"didFailNavigation 方法体应只含一行调用，实际 {norm_lines(fail_b)}")
        check("if (self.onFail) self.onFail(error);" not in fail_b, "didFailNavigation 旧回调行未清零")
        check('NSLog(@"[PCWebNav] didFailNavigation: %@", error);' not in fail_b,
              "didFailNavigation 旧日志行未清零")
        check("PCWebNavNotifyFail(self, error, \"didFailNavigation\")" not in fail_b,
              "helper 调用应带 @\"didFailNavigation\" 标签")
    if prov_b is not None:
        check(norm_lines(prov_b) == [CALL_PROV],
              f"didFailProvisionalNavigation 方法体应只含一行调用，实际 {norm_lines(prov_b)}")
        check("if (self.onFail) self.onFail(error);" not in prov_b, "didFailProvisionalNavigation 旧回调行未清零")
        check('NSLog(@"[PCWebNav] didFailProvisionalNavigation: %@", error);' not in prov_b,
              "didFailProvisionalNavigation 旧日志行未清零")

    # didFinishNavigation / decidePolicyForNavigationAction 未受影响
    fin_b = body_of(src, SIG_FINISH)
    check(fin_b is not None and "if (self.onFinish) self.onFinish();" in fin_b,
          "didFinishNavigation: 的 onFinish 回调应保留")
    check(fin_b is not None and "PCWebNavNotifyFail" not in fin_b,
          "didFinishNavigation: 不应被改成 NotifyFail（语义不同：成功回调无 error）")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 92 轮：didFailNavigation:")
        check(hdr_start > 0, "找不到 helper 头部注释块")
        if hdr_start > 0:
            i_h = src.find(SIG_HELPER)
            h_end = i_h + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接两个换行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            new_fail = "    " + CALL_FAIL
            new_prov = "    " + CALL_PROV
            check(rebuilt.count(new_fail) == 1, "重建时未找到 didFailNavigation 调用行")
            rebuilt = rebuilt.replace(new_fail, OLD_FAIL, 1)
            check(rebuilt.count(new_prov) == 1, "重建时未找到 didFailProvisionalNavigation 调用行")
            rebuilt = rebuilt.replace(new_prov, OLD_PROV, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与两处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 PCWebNavNotifyFail")
        check(base.count("if (self.onFail) self.onFail(error);") == 2,
              "基线应恰有 2 处旧 onFail 回调行")
        check(len(base.splitlines()) == 302, f"基线行数应 302，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 306, f"当前行数应 306，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "mediacore_notify_fail_probe.cpp"
        probe_bin = SCRATCH / "mediacore_notify_fail_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            out = rr.stdout
            check(rr.returncode == 0 and "mediacore_notify_fail_probe OK" in out,
                  f"探针运行失败: rc={rr.returncode} out={out[:300]} err={rr.stderr[:200]}")
            check("[PCWebNav] didFailNavigation: 0x11223344" in out,
                  f"探针输出缺少 didFailNavigation 日志行:\n{out[:600]}")
            check("[PCWebNav] didFailProvisionalNavigation: 0x55667788" in out,
                  f"探针输出缺少 didFailProvisionalNavigation 日志行:\n{out[:600]}")
            # 回调顺序：CB: 行在对应 [PCWebNav] 日志行之前（先回调后日志）
            check(out.find("CB:0x11223344") < out.find("[PCWebNav] didFailNavigation: 0x11223344"),
                  "探针：onFail 回调应在 NSLog 日志之前发生")
            # ref 与 new 的 stdout 段（case3 与 case3b）应逐字一致
            seg = out.split("=== case3 ===\n")
            if len(seg) == 2:
                c3 = seg[1].split("=== case3b ===\n")
                if len(c3) == 2:
                    c3b = c3[1].split("=== case4 ===\n")
                    check(c3[0] == c3b[0],
                          f"ref 与 new 的 case3 输出应逐字一致:\nref={c3[0]!r}\nnew={c3b[0]!r}")
            # case4 / case4b（onFail 为空）输出也应一致
            seg4 = out.split("=== case4 ===\n")
            if len(seg4) == 2:
                c4 = seg4[1].split("=== case4b ===\n")
                if len(c4) == 2:
                    c4b = c4[1].split("mediacore_notify_fail_probe OK")
                    check(c4[0] == c4b[0],
                          f"ref 与 new 的 case4 输出应逐字一致:\nref={c4[0]!r}\nnew={c4b[0]!r}")
            # onFail 为空时不应有 CB: 行出现在 case4 段
            if len(seg4) == 2:
                c4seg = seg4[1].split("mediacore_notify_fail_probe OK")[0]
                check("CB:" not in c4seg, f"onFail 为空时不应出现回调输出:\n{c4seg[:200]}")

    print(f"[test_mediacore_notify_fail] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
