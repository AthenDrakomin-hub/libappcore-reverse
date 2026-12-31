#!/usr/bin/env python3
"""test_ath_reporter_load_paths.py — 第 80 轮：ATHelperReporter 主程序加载路径收口对拍

第 80 轮把 src/telemetry/ATHelperReporter.m 里两处逐字同形的 5 行块
（mainExecutableReferencesDylibLoadPath:bundlePath: 与
mainExecutableHasStrongDylibLoadCommand:bundlePath: 两个方法开头）：

    NSString* exe = [NSBundle mainBundle].executablePath;
    NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;
    if (!data) return NO;
    NSArray<NSString*>* paths = [self expectedDylibLoadPathsForDylibPath:dylibPath
                                                             bundlePath:bundlePath];

收口为文件内私有方法（类扩展 @interface ATTools () 中声明）：

    - (NSData*)mainExecutableDataWithLoadPaths:(NSArray<NSString*>**)outPaths
                                     dylibPath:(NSString*)dylibPath
                                    bundlePath:(NSString*)bundlePath {
        NSString* exe = [NSBundle mainBundle].executablePath;
        NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;
        if (!data) return nil;
        if (outPaths) {
            *outPaths = [self expectedDylibLoadPathsForDylibPath:dylibPath
                                                      bundlePath:bundlePath];
        }
        return data;
    }

两处调用点改为：

    NSArray<NSString*>* paths = nil;
    NSData* data = [self mainExecutableDataWithLoadPaths:&paths
                                              dylibPath:dylibPath
                                             bundlePath:bundlePath];
    if (!data) return NO;

做六件事：
  1. helper 形态断言（签名 / 体内 8 行逐行一致 / 空判 return nil 在 outPaths 之前 /
     return data 收尾 / 无 return NO）
  2. 类扩展声明（@interface ATTools () 与紧随其后的 @end 之间）唯一
  3. 两处调用点形态（paths=nil + 调 helper + if (!data) return NO;；体内旧 5 行清零；
     后续引用检查（方法 1）与 machoData 单行返回（方法 2）保留）
  4. 计数对拍（剥注释，基线与当前双对拍）+ 未动面保留
  5. 位置序：类扩展 decl < helper 实现 < References 实现 < HasStrong 实现 < machoData 实现
  6. 文本重建等价（删 decl 块 + 删 helper 块 + 2 处调用点换回旧 5 行后 == 基线全文）
     + git 基线 9ae235e（第 79 轮）对拍 + 行数 1327 → 1349

该文件为 Objective-C（UIKit/CommonCrypto/mach-o/Security），Linux 不可整体编译，
走源码静态对拍 + 文本重建等价模式。

运行: python3 tests/test_ath_reporter_load_paths.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/telemetry/ATHelperReporter.m"
BASE_COMMIT = "9ae235e"  # 第 79 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


def impl_func_full(src, sig):
    """只匹配 @implementation ATTools 之后的实现（跳过类扩展里的声明：
    声明的 ';' 早于 '{'）。"""
    pos = src.find("@implementation ATTools")
    if pos < 0:
        pos = 0
    while True:
        i = src.find(sig, pos)
        if i < 0:
            return None
        j = src.find("{", i)
        k = src.find(";", i)
        if j < 0:
            return None
        if k >= 0 and k < j:
            pos = i + 1
            continue
        depth = 0
        for m in range(j, len(src)):
            if src[m] == "{":
                depth += 1
            elif src[m] == "}":
                depth -= 1
                if depth == 0:
                    return src[i:m + 1]
        return None


def impl_body_of(src, sig):
    f = impl_func_full(src, sig)
    if f is None:
        return None
    return f.split("{", 1)[1].rsplit("}", 1)[0]


def git_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


SIG_HELPER = "- (NSData*)mainExecutableDataWithLoadPaths:"
SIG_REF = "- (BOOL)mainExecutableReferencesDylibLoadPath:"
SIG_STRONG = "- (BOOL)mainExecutableHasStrongDylibLoadCommand:"
SIG_MACHO = "- (BOOL)machoData:(NSData*)data hasStrongLoadForPaths:(NSArray<NSString*>*)paths validMachO:"
SIG_EXPECT = "- (NSArray<NSString*>*)expectedDylibLoadPathsForDylibPath:"

HELPER_LINES = [
    "NSString* exe = [NSBundle mainBundle].executablePath;",
    "NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;",
    "if (!data) return nil;",
    "if (outPaths) {",
    "*outPaths = [self expectedDylibLoadPathsForDylibPath:dylibPath",
    "bundlePath:bundlePath];",
    "}",
    "return data;",
]

# (计数键, 基线期望, 当前期望)
COUNTS = [
    ("NSString* exe = [NSBundle mainBundle].executablePath;", 2, 1),
    ("NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;", 2, 1),
    ("if (!data) return NO;", 2, 2),
    ("if (!data) return nil;", 1, 2),
    ("NSArray<NSString*>* paths = nil;", 0, 2),
    ("mainExecutableDataWithLoadPaths:", 0, 4),
    ("expectedDylibLoadPathsForDylibPath:", 3, 2),
    ("NSArray<NSString*>* paths = [self expectedDylibLoadPathsForDylibPath:dylibPath", 2, 0),
    ("if (outPaths)", 0, 1),
    ("*outPaths = [self expectedDylibLoadPathsForDylibPath:dylibPath", 0, 1),
    ("[self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];", 3, 3),
    ("mainExecutableReferencesDylibLoadPath:", 1, 1),
    ("mainExecutableHasStrongDylibLoadCommand:", 3, 3),
]


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/telemetry/ATHelperReporter.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = impl_func_full(src, SIG_HELPER)
    check(h is not None, "找不到 mainExecutableDataWithLoadPaths 定义")
    check(ssrc.count(SIG_HELPER) == 2,
          f"helper 声明 + 定义应共 2 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = impl_body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("return NO" not in hb, "helper 体内不应出现 return NO")
        check(hb.count("dataWithContentsOfFile:exe") == 1, "helper 应恰 1 次读 exe 文件")
        check(hb.count("expectedDylibLoadPathsForDylibPath:") == 1,
              "helper 应恰 1 次调用 expectedDylibLoadPathsForDylibPath:")
        check(hb.find("if (!data) return nil;") < hb.find("if (outPaths)"),
              "helper 的空判应在 outPaths 赋值之前")
        check(hb.find("if (outPaths)") < hb.find("return data;"),
              "helper 的 outPaths 赋值应在 return data 之前")
        check(hb.strip().endswith("return data;"),
              "helper 应以 return data 收尾")
        check(hb.count("return ") == 2, f"helper 应恰 2 个 return，实际 {hb.count('return ')}")

    # ---- 2. 类扩展声明 ----
    i_ext = src.find("@interface ATTools ()")
    i_ext_end = src.find("@end", i_ext) if i_ext >= 0 else -1
    check(i_ext >= 0 and i_ext_end > i_ext, "找不到 @interface ATTools () 类扩展")
    if i_ext >= 0 and i_ext_end > i_ext:
        ext = src[i_ext:i_ext_end]
        check(SIG_HELPER in ext, "类扩展内缺 helper 声明")
        check("dylibPath:(NSString*)dylibPath" in ext, "类扩展声明缺 dylibPath 形参")
        check("bundlePath:(NSString*)bundlePath;" in ext, "类扩展声明缺 bundlePath 形参 / 分号")
        check(ext.count("mainExecutableDataWithLoadPaths:") == 1,
              "类扩展内 helper 声明应恰 1 处")

    # ---- 3. 两个调用点 ----
    br = impl_body_of(src, SIG_REF)
    bs = impl_body_of(src, SIG_STRONG)
    check(br is not None, "找不到 mainExecutableReferencesDylibLoadPath 方法")
    check(bs is not None, "找不到 mainExecutableHasStrongDylibLoadCommand 方法")
    for name, body in (("References", br), ("HasStrong", bs)):
        if body is None:
            continue
        check("NSArray<NSString*>* paths = nil;" in body, f"{name} 缺 paths = nil 初始化")
        check("[self mainExecutableDataWithLoadPaths:&paths" in body,
              f"{name} 未接上 helper 调用")
        check("dylibPath:dylibPath" in body, f"{name} 缺 dylibPath 实参")
        check("bundlePath:bundlePath];" in body, f"{name} 缺 bundlePath 实参")
        check("if (!data) return NO;" in body, f"{name} 缺 !data 早退")
        check("NSString* exe" not in body, f"{name} 体内仍残留 NSString* exe")
        check("dataWithContentsOfFile:exe" not in body, f"{name} 体内仍残留读 exe 文件")
        check("[self expectedDylibLoadPathsForDylibPath:dylibPath" not in body,
              f"{name} 体内仍残留内联 expectedDylibLoadPaths 调用")
        check(body.find("mainExecutableDataWithLoadPaths:") < body.find("if (!data) return NO;"),
              f"{name} 应先调 helper 再作 !data 判空")

    if br:
        # 方法 1 后续引用检查段保留
        check("BOOL valid = NO;" in br, "References 缺 BOOL valid")
        check("BOOL strong = [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];" in br,
              "References 缺 machoData 调用")
        check("if (!valid) return NO;" in br, "References 缺 !valid 早退")
        check("const uint8_t* p = data.bytes;" in br, "References 缺引用检查段")
        check("LC_REEXPORT_DYLIB" in br, "References 缺 LC_REEXPORT_DYLIB 分支")
        check("LC_LOAD_UPWARD_DYLIB" in br, "References 缺 LC_LOAD_UPWARD_DYLIB 分支")
        check("return strong;" in br, "References 缺 return strong")
    if bs:
        check("BOOL valid = NO;" in bs, "HasStrong 缺 BOOL valid")
        check("return [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];" in bs,
              "HasStrong 缺 machoData 单行返回")

    # 两处调用点文本一致（同形）
    new_call_start = "    NSArray<NSString*>* paths = nil;\n    NSData* data = [self mainExecutableDataWithLoadPaths:&paths"
    i_nc = src.find(new_call_start)
    check(i_nc >= 0, "找不到新调用点起始文本")
    if i_nc >= 0:
        j_nc = src.find("if (!data) return NO;\n", i_nc) + len("if (!data) return NO;\n")
        new_call = src[i_nc:j_nc]
        check(src.count(new_call) == 2, f"新调用点应 2 处同形，实际 {src.count(new_call)}")

    # ---- 4. 计数对拍（剥注释） ----
    for key, exp_base, exp_cur in COUNTS:
        if base is not None:
            check(sbase.count(key) == exp_base,
                  f"基线 {key!r} 应 {exp_base}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == exp_cur,
              f"当前 {key!r} 应 {exp_cur}，实际 {ssrc.count(key)}")

    # 未动面：expectedDylibLoadPaths 定义与 machoData 定义保留
    check(ssrc.count(SIG_EXPECT) == 1, "expectedDylibLoadPathsForDylibPath 定义应恰 1 处")
    b_exp = impl_body_of(src, SIG_EXPECT)
    if b_exp:
        check("return [paths copy];" in b_exp, "expectedDylibLoadPaths 缺 return [paths copy]")
        check("@executable_path/" in b_exp and "@loader_path/" in b_exp,
              "expectedDylibLoadPaths 路径拼装丢失")
        check("Frameworks/AppRuntime/" in b_exp, "expectedDylibLoadPaths 缺 AppRuntime 拼接")
    check(ssrc.count(SIG_MACHO) == 1, "machoData:...:validMachO: 定义应恰 1 处")

    # ---- 5. 位置序 ----
    i_impl = src.find("@implementation ATTools")
    i_decl = src.find(SIG_HELPER)
    i_h = src.find(SIG_HELPER, i_impl)
    i_exp = src.find(SIG_EXPECT, i_impl)
    i_ref = src.find(SIG_REF, i_impl)
    i_strong = src.find(SIG_STRONG, i_impl)
    i_macho = src.find(SIG_MACHO, i_impl)
    check(0 <= i_ext < i_decl < i_ext_end < i_impl < i_exp < i_h < i_ref < i_strong < i_macho,
          f"位置序应为 类扩展decl < expectedDylibLoadPaths < helper < References < HasStrong < machoData "
          f"({i_ext}/{i_decl}/{i_ext_end}/{i_impl}/{i_exp}/{i_h}/{i_ref}/{i_strong}/{i_macho})")

    # ---- 6. 文本重建等价 ----
    if base is not None:
        rebuilt = src

        # (a) 删类扩展 decl 块（3 行注释 + 3 行声明）
        d_start = rebuilt.find("// 第 80 轮：mainExecutableReferencesDylibLoadPath: / mainExecutableHasStrongDylibLoadCommand:\n// 开头 4 行逐字同形 → 私有 helper")
        check(d_start >= 0, "找不到类扩展 decl 注释块")
        if d_start >= 0:
            d_end_mark = "bundlePath:(NSString*)bundlePath;\n"
            d_end = rebuilt.find(d_end_mark, d_start)
            check(d_end >= 0, "找不到类扩展 decl 结尾")
            if d_end >= 0:
                rebuilt = rebuilt[:d_start] + rebuilt[d_end + len(d_end_mark):]

        # (b) 删 helper 实现块（含 4 行注释 + 函数 + 尾部空行）
        h_start = rebuilt.find("// 第 80 轮：mainExecutableReferencesDylibLoadPath: / mainExecutableHasStrongDylibLoadCommand:\n// 开头 4 行逐字同形（executablePath")
        check(h_start >= 0, "找不到 helper 注释块")
        if h_start >= 0:
            h_end_mark = "    return data;\n}\n\n"
            h_end = rebuilt.find(h_end_mark, h_start)
            check(h_end >= 0, "找不到 helper 结尾")
            if h_end >= 0:
                rebuilt = rebuilt[:h_start] + rebuilt[h_end + len(h_end_mark):]

        # (c) 两处新调用点换回旧 5 行块（从基线抓取，保证空白逐字一致）
        old_start = "    NSString* exe = [NSBundle mainBundle].executablePath;\n    NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;"
        i_old = base.find(old_start)
        check(i_old >= 0, "基线里找不到旧 5 行块")
        if i_old >= 0:
            j_old = base.find("bundlePath:bundlePath];\n", i_old) + len("bundlePath:bundlePath];\n")
            old_call = base[i_old:j_old]
            check(base.count(old_call) == 2, f"基线里旧 5 行块应 2 处，实际 {base.count(old_call)}")
            check(rebuilt.count(new_call) == 2 if i_nc >= 0 else False,
                  "重建前新调用点应 2 处")
            rebuilt = rebuilt.replace(new_call, old_call)
        check(rebuilt == base, "重建后（删 decl/helper + 调用点换回旧块）应与基线全文逐字相等")

        # 行数
        check(len(base.splitlines()) == 1327, f"基线行数应 1327，实际 {len(base.splitlines())}")
        check(len(src.splitlines()) == 1349, f"当前行数应 1349，实际 {len(src.splitlines())}")
        check(base.count("mainExecutableDataWithLoadPaths:") == 0,
              "基线不应已有本轮 helper 名")

    print(f"[test_ath_reporter_load_paths] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
