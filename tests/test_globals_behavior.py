#!/usr/bin/env python3
"""test_globals_behavior.py — 第 14 轮：lara.* 全局键 / xpf 14 全局项 / iOS 17-18 行为分支接入

做五件事：
  1. 源码层断言：9 个改动文件里的关键符号 / 字符串证据行号齐备
  2. 名字表对拍：样本 libxpf strings 的 79 个唯一名 ⊇ XpfPatchfinder 的 14 个全局项
  3. lara.* 六键：样本 libuiopsersvc strings 里确实出现（:1301-1308），与 C++ 表一致
  4. 行为分支接入：KernelUcredStealer / WalletKeychainExtractor / AgentKeyUnwrapper 已引 VersionSupport
  5. C++ 单测：编译并运行 tests/globals_behavior_test.cpp（251 断言）

运行: python3 tests/test_globals_behavior.py
编译产物落 .slb-scratch/
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".slb-scratch"
SCRATCH.mkdir(exist_ok=True)
TEST_CPP = ROOT / "tests/globals_behavior_test.cpp"

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


def read(p):
    return (ROOT / p).read_text(encoding="utf-8", errors="replace")


def strings_sample(name):
    p = SCRATCH / "strings" / name
    if not p.exists():
        return None
    return p.read_text(encoding="utf-8", errors="replace")


def main():
    uos_cpp = read("src/kernel/UserOffsetStore.cpp")
    uos_h = read("include/kernel/UserOffsetStore.h")
    xpf_cpp = read("src/kernel/XpfPatchfinder.cpp")
    xpf_h = read("include/kernel/XpfPatchfinder.h")
    kus_cpp = read("src/permissions/KernelUcredStealer.cpp")
    kus_h = read("include/permissions/KernelUcredStealer.h")
    wke_h = read("include/permissions/WalletKeychainExtractor.h")
    wke_mm = read("src/permissions/WalletKeychainExtractor.mm")
    aku_cpp = read("src/keychain/AgentKeyUnwrapper.cpp")
    vs_cpp = read("src/kernel/VersionSupport.cpp")
    vs_h = read("include/kernel/VersionSupport.h")

    # ---- 1. UserOffsetStore 裸键 + lara.* 全局键 ----
    for fn in ("LoadRaw", "SaveRaw", "RemoveRaw", "LaraGlobalNames",
               "LoadLaraGlobals", "SaveLaraGlobals"):
        check(fn in uos_h and fn in uos_cpp, f"UserOffsetStore 缺 {fn}")
    check("struct LaraGlobals" in uos_h, "UserOffsetStore.h 缺 LaraGlobals")
    for f in ("kernprocoff", "allprocoff", "rootvnodeoff", "kernproc_size",
              "mac_proc_enforce_off", "t1sz_boot"):
        check(f"uint64_t {f}" in uos_h, f"LaraGlobals 缺字段 {f}")
        check(f"bool has_{f}" in uos_h, f"LaraGlobals 缺 has_{f}")

    lara_sample = strings_sample(
        "Frameworks_libuiopsersvc.framework_libuiopsersvc.txt")
    lara_names = ["lara.kernprocoff", "lara.allprocoff", "lara.rootvnodeoff",
                  "lara.kernproc_size", "lara.mac_proc_enforce_off", "lara.t1sz_boot"]
    for n in lara_names:
        check(f'"{n}"' in uos_cpp, f"UserOffsetStore.cpp 缺键名 {n}")
        if lara_sample is not None:
            check(n in lara_sample, f"样本 strings 未出现 {n}")
    # 顺序：kLaraGlobalNames 里六项按 LaraGlobals 字段顺序
    m = re.search(r"kLaraGlobalNames\[6\]\s*=\s*\{(.*?)\};", uos_cpp, re.S)
    check(m is not None, "找不到 kLaraGlobalNames 表")
    if m:
        order = re.findall(r'"(lara\.[a-z0-9_]+)"', m.group(1))
        check(order == lara_names, f"kLaraGlobalNames 顺序不符: {order}")
    # 裸键不带前缀：LoadRaw 实现里不应再拼 KeyPrefix()
    m2 = re.search(r"bool UserOffsetStore::LoadRaw\(.*?\n\}", uos_cpp, re.S)
    check(m2 is not None and "KeyPrefix()" not in m2.group(0),
          "LoadRaw 不应拼 lara.offset. 前缀")
    # 样本 :1301-1308 注释行号保留
    blob = uos_h + uos_cpp
    check(":1301" in blob, "lara.* 证据行号 :1301 丢失")
    check("1308" in blob, "lara.* 证据行号 :1308 丢失")
    check("lara.kernelcache_path" in blob, "缺 lara.kernelcache_path 说明（字符串路径键）")

    # ---- 2. XpfPatchfinder 14 个全局项 ----
    check("ResolveGlobals" in xpf_h and "ResolveGlobals" in xpf_cpp, "缺 ResolveGlobals")
    check("GlobalItemNames" in xpf_h and "GlobalItemNames" in xpf_cpp, "缺 GlobalItemNames")
    m = re.search(r"enum XpfGlobalField\s*\{(.*?)\};", xpf_h, re.S)
    check(m is not None, "缺 enum XpfGlobalField")
    enum_items = []
    if m:
        for line in m.group(1).splitlines():
            line = line.split("//")[0].strip().rstrip(",")
            if line.startswith("kXpfGlobal") and line != "kXpfGlobalCount":
                enum_items.append(line)
    check(len(enum_items) == 14, f"XpfGlobalField 项数={len(enum_items)} != 14")
    check("kXpfGlobalCount" in xpf_h, "缺 kXpfGlobalCount")

    m = re.search(r"kGlobalItemNames\[kXpfGlobalCount\]\s*=\s*\{(.*?)\};", xpf_cpp, re.S)
    check(m is not None, "找不到 kGlobalItemNames 表")
    global_names = re.findall(r'"((?:kernelSymbol|kernelStruct|kernelConstant|kernelGadget)\.[^"]+)"',
                              m.group(1)) if m else []
    check(len(global_names) == 14, f"kGlobalItemNames 项数={len(global_names)} != 14")
    check(len(set(global_names)) == 14, "kGlobalItemNames 有重复")
    for n in global_names:
        check(n.startswith(("kernelSymbol.", "kernelStruct.", "kernelConstant.", "kernelGadget.")),
              f"全局项前缀非法: {n}")

    # 样本 libxpf strings：14 个名必须真在样本里（不编造）
    xpf_sample = strings_sample("Frameworks_libxpf.dylib.txt")
    if xpf_sample is not None:
        for n in global_names:
            check(n in xpf_sample, f"样本 libxpf strings 未出现 {n}")
    else:
        print("SKIP  样本 strings 不存在，跳过样本名对拍（"
              ".slb-scratch/strings/Frameworks_libxpf.dylib.txt）")

    # ---- 3. 行为分支接入 ----
    check("PreferredPathForVersion" in kus_h and "PreferredPathForVersion" in kus_cpp,
          "KernelUcredStealer 缺 PreferredPathForVersion")
    check("PreferredPathForCurrentDevice" in kus_h and "PreferredPathForCurrentDevice" in kus_cpp,
          "KernelUcredStealer 缺 PreferredPathForCurrentDevice")
    check('#include "kernel/VersionSupport.h"' in kus_cpp,
          "KernelUcredStealer.cpp 未包含 VersionSupport.h")
    check("BehaviorForVersion" in kus_cpp, "KernelUcredStealer.cpp 未读 BehaviorForVersion")
    check('"ios18-minimal-helper-only"' in kus_cpp, "KernelUcredStealer 缺 ios18 分支返回串")
    check('"securityd-first"' in kus_cpp, "KernelUcredStealer 缺 securityd-first 分支返回串")
    check("no setuid on iOS 17+" in kus_cpp or "allows_setuid" in kus_cpp,
          "KernelUcredStealer 缺 no-setuid 17+ 打印")
    check(":2204" in kus_h or ":2204" in kus_cpp, "KernelUcredStealer 缺证据行号 :2204")

    check("ExtractModeForVersion" in wke_h and "ExtractModeForVersion" in wke_mm,
          "WalletKeychainExtractor 缺 ExtractModeForVersion")
    check("ExtractModeForCurrentDevice" in wke_h and "ExtractModeForCurrentDevice" in wke_mm,
          "WalletKeychainExtractor 缺 ExtractModeForCurrentDevice")
    check('#include "kernel/VersionSupport.h"' in wke_mm,
          "WalletKeychainExtractor.mm 未包含 VersionSupport.h")
    check('"in-process-copykeychain"' in wke_mm, "WalletKeychainExtractor 缺 in-process 返回串")
    check('"ios18-minimal-helper-only"' in wke_mm, "WalletKeychainExtractor 缺 ios18 返回串")
    check(":2206" in wke_h or ":2206" in wke_mm, "WalletKeychainExtractor 缺证据行号 :2206")

    check('#include "kernel/VersionSupport.h"' in aku_cpp,
          "AgentKeyUnwrapper.cpp 未包含 VersionSupport.h")

    # ---- 4. allows_setuid 语义：15/16 允许 setuid，17+ 禁止 ----
    m = re.search(r"IOSBehavior BehaviorForVersion\(.*?\n\}", vs_cpp, re.S)
    check(m is not None, "找不到 BehaviorForVersion 实现")
    if m:
        body = m.group(0)
        check("b.allows_setuid = true" in body, "BehaviorForVersion 未给 15/16 置 allows_setuid=true")
        check("b.allows_setuid = false" in body, "BehaviorForVersion 未给 17+ 置 allows_setuid=false")
    check("allows_setuid" in vs_h, "VersionSupport.h 缺 allows_setuid 字段")

    # ---- 5. 编译 + 运行 C++ 单测 ----
    exe = SCRATCH / "globals_behavior_test"
    cmd = [
        "g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-Iinclude",
        str(TEST_CPP.relative_to(ROOT)),
        "src/kernel/XpfPatchfinder.cpp",
        "src/kernel/UserOffsetStore.cpp",
        "src/kernel/VersionSupport.cpp",
        "src/permissions/SecuritydFirstPath.cpp",
        "src/permissions/KernelUcredStealer.cpp",
        "src/kernel/KernelStructAccessor.cpp",   # 第 21 轮：KernelUcredStealer 迁到 accessor
        "src/kernel/SampleStructGroups.cpp",     # 第 25 轮：80 项样本偏移按结构分组
        "-ldl", "-o", str(exe.relative_to(ROOT)),
    ]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    check(r.returncode == 0, f"C++ 单测编译失败: {r.stderr[:400]}")
    if r.returncode == 0:
        run = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
        out = run.stdout + run.stderr
        m = re.search(r"\[globals_behavior_test\] checks=(\d+) fails=(\d+)", out)
        check(m is not None, "C++ 单测没有输出统计行")
        if m:
            n_checks, n_fails = int(m.group(1)), int(m.group(2))
            print(f"[globals_behavior_test] checks={n_checks} fails={n_fails}")
            check(n_fails == 0, f"C++ 单测失败 {n_fails} 项")
            check(n_checks >= 240, f"C++ 断言数 {n_checks} < 240")
        check("resolve_globals → 0/14" in out, "未看到 resolve_globals → 0/14 输出")
        check("dlopen(@executable_path/Frameworks/libxpf.dylib) failed" in out,
              "未看到 libxpf dlopen 失败提示")

    print(f"[test_globals_behavior] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
