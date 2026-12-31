#!/usr/bin/env python3
"""test_mcmlease_classdir_helper.py — 第 89 轮：MCMLease.m classDir switch 收口对拍

第 89 轮把 src/mcm/MCMLease.m 里
- (instancetype)initWithClass:identifier:group:part:flags:
与
- (NSArray<NSString*>*)enumerateIdentifiersForClass:
两处 classDir switch（前 3 个 case 逐字同形，差异在 Temporary / Cache 两分支只出现在
前者；后者回落 default @"Data"）：

    NSString* classDir;
    switch (cls) {
        case MCMContainerClassApplication: classDir = @"Application"; break;
        ...

收口为文件内 static 函数（置于 #import <Foundation/Foundation.h> 之后、@implementation MCMLease 之前）：

    static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended) {
        switch (cls) {
            case MCMContainerClassApplication: return @"Application";
            case MCMContainerClassData: return @"Data/Application";
            case MCMContainerClassGroup: return @"Data/Group";
            case MCMContainerClassTemporary: if (extended) return @"Data/Temporary"; break;
            case MCMContainerClassCache: if (extended) return @"Data/Caches"; break;
            default: break;
        }
        return @"Data";
    }

两处调用点改为:
    NSString* classDir = MCMClassDirForClass(cls, YES);   // 缩进 8，initWithClass:（原 6 分支语义）
    NSString* classDir = MCMClassDirForClass(cls, NO);    // 缩进 4，enumerateIdentifiersForClass:（原 4 分支语义）

语义等价关键：extended=YES 时 Temporary / Cache 走专门分支；extended=NO 时二者
break 出 switch 回落 @"Data"，与原 enumerateIdentifiersForClass: 的 default 分支一致。

做七件事：
  1. helper 形态断言（签名 2 参 / 体内 10 行逐行一致 / 5 个 case + default: break / 末尾 return @"Data"）
  2. 位置序：#import <Foundation/Foundation.h> < helper < @implementation MCMLease <
     initWithClass: < @implementation MCMSharedAPI < enumerateIdentifiersForClass: < MCMFilzaStart
  3. 两处调用点：行级锚定（缩进 8 的 YES / 缩进 4 的 NO）、旧 switch 清零、两方法体内其余段保留
  4. 32 项计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 段 + 两处调用换回基线旧 switch 后 == 基线全文）
  6. git 基线 7e92e94（第 88 轮）对拍 + 行数 167 → 168
  7. Linux g++ 探针：抽 helper 原文映射成 C++（NSString*→const char* / BOOL→bool /
     @"..."→"..." / MCMContainerClass 枚举 stub），真编译真跑，对 cls ∈ {0,1,2,3,4,5,6,99}
     × extended ∈ {true,false} 共 16 组逐一与「基线两个 switch 的参考实现」逐字比对，
     并额外验证 baseline 语义（extended=false 时 4/5 → "Data"；extended=true 时 4/5 →
     "Data/Temporary"/"Data/Caches"；未知值恒 "Data"）

该文件依赖 Foundation / ObjC 运行时，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_mcmlease_classdir_helper.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/mcm/MCMLease.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "7e92e94"  # 第 88 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static NSString* MCMClassDirForClass("
SIG_INIT = "- (instancetype)initWithClass:"
SIG_ENUM_FOR = "- (NSArray<NSString*>*)enumerateIdentifiersForClass:"
SIG_ENUM_CONTAINERS = "- (NSArray<MCMLease*>*)enumerateContainersOfClass:"
SIG_SHARED_IMPL = "@implementation MCMSharedAPI"
SIG_LEASE_IMPL = "@implementation MCMLease"
SIG_FILZA = "void MCMFilzaStart(void) {"

HELPER_LINES = [
    "switch (cls) {",
    'case MCMContainerClassApplication: return @"Application";',
    'case MCMContainerClassData: return @"Data/Application";',
    'case MCMContainerClassGroup: return @"Data/Group";',
    'case MCMContainerClassTemporary: if (extended) return @"Data/Temporary"; break;',
    'case MCMContainerClassCache: if (extended) return @"Data/Caches"; break;',
    "default: break;",
    "}",
    'return @"Data";',
]

NEW_CALL_YES = "        NSString* classDir = MCMClassDirForClass(cls, YES);"
NEW_CALL_NO = "    NSString* classDir = MCMClassDirForClass(cls, NO);"

OLD_BLOCK_YES = ('        NSString* classDir;\n'
                 "        switch (cls) {\n"
                 '            case MCMContainerClassApplication: classDir = @"Application"; break;\n'
                 '            case MCMContainerClassData: classDir = @"Data/Application"; break;\n'
                 '            case MCMContainerClassGroup: classDir = @"Data/Group"; break;\n'
                 '            case MCMContainerClassTemporary: classDir = @"Data/Temporary"; break;\n'
                 '            case MCMContainerClassCache: classDir = @"Data/Caches"; break;\n'
                 '            default: classDir = @"Data"; break;\n'
                 "        }\n")

OLD_BLOCK_NO = ('    NSString* classDir;\n'
                "    switch (cls) {\n"
                '        case MCMContainerClassApplication: classDir = @"Application"; break;\n'
                '        case MCMContainerClassData: classDir = @"Data/Application"; break;\n'
                '        case MCMContainerClassGroup: classDir = @"Data/Group"; break;\n'
                '        default: classDir = @"Data"; break;\n'
                "    }\n")

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("switch (cls) {", 2, 1),
    ('case MCMContainerClassApplication: classDir = @"Application"; break;', 2, 0),
    ('case MCMContainerClassData: classDir = @"Data/Application"; break;', 2, 0),
    ('case MCMContainerClassGroup: classDir = @"Data/Group"; break;', 2, 0),
    ('case MCMContainerClassTemporary: classDir = @"Data/Temporary"; break;', 1, 0),
    ('case MCMContainerClassCache: classDir = @"Data/Caches"; break;', 1, 0),
    ('default: classDir = @"Data"; break;', 2, 0),
    ("NSString* classDir;", 2, 0),
    ("NSString* classDir = MCMClassDirForClass(cls, YES);", 0, 1),
    ("NSString* classDir = MCMClassDirForClass(cls, NO);", 0, 1),
    ("MCMClassDirForClass(", 0, 3),
    ("static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended) {", 0, 1),
    ('case MCMContainerClassApplication: return @"Application";', 0, 1),
    ('case MCMContainerClassData: return @"Data/Application";', 0, 1),
    ('case MCMContainerClassGroup: return @"Data/Group";', 0, 1),
    ('case MCMContainerClassTemporary: if (extended) return @"Data/Temporary"; break;', 0, 1),
    ('case MCMContainerClassCache: if (extended) return @"Data/Caches"; break;', 0, 1),
    ("default: break;", 0, 1),
    ('return @"Data";', 0, 1),
    ('@"/var/mobile/Containers"', 2, 2),
    ("leaseForClass:", 3, 3),
    ('NSLog(@"MCMLease', 2, 2),
    ("enumerateIdentifiersForClass:", 2, 2),
    ("enumerateContainersOfClass:", 2, 2),
    ("MCMFilzaStart", 2, 2),
    ("MCMEnsureState", 2, 2),
    ("MCMBridge", 2, 2),
    ("dispatch_once", 2, 2),
    ("activate:", 2, 2),
    ("invalidate", 3, 3),
    ("case MCMContainerClass", 8, 5),
    ("default:", 2, 1),
]


def map_helper_to_cpp(helper_src):
    """把 ObjC helper 原文映射成 C++：NSString*→const char* / BOOL→bool / @"..."→"..."。"""
    b = helper_src
    b = b.replace("static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended) {",
                  "static const char* MCMClassDirForClass(int cls, bool extended) {")
    b = b.replace('@"', '"')
    return b


def build_probe(helper_src):
    b = map_helper_to_cpp(helper_src)
    return r'''#include <cstdio>
#include <cstring>

enum {
    MCMContainerClassApplication = 1,
    MCMContainerClassData = 2,
    MCMContainerClassGroup = 3,
    MCMContainerClassTemporary = 4,
    MCMContainerClassCache = 5,
};

''' + b + r'''

// 基线参考实现：initWithClass: 的 6 分支 switch（行 23-30）
static const char* ref_init(int cls) {
    const char* classDir = "Data";
    switch (cls) {
        case MCMContainerClassApplication: classDir = "Application"; break;
        case MCMContainerClassData: classDir = "Data/Application"; break;
        case MCMContainerClassGroup: classDir = "Data/Group"; break;
        case MCMContainerClassTemporary: classDir = "Data/Temporary"; break;
        case MCMContainerClassCache: classDir = "Data/Caches"; break;
        default: classDir = "Data"; break;
    }
    return classDir;
}

// 基线参考实现：enumerateIdentifiersForClass: 的 4 分支 switch（行 117-122）
static const char* ref_enum(int cls) {
    const char* classDir = "Data";
    switch (cls) {
        case MCMContainerClassApplication: classDir = "Application"; break;
        case MCMContainerClassData: classDir = "Data/Application"; break;
        case MCMContainerClassGroup: classDir = "Data/Group"; break;
        default: classDir = "Data"; break;
    }
    return classDir;
}

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    const int classes[8] = {0, 1, 2, 3, 4, 5, 6, 99};

    // 1. extended=true 与基线 init switch 逐组对拍（含未知值 0/6/99）
    for (int i = 0; i < 8; i++) {
        int c = classes[i];
        const char* got = MCMClassDirForClass(c, true);
        const char* exp = ref_init(c);
        if (std::strcmp(got, exp) != 0) {
            fails++;
            printf("FAIL extended=true cls=%d got=%s exp=%s\n", c, got, exp);
        }
    }

    // 2. extended=false 与基线 enumerate switch 逐组对拍（Temporary/Cache 必须回落 "Data"）
    for (int i = 0; i < 8; i++) {
        int c = classes[i];
        const char* got = MCMClassDirForClass(c, false);
        const char* exp = ref_enum(c);
        if (std::strcmp(got, exp) != 0) {
            fails++;
            printf("FAIL extended=false cls=%d got=%s exp=%s\n", c, got, exp);
        }
    }

    // 3. 显式语义断言
    chk(std::strcmp(MCMClassDirForClass(MCMContainerClassApplication, true), "Application") == 0,
        "app/enum true");
    chk(std::strcmp(MCMClassDirForClass(MCMContainerClassData, false), "Data/Application") == 0,
        "data/ext false");
    chk(std::strcmp(MCMClassDirForClass(MCMContainerClassGroup, true), "Data/Group") == 0,
        "group/ext true");
    chk(std::strcmp(MCMClassDirForClass(MCMContainerClassTemporary, true), "Data/Temporary") == 0,
        "temp/ext true");
    chk(std::strcmp(MCMClassDirForClass(MCMContainerClassCache, true), "Data/Caches") == 0,
        "cache/ext true");
    chk(std::strcmp(MCMClassDirForClass(MCMContainerClassTemporary, false), "Data") == 0,
        "temp/ext false 回落 Data");
    chk(std::strcmp(MCMClassDirForClass(MCMContainerClassCache, false), "Data") == 0,
        "cache/ext false 回落 Data");
    chk(std::strcmp(MCMClassDirForClass(0, true), "Data") == 0, "cls=0 true 回落 Data");
    chk(std::strcmp(MCMClassDirForClass(99, false), "Data") == 0, "cls=99 false 回落 Data");
    chk(std::strcmp(MCMClassDirForClass(99, true), "Data") == 0, "cls=99 true 回落 Data");

    if (fails == 0) printf("mcmlease_classdir_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/mcm/MCMLease.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 MCMClassDirForClass 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"MCMClassDirForClass 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended) {" in h,
              "helper 签名应为 static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended)")
        check(hb.count("switch (cls) {") == 1, f"helper 应恰 1 个 switch (cls)，实际 {hb.count('switch (cls) {')}")
        check(hb.count("case MCMContainerClass") == 5,
              f"helper 应恰 5 个 case，实际 {hb.count('case MCMContainerClass')}")
        check(hb.count("return ") == 6,
              f"helper 体内应恰 6 个 return（3 个固定分支 + 2 个 extended 分支 + 末尾 return @\"Data\"），实际 {hb.count('return ')}")
        check(hb.count('if (extended) return @"Data/Temporary"; break;') == 1,
              "Temporary 分支应为 if (extended) return @\"Data/Temporary\"; break;")
        check(hb.count('if (extended) return @"Data/Caches"; break;') == 1,
              "Cache 分支应为 if (extended) return @\"Data/Caches\"; break;")
        check(hb.count("default: break;") == 1, "helper 应有 default: break;（回落路径）")
        check(hb.rstrip().endswith('return @"Data";\n}') or hb.strip().endswith('return @"Data";'),
              "helper 末尾应 return @\"Data\";")
        check("static" in h.split("(")[0], "helper 应是 file-local static")
        check("BOOL extended" in h, "helper 第二参应为 BOOL extended")

    # ---- 2. 位置序 ----
    i_import = src.find("#import <Foundation/Foundation.h>")
    i_helper = src.find(SIG_HELPER)
    i_lease_impl = src.find(SIG_LEASE_IMPL)
    i_init = src.find(SIG_INIT)
    i_enum_for = src.find(SIG_ENUM_FOR)
    i_shared_impl = src.find(SIG_SHARED_IMPL)
    i_filza = src.find(SIG_FILZA)
    check(0 <= i_import < i_helper < i_lease_impl < i_init < i_shared_impl < i_enum_for < i_filza,
          "位置序应为 #import <Foundation/Foundation.h> < helper < @implementation MCMLease < "
          "initWithClass: < @implementation MCMSharedAPI < enumerateIdentifiersForClass: < MCMFilzaStart "
          f"({i_import}/{i_helper}/{i_lease_impl}/{i_init}/{i_shared_impl}/{i_enum_for}/{i_filza})")

    # ---- 3. 两处调用点 ----
    lines = src.splitlines()
    for call, ind in ((NEW_CALL_YES, 8), (NEW_CALL_NO, 4)):
        occ = [(i, l) for i, l in enumerate(lines) if l.strip() == call.strip()]
        check(len(occ) == 1, f"调用行 {call.strip()!r} 应恰 1 处，实际 {len(occ)}")
        if len(occ) == 1:
            l = occ[0][1]
            got_ind = len(l) - len(l.lstrip())
            check(got_ind == ind, f"{call.strip()!r} 缩进应 {ind}，实际 {got_ind}")
            check(l == call, f"调用行原文不符: {l!r}")
    init_b = body_of(src, SIG_INIT)
    enum_b = body_of(src, SIG_ENUM_FOR)
    check(init_b is not None, "找不到 initWithClass: 方法体")
    check(enum_b is not None, "找不到 enumerateIdentifiersForClass: 方法体")
    if init_b is not None:
        check(init_b.count("MCMClassDirForClass(cls, YES)") == 1,
              "initWithClass: 体内应恰 1 处 MCMClassDirForClass(cls, YES)")
        check("MCMClassDirForClass(cls, NO)" not in init_b,
              "initWithClass: 体内不应出现 extended=NO 调用")
        for old in ("switch (cls) {", 'classDir = @"Application"; break;',
                    'default: classDir = @"Data"; break;', "NSString* classDir;"):
            check(old not in init_b, f"initWithClass: 体内旧 switch 残留: {old}")
        check('NSString* base = @"/var/mobile/Containers";' in init_b,
              "initWithClass: 的 base 赋值应保留")
        check("if (group && group.length > 0) {" in init_b, "initWithClass: 的 group 分支应保留")
        check('_rootPath = [NSURL fileURLWithPath:[NSString stringWithFormat:@"%@/%@/%@", base, classDir, group]];'
              in init_b, "initWithClass: 的 group 路径拼装应保留")
        check('_rootPath = [NSURL fileURLWithPath:[NSString stringWithFormat:@"%@/%@/%@", base, classDir, identifier]];'
              in init_b, "initWithClass: 的 identifier 路径拼装应保留")
        i_base = init_b.find('NSString* base = @"/var/mobile/Containers";')
        i_dir = init_b.find("MCMClassDirForClass(cls, YES)")
        i_path = init_b.find("_rootPath = [NSURL fileURLWithPath:")
        check(0 <= i_base < i_dir < i_path, "initWithClass: 内顺序应为 base < classDir < _rootPath")
    if enum_b is not None:
        check(enum_b.count("MCMClassDirForClass(cls, NO)") == 1,
              "enumerateIdentifiersForClass: 体内应恰 1 处 MCMClassDirForClass(cls, NO)")
        check("MCMClassDirForClass(cls, YES)" not in enum_b,
              "enumerateIdentifiersForClass: 体内不应出现 extended=YES 调用")
        for old in ("switch (cls) {", 'classDir = @"Application"; break;',
                    'default: classDir = @"Data"; break;', "NSString* classDir;"):
            check(old not in enum_b, f"enumerateIdentifiersForClass: 体内旧 switch 残留: {old}")
        check('NSString* base = @"/var/mobile/Containers";' in enum_b,
              "enumerateIdentifiersForClass: 的 base 赋值应保留")
        check("NSString* path = [base stringByAppendingPathComponent:classDir];" in enum_b,
              "enumerateIdentifiersForClass: 的 path 拼装应保留")
        check("NSArray* contents = [fm contentsOfDirectoryAtPath:path error:nil];" in enum_b,
              "enumerateIdentifiersForClass: 的目录枚举应保留")
        check("return contents ?: @[];" in enum_b, "enumerateIdentifiersForClass: 的返回应保留")
    # 旧 switch 全文件清零（剥注释后只剩 helper 内 1 个）
    check(ssrc.count("switch (cls) {") == 1,
          f"switch (cls) {{ 应只剩 helper 内 1 处，实际 {ssrc.count('switch (cls) {')}")
    check(ssrc.count("classDir = @") == 0, "旧 classDir = @... 赋值块应清零")
    # 其他方法保留
    for k in ("+ (instancetype)leaseForClass:", "partDomain:(uint64_t)partDomain",
              "- (BOOL)activate:(NSError**)error {", "- (void)invalidate {", "- (void)dealloc {",
              "+ (instancetype)sharedAPI {", "- (NSArray<MCMLease*>*)enumerateContainersOfClass:",
              "void MCMFilzaStart(void) {", "void MCMEnsureState(void) {", "void MCMBridge(void) {"):
        check(k in src, f"保留段缺失: {k}")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 89 轮：initWithClass:")
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0:
            i_helper = src.find(SIG_HELPER)
            h_end = i_helper + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n@implementation MCMLease"),
                  f"helper 之后应接空行 + @implementation MCMLease，实际 {tail[:30]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            n1 = NEW_CALL_YES + "\n"
            n2 = NEW_CALL_NO + "\n"
            check(rebuilt.count(n1) == 1, "重建时未找到 YES 调用点")
            check(rebuilt.count(n2) == 1, "重建时未找到 NO 调用点")
            rebuilt = rebuilt.replace(n1, OLD_BLOCK_YES, 1).replace(n2, OLD_BLOCK_NO, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与两处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 MCMClassDirForClass")
        check(len(base.splitlines()) == 167, f"基线行数应 167，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 168, f"当前行数应 168，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "mcmlease_classdir_probe.cpp"
        probe_bin = SCRATCH / "mcmlease_classdir_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "mcmlease_classdir_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_mcmlease_classdir_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
