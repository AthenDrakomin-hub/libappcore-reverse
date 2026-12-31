#!/usr/bin/env python3
"""test_securityd_path.py — 第 15 轮：iOS 17/18 securityd-first 路径阶段判定 + lara.* 字符串/额外键

做五件事：
  1. 源码层断言：CMakeLists 已纳管 SecuritydFirstPath.cpp；新 API 齐全
  2. 证据行号对拍：SecuritydFirstPath.cpp 里每个 (reason, line) 的 line 在样本 strings 里
     确实是那一行（防止行号漂移 / 编造）
  3. 阶段 / 阻塞名字表齐全（PhaseName / BlockName 覆盖全部枚举）
  4. UserOffsetStore 字符串键 + ExtraGlobals 4 键名与样本一致
  5. 编译并运行 tests/securityd_path_test.cpp（120 断言）

运行: python3 tests/test_securityd_path.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".slb-scratch"
SCRATCH.mkdir(exist_ok=True)
TEST_CPP = ROOT / "tests/securityd_path_test.cpp"
STRINGS = SCRATCH / "strings" / "Frameworks_libuiopsersvc.framework_libuiopsersvc.txt"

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


def main():
    cmake = read("CMakeLists.txt")
    sfp_h = read("include/permissions/SecuritydFirstPath.h")
    sfp_cpp = read("src/permissions/SecuritydFirstPath.cpp")
    uos_h = read("include/kernel/UserOffsetStore.h")
    uos_cpp = read("src/kernel/UserOffsetStore.cpp")

    # ---- 1. CMake / API ----
    check("src/permissions/SecuritydFirstPath.cpp" in cmake,
          "CMakeLists 缺 SecuritydFirstPath.cpp")
    for sym in ("PlanForVersion", "PhaseName", "BlockName", "SecuritydCopyState",
                "SecuritydCopyPlan", "SecuritydPhase", "SecuritydBlock"):
        check(sym in sfp_h, f"SecuritydFirstPath.h 缺 {sym}")
    check("PlanForVersion" in sfp_cpp, "SecuritydFirstPath.cpp 缺 PlanForVersion")
    check("BehaviorForVersion" in sfp_cpp, "PlanForVersion 未读 BehaviorForVersion")

    # ---- 1.5 接入执行路径（第 15 轮）：KernelUcredStealer + XpfPatchfinder ----
    kus_h = read("include/permissions/KernelUcredStealer.h")
    kus_cpp = read("src/permissions/KernelUcredStealer.cpp")
    xpf_h = read("include/kernel/XpfPatchfinder.h")
    xpf_cpp = read("src/kernel/XpfPatchfinder.cpp")
    check("SecuritydFirstPath.h" in kus_h, "KernelUcredStealer.h 未包含 SecuritydFirstPath.h")
    check("CopyPlanForVersion" in kus_h and "CopyPlanForVersion" in kus_cpp,
          "KernelUcredStealer 缺 CopyPlanForVersion")
    check("PlanForVersion" in kus_cpp, "KernelUcredStealer.cpp 未调用 PlanForVersion")
    check("PhaseName" in kus_cpp and "BlockName" in kus_cpp,
          "KernelUcredStealer.cpp 未输出 PhaseName/BlockName")
    check("StoredKernelPath" in xpf_h and "StoredKernelPath" in xpf_cpp,
          "XpfPatchfinder 缺 StoredKernelPath")
    check("StartWithStoredKernelPath" in xpf_h and "StartWithStoredKernelPath" in xpf_cpp,
          "XpfPatchfinder 缺 StartWithStoredKernelPath")
    check("lara.kernelcache_path" in xpf_cpp, "XpfPatchfinder.cpp 未读 lara.kernelcache_path")
    check("KernelUcredStealer.cpp" in read("tests/test_securityd_path.py"),
          "test_securityd_path.py 编译命令未纳入 KernelUcredStealer.cpp")

    # ---- 2. 证据行号对拍（样本 strings 逐行） ----
    if STRINGS.exists():
        lines = STRINGS.read_text(encoding="utf-8", errors="replace").splitlines()
        # SecuritydFirstPath.cpp 里 make_plan(..., "reason", LINE)
        # 取 #include 之后所有 "..." 结尾的行号参数对
        pairs = re.findall(r'"([^"]+)"[\s\n]*,\s*(\d+)\s*\)', sfp_cpp)
        check(len(pairs) >= 10, f"证据对不足 10 个（{len(pairs)}）")
        for reason, ln in pairs:
            idx = int(ln) - 1
            if idx < 0 or idx >= len(lines):
                check(False, f"行号越界: {ln}")
                continue
            text = lines[idx]
            # reason 里的格式化符（%d/%s/%ds）替换为通配再匹配
            pat = re.escape(reason)
            pat = pat.replace(r"%d", ".+?").replace(r"%s", ".+?").replace(r"%ds", ".+?")
            ok = re.search(pat, text) is not None
            check(ok, f"样本第 {ln} 行不含 {reason!r}；实际: {text!r}")
    else:
        print(f"SKIP  样本 strings 不存在: {STRINGS}")

    # ---- 3. 阶段 / 阻塞名表 ----
    phases = re.findall(r"k[A-Z]\w+", sfp_h.split("enum class SecuritydPhase")[1].split("};")[0])
    blocks = re.findall(r"k[A-Z]\w+", sfp_h.split("enum class SecuritydBlock")[1].split("};")[0])
    phase_names = set(re.findall(r'return "([a-z0-9-]+)"', sfp_cpp.split("PhaseName")[1].split("BlockName")[0]))
    block_names = set(re.findall(r'return "([a-z0-9-]+)"', sfp_cpp.split("BlockName")[1]))
    check(len(phases) == 10, f"SecuritydPhase 应 10 项，实际 {len(phases)}")
    check(len(blocks) == 8, f"SecuritydBlock 应 8 项，实际 {len(blocks)}")
    check(len(phase_names) >= 10, f"PhaseName 覆盖不足: {phase_names}")
    check(len(block_names) >= 8, f"BlockName 覆盖不足: {block_names}")
    for n in ("check-preconditions", "blocked", "legacy-in-process", "securityd-first",
              "ios18-helper-first", "springboard-rc", "securityd-attach", "fopen-copy",
              "secitem-v4", "done"):
        check(n in phase_names, f"PhaseName 缺 {n}")
    for n in ("none", "exploit-not-ready", "vdata-final-local-only", "keychain-remote-skip",
              "poisoned-this-boot", "prepare-done-this-boot", "max-attach-reached",
              "sb-rc-not-ready"):
        check(n in block_names, f"BlockName 缺 {n}")

    # ---- 4. UserOffsetStore 字符串键 + ExtraGlobals ----
    for sym in ("LoadStringRaw", "SaveStringRaw", "RemoveStringRaw",
                "ExtraGlobals", "ExtraGlobalNames", "LoadExtraGlobals", "SaveExtraGlobals"):
        check(sym in uos_h, f"UserOffsetStore.h 缺 {sym}")
        check(sym in uos_cpp, f"UserOffsetStore.cpp 缺 {sym}")
    m = re.search(r"kExtraGlobalNames\[4\]\s*=\s*\{(.*?)\};", uos_cpp, re.S)
    check(m is not None, "找不到 kExtraGlobalNames 表")
    if m:
        names = re.findall(r'"([^"]+)"', m.group(1))
        check(names == ["t1sz_boot", "smr_base", "sizeof_ipc_entry", "pac_mask"],
              f"kExtraGlobalNames 顺序不符: {names}")
    # 样本里 4 个键（无 lara. 前缀）真实存在
    if STRINGS.exists():
        blob = STRINGS.read_text(encoding="utf-8", errors="replace")
        for n in ("t1sz_boot", "smr_base", "sizeof_ipc_entry", "pac_mask",
                  "lara.kernelcache_path"):
            check(n in blob, f"样本 strings 未出现 {n}")
    # file_get 只认数字值（字符串键不算数值命中）
    m = re.search(r"static bool file_get\(.*?\n\}", uos_cpp, re.S)
    check(m is not None and "endp" in m.group(0),
          "file_get 未做「只认数字值」校验（字符串键会被当数值命中）")

    # ---- 5. 编译 + 运行 C++ 单测 ----
    exe = SCRATCH / "securityd_path_test"
    cmd = [
        "g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-Iinclude",
        str(TEST_CPP.relative_to(ROOT)),
        "src/permissions/SecuritydFirstPath.cpp",
        "src/permissions/KernelUcredStealer.cpp",
        "src/kernel/KernelStructAccessor.cpp",   # 第 21 轮：KernelUcredStealer 迁到 accessor
        "src/kernel/SampleStructGroups.cpp",     # 第 25 轮：80 项样本偏移按结构分组
        "src/kernel/VersionSupport.cpp",
        "src/kernel/UserOffsetStore.cpp",
        "-ldl", "-o", str(exe.relative_to(ROOT)),
    ]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    check(r.returncode == 0, f"C++ 单测编译失败: {r.stderr[:400]}")
    if r.returncode == 0:
        run = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
        out = run.stdout + run.stderr
        m = re.search(r"\[securityd_path_test\] checks=(\d+) fails=(\d+)", out)
        check(m is not None, "C++ 单测没有输出统计行")
        if m:
            n_checks, n_fails = int(m.group(1)), int(m.group(2))
            print(f"[securityd_path_test] checks={n_checks} fails={n_fails}")
            check(n_fails == 0, f"C++ 单测失败 {n_fails} 项")
            check(n_checks >= 110, f"C++ 断言数 {n_checks} < 110")

    print(f"[test_securityd_path] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
