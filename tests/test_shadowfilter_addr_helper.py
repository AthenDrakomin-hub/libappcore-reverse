#!/usr/bin/env python3
"""test_shadowfilter_addr_helper.py — 第 91 轮：ShadowFilter.m 低地址判定收口对拍

第 91 轮把 src/sample/ShadowFilter.m 的
- (BOOL)isAddrExternal:(const void*)addr
- (BOOL)isAddrRestricted:(const void*)addr
两处共同前缀（逐字同形 3 行）：

    if (!addr) return NO;
    uintptr_t a = (uintptr_t)addr;
    if (a < 0x100000000ULL) return NO;

收口为文件内 static 函数（置于 #pragma mark - Shadow 之前）：

    static BOOL ShadowAddrIsLowOrNull(const void* addr) {
        if (!addr) return YES;
        uintptr_t a = (uintptr_t)addr;
        return a < 0x100000000ULL;
    }

两处调用点改为（缩进 4）：
    if (ShadowAddrIsLowOrNull(addr)) return NO;

（isAddrExternal 原 4 行 → 3 行：helper 判空 + 低地址，随后保留共享缓存区间判断；
  isAddrRestricted 原 4 行 → 3 行：helper 判空 + 低地址，随后保留 _dyld 镜像遍历。
  低地址与共享缓存区间不重叠（< 4GB vs 0x7000_0000_0000..0x8000_0000_0000），
  判断先后顺序不影响结果。）

做七件事：
  1. helper 形态断言（签名 / 体内 3 行逐行一致 / 恰 2 个 return + 恰 1 个 if /
     判空返回 YES / 常量 0x100000000ULL / file-local static）
  2. 位置序：helper < #pragma mark - Shadow < @interface Shadow () < @implementation Shadow
     < isAddrExternal: < isAddrRestricted: < bundlePath
  3. 两处调用点：整行逐字（缩进 4）各 1 处；isAddrExternal 体内 / isAddrRestricted 体内
     旧 3 行清零、保留段在（共享缓存区间 / 注释 / _dyld 遍历 / isPathRestricted:）
  4. 45 项计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 段 + 两处调用换回基线旧 3 行后 == 基线全文）
  6. git 基线 e6fe683（第 90 轮）对拍 + 行数 445 → 451
  7. Linux g++ 探针：抽 helper 原文映射成 C++（BOOL→bool / YES→true），真编译真跑，
     对 10 个样点断言 helper 返回值；并用 helper 重建 isAddrExternal / isAddrRestricted
     的低地址判定，与基线逐字语义的参考实现 ref 双向对拍

该文件依赖 Foundation / ObjC 运行时，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_shadowfilter_addr_helper.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/ShadowFilter.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "e6fe683"  # 第 90 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static BOOL ShadowAddrIsLowOrNull("
SIG_PM_SHADOW = "#pragma mark - Shadow\n"
SIG_IFACE_SHADOW = "@interface Shadow ()"
SIG_IMPL_SHADOW = "@implementation Shadow\n"
SIG_EXT = "- (BOOL)isAddrExternal:"
SIG_RES = "- (BOOL)isAddrRestricted:"
SIG_BUNDLE = "- (NSString*)bundlePath { return _bundlePath; }"

HELPER_LINES = [
    "if (!addr) return YES;",
    "uintptr_t a = (uintptr_t)addr;",
    "return a < 0x100000000ULL;",
]

CALL_LINE = "if (ShadowAddrIsLowOrNull(addr)) return NO;"

# 基线两处旧 3 行（用于重建）
OLD_PREFIX = "    if (!addr) return NO;\n    uintptr_t a = (uintptr_t)addr;\n    if (a < 0x100000000ULL) return NO;\n"

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("if (!addr) return NO;", 2, 0),
    ("uintptr_t a = (uintptr_t)addr;", 2, 3),
    ("if (a < 0x100000000ULL) return NO;", 2, 0),
    ("if (a < 0x100000000ULL)", 2, 0),
    ("0x100000000ULL", 2, 1),
    ("ShadowAddrIsLowOrNull(", 0, 3),
    ("if (ShadowAddrIsLowOrNull(addr)) return NO;", 0, 2),
    ("if (!addr) return YES;", 0, 1),
    ("return a < 0x100000000ULL;", 0, 1),
    ("static BOOL ShadowAddrIsLowOrNull(const void* addr) {", 0, 1),
    ("static BOOL ShadowAddrIsLowOrNull(", 0, 1),
    ("0x700000000000ULL", 1, 1),
    ("0x800000000000ULL", 1, 1),
    ("0x40000000ULL", 1, 1),
    ("isAddrExternal:", 1, 1),
    ("isAddrRestricted:", 1, 1),
    ("_dyld_image_count()", 2, 2),
    ("_dyld_get_image_header(", 1, 1),
    ("_dyld_get_image_name(", 2, 2),
    ("if (!hdr) continue;", 1, 1),
    ("if (!nm) return NO;", 1, 1),
    ("uintptr_t base = (uintptr_t)hdr;", 1, 1),
    ("isCPathRestricted:", 1, 1),
    ("isPathRestricted:", 10, 10),
    ("isURLRestricted:", 3, 3),
    ("isSchemeRestricted:", 6, 6),
    ("return YES;", 6, 7),
    ("return NO;", 22, 20),
    ("@implementation", 4, 4),
    ("@end", 8, 8),
    ("#pragma mark - ", 5, 5),
    ("dispatch_once", 6, 6),
    ("self.backend isPathRestricted", 2, 2),
    ("self.backend isSchemeRestricted", 1, 1),
    ("getStandardizedPath", 2, 2),
    ("getExecutablePath", 2, 2),
    ("generateDatabase", 1, 1),
    ("filterPathArray", 1, 1),
    ("ShadowSettings", 5, 5),
    ("ShadowBackend", 6, 6),
    ("ShadowRuleset", 18, 18),
    ("kShadowRestrictionEnableResolve", 4, 4),
    ("ATHelper.dylib", 2, 2),
    ("/var/jb", 1, 1),
    ('@"/Library/Shadow/Rulesets"', 1, 1),
    ("NSPredicate", 6, 6),
    ("NSCompoundPredicate", 2, 2),
    ("sharedInstance", 3, 3),
]


def map_helper_to_cpp(helper_src):
    """把 ObjC helper 原文映射成 C++：BOOL→bool / return YES;→return true;"""
    b = helper_src
    b = b.replace("static BOOL ShadowAddrIsLowOrNull(const void* addr) {",
                  "static bool ShadowAddrIsLowOrNull(const void* addr) {")
    b = b.replace("    if (!addr) return YES;", "    if (!addr) return true;")
    assert "YES" not in b, "helper 内仍有未映射的 YES"
    return b


def build_probe(helper_src):
    b = map_helper_to_cpp(helper_src)
    return r'''#include <cstdio>
#include <cstdint>
#include <cstddef>

''' + b + r'''

// 用 helper 重建的两处方法（低地址判定段）
static bool isAddrExternal_new(const void* addr) {
    if (ShadowAddrIsLowOrNull(addr)) return false;
    uintptr_t a = (uintptr_t)addr;
    if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return false;
    return true;
}
static bool isAddrRestricted_low_new(const void* addr) {
    if (ShadowAddrIsLowOrNull(addr)) return false;
    return true;  // 模拟继续走 _dyld 镜像遍历（此处仅测低地址段）
}

// 基线逐字语义的参考实现
static bool isAddrExternal_ref(const void* addr) {
    if (!addr) return false;
    uintptr_t a = (uintptr_t)addr;
    if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return false;
    if (a < 0x100000000ULL) return false;
    return true;
}
static bool isAddrRestricted_low_ref(const void* addr) {
    if (!addr) return false;
    uintptr_t a = (uintptr_t)addr;
    if (a < 0x100000000ULL) return false;
    return true;
}

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    struct Case { const void* p; bool low; bool ext; bool reslow; const char* name; };
    Case cs[] = {
        {nullptr,                  true,  false, false, "null"},
        {(const void*)0x0ULL,      true,  false, false, "0x0"},
        {(const void*)0x1ULL,      true,  false, false, "0x1"},
        {(const void*)0xFFFFULL,   true,  false, false, "0xFFFF"},
        {(const void*)0xFFFFFFFFULL,   true,  false, false, "0xFFFFFFFF(4G-1)"},
        {(const void*)0x100000000ULL,  false, true,  true,  "0x100000000(4G 边界)"},
        {(const void*)0x100000001ULL,  false, true,  true,  "0x100000001(4G+1)"},
        {(const void*)0x7FFF00000000ULL, false, false, true, "0x7FFF00000000(共享缓存内)"},
        {(const void*)0x700000000000ULL, false, false, true, "0x700000000000(共享缓存下界)"},
        {(const void*)0x800000000000ULL, false, true,  true, "0x800000000000(共享缓存上界外)"},
        {(const void*)0xFFFFFFFFFFFFULL, false, true,  true, "0xFFFFFFFFFFFF"},
    };
    int n = (int)(sizeof(cs) / sizeof(cs[0]));
    for (int i = 0; i < n; i++) {
        bool low = ShadowAddrIsLowOrNull(cs[i].p);
        chk(low == cs[i].low, cs[i].name);
        bool ext = isAddrExternal_new(cs[i].p);
        chk(ext == cs[i].ext, cs[i].name);
        chk(ext == isAddrExternal_ref(cs[i].p), cs[i].name);
        bool rl = isAddrRestricted_low_new(cs[i].p);
        chk(rl == cs[i].reslow, cs[i].name);
        chk(rl == isAddrRestricted_low_ref(cs[i].p), cs[i].name);
    }
    // 显式边界：0xFFFFFFFF 算低地址，0x100000000 不算
    chk(ShadowAddrIsLowOrNull((const void*)0xFFFFFFFFULL) == true, "4G-1 是低地址");
    chk(ShadowAddrIsLowOrNull((const void*)0x100000000ULL) == false, "4G 不是低地址");
    chk(ShadowAddrIsLowOrNull(nullptr) == true, "null 视为低地址");
    // isAddrExternal：4G-1 是 false（低地址），4G 是 true，共享缓存内 false
    chk(isAddrExternal_new((const void*)0xFFFFFFFFULL) == false, "ext 4G-1 false");
    chk(isAddrExternal_new((const void*)0x100000000ULL) == true, "ext 4G true");
    chk(isAddrExternal_new((const void*)0x700000000000ULL) == false, "ext 共享缓存 false");

    if (fails == 0) printf("shadowfilter_addr_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/sample/ShadowFilter.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 ShadowAddrIsLowOrNull 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"ShadowAddrIsLowOrNull 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static BOOL ShadowAddrIsLowOrNull(const void* addr) {" in h,
              "helper 签名应为 static BOOL ShadowAddrIsLowOrNull(const void* addr)")
        check(hb.count("return ") == 2, f"helper 体内应恰 2 个 return，实际 {hb.count('return ')}")
        check(hb.count("if (") == 1, f"helper 体内应恰 1 个 if，实际 {hb.count('if (')}")
        check("if (!addr) return YES;" in hb, "helper 空地址应返回 YES（视为低地址）")
        check("return a < 0x100000000ULL;" in hb, "helper 应以 < 4GB 判定低地址")
        check("uintptr_t a = (uintptr_t)addr;" in hb, "helper 应转 uintptr_t 后比较")
        check("static" in h.split("(")[0], "helper 应是 file-local static")

    # ---- 2. 位置序 ----
    i_helper = src.find(SIG_HELPER)
    i_pm = src.find(SIG_PM_SHADOW)
    i_iface = src.find(SIG_IFACE_SHADOW)
    i_impl = src.find(SIG_IMPL_SHADOW)
    i_ext = src.find(SIG_EXT)
    i_res = src.find(SIG_RES)
    i_bundle = src.find(SIG_BUNDLE)
    check(0 <= i_helper < i_pm < i_iface < i_impl < i_ext < i_res < i_bundle,
          "位置序应为 helper < #pragma mark - Shadow < @interface Shadow () < @implementation Shadow "
          f"< isAddrExternal: < isAddrRestricted: < bundlePath ({i_helper}/{i_pm}/{i_iface}/{i_impl}/{i_ext}/{i_res}/{i_bundle})")

    # ---- 3. 两处调用点 ----
    lines = src.splitlines()
    occ = [l for l in lines if l.strip() == CALL_LINE]
    check(len(occ) == 2, f"调用行 {CALL_LINE!r} 应恰 2 处，实际 {len(occ)}")
    for l in occ:
        check(l == "    " + CALL_LINE, f"调用行原文/缩进不符: {l!r}")
    check(src.count("if (ShadowAddrIsLowOrNull(addr)) return NO;") == 2,
          "调用行计数应 2（isAddrExternal / isAddrRestricted 各 1）")
    ext_b = body_of(src, SIG_EXT)
    res_b = body_of(src, SIG_RES)
    check(ext_b is not None, "找不到 isAddrExternal: 方法体")
    check(res_b is not None, "找不到 isAddrRestricted: 方法体")
    if ext_b is not None:
        check(ext_b.count(CALL_LINE) == 1, "isAddrExternal: 体内应有 1 处 helper 调用")
        check("if (!addr) return NO;" not in ext_b, "isAddrExternal: 旧空地址判定未清零")
        check("if (a < 0x100000000ULL) return NO;" not in ext_b, "isAddrExternal: 旧低地址判定未清零")
        check("uintptr_t a = (uintptr_t)addr;" in ext_b, "isAddrExternal: 仍需 uintptr_t a 供共享缓存判断")
        check("if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return NO;" in ext_b,
              "isAddrExternal: 共享缓存区间判定应保留")
        check("// 共享缓存区间" in ext_b, "isAddrExternal: 共享缓存注释应保留")
        check(ext_b.count("return ") == 3, f"isAddrExternal: 应恰 3 个 return（helper 早退 + 缓存早退 + return YES），实际 {ext_b.count('return ')}")
        check(ext_b.rstrip().endswith("return YES;\n}") or ext_b.strip().endswith("return YES;"),
              "isAddrExternal: 末尾应 return YES")
    if res_b is not None:
        check(res_b.count(CALL_LINE) == 1, "isAddrRestricted: 体内应有 1 处 helper 调用")
        check("if (!addr) return NO;" not in res_b, "isAddrRestricted: 旧空地址判定未清零")
        check("if (a < 0x100000000ULL) return NO;" not in res_b, "isAddrRestricted: 旧低地址判定未清零")
        check("uintptr_t a = (uintptr_t)addr;" in res_b, "isAddrRestricted: 仍需 uintptr_t a 供镜像区间判断")
        check("// 指向受限路径的镜像名（如 /Library/Shadow 下的注入库）视为受限" in res_b,
              "isAddrRestricted: 镜像名注释应保留")
        check("uint32_t count = _dyld_image_count();" in res_b, "isAddrRestricted: _dyld 遍历应保留")
        check("if (!hdr) continue;" in res_b, "isAddrRestricted: hdr 判空应保留")
        check("uintptr_t base = (uintptr_t)hdr;" in res_b, "isAddrRestricted: 镜像基址应保留")
        check("a >= base && a < base + 0x40000000ULL" in res_b, "isAddrRestricted: 镜像区间判定应保留")
        check("if (!nm) return NO;" in res_b, "isAddrRestricted: nm 判空应保留")
        check("return [self isPathRestricted:p];" in res_b, "isAddrRestricted: isPathRestricted: 调用应保留")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 91 轮：isAddrExternal:")
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0:
            i_helper = src.find(SIG_HELPER)
            h_end = i_helper + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接空行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            # 第一处调用点（isAddrExternal）：helper 行 + uintptr_t a + 共享缓存早退 + return YES
            new_ext = ("    " + CALL_LINE + "\n"
                       "    uintptr_t a = (uintptr_t)addr;\n"
                       "    if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return NO;  // 共享缓存区间\n"
                       "    return YES;")
            old_ext = ("    if (!addr) return NO;\n"
                       "    uintptr_t a = (uintptr_t)addr;\n"
                       "    if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return NO;  // 共享缓存区间\n"
                       "    if (a < 0x100000000ULL) return NO;\n"
                       "    return YES;")
            check(rebuilt.count(new_ext) == 1, "重建时未找到 isAddrExternal 调用点")
            rebuilt = rebuilt.replace(new_ext, old_ext, 1)
            # 第二处调用点（isAddrRestricted）：helper 行 + uintptr_t a + 镜像名注释
            new_res = ("    " + CALL_LINE + "\n"
                       "    uintptr_t a = (uintptr_t)addr;\n"
                       "    // 指向受限路径的镜像名")
            old_res = ("    if (!addr) return NO;\n"
                       "    uintptr_t a = (uintptr_t)addr;\n"
                       "    if (a < 0x100000000ULL) return NO;\n"
                       "    // 指向受限路径的镜像名")
            check(rebuilt.count(new_res) == 1, "重建时未找到 isAddrRestricted 调用点")
            rebuilt = rebuilt.replace(new_res, old_res, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与两处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 ShadowAddrIsLowOrNull")
        check(len(base.splitlines()) == 445, f"基线行数应 445，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 451, f"当前行数应 451，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "shadowfilter_addr_probe.cpp"
        probe_bin = SCRATCH / "shadowfilter_addr_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "shadowfilter_addr_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_shadowfilter_addr_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
