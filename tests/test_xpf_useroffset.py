#!/usr/bin/env python3
"""test_xpf_useroffset.py — 第 13 轮：libxpf 封装 / lara.offset 用户偏移 / iOS 17-18 行为位

做四件事：
  1. 源码层断言：CMakeLists 已纳管 XpfPatchfinder.cpp / UserOffsetStore.cpp
  2. 符号层对拍：XpfPatchfinder.cpp 里的 dlsym 名 = libxpf 符号表里的名字
  3. C++ 单测：编译并运行 tests/xpf_useroffset_test.cpp（137 断言）
  4. 名字表一致性：UserOffsetStore 的 19 个 off_* 名 == XpfOffsetField 顺序

运行: python3 tests/test_xpf_useroffset.py
编译产物落 .slb-scratch/
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".slb-scratch"
TEST_CPP = ROOT / "tests/xpf_useroffset_test.cpp"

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
    xpf_cpp = read("src/kernel/XpfPatchfinder.cpp")
    xpf_h = read("include/kernel/XpfPatchfinder.h")
    uos_cpp = read("src/kernel/UserOffsetStore.cpp")
    uos_h = read("include/kernel/UserOffsetStore.h")
    vs_cpp = read("src/kernel/VersionSupport.cpp")
    vs_h = read("include/kernel/VersionSupport.h")

    # ---- 1. CMake ----
    check("src/kernel/XpfPatchfinder.cpp" in cmake, "CMakeLists 缺 XpfPatchfinder.cpp")
    check("src/kernel/UserOffsetStore.cpp" in cmake, "CMakeLists 缺 UserOffsetStore.cpp")

    # ---- 2. libxpf 入口符号（必须全在 XpfPatchfinder.cpp 里 dlsym） ----
    must_syms = [
        "_xpf_start_with_kernel_path",
        "_xpf_construct_offset_dictionary",
        "_xpf_item_resolve",
        "_xpf_set_is_supported",
        "_xpf_get_error",
        "_xpf_stop",
    ]
    for s in must_syms:
        check(f'"{s}"' in xpf_cpp, f"XpfPatchfinder.cpp 缺 dlsym 符号 {s}")

    preds = [
        "_xpf_supported_always",
        "_xpf_supported_1516",
        "_xpf_supported_15up",
        "_xpf_supported_15down",
        "_xpf_supported_16up",
        "_xpf_supported_16down",
        "_xpf_supported_arm64",
    ]
    for s in preds:
        check(f'"{s}"' in xpf_cpp, f"XpfPatchfinder.cpp 缺版本谓词 {s}")

    # 4 类前缀
    for p in ("kernelSymbol.", "kernelStruct.", "kernelConstant.", "kernelGadget."):
        check(f'"{p}"' in xpf_cpp, f"XpfPatchfinder.cpp 缺 xpf 字典前缀 {p}")

    # ---- 3. 名字表顺序一致性 ----
    m = re.search(r"kOffsetItemNames\[kXpfFieldCount\]\s*=\s*\{(.*?)\n\};", xpf_cpp, re.S)
    check(m is not None, "XpfPatchfinder.cpp 缺 kOffsetItemNames[]")
    if m:
        body = m.group(1)
        # 逐行：kXpfXxx 注释 + 值（nullptr 或 "name"）
        entries = re.findall(r"(\w+)\s*,?\s*//\s*(kXpf\w+)|(nullptr|\"[^\"]+\"),\s*//\s*(kXpf\w+)", body)
        # 数一数注释里的字段全名，确认 19 项齐全且顺序 == enum
        enum_part = xpf_h.split("enum XpfOffsetField")[1].split("enum XpfGlobalField")[0]
        enum_order = re.findall(r"kXpf(\w+)\s*(?:=\s*\d+)?\s*,", enum_part)
        enum_order = [e for e in enum_order if e != "FieldCount"]
        names_in_cpp = re.findall(r"//\s*(kXpf\w+)", body)
        check(len(names_in_cpp) == 19, f"kOffsetItemNames 标注字段数应为 19，实际 {len(names_in_cpp)}")
        check([n[len("kXpf"):] for n in names_in_cpp] == enum_order,
              f"kOffsetItemNames 与 XpfOffsetField 顺序不一致: {names_in_cpp} vs {enum_order}")
        # 目前只有 task.itk_space 有值
        non_null = re.findall(r'"(kernel\w+\.\w+(?:\.\w+)?)"', body)
        check(non_null == ["kernelStruct.task.itk_space"],
              f"应只有 kernelStruct.task.itk_space 有项名，实际 {non_null}")

    m = re.search(r"kOffsetFieldNames\[\]\s*=\s*\{(.*?)\n\};", uos_cpp, re.S)
    check(m is not None, "UserOffsetStore.cpp 缺 kOffsetFieldNames[]")
    if m:
        uos_names = re.findall(r'"([^"]+)"', m.group(1))
        check(len(uos_names) == 19, f"UserOffsetStore 字段名应为 19，实际 {len(uos_names)}")
        check(uos_names[0] == "off_proc_p_proc_ro", "UserOffsetStore 第 0 项应为 off_proc_p_proc_ro")
        check(uos_names[12] == "off_task_itk_space", "UserOffsetStore 第 12 项应为 off_task_itk_space")
        check(uos_names[18] == "off_vm_map_entry_links_next",
              "UserOffsetStore 第 18 项应为 off_vm_map_entry_links_next")
        check(len(set(uos_names)) == 19, "UserOffsetStore 字段名有重复")

    # KeyPrefix / lara.offset.%s 证据
    check('"lara.offset."' in uos_cpp, "UserOffsetStore.cpp 缺 lara.offset. 前缀")
    check("lara.offset." in uos_h, "UserOffsetStore.h 缺 lara.offset. 证据注释")

    # ---- 4. iOS 17/18 行为位 ----
    check("BehaviorForVersion" in vs_h, "VersionSupport.h 缺 BehaviorForVersion 声明")
    check("IOSBehavior BehaviorForVersion(" in vs_cpp, "VersionSupport.cpp 缺 BehaviorForVersion 实现")
    for flag in ("securityd_first", "allows_setuid", "minimal_helper_only",
                 "ucred_zone_may_be_ro", "aks_skip_heavy_decrypt", "aks_skip_lara_open",
                 "springboard_rc_blocked", "securityd_mig_first",
                 "securityd_skip_plain_retry", "xpf_defer_hardcoded", "securityd_required"):
        check(flag in vs_h, f"IOSBehavior 缺字段 {flag}")
        check(flag in vs_cpp, f"BehaviorForVersion 未设置 {flag}")
    # 证据注释行号保留
    for ln in (":2204", ":2186", ":2206", ":2184", ":2616", ":2640", ":2750", ":2774", ":2800"):
        check(ln in vs_h, f"VersionSupport.h 缺证据行号 {ln}")

    # ---- 5. 编译并运行 C++ 单测 ----
    SCRATCH.mkdir(exist_ok=True)
    exe = SCRATCH / "xpf_useroffset_test"
    cmd = ["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
           f"-I{ROOT / 'include'}",
           str(TEST_CPP),
           str(ROOT / "src/kernel/XpfPatchfinder.cpp"),
           str(ROOT / "src/kernel/UserOffsetStore.cpp"),
           str(ROOT / "src/kernel/VersionSupport.cpp"),
           str(ROOT / "src/kernel/VersionedOffsetProvider.cpp"),
           "-ldl", "-o", str(exe)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stderr[:4000])
        check(False, f"C++ 单测编译失败 (rc={p.returncode})")
    else:
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stdout)
        m2 = re.search(r"checks=(\d+) fails=(\d+)", r.stdout)
        check(r.returncode == 0, f"C++ 单测运行失败 rc={r.returncode}")
        check(m2 is not None, "C++ 单测输出缺 checks/fails 汇总")
        if m2:
            check(int(m2.group(2)) == 0, f"C++ 单测有失败断言 fails={m2.group(2)}")
            check(int(m2.group(1)) >= 130, f"C++ 单测断言数偏少: {m2.group(1)}")

    print(f"\n[test_xpf_useroffset] checks={checks} fails={len(fails)}")
    if fails:
        for f in fails:
            print("  -", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
