#!/usr/bin/env python3
"""test_netguard_replace_method.py — 第 79 轮：NetGuard.m hook 工具收口对拍

第 79 轮把 src/sample/NetGuard.m 里 NGReplaceInstance 与 NGReplaceClass 两处
逐字同形的 6 行（仅 cls / meta 实参不同）收口为文件内静态 helper NGReplaceMethod：

    static IMP NGReplaceMethod(Class cls, SEL orig, SEL ng) {
        Method mOrig = class_getInstanceMethod(cls, orig);
        Method mNg   = class_getInstanceMethod(cls, ng);
        if (!mOrig || !mNg) return NULL;
        IMP origImp = method_getImplementation(mOrig);
        const char* types = method_getTypeEncoding(mOrig);
        class_replaceMethod(cls, orig, method_getImplementation(mNg), types);
        return origImp;
    }

    static IMP NGReplaceInstance(Class cls, SEL orig, SEL ng) {
        return NGReplaceMethod(cls, orig, ng);
    }

    static IMP NGReplaceClass(Class cls, SEL orig, SEL ng) {
        Class meta = object_getClass(cls);
        return NGReplaceMethod(meta, orig, ng);
    }

做六件事：
  1. helper 形态断言（签名 / 体内 7 行逐行一致 / 无 meta / 单次 class_replaceMethod）
  2. 两个 wrapper 转调形态（NGReplaceInstance 体 == 1 行转调；
     NGReplaceClass 体 == meta 计算 + 面向 meta 的转调）
  3. 计数对拍（剥注释）：class_getInstanceMethod 4→2、method_getImplementation 4→2、
     method_getTypeEncoding 2→1、if (!mOrig || !mNg) 2→1、IMP origImp 2→1、
     return origImp; 2→1、class_replaceMethod 5→4（3 处既有 + helper 内 1）、
     NGReplaceInstance( 21 不变、NGReplaceClass( 7 不变、NGReplaceMethod( 0→3、
     行数 589 不变
  4. 位置序：hook 工具段 < NGReplaceMethod < NGReplaceInstance < NGReplaceClass <
     改写段 < NGRewrite
  5. 文本重建等价：当前文件把 hook 工具段还原为基线两函数后 == 基线全文；
     三份函数体参数化（cls / meta → {T}）后逐行一致
  6. git 基线对拍（固定 BASE_COMMIT=597a927，不用 HEAD）+ Linux g++ 探针
     （抽三函数原文 + 最小 objc runtime stub 真编译真跑：实例路径 / 元类路径 /
       mOrig 缺失短路 / mNg 缺失短路）

该文件为 Objective-C（Foundation/UIKit/CFNetwork/objc runtime），Linux 不可整体编译，
走源码静态对拍 + 文本重建 + 片段探针模式。

运行: python3 tests/test_netguard_replace_method.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/NetGuard.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "597a927"  # 第 78 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static IMP NGReplaceMethod(Class cls, SEL orig, SEL ng)"
SIG_INST = "static IMP NGReplaceInstance(Class cls, SEL orig, SEL ng)"
SIG_CLASS = "static IMP NGReplaceClass(Class cls, SEL orig, SEL ng)"

HELPER_LINES = [
    "Method mOrig = class_getInstanceMethod(cls, orig);",
    "Method mNg   = class_getInstanceMethod(cls, ng);",
    "if (!mOrig || !mNg) return NULL;",
    "IMP origImp = method_getImplementation(mOrig);",
    "const char* types = method_getTypeEncoding(mOrig);",
    "class_replaceMethod(cls, orig, method_getImplementation(mNg), types);",
    "return origImp;",
]

INST_LINES = ["return NGReplaceMethod(cls, orig, ng);"]
CLASS_LINES = ["Class meta = object_getClass(cls);", "return NGReplaceMethod(meta, orig, ng);"]

# 计数表： (计数键, 基线期望, 当前期望)
COUNTS = [
    ("NGReplaceInstance(", 21, 21),
    ("NGReplaceClass(", 7, 7),
    ("NGReplaceMethod(", 0, 3),
    ("class_replaceMethod(", 5, 4),
    ("method_getImplementation(", 4, 2),
    ("method_getTypeEncoding(", 2, 1),
    ("object_getClass(", 3, 3),
    ("if (!mOrig || !mNg) return NULL;", 2, 1),
    ("class_getInstanceMethod(", 4, 2),
    ("IMP origImp", 2, 1),
    ("return origImp;", 2, 1),
    ("return NGReplaceMethod(", 0, 2),
    ("Class meta = object_getClass(cls);", 2, 2),
]


def parametrize(body, var):
    lines = norm_lines(body)
    out = []
    for l in lines:
        out.append(l.replace(f"{var}, orig", "{T}, orig")
                    .replace(f"{var}, ng", "{T}, ng")
                    .replace(f"class_getInstanceMethod({var},", "class_getInstanceMethod({T},")
                    .replace(f"class_replaceMethod({var},", "class_replaceMethod({T},"))
    return out


def block_between(src, start_mark, end_mark):
    i = src.find(start_mark)
    j = src.find(end_mark, i)
    if i < 0 or j < 0:
        return None
    return src[i:j]


def build_probe(helper_src, inst_src, cls_src):
    return r'''#include <cstdio>
#include <cstddef>
#include <cstring>

typedef void* Class;
typedef void* SEL;
typedef void* IMP;
typedef void* Method;

struct MethodRec { IMP imp; const char* types; };

static MethodRec g_origRec = { (IMP)0xAAAAu, "v@:" };
static MethodRec g_ngRec   = { (IMP)0xBBBBu, "v@::" };

static int   g_getInstCalls = 0;
static Class g_lastGetInstCls = nullptr;
static int   g_replaceCalls = 0;
static Class g_lastReplaceCls = nullptr;
static SEL   g_lastReplaceSel = nullptr;
static IMP   g_lastReplaceImp = nullptr;
static const char* g_lastReplaceTypes = nullptr;
static int   g_objGetClassCalls = 0;
static Class g_lastObjGetIn = nullptr;
static bool  g_missingOrig = false;
static bool  g_missingNg = false;

static void reset_counters() {
    g_getInstCalls = 0; g_lastGetInstCls = nullptr;
    g_replaceCalls = 0; g_lastReplaceCls = nullptr; g_lastReplaceSel = nullptr;
    g_lastReplaceImp = nullptr; g_lastReplaceTypes = nullptr;
    g_objGetClassCalls = 0; g_lastObjGetIn = nullptr;
    g_missingOrig = false; g_missingNg = false;
}

static Method class_getInstanceMethod(Class cls, SEL sel) {
    g_getInstCalls++;
    g_lastGetInstCls = cls;
    if (sel == (SEL)1) return g_missingOrig ? nullptr : &g_origRec;
    if (sel == (SEL)2) return g_missingNg ? nullptr : &g_ngRec;
    return nullptr;
}
static IMP method_getImplementation(Method m) { return ((MethodRec*)m)->imp; }
static const char* method_getTypeEncoding(Method m) { return ((MethodRec*)m)->types; }
static IMP class_replaceMethod(Class cls, SEL sel, IMP imp, const char* types) {
    g_replaceCalls++;
    g_lastReplaceCls = cls; g_lastReplaceSel = sel;
    g_lastReplaceImp = imp; g_lastReplaceTypes = types;
    return imp;
}
static Class object_getClass(Class cls) {
    g_objGetClassCalls++; g_lastObjGetIn = cls;
    return (Class)0x2000u;
}

/* ---- 抽自 src/sample/NetGuard.m 的原文 ---- */
''' + helper_src + "\n\n" + inst_src + "\n\n" + cls_src + r'''

int main() {
    int ok = 1;
    /* 1. 实例路径 */
    reset_counters();
    IMP r = NGReplaceInstance((Class)0x1000u, (SEL)1, (SEL)2);
    if (r != (IMP)0xAAAAu) { ok = 0; printf("FAIL inst ret\n"); }
    if (g_getInstCalls != 2 || g_lastGetInstCls != (Class)0x1000u) { ok = 0; printf("FAIL inst lookup\n"); }
    if (g_replaceCalls != 1 || g_lastReplaceCls != (Class)0x1000u ||
        g_lastReplaceSel != (SEL)1 || g_lastReplaceImp != (IMP)0xBBBBu) { ok = 0; printf("FAIL inst replace args\n"); }
    if (!g_lastReplaceTypes || strcmp(g_lastReplaceTypes, "v@:") != 0) { ok = 0; printf("FAIL inst types\n"); }
    if (g_objGetClassCalls != 0) { ok = 0; printf("FAIL inst objc_getClass should not be called\n"); }

    /* 2. 类方法路径（走 meta） */
    reset_counters();
    IMP r2 = NGReplaceClass((Class)0x1000u, (SEL)1, (SEL)2);
    if (r2 != (IMP)0xAAAAu) { ok = 0; printf("FAIL cls ret\n"); }
    if (g_objGetClassCalls != 1 || g_lastObjGetIn != (Class)0x1000u) { ok = 0; printf("FAIL cls objc_getClass\n"); }
    if (g_getInstCalls != 2 || g_lastGetInstCls != (Class)0x2000u) { ok = 0; printf("FAIL cls meta lookup\n"); }
    if (g_replaceCalls != 1 || g_lastReplaceCls != (Class)0x2000u ||
        g_lastReplaceImp != (IMP)0xBBBBu) { ok = 0; printf("FAIL cls replace args\n"); }

    /* 3. mOrig 缺失短路 */
    reset_counters();
    g_missingOrig = true;
    if (NGReplaceInstance((Class)0x1000u, (SEL)1, (SEL)2) != nullptr) { ok = 0; printf("FAIL orig missing ret\n"); }
    if (g_replaceCalls != 0) { ok = 0; printf("FAIL orig missing replace\n"); }

    /* 4. mNg 缺失短路 */
    reset_counters();
    g_missingNg = true;
    if (NGReplaceClass((Class)0x1000u, (SEL)1, (SEL)2) != nullptr) { ok = 0; printf("FAIL ng missing ret\n"); }
    if (g_replaceCalls != 0) { ok = 0; printf("FAIL ng missing replace\n"); }

    if (ok) printf("netguard_replace_method_probe OK\n");
    return ok ? 0 : 1;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/sample/NetGuard.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 NGReplaceMethod 定义")
    check(src.count(SIG_HELPER) == 1,
          f"NGReplaceMethod 定义应恰 1 处，实际 {src.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("meta" not in hb, "helper 体内不应出现 meta")
        check("NGReplaceInstance" not in h, "helper 内不应引用 NGReplaceInstance")
        check("NGReplaceClass" not in h, "helper 内不应引用 NGReplaceClass")
        check(hb.count("class_replaceMethod(") == 1, "helper 应恰 1 次 class_replaceMethod")
        check(hb.count("class_getInstanceMethod(") == 2, "helper 应恰 2 次 class_getInstanceMethod")
        check(hb.count("return ") == 2, "helper 应恰 2 个 return（NULL 短路 + origImp）")

    # ---- 2. 两个 wrapper ----
    fi = func_full(src, SIG_INST)
    check(fi is not None, "找不到 NGReplaceInstance 定义")
    check(src.count(SIG_INST) == 1,
          f"NGReplaceInstance 定义应恰 1 处，实际 {src.count(SIG_INST)}")
    if fi:
        ib = body_of(src, SIG_INST)
        check(norm_lines(ib) == INST_LINES,
              f"NGReplaceInstance 体应只剩转调:\n  {norm_lines(ib)}")
        for gone in ("class_getInstanceMethod", "method_getImplementation(",
                     "method_getTypeEncoding(", "class_replaceMethod"):
            check(gone not in ib, f"NGReplaceInstance 体内仍残留 {gone}")

    fc = func_full(src, SIG_CLASS)
    check(fc is not None, "找不到 NGReplaceClass 定义")
    check(src.count(SIG_CLASS) == 1,
          f"NGReplaceClass 定义应恰 1 处，实际 {src.count(SIG_CLASS)}")
    if fc:
        cb = body_of(src, SIG_CLASS)
        check(norm_lines(cb) == CLASS_LINES,
              f"NGReplaceClass 体不符:\n  {norm_lines(cb)}\n  {CLASS_LINES}")
        check("object_getClass(cls)" in cb, "NGReplaceClass 缺 meta 计算")
        check("NGReplaceMethod(meta, orig, ng)" in cb, "NGReplaceClass 未面向 meta 转调")
        for gone in ("class_getInstanceMethod", "method_getImplementation(",
                     "method_getTypeEncoding(", "class_replaceMethod"):
            check(gone not in cb, f"NGReplaceClass 体内仍残留 {gone}")

    # ---- 3. 计数对拍（剥注释） ----
    for key, exp_base, exp_cur in COUNTS:
        if base is not None:
            check(sbase.count(key) == exp_base,
                  f"基线 {key!r} 应 {exp_base}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == exp_cur,
              f"当前 {key!r} 应 {exp_cur}，实际 {ssrc.count(key)}")

    # 全文件各方法定义唯一
    check(ssrc.count("static IMP NGReplaceInstance(") == 1, "NGReplaceInstance 定义数 != 1")
    check(ssrc.count("static IMP NGReplaceClass(") == 1, "NGReplaceClass 定义数 != 1")

    # 未动面：卸载宏 / 其他 class_replaceMethod 调用点保留
    check("class_replaceMethod(object_getClass(cls_), sel_, (IMP)(var_), NULL);" in src,
          "缺类方法卸载宏（object_getClass 变体）")
    check("class_replaceMethod(cls_, sel_, (IMP)(var_), NULL);" in src,
          "缺实例方法卸载宏")
    check("class_replaceMethod(bgCls, @selector(dataTaskWithRequest:), (IMP)ng_orig_dataTaskWithRequest, NULL);" in src,
          "缺后台会话 class_replaceMethod 还原点")
    check(src.count("NGReplaceInstance(") == 21, "NGReplaceInstance 调用点应保持 20+1")
    check(src.count("NGReplaceClass(") == 7, "NGReplaceClass 调用点应保持 6+1")

    # ---- 4. 位置序 ----
    i_tool = src.find("// ---- hook 工具")
    i_h = src.find(SIG_HELPER)
    i_i = src.find(SIG_INST)
    i_c = src.find(SIG_CLASS)
    i_rw = src.find("// ---- 改写 / 记录 的统一入口")
    i_rwf = src.find("static NSURLRequest* NGRewrite(")
    check(0 <= i_tool < i_h < i_i < i_c < i_rw < i_rwf,
          f"位置序应为 hook工具 < NGReplaceMethod < Instance < Class < 改写段 < NGRewrite "
          f"({i_tool}/{i_h}/{i_i}/{i_c}/{i_rw}/{i_rwf})")

    # ---- 5. 文本重建等价 ----
    if base is not None:
        cur_block = block_between(src, "// ---- hook 工具", "// ---- 改写 / 记录 的统一入口")
        base_block = block_between(base, "// ---- hook 工具", "// ---- 改写 / 记录 的统一入口")
        check(cur_block is not None and base_block is not None, "取 hook 工具段失败")
        if cur_block is not None and base_block is not None:
            rebuilt = src.replace(cur_block, base_block, 1)
            check(rebuilt == base, "把 hook 工具段还原为基线两函数后，全文件文本应与基线逐字相等")

        # 函数体参数化等价：基线两函数体（cls / meta → {T}）与当前 helper 体一致
        b_ib = body_of(base, SIG_INST)
        b_cb = body_of(base, SIG_CLASS)
        if b_ib and b_cb and hb is not None:
            norm_ib = parametrize(b_ib, "cls")
            class_lines = norm_lines(b_cb)
            check(class_lines and class_lines[0] == "Class meta = object_getClass(cls);",
                  "基线 NGReplaceClass 首行应为 meta 计算")
            norm_cb = parametrize("\n".join(class_lines[1:]), "meta")
            check(norm_ib == norm_cb,
                  f"基线两个函数体参数化后应一致:\n  {norm_ib}\n  {norm_cb}")
            helper_param = parametrize(body_of(src, SIG_HELPER), "cls")
            check(helper_param == norm_ib,
                  f"当前 helper 体应与基线函数体参数化一致:\n  {helper_param}\n  {norm_ib}")

        # 行数不变
        check(len(base.splitlines()) == 589,
              f"基线行数应 589，实际 {len(base.splitlines())}")
        check(len(src.splitlines()) == 589,
              f"当前行数应 589，实际 {len(src.splitlines())}")

    # ---- 6. g++ 片段探针 ----
    if h and fi and fc:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "netguard_replace_method_probe.cpp"
        probe_bin = SCRATCH / "netguard_replace_method_probe"
        probe_cpp.write_text(build_probe(h, fi, fc), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "netguard_replace_method_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_netguard_replace_method] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
