#!/usr/bin/env python3
"""test_openbridges_fail_helper.py — 第 90 轮：OpenBridges.m NSError 构造块收口对拍

第 90 轮把 src/sample/OpenBridges.m 的
+ (NSArray<NSDictionary*>*)loadRulesNamed:inBundle:error:
里 4 处逐字同形的 NSError 构造块（差异仅在 code 1/2/3/4 与 description 文案）：

    if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:<N>
                                        userInfo:@{NSLocalizedDescriptionKey: <desc>}];
    return nil;

收口为文件内 static 函数（置于 #import <dlfcn.h> 之后、#pragma mark - VarCleanBridge 之前）：

    static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description) {
        if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:code
                                            userInfo:@{NSLocalizedDescriptionKey: description}];
        return nil;
    }

四处调用点改为（缩进 4）：
    if (name.length == 0) return OBFailWithError(error, 1, @"empty rule name");
    if (!path) return OBFailWithError(error, 2, [NSString stringWithFormat:@"rules not found: %@", name]);
    if (!data) return OBFailWithError(error, 3, @"rules unreadable");
    return OBFailWithError(error, 4, @"unexpected rule format");

（`if (!obj) { if (error) *error = perr; return nil; }` 是透传已有 NSError* 指针的路径，
  形态不同，不在本轮收口范围，逐字保留。）

做七件事：
  1. helper 形态断言（签名 3 参 / 体内 3 行逐行一致 / 恰 1 个 return + 恰 1 个 if /
     判空写回 *error / 不硬编码任何 description 文案）
  2. 位置序：#import <dlfcn.h> < helper < #pragma mark - VarCleanBridge < @implementation VarCleanBridge
     < loadRulesNamed: < probePathExists: < @implementation OPENVariableBlurView < fix_initForOpeningContentTypes:
  3. 四处调用点：行级锚定（缩进 4）、四段 description 各 1 次、旧块清零、perr 透传路径保留
  4. 33 项计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 段 + 四处调用换回基线旧块后 == 基线全文）
  6. git 基线 2bb4259（第 89 轮）对拍 + 行数 255 → 248
  7. Linux g++ 探针：抽 helper 原文映射成 C++（NSError 构造 → MakeNSError stub），
     真编译真跑，覆盖 error 非空写回（domain/code/description 三字段）、error == nullptr
     不崩且不构造、覆盖旧 *error 指针且旧对象不被改写、四组 code/description 全量、返回值恒 nil

该文件依赖 Foundation / ObjC 运行时，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_openbridges_fail_helper.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/OpenBridges.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "2bb4259"  # 第 89 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static NSArray* OBFailWithError("
SIG_IMPORT = "#import <dlfcn.h>"
SIG_PRAGMA = "#pragma mark - VarCleanBridge"
SIG_IMPL_VB = "@implementation VarCleanBridge"
SIG_LOAD = "+ (NSArray<NSDictionary*>*)loadRulesNamed:"
SIG_PROBE = "+ (BOOL)probePathExists:"
SIG_IMPL_VBV = "@implementation OPENVariableBlurView"
SIG_FIX = "- (instancetype)fix_initForOpeningContentTypes:"

HELPER_LINES = [
    'if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:code',
    "userInfo:@{NSLocalizedDescriptionKey: description}];",
    "return nil;",
]

CALL_A = 'if (name.length == 0) return OBFailWithError(error, 1, @"empty rule name");'
CALL_B = 'if (!path) return OBFailWithError(error, 2, [NSString stringWithFormat:@"rules not found: %@", name]);'
CALL_C = 'if (!data) return OBFailWithError(error, 3, @"rules unreadable");'
CALL_D = 'return OBFailWithError(error, 4, @"unexpected rule format");'
CALL_LINES = [CALL_A, CALL_B, CALL_C, CALL_D]

OLD_A = ('    if (name.length == 0) {\n'
         '        if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:1\n'
         '                                            userInfo:@{NSLocalizedDescriptionKey: @"empty rule name"}];\n'
         '        return nil;\n'
         '    }\n')
OLD_B = ('    if (!path) {\n'
         '        if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:2\n'
         '                                            userInfo:@{NSLocalizedDescriptionKey:\n'
         '                                                       [NSString stringWithFormat:@"rules not found: %@", name]}];\n'
         '        return nil;\n'
         '    }\n')
OLD_C = ('    if (!data) {\n'
         '        if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:3\n'
         '                                            userInfo:@{NSLocalizedDescriptionKey: @"rules unreadable"}];\n'
         '        return nil;\n'
         '    }\n')
OLD_D = ('    if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:4\n'
         '                                        userInfo:@{NSLocalizedDescriptionKey: @"unexpected rule format"}];\n'
         '    return nil;\n')

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ('[NSError errorWithDomain:@"VarCleanBridge"', 4, 1),
    ('if (error) *error = [NSError errorWithDomain:@"VarCleanBridge"', 4, 1),
    ("if (error) *error = ", 5, 2),
    ("if (error) *error = perr;", 1, 1),
    ("userInfo:@{NSLocalizedDescriptionKey:", 4, 1),
    ("NSLocalizedDescriptionKey: description", 0, 1),
    ("return nil;", 5, 2),
    ("OBFailWithError(", 0, 5),
    ("return OBFailWithError(", 0, 4),
    ("static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description) {", 0, 1),
    ("static NSArray* OBFailWithError(", 0, 1),
    ("code:code", 0, 1),
    ("code:1", 1, 0),
    ("code:2", 1, 0),
    ("code:3", 1, 0),
    ("code:4", 1, 0),
    ('@"empty rule name"', 1, 1),
    ('@"rules unreadable"', 1, 1),
    ('@"unexpected rule format"', 1, 1),
    ('[NSString stringWithFormat:@"rules not found: %@", name]', 1, 1),
    ('@"VarCleanBridge"', 4, 1),
    ("loadRulesNamed:", 1, 1),
    ("probePathExists:", 1, 1),
    ("lstat(", 1, 1),
    ("S_ISLNK(", 1, 1),
    ("S_ISDIR(", 1, 1),
    ("pc_setup", 5, 5),
    ("fix_initForOpeningContentTypes:", 1, 1),
    ("- (instancetype)init {", 3, 3),
    ("NSPropertyListSerialization", 1, 1),
    ("NSJSONSerialization", 1, 1),
    ("pathForResource:", 1, 1),
    ("fileExistsAtPath:", 1, 1),
    ("bookmarkDataWithOptions", 1, 1),
    ("NSNotificationCenter", 1, 1),
    ("self.dismissAction", 4, 4),
    ('NSLog(@"', 2, 2),
    ("@implementation", 6, 6),
    ("@end", 7, 7),
    ("#pragma mark - ", 6, 6),
    ("isKindOfClass:[NSArray class]", 2, 2),
    ("isKindOfClass:[NSDictionary class]", 1, 1),
    ("propertyListWithData:data options:0 format:NULL error:&perr", 1, 1),
    ("JSONObjectWithData:data options:0 error:&perr", 1, 1),
    ("_selectedURL = nil;", 1, 1),
    ("_parent = nil;", 1, 1),
    ("_slot = 0;", 1, 1),
    ("copyItemAtPath:", 1, 1),
    ("removeItemAtPath:", 1, 1),
    ("NSTemporaryDirectory()", 1, 1),
]


def map_helper_to_cpp(helper_src):
    """把 ObjC helper 原文映射成 C++：NSArray*→void* / NSInteger→long / NSString*→const char* /
    [NSError errorWithDomain:...] 两行 → MakeNSError(...) 调用。"""
    b = helper_src
    b = b.replace("static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description) {",
                  "static void* OBFailWithError(NSError** error, long code, const char* description) {")
    old_ns = ('    if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:code\n'
              "                                        userInfo:@{NSLocalizedDescriptionKey: description}];")
    assert old_ns in b, "helper 内 NSError 构造两行未匹配映射模板"
    b = b.replace(old_ns,
                  '    if (error) *error = MakeNSError("VarCleanBridge", code, description);')
    b = b.replace("    return nil;", "    return nullptr;")
    return b


def build_probe(helper_src):
    b = map_helper_to_cpp(helper_src)
    return r'''#include <cstdio>
#include <string>

struct NSError {
    std::string domain;
    long code;
    std::string description;
};

static int g_make_calls = 0;

static NSError* MakeNSError(const char* domain, long code, const char* description) {
    g_make_calls++;
    NSError* e = new NSError();
    e->domain = domain;
    e->code = code;
    e->description = description;
    return e;
}

''' + b + r'''

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    // 1. error 非空：返回 nullptr，*error 写入 domain/code/description 三字段
    g_make_calls = 0;
    NSError* e = nullptr;
    void* r = OBFailWithError(&e, 1, "empty rule name");
    chk(r == nullptr, "1 返回恒 nil");
    chk(g_make_calls == 1, "1 NSError 恰构造 1 次");
    chk(e != nullptr, "1 *error 被写入");
    chk(e && e->domain == "VarCleanBridge", "1 domain == VarCleanBridge");
    chk(e && e->code == 1, "1 code == 1");
    chk(e && e->description == "empty rule name", "1 description 透传");

    // 2. error == nullptr：不崩、不构造 NSError、仍返回 nil
    g_make_calls = 0;
    void* r2 = OBFailWithError(nullptr, 2, "rules not found: x");
    chk(r2 == nullptr, "2 error==nullptr 仍返回 nil");
    chk(g_make_calls == 0, "2 error==nullptr 不构造 NSError");

    // 3. 覆盖已有 *error 指针（旧对象被替换）
    NSError* e3 = MakeNSError("old.cn", 99, "old");
    NSError* old = e3;
    g_make_calls = 0;
    r = OBFailWithError(&e3, 3, "rules unreadable");
    chk(r == nullptr, "3 返回 nil");
    chk(g_make_calls == 1, "3 新建 1 个 NSError");
    chk(e3 != old, "3 *error 被替换为新指针");
    chk(e3 && e3->domain == "VarCleanBridge", "3 domain 被覆盖");
    chk(e3 && e3->code == 3, "3 code 被覆盖为 3");
    chk(e3 && e3->description == "rules unreadable", "3 description 覆盖为 rules unreadable");
    chk(old->domain == "old.cn" && old->code == 99 && old->description == "old", "3 旧对象不被改写");

    // 4. 四组 code/description 全量回传（与 4 处调用点一一对应）
    struct { long code; const char* desc; } cases[4] = {
        {1, "empty rule name"},
        {2, "rules not found: MyRules"},
        {3, "rules unreadable"},
        {4, "unexpected rule format"},
    };
    for (int i = 0; i < 4; i++) {
        NSError* x = nullptr;
        void* rr = OBFailWithError(&x, cases[i].code, cases[i].desc);
        chk(rr == nullptr, "4 返回 nil");
        chk(x != nullptr, "4 *error 非空");
        chk(x && x->description == cases[i].desc, "4 description 逐字回传");
        chk(x && x->domain == "VarCleanBridge" && x->code == cases[i].code, "4 domain 恒定 / code 精确");
    }

    // 5. 连续两次写同一 error 槽：第二次指针替换
    NSError* e5 = nullptr;
    OBFailWithError(&e5, 1, "empty rule name");
    NSError* first = e5;
    OBFailWithError(&e5, 4, "unexpected rule format");
    chk(e5 != first, "5 第二次写同一 error 槽替换指针");
    chk(first && first->code == 1 && first->description == "empty rule name", "5 首次对象不被改写");
    chk(e5 && e5->code == 4 && e5->description == "unexpected rule format", "5 第二次 code/desc 正确");

    if (fails == 0) printf("openbridges_fail_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/sample/OpenBridges.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 OBFailWithError 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"OBFailWithError 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description) {" in h,
              "helper 签名应为 static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description)")
        check(hb.count("return ") == 1, f"helper 体内应恰 1 个 return，实际 {hb.count('return ')}")
        check(hb.count("if (") == 1, f"helper 体内应恰 1 个 if，实际 {hb.count('if (')}")
        check("return nil;" in hb, "helper 应返回 nil（表示失败）")
        check("if (error)" in hb, "helper 应对 error 判空后再写 *error")
        check("*error = [NSError" in hb, "helper 应写回 *error")
        check('@"VarCleanBridge"' in hb, "helper 应使用 VarCleanBridge error domain")
        check("code:code" in hb, "helper 的 code 应透传入参")
        check("NSLocalizedDescriptionKey: description" in hb,
              "helper 的 userInfo 应把 description 透传给 NSLocalizedDescriptionKey")
        check("static" in h.split("(")[0], "helper 应是 file-local static")
        for lit in ('@"empty rule name"', '@"rules unreadable"', '@"unexpected rule format"',
                    '@"rules not found: %@"'):
            check(lit not in h, f"helper 内不应硬编码 {lit}")

    # ---- 2. 位置序 ----
    i_imp = src.find(SIG_IMPORT)
    i_helper = src.find(SIG_HELPER)
    i_pragma = src.find(SIG_PRAGMA)
    i_impl = src.find(SIG_IMPL_VB)
    i_load = src.find(SIG_LOAD)
    i_probe = src.find(SIG_PROBE)
    i_vbv = src.find(SIG_IMPL_VBV)
    i_fix = src.find(SIG_FIX)
    check(0 <= i_imp < i_helper < i_pragma < i_impl < i_load < i_probe < i_vbv < i_fix,
          "位置序应为 #import <dlfcn.h> < helper < #pragma mark - VarCleanBridge < @implementation VarCleanBridge "
          f"< loadRulesNamed: < probePathExists: < @implementation OPENVariableBlurView < fix_initForOpeningContentTypes: "
          f"({i_imp}/{i_helper}/{i_pragma}/{i_impl}/{i_load}/{i_probe}/{i_vbv}/{i_fix})")

    # ---- 3. 四处调用点 ----
    lines = src.splitlines()
    for call in CALL_LINES:
        occ = [l for l in lines if l.strip() == call]
        check(len(occ) == 1, f"调用行 {call!r} 应恰 1 处，实际 {len(occ)}")
        if len(occ) == 1:
            l = occ[0]
            indent = len(l) - len(l.lstrip())
            check(indent == 4, f"调用 {call!r} 缩进应 4，实际 {indent}")
            check(l == "    " + call, f"调用行原文不符: {l!r}")
    check(src.count("return OBFailWithError(") == 4,
          f"return OBFailWithError( 应恰 4 处，实际 {src.count('return OBFailWithError(')}")
    check(src.count("OBFailWithError(") == 5,
          f"OBFailWithError( 应恰 5 处（1 定义 + 4 调用），实际 {src.count('OBFailWithError(')}")
    load_b = body_of(src, SIG_LOAD)
    check(load_b is not None, "找不到 loadRulesNamed: 方法体")
    if load_b is not None:
        for call in CALL_LINES:
            check(load_b.count(call) == 1, f"loadRulesNamed: 内应有 1 处 {call!r}")
        i0 = load_b.find(CALL_A)
        i1 = load_b.find(CALL_B)
        i2 = load_b.find(CALL_C)
        i3 = load_b.find(CALL_D)
        check(0 <= i0 < i1 < i2 < i3,
              "loadRulesNamed: 内四处调用顺序应为 name 空 < path 空 < data 空 < format 未知")
        for old in (OLD_A, OLD_B, OLD_C, OLD_D):
            check(old not in load_b, "loadRulesNamed: 内旧 NSError 构造块未清零")
        for k in ("NSBundle* b = bundle ?: [NSBundle mainBundle];",
                  'id rules = d[@"rules"] ?: d[@"items"];',
                  'if ([rules isKindOfClass:[NSArray class]]) return rules;',
                  "for (NSString* ext in @[@"):
            check(k in load_b, f"loadRulesNamed: 保留段缺失: {k}")
        # perr 透传路径保留（形态不同，不在收口范围）
        check("if (error) *error = perr;" in load_b, "perr 透传路径应逐字保留")
        check(load_b.count("if (error) *error = ") == 1,
              "loadRulesNamed: 内只剩 perr 一处 `if (error) *error = ` 直写")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 90 轮：loadRulesNamed:")
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0:
            i_helper = src.find(SIG_HELPER)
            h_end = i_helper + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接空行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            for new_call, old_block in ((CALL_A, OLD_A), (CALL_B, OLD_B),
                                        (CALL_C, OLD_C), (CALL_D, OLD_D)):
                nc = "    " + new_call + "\n"
                check(rebuilt.count(nc) == 1, f"重建时未找到调用点 {new_call!r}")
                rebuilt = rebuilt.replace(nc, old_block, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与四处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 OBFailWithError")
        check(len(base.splitlines()) == 255, f"基线行数应 255，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 248, f"当前行数应 248，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "openbridges_fail_probe.cpp"
        probe_bin = SCRATCH / "openbridges_fail_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "openbridges_fail_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_openbridges_fail_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
