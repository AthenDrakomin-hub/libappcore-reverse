#!/usr/bin/env python3
"""test_version_support_sysctl.py — 第 69 轮：VersionSupport.cpp 三处 sysctl 字符串读取收口对拍

第 69 轮把 src/kernel/VersionSupport.cpp 里
  CurrentVersionString / CurrentBuildString / CurrentDeviceString
三处同形的
  static char buf[64] = {0}; (void)buf;
  #if defined(__APPLE__)
      size_t size = sizeof(buf) - 1;
      if (sysctlbyname("<key>", buf, &size, nullptr, 0) == 0) { return buf; }
  #endif
  return kEmptyStr;
收口为匿名 namespace 内的：
  static bool SysctlString(const char* name, char* buf, size_t cap)

做五件事：
  1. 断言 helper 签名与体内形态（判空、cap > 1、size = cap - 1、sysctlbyname 四实参、非 Darwin 分支 (void) 三参）
  2. 断言三个 getter 调用点改为 SysctlString(...) 且各键名不变；
     CurrentVersionString 保留 kern.osrelease 兜底（snprintf "%d.0"）与 buf[0] 判据
  3. 反向断言：size_t size = sizeof(buf) - 1; 清零；sysctlbyname( 只剩 3 处（helper/osrelease/cpusubtype）
  4. 计数与位置：SysctlString( == 4、sysctlbyname( == 3、static char buf[64] = {0}; == 3；
     kEmptyStr < SysctlString < } // namespace < … < CurrentVersionString < CurrentBuildString
     < CurrentDeviceString < CurrentIsArm64e
  5. Linux 探针：抽 helper + 三个 getter 原文 + sysctlbyname 最小 stub（#define __APPLE__ 1）真编译真跑：
     空串走 osrelease 兜底 / 正常返回 / 失败回 kEmptyStr / cap-1 透传（oldlenp 初值 == cap-1）/
     cap<=1 与空指针不调用 sysctlbyname / 连续两次各自独立

运行: python3 tests/test_version_support_sysctl.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/kernel/VersionSupport.cpp"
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


PROBE_STUB = r'''
static int g_calls = 0;
static std::string g_last_name;
static void* g_last_oldp = nullptr;
static size_t g_last_oldlen_in = 0;
static std::string g_value;    // 字符串型 sysctl 的返回值
static bool g_str_ok = true;   // 字符串型 sysctl 是否成功
static int g_major = 0;        // kern.osrelease 的 major（<=0 视为失败）

static int sysctlbyname(const char* name, void* oldp, size_t* oldlenp,
                        void* newp, size_t newlen) {
    (void)newp; (void)newlen;
    ++g_calls;
    g_last_name = name ? name : "";
    g_last_oldp = oldp;
    g_last_oldlen_in = oldlenp ? *oldlenp : 0;
    if (!name || !oldp || !oldlenp) return 22;
    if (strcmp(name, "kern.osrelease") == 0) {
        if (g_major <= 0) return 1;
        *(int*)oldp = g_major;
        *oldlenp = sizeof(int);
        return 0;
    }
    if (!g_str_ok) return 1;
    size_t n = g_value.size();
    if (n > *oldlenp) n = *oldlenp;
    if (n) memcpy(oldp, g_value.data(), n);
    *oldlenp = n;
    return 0;
}
'''


PROBE_MAIN = r'''
static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}
static void reset(void) {
    g_calls = 0; g_last_name.clear(); g_last_oldp = nullptr; g_last_oldlen_in = 0;
    g_value.clear(); g_str_ok = true; g_major = 0;
}
static bool eq(const char* a, const char* b) {
    return a && b && strcmp(a, b) == 0;
}

int main(void) {
    // ---- 1. 空串（首次调用，static buf 仍全 0）→ 走 kern.osrelease 兜底 ----
    reset();
    g_value = ""; g_str_ok = true; g_major = 23;
    {
        const char* v = CurrentVersionString();
        chk(eq(v, "23.0"), "osproductversion 空串应走 osrelease → \"23.0\"");
        chk(g_calls == 2, "空串路径应调 2 次 sysctlbyname");
        chk(g_last_name == "kern.osrelease", "第 2 次键名为 kern.osrelease");
    }

    // ---- 2. 正常：osproductversion 直接命中 ----
    reset();
    g_value = "17.3.1"; g_str_ok = true;
    {
        const char* v = CurrentVersionString();
        chk(eq(v, "17.3.1"), "CurrentVersionString 应返回 17.3.1");
        chk(g_calls == 1, "命中时应只调 1 次");
        chk(g_last_name == "kern.osproductversion", "键名应为 kern.osproductversion");
        chk(g_last_oldlen_in == 63, "oldlenp 初值应为 cap-1 == 63");
        chk(g_last_oldp != nullptr, "oldp 应为 buf");
    }

    // ---- 3. osproductversion 失败 + osrelease 兜底 ----
    reset();
    g_str_ok = false; g_major = 21;
    {
        const char* v = CurrentVersionString();
        chk(eq(v, "21.0"), "osproductversion 失败应走 osrelease → \"21.0\"");
        chk(g_calls == 2, "失败路径应调 2 次");
    }

    // ---- 4. osproductversion 与 osrelease 都失败 → kEmptyStr ----
    reset();
    g_str_ok = false; g_major = 0;
    {
        const char* v = CurrentVersionString();
        chk(eq(v, ""), "两级 sysctl 全失败应返回 kEmptyStr(\"\")");
        chk(g_calls == 2, "全失败应调 2 次（osproductversion + osrelease）");
    }

    // ---- 5. BuildString 正常 / 失败 ----
    reset();
    g_value = "21E219"; g_str_ok = true;
    {
        const char* v = CurrentBuildString();
        chk(eq(v, "21E219"), "CurrentBuildString 应返回 21E219");
        chk(g_calls == 1, "BuildString 命中应只调 1 次");
        chk(g_last_name == "kern.osversion", "BuildString 键名应为 kern.osversion");
        chk(g_last_oldlen_in == 63, "BuildString oldlenp 初值应为 63");
    }
    reset();
    g_str_ok = false;
    {
        const char* v = CurrentBuildString();
        chk(eq(v, ""), "BuildString 失败应返回 kEmptyStr");
        chk(g_calls == 1, "BuildString 失败只调 1 次（无兜底）");
    }

    // ---- 6. DeviceString 正常 / 失败 ----
    reset();
    g_value = "iPhone15,2"; g_str_ok = true;
    {
        const char* v = CurrentDeviceString();
        chk(eq(v, "iPhone15,2"), "CurrentDeviceString 应返回 iPhone15,2");
        chk(g_calls == 1, "DeviceString 命中应只调 1 次");
        chk(g_last_name == "hw.machine", "DeviceString 键名应为 hw.machine");
        chk(g_last_oldlen_in == 63, "DeviceString oldlenp 初值应为 63");
    }
    reset();
    g_str_ok = false;
    {
        const char* v = CurrentDeviceString();
        chk(eq(v, ""), "DeviceString 失败应返回 kEmptyStr");
        chk(g_calls == 1, "DeviceString 失败只调 1 次");
    }

    // ---- 7. helper 直接调用：成功 + cap-1 语义 ----
    reset();
    g_value = "18.2"; g_str_ok = true;
    {
        char buf[64] = {0};
        bool r = SysctlString("kern.osproductversion", buf, sizeof(buf));
        chk(r == true, "SysctlString 成功应返回 true");
        chk(eq(buf, "18.2"), "SysctlString 应写入 buf");
        chk(g_calls == 1, "直接调用应调 1 次");
        chk(g_last_name == "kern.osproductversion", "name 应透传");
        chk(g_last_oldlen_in == 63, "cap=64 → oldlenp 初值 63");
    }
    // cap = 6 → oldlenp 初值 5（cap-1），结果被截到 5 字节
    reset();
    g_value = "17.3.1"; g_str_ok = true;
    {
        char buf[6] = {0};
        bool r = SysctlString("kern.osproductversion", buf, sizeof(buf));
        chk(r == true, "cap=6 仍应返回 true");
        chk(g_last_oldlen_in == 5, "cap=6 → oldlenp 初值应为 cap-1 == 5");
        chk(eq(buf, "17.3."), "cap=6 时应只写入 cap-1=5 字节（17.3.）");
    }

    // ---- 8. 边界：cap<=1 / 空指针 → 不调 sysctlbyname，返回 false ----
    reset();
    {
        char buf[64] = {0};
        chk(SysctlString("kern.osversion", buf, 1) == false, "cap==1 应返回 false");
        chk(SysctlString("kern.osversion", buf, 0) == false, "cap==0 应返回 false");
        chk(SysctlString(nullptr, buf, sizeof(buf)) == false, "name==nullptr 应返回 false");
        chk(SysctlString("kern.osversion", nullptr, 64) == false, "buf==nullptr 应返回 false");
        chk(g_calls == 0, "边界路径一律不得调用 sysctlbyname");
    }

    // ---- 9. 连续两次各自独立 ----
    reset();
    g_value = "16.5"; g_str_ok = true;
    {
        char b1[32] = {0};
        SysctlString("kern.osproductversion", b1, sizeof(b1));
        g_value = "iPhone14,3";
        char b2[32] = {0};
        SysctlString("hw.machine", b2, sizeof(b2));
        chk(g_calls == 2, "两次调用调 2 次");
        chk(g_last_name == "hw.machine", "第 2 次键名独立");
        chk(eq(b1, "16.5") && eq(b2, "iPhone14,3"), "两次结果互不干扰");
    }

    printf("version_support_sysctl_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = CPP.read_text(encoding="utf-8")
    code = strip_comments(src)

    # ---------- 0. 前提 ----------
    check(CPP.exists(), "VersionSupport.cpp 存在")
    check('#include "kernel/VersionSupport.h"' in code, "仍 include kernel/VersionSupport.h")
    check("namespace kernel {" in code and "namespace versionsupport {" in code,
          "仍处于 kernel::versionsupport 命名空间")
    check("} // namespace versionsupport" in src and "} // namespace kernel" in src,
          "文件仍以两个命名空间收尾")

    # ---------- 1. helper 形态 ----------
    hb = func_body(code, "static bool SysctlString(const char* name, char* buf, size_t cap)")
    check(hb is not None, "缺 SysctlString（第 69 轮）")
    if hb:
        check("name && buf && cap > 1" in hb, "SysctlString 缺 name/buf 判空与 cap > 1 判据")
        check("size_t size = cap - 1;" in hb, "SysctlString 应 size = cap - 1")
        check('sysctlbyname(name, buf, &size, nullptr, 0) == 0' in hb,
              "SysctlString 应调 sysctlbyname(name, buf, &size, nullptr, 0) == 0")
        check("return true;" in hb and "return false;" in hb, "SysctlString 应两路 return")
        check("(void)name;" in hb and "(void)buf;" in hb and "(void)cap;" in hb,
              "SysctlString 非 Darwin 分支应 (void) 三参")
        check("#if defined(__APPLE__)" in hb and "#else" in hb and "#endif" in hb,
              "SysctlString 应保留 __APPLE__ 条件编译")

    # ---------- 2. 三个 getter 调用点 ----------
    vs = func_body(code, "const char* CurrentVersionString()")
    check(vs is not None, "CurrentVersionString 存在")
    if vs:
        check('SysctlString("kern.osproductversion", buf, sizeof(buf)) && buf[0]' in vs,
              "CurrentVersionString 未走 SysctlString(kern.osproductversion) && buf[0]")
        check('sysctlbyname("kern.osrelease", &major, &sz, nullptr, 0) == 0 && major > 0' in vs,
              "CurrentVersionString 应保留 kern.osrelease 兜底")
        check('snprintf(buf, sizeof(buf), "%d.0", major);' in vs,
              'CurrentVersionString 应保留 snprintf(buf, sizeof(buf), "%d.0", major)')
        check("return kEmptyStr;" in vs, "CurrentVersionString 应保留 kEmptyStr 兜底")
        check("size_t size = sizeof(buf) - 1;" not in vs,
              "CurrentVersionString 仍残留旧 size 计算")

    bs = func_body(code, "const char* CurrentBuildString()")
    check(bs is not None, "CurrentBuildString 存在")
    if bs:
        check('if (SysctlString("kern.osversion", buf, sizeof(buf))) {' in bs,
              "CurrentBuildString 未走 SysctlString(kern.osversion)")
        check("return kEmptyStr;" in bs, "CurrentBuildString 应保留 kEmptyStr 兜底")
        check("sysctlbyname(" not in bs, "CurrentBuildString 仍直调 sysctlbyname")
        check("size_t size = sizeof(buf) - 1;" not in bs,
              "CurrentBuildString 仍残留旧 size 计算")

    ds = func_body(code, "const char* CurrentDeviceString()")
    check(ds is not None, "CurrentDeviceString 存在")
    if ds:
        check('if (SysctlString("hw.machine", buf, sizeof(buf))) {' in ds,
              "CurrentDeviceString 未走 SysctlString(hw.machine)")
        check("return kEmptyStr;" in ds, "CurrentDeviceString 应保留 kEmptyStr 兜底")
        check("sysctlbyname(" not in ds, "CurrentDeviceString 仍直调 sysctlbyname")
        check("size_t size = sizeof(buf) - 1;" not in ds,
              "CurrentDeviceString 仍残留旧 size 计算")

    # CurrentIsArm64e 不动（非字符串 getter）
    arm = func_body(code, "bool CurrentIsArm64e()")
    check(arm is not None, "CurrentIsArm64e 存在")
    if arm:
        check('sysctlbyname("hw.cpusubtype", &subtype, &sz, nullptr, 0) == 0' in arm,
              "CurrentIsArm64e 应保持原样（hw.cpusubtype）")
        check("(subtype & 0xff) == 2" in arm, "CurrentIsArm64e 判据不应改动")

    # ---------- 3. 计数与位置 ----------
    check(code.count("sysctlbyname(") == 3,
          f"sysctlbyname( 计数应为 3（helper + osrelease + cpusubtype），实际 {code.count('sysctlbyname(')}")
    check(code.count("SysctlString(") == 4,
          f"SysctlString( 计数应为 4（1 定义 + 3 调用），实际 {code.count('SysctlString(')}")
    check(code.count("size_t size = sizeof(buf) - 1;") == 0,
          f"旧 size 计算应清零，实际 {code.count('size_t size = sizeof(buf) - 1;')}")
    check(code.count("static char buf[64] = {0};") == 3,
          f"static char buf[64] = {{0}}; 应仍为 3 处，实际 {code.count('static char buf[64] = {0};')}")
    check(code.count("return kEmptyStr;") == 3,
          f"return kEmptyStr; 应仍为 3 处，实际 {code.count('return kEmptyStr;')}")

    i_empty = src.find('static const char* kEmptyStr = "";')
    i_help = src.find("static bool SysctlString(")
    i_nsend = src.find("} // namespace")
    i_vs = src.find("const char* CurrentVersionString()")
    i_bs = src.find("const char* CurrentBuildString()")
    i_ds = src.find("const char* CurrentDeviceString()")
    i_arm = src.find("bool CurrentIsArm64e()")
    check(0 < i_empty < i_help < i_nsend,
          f"kEmptyStr < SysctlString < 匿名 namespace 收尾（实际 {i_empty}/{i_help}/{i_nsend}）")
    check(0 < i_nsend < i_vs < i_bs < i_ds < i_arm,
          f"位置应为 匿名namespace < CurrentVersionString < CurrentBuildString < CurrentDeviceString < CurrentIsArm64e"
          f"（实际 {i_nsend}/{i_vs}/{i_bs}/{i_ds}/{i_arm}）")

    # ---------- 4. Linux 探针 ----------
    helper_full = func_full(code, "static bool SysctlString(")
    gen_full = (
        func_full(code, "const char* CurrentVersionString()")
        and func_full(code, "const char* CurrentBuildString()")
        and func_full(code, "const char* CurrentDeviceString()")
    )
    if helper_full and gen_full:
        probe_dir = SCRATCH
        probe_dir.mkdir(parents=True, exist_ok=True)
        probe = probe_dir / "version_support_sysctl_probe.cpp"
        probe_src = (
            "#include <cstdint>\n#include <cstdio>\n#include <cstring>\n"
            "#include <cstddef>\n#include <string>\n\n"
            "#define __APPLE__ 1\n\n"
            'static const char* kEmptyStr = "";\n\n'
            + PROBE_STUB + "\n\n"
            + helper_full + "\n\n"
            + func_full(code, "const char* CurrentVersionString()") + "\n\n"
            + func_full(code, "const char* CurrentBuildString()") + "\n\n"
            + func_full(code, "const char* CurrentDeviceString()") + "\n\n"
            + PROBE_MAIN
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = probe_dir / "version_support_sysctl_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-800:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-400:]}")
            check("PROBE-FAIL" not in rr.stdout, f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("version_support_sysctl_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")
    else:
        check(False, "探针前提不全（SysctlString / 三个 getter 全文抽不出）")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
