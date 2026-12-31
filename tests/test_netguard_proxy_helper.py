#!/usr/bin/env python3
"""test_netguard_proxy_helper.py — 第 74 轮：NetGuard.m 代理字典 helper 收口对拍

第 74 轮把 src/sample/NetGuard.m 里两处逐字同形的代理字典注入块收口为
文件内静态 helper：

    + (NSURLSessionConfiguration*)ng_configurationWithProxy { … }
    + (NSURLSessionConfiguration*)ng_applyProxyToConfiguration:(NSURLSessionConfiguration*)cfg { … }

两处原为同样的 6 行：

    if (g.proxyHost.length > 0 && g.proxyPort > 0) {
        cfg.connectionProxyDictionary = @{
            (__bridge NSString*)kCFStreamPropertyHTTPProxyHost: g.proxyHost,
            (__bridge NSString*)kCFStreamPropertyHTTPProxyPort: @(g.proxyPort),
            (__bridge NSString*)kCFStreamPropertyHTTPSProxyHost: g.proxyHost,
            (__bridge NSString*)kCFStreamPropertyHTTPSProxyPort: @(g.proxyPort),
        };
    }

→ static void NGApplyProxyDictionary(NRNetGuard* g, NSURLSessionConfiguration* cfg)

做五件事：
  1. helper 形态断言（签名 / if 条件 / 字典四键 / 赋值 / 结尾）
  2. 两处调用点断言（ng_configurationWithProxy 与 ng_applyProxyToConfiguration
     方法体内各有一行 NGApplyProxyDictionary(g, cfg);，且方法其余语句未动）
  3. 计数：proxy 四键各 1（只剩 helper 内）、connectionProxyDictionary == 1、
     NGApplyProxyDictionary( == 3（1 定义 + 2 调用）、
     `g.proxyHost.length > 0 && g.proxyPort > 0` == 1、未动面（HTTPAdditionalHeaders /
     userAgent / ng_applyProxyToConfiguration 调用点 2 处）保留
  4. 位置序：NGApplyProxyDictionary 定义 < @interface NRNetGuard () <
     @implementation NRNetGuard < ng_configurationWithProxy < ng_applyProxyToConfiguration
  5. 文本重建等价（helper 的 if 块与原始 6 行逐行相等）+ git 基线对拍
     （基线 7d0c003 = 第 73 轮，NetGuard.m 改动前：原块 2 处、无 helper 名）

该文件为 Objective-C（Foundation/UIKit/CFNetwork/objc runtime），Linux 不可编译，
走源码静态对拍 + 文本重建等价模式。

运行: python3 tests/test_netguard_proxy_helper.py
"""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/NetGuard.m"

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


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


# 基线 commit：第 73 轮（NetGuard.m 本轮改动之前）。固定 hash 而非 HEAD，
# 避免提交本轮改动后对拍基线漂移导致断言恒失败。
BASE_COMMIT = "7d0c003"


def git_head_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


# 原始 6 行块（去掉缩进后的行列表），用于文本重建等价
ORIG_PROXY_LINES = [
    "if (g.proxyHost.length > 0 && g.proxyPort > 0) {",
    "cfg.connectionProxyDictionary = @{",
    "(__bridge NSString*)kCFStreamPropertyHTTPProxyHost: g.proxyHost,",
    "(__bridge NSString*)kCFStreamPropertyHTTPProxyPort: @(g.proxyPort),",
    "(__bridge NSString*)kCFStreamPropertyHTTPSProxyHost: g.proxyHost,",
    "(__bridge NSString*)kCFStreamPropertyHTTPSProxyPort: @(g.proxyPort),",
    "};",
    "}",
]


