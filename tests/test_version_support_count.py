#!/usr/bin/env python3
"""test_version_support_count.py — 第 70 轮：VersionSupport.cpp 两处 nullptr 结尾数组计数收口对拍

第 70 轮把 src/kernel/VersionSupport.cpp 里
  SupportedDevices() 的「if (count) { int n = 0; while (kSupportedDevices[n]) n++; *count = n; }」与
  BuildsForVersion() 的「if (count) { int n = 0; while (kBuildTable[i].builds[n]) n++; *count = n; }」
两处同形的 nullptr 结尾计数循环收口为匿名 namespace 内的：
  static int CountStrings(const char* const* arr)

做四件事：
  1. 断言 helper 签名与体内形态（int n = 0 / while (arr[n]) n++ / return n）
  2. 断言两处调用点改为 `if (count) *count = CountStrings(...)`；Catalog() 的
     `while (kCatalog[n].flavor) n++;` 结构不同（FlavorChoice 结构体数组）保持原样
  3. 计数与位置：CountStrings( == 3（1 定义 + 2 调用）、旧计数循环清零、
     kCatalog 计数循环仍为 1、位置序 CountStrings < } // namespace < SupportedDevices < BuildsForVersion < Catalog
  4. C++ 探针（真编译整个 VersionSupport.cpp + 探针 main，Linux 上可编）：
     SupportedDevices(&n) n==45 且末尾 nullptr、前 45 项非 null；
     SupportedDevices(nullptr) 不崩；BuildsForVersion 各版本计数（26.0.1 → 3 / 17.3.1 → 4 /
     16.3.1 → 3 / 15.1.1 → 1 / 15.7.3 → 1）；未命中 → nullptr 且 *count == 0；
     version==nullptr → nullptr 且 *count == 0；count==nullptr 不崩；
     BuildSupported 仍按新计数工作（26.0.1 的 3 个 build 全 true，未知 build false）；
     Catalog(&n) 仍为 5（未动面）

运行: python3 tests/test_version_support_count.py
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


PROBE_MAIN = r'''
#include "kernel/VersionSupport.h"
#include <cstdio>
#include <cstring>

static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}

using namespace kernel::versionsupport;

int main(void) {
    // ---- 1. SupportedDevices: 45 项 + 末尾 nullptr ----
    {
        int n = -1;
        const char* const* d = SupportedDevices(&n);
        chk(d != nullptr, "SupportedDevices 返回非空");
        chk(n == 45, "SupportedDevices 计数应为 45");
        chk(d && d[45] == nullptr, "SupportedDevices 第 46 项应为 nullptr");
        bool nonnull = true;
        for (int i = 0; i < 45; i++) if (!d[i]) nonnull = false;
        chk(nonnull, "SupportedDevices 前 45 项应全部非空");
        // count == nullptr 不崩
        chk(SupportedDevices(nullptr) != nullptr, "count==nullptr 仍应返回数组");
        // 首尾抽查
        chk(d && strcmp(d[0], "iPhone12,1") == 0, "SupportedDevices[0] 应为 iPhone12,1");
        chk(d && strcmp(d[44], "iPad14,11") == 0, "SupportedDevices[44] 应为 iPad14,11");
    }

    // ---- 2. BuildsForVersion: 各版本计数 ----
    {
        struct Case { const char* ver; int expect; };
        Case cases[] = {
            {"15.1.1", 1}, {"15.4.1", 3}, {"15.7.3", 1}, {"15.7.6", 1},
            {"15.8.6", 1}, {"16.3.1", 3}, {"16.5.1", 3}, {"16.6.1", 3},
            {"17.3.1", 4}, {"26.0.1", 3},
        };
        for (const Case& c : cases) {
            int n = -1;
            const char* const* b = BuildsForVersion(c.ver, &n);
            chk(b != nullptr, "BuildsForVersion 应命中已知版本");
            chk(n == c.expect, "BuildsForVersion 计数与表一致");
            chk(b && b[c.expect] == nullptr, "BuildsForVersion 末项应为 nullptr");
        }
        // 26.0.1 内容抽查
        int n = 0;
        const char* const* b = BuildsForVersion("26.0.1", &n);
        chk(n == 3 && b && strcmp(b[0], "23B5044l") == 0 && strcmp(b[1], "23B5059e") == 0
            && strcmp(b[2], "23B5064e") == 0, "26.0.1 build 列表应为 23B5044l/23B5059e/23B5064e");
    }

    // ---- 3. 未命中 / 空版本 / count==nullptr ----
    {
        int n = 99;
        const char* const* b = BuildsForVersion("99.0", &n);
        chk(b == nullptr, "未知版本应返回 nullptr");
        chk(n == 0, "未知版本 *count 应被预置为 0");

        n = 99;
        b = BuildsForVersion(nullptr, &n);
        chk(b == nullptr, "version==nullptr 应返回 nullptr");
        chk(n == 0, "version==nullptr 时 *count 应为 0");

        b = BuildsForVersion("26.0.1", nullptr);
        chk(b != nullptr, "count==nullptr 仍应返回列表（不崩）");
    }

    // ---- 4. BuildSupported 仍按新计数工作 ----
    {
        chk(BuildSupported("26.0.1", "23B5044l") == true, "26.0.1 的首个 build 应支持");
        chk(BuildSupported("26.0.1", "23B5059e") == true, "26.0.1 第 2 个 build 应支持");
        chk(BuildSupported("26.0.1", "23B5064e") == true, "26.0.1 第 3 个 build 应支持");
        chk(BuildSupported("26.0.1", "23B9999x") == false, "26.0.1 未知 build 应 false");
        chk(BuildSupported("17.3.1", "21E5200d") == true, "17.3.1 第 4 个 build 应支持");
        chk(BuildSupported("99.0", "x") == false, "未知版本应 false");
    }

    // ---- 5. Catalog（未动面）仍为 5 项 ----
    {
        int n = -1;
        const FlavorChoice* c = Catalog(&n);
        chk(c != nullptr, "Catalog 返回非空");
        chk(n == 5, "Catalog 计数应仍为 5");
        chk(c && c[5].flavor == nullptr, "Catalog 第 6 项 flavor 应为 nullptr");
        chk(c && c[0].priority == 100 && c[4].priority == 60, "Catalog priority 100..60 未变");
    }

    printf("version_support_count_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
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

    # ---------- 1. helper 形态 ----------
    hb = func_body(code, "static int CountStrings(const char* const* arr)")
    check(hb is not None, "缺 CountStrings（第 70 轮）")
    if hb:
        check("int n = 0;" in hb, "CountStrings 应以 int n = 0 起")
        check("while (arr[n]) n++;" in hb, "CountStrings 应以 while (arr[n]) n++; 计数")
        check("return n;" in hb, "CountStrings 应 return n")
        check("nullptr" not in hb.replace("const char* const* arr", ""),
              "CountStrings 不应再判 nullptr（数组以 nullptr 结尾）")

    # ---------- 2. 两处调用点 ----------
    sd = func_body(code, "const char* const* SupportedDevices(int* count)")
    check(sd is not None, "SupportedDevices 存在")
    if sd:
        check("if (count) *count = CountStrings(kSupportedDevices);" in sd,
              "SupportedDevices 未走 CountStrings(kSupportedDevices)")
        check("while (" not in sd, "SupportedDevices 仍残留 while 计数循环")
        check("return kSupportedDevices;" in sd, "SupportedDevices 应仍返回 kSupportedDevices")

    bf = func_body(code, "const char* const* BuildsForVersion(const char* version, int* count)")
    check(bf is not None, "BuildsForVersion 存在")
    if bf:
        check("if (count) *count = CountStrings(kBuildTable[i].builds);" in bf,
              "BuildsForVersion 未走 CountStrings(kBuildTable[i].builds)")
        check("while (" not in bf, "BuildsForVersion 仍残留 while 计数循环")
        check("if (count) *count = 0;" in bf, "BuildsForVersion 应保留 *count 预置 0")
        check("if (!version) return nullptr;" in bf, "BuildsForVersion 应保留 version 判空")
        check("return kBuildTable[i].builds;" in bf, "BuildsForVersion 应仍返回 builds")

    # ---------- 3. Catalog 未动（FlavorChoice 结构体数组，结构不同） ----------
    ct = func_body(code, "const FlavorChoice* Catalog(int* count)")
    check(ct is not None, "Catalog 存在")
    if ct:
        check("while (kCatalog[n].flavor) n++;" in ct, "Catalog 计数循环应保持原样")
        check("CountStrings(" not in ct, "Catalog 不应误用 CountStrings（元素是 FlavorChoice）")

    # ---------- 4. 计数与位置 ----------
    check(code.count("CountStrings(") == 3,
          f"CountStrings( 计数应为 3（1 定义 + 2 调用），实际 {code.count('CountStrings(')}")
    check(code.count("while (kSupportedDevices[n]) n++;") == 0,
          "SupportedDevices 旧计数循环应清零")
    check(code.count("while (kBuildTable[i].builds[n]) n++;") == 0,
          "BuildsForVersion 旧计数循环应清零")
    check(code.count("while (kCatalog[n].flavor) n++;") == 1,
          "Catalog 计数循环应仍为 1 处")
    # （`int n = 0;` 全文件多处出现：ParseVersion / CountStrings / Catalog 等，不做全局计数断言）

    i_help = src.find("static int CountStrings(")
    i_nsend = src.find("} // namespace")
    i_sd = src.find("const char* const* SupportedDevices(")
    i_bf = src.find("const char* const* BuildsForVersion(")
    i_ct = src.find("const FlavorChoice* Catalog(")
    check(0 < i_help < i_nsend,
          f"CountStrings 应在匿名 namespace 内（实际 {i_help} vs {i_nsend}）")
    check(0 < i_nsend < i_sd < i_bf < i_ct,
          f"位置应为 匿名namespace < SupportedDevices < BuildsForVersion < Catalog（实际 {i_nsend}/{i_sd}/{i_bf}/{i_ct}）")

    # ---------- 5. C++ 探针 ----------
    SCRATCH.mkdir(parents=True, exist_ok=True)
    probe = SCRATCH / "version_support_count_probe.cpp"
    probe.write_text(PROBE_MAIN, encoding="utf-8")
    exe = SCRATCH / "version_support_count_probe"
    cmd = ["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
           f"-I{ROOT / 'include'}", str(probe), str(CPP), "-o", str(exe)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    check(r.returncode == 0, f"探针编译失败: {r.stderr[-800:]}")
    if r.returncode == 0:
        rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
        check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-500:]}")
        check("PROBE-FAIL" not in rr.stdout, f"探针无 PROBE-FAIL（out={rr.stdout[-500:]}）")
        check("version_support_count_probe OK" in rr.stdout,
              f"探针应以 OK 收尾（out={rr.stdout[-300:]}）")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