def norm_lines(s):
    return [l.strip() for l in s.strip().splitlines() if l.strip()]


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")

    # ---- 1. helper 形态 ----
    h = func_full(src, "static void NGApplyProxyDictionary(NRNetGuard* g, NSURLSessionConfiguration* cfg)")
    check(h is not None, "找不到 NGApplyProxyDictionary 定义")
    if h:
        check("if (g.proxyHost.length > 0 && g.proxyPort > 0) {" in h,
              "helper 缺 if 条件（proxyHost/proxyPort 判空）")
        check("cfg.connectionProxyDictionary = @{" in h, "helper 缺 connectionProxyDictionary 赋值")
        check("(__bridge NSString*)kCFStreamPropertyHTTPProxyHost: g.proxyHost," in h,
              "helper 缺 HTTPProxyHost 键")
        check("(__bridge NSString*)kCFStreamPropertyHTTPProxyPort: @(g.proxyPort)," in h,
              "helper 缺 HTTPProxyPort 键")
        check("(__bridge NSString*)kCFStreamPropertyHTTPSProxyHost: g.proxyHost," in h,
              "helper 缺 HTTPSProxyHost 键")
        check("(__bridge NSString*)kCFStreamPropertyHTTPSProxyPort: @(g.proxyPort)," in h,
              "helper 缺 HTTPSProxyPort 键")
        check("return" not in h, "helper 应为 void，不应有 return")
        check(h.count("if (") == 1, "helper 应恰 1 个 if")
        check(h.count("@{") == 1, "helper 应恰 1 个字面量字典")

    # ---- 2. 两处调用点 ----
    b1 = body_of(src, "+ (NSURLSessionConfiguration*)ng_configurationWithProxy")
    check(b1 is not None, "找不到 ng_configurationWithProxy 方法")
    if b1:
        check("NGApplyProxyDictionary(g, cfg);" in b1, "ng_configurationWithProxy 未接上 helper 调用")
        check("NSURLSessionConfiguration* cfg = [NSURLSessionConfiguration defaultSessionConfiguration];" in b1,
              "ng_configurationWithProxy 的 defaultSessionConfiguration 丢失")
        check("NRNetGuard* g = [NRNetGuard shared];" in b1, "ng_configurationWithProxy 的 shared 取单例丢失")
        check('cfg.HTTPAdditionalHeaders = @{ @"User-Agent": [g userAgent] };' in b1,
              "ng_configurationWithProxy 的 UA 头设置丢失")
        check("return cfg;" in b1, "ng_configurationWithProxy 缺 return cfg")
        check("connectionProxyDictionary" not in b1, "ng_configurationWithProxy 体内仍残留内联代理字典")
        check("kCFStreamProperty" not in b1, "ng_configurationWithProxy 体内仍残留 kCFStreamProperty 键")

    b2 = body_of(src, "+ (NSURLSessionConfiguration*)ng_applyProxyToConfiguration:(NSURLSessionConfiguration*)cfg")
    check(b2 is not None, "找不到 ng_applyProxyToConfiguration: 方法")
    if b2:
        check("NGApplyProxyDictionary(g, cfg);" in b2, "ng_applyProxyToConfiguration 未接上 helper 调用")
        check("if (!cfg) return cfg;" in b2, "ng_applyProxyToConfiguration 的 !cfg 早退丢失")
        check("NSMutableDictionary* h = [NSMutableDictionary dictionaryWithDictionary:(cfg.HTTPAdditionalHeaders ?: @{})];" in b2,
              "ng_applyProxyToConfiguration 的 header 合并字典丢失")
        check('h[@"User-Agent"] = [g userAgent];' in b2, "ng_applyProxyToConfiguration 的 UA 合并丢失")
        check("return cfg;" in b2, "ng_applyProxyToConfiguration 缺 return cfg")
        check("connectionProxyDictionary" not in b2, "ng_applyProxyToConfiguration 体内仍残留内联代理字典")
        check("kCFStreamProperty" not in b2, "ng_applyProxyToConfiguration 体内仍残留 kCFStreamProperty 键")

    # 两处调用点都在各自方法体内（而非别处）
    check(src.count("NGApplyProxyDictionary(g, cfg);") == 2,
          f"NGApplyProxyDictionary(g, cfg); 应 2 处，实际 {src.count('NGApplyProxyDictionary(g, cfg);')}")

    # ---- 3. 计数 ----
    def cnt(s):
        return src.count(s)

    check(cnt("NGApplyProxyDictionary(") == 3,
          f"NGApplyProxyDictionary( 应 3（1 定义 + 2 调用），实际 {cnt('NGApplyProxyDictionary(')}")
    check(cnt("kCFStreamPropertyHTTPProxyHost") == 1,
          f"kCFStreamPropertyHTTPProxyHost 应只剩 helper 内 1 处，实际 {cnt('kCFStreamPropertyHTTPProxyHost')}")
    check(cnt("kCFStreamPropertyHTTPProxyPort") == 1,
          f"kCFStreamPropertyHTTPProxyPort 应 1，实际 {cnt('kCFStreamPropertyHTTPProxyPort')}")
    check(cnt("kCFStreamPropertyHTTPSProxyHost") == 1,
          f"kCFStreamPropertyHTTPSProxyHost 应 1，实际 {cnt('kCFStreamPropertyHTTPSProxyHost')}")
    check(cnt("kCFStreamPropertyHTTPSProxyPort") == 1,
          f"kCFStreamPropertyHTTPSProxyPort 应 1，实际 {cnt('kCFStreamPropertyHTTPSProxyPort')}")
    check(cnt("connectionProxyDictionary") == 1,
          f"connectionProxyDictionary 应 1（只剩 helper 内），实际 {cnt('connectionProxyDictionary')}")
    check(cnt("if (g.proxyHost.length > 0 && g.proxyPort > 0) {") == 1,
          f"代理判空 if 应 1 处，实际 {cnt('if (g.proxyHost.length > 0 && g.proxyPort > 0) {')}")

    # 未动面
    check(cnt("@implementation NRNetGuard") == 1, "缺 @implementation NRNetGuard")
    check(cnt("@interface NRNetGuard ()") == 1, "缺 @interface NRNetGuard ()")
    check(cnt("[[NRNetGuard class] ng_applyProxyToConfiguration:configuration]") == 2,
          "ng_applyProxyToConfiguration 的既有两处调用点应保留 2 处")
    check(cnt("ng_configurationWithProxy") >= 1, "ng_configurationWithProxy 方法应保留")
    check(cnt("static IMP NGReplaceInstance(") == 1, "NGReplaceInstance 应保留")
    check(cnt("static IMP NGReplaceClass(") == 1, "NGReplaceClass 应保留")
    check(cnt("static NSURLRequest* NGRewrite(") == 1, "NGRewrite 应保留")
    check(cnt("static NSURLRequest* NGRewriteURL(") == 1, "NGRewriteURL 应保留")

    # ---- 位置序 ----
    i_helper = src.find("static void NGApplyProxyDictionary(")
    i_ifc = src.find("@interface NRNetGuard ()")
    i_impl = src.find("@implementation NRNetGuard")
    i_c1 = src.find("+ (NSURLSessionConfiguration*)ng_configurationWithProxy")
    i_c2 = src.find("+ (NSURLSessionConfiguration*)ng_applyProxyToConfiguration:")
    check(i_helper >= 0 and i_ifc > i_helper and i_impl > i_ifc and i_c1 > i_impl and i_c2 > i_c1,
          f"位置序应为 helper < @interface < @implementation < configurationWithProxy < applyProxyToConfiguration"
          f"（{i_helper}/{i_ifc}/{i_impl}/{i_c1}/{i_c2}）")

    # ---- 4. 文本重建等价 ----
    if h:
        body = h.split("{", 1)[1].rsplit("}", 1)[0]
        lines = norm_lines(body)
        check(lines == ORIG_PROXY_LINES,
              f"helper 重建后与原始 6 行不一致:\n  {lines}\n  {ORIG_PROXY_LINES}")

    # ---- 5. git 基线对拍 ----
    base = git_head_file("src/sample/NetGuard.m")
    if base is not None:
        def squash(s):
            return "\n".join(l.strip() for l in s.splitlines() if l.strip())
        base_sq = squash(base)
        sql = "\n".join(ORIG_PROXY_LINES)
        check(base_sq.count(sql) == 2, f"基线里原 6 行块应 2 处，实际 {base_sq.count(sql)}")
        check(base.count("kCFStreamPropertyHTTPProxyHost") == 2,
              "基线里 kCFStreamPropertyHTTPProxyHost 应 2 处")
        check(base.count("connectionProxyDictionary") == 2,
              "基线里 connectionProxyDictionary 应 2 处")
        check("NGApplyProxyDictionary" not in base, "基线不应已有本轮 helper")
        check(squash(src).count(sql) == 1,
              f"当前版本原 6 行块应只剩 helper 内 1 处，实际 {squash(src).count(sql)}")
    else:
        print("SKIP  git 基线不可用")

    print(f"[test_netguard_proxy_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
