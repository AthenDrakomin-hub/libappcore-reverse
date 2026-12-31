#!/usr/bin/env python3
"""test_sample_offsets.py — 第 16 轮：样本 80 个 off_* 偏移键全表对拍 + C++ 单测

做四件事：
  1. 从样本 libuiopsersvc strings 抽出全部 off_* 名（80 项，去重后仍 80）
  2. 从 src/kernel/UserOffsetStore.cpp 抽 kSampleOffsetNames[] 表
  3. 断言两表**顺序逐一相等**（改名 / 漏项 / 顺序漂移都会失败）
  4. 编译并运行 tests/sample_offsets_test.cpp（C++ 单测）

运行: python3 tests/test_sample_offsets.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".slb-scratch"
SCRATCH.mkdir(exist_ok=True)
TEST_CPP = ROOT / "tests/sample_offsets_test.cpp"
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
    uos_h = read("include/kernel/UserOffsetStore.h")
    uos_cpp = read("src/kernel/UserOffsetStore.cpp")
    cmake = read("CMakeLists.txt")
    test_cpp = read("tests/sample_offsets_test.cpp")

    # ---- 1. 声明 / 实现 / 文件纳管 ----
    for sym in ("SampleOffsetNames", "LoadSampleOffsets", "SaveSampleOffsets"):
        check(sym in uos_h, f"UserOffsetStore.h 缺 {sym}")
        check(sym in uos_cpp, f"UserOffsetStore.cpp 缺 {sym}")
    check("src/kernel/UserOffsetStore.cpp" in cmake, "CMakeLists 缺 UserOffsetStore.cpp")
    check(TEST_CPP.exists(), "tests/sample_offsets_test.cpp 不存在")
    check("[sample_offsets_test] checks=" in test_cpp, "C++ 单测缺统计行输出")
    check("LoadSampleOffsets" in test_cpp and "SaveSampleOffsets" in test_cpp,
          "C++ 单测未覆盖 LoadSampleOffsets/SaveSampleOffsets")

    # ---- 2. 仓库 80 项表 ----
    m = re.search(r"kSampleOffsetNames\[\]\s*=\s*\{(.*?)\n\};", uos_cpp, re.S)
    check(m is not None, "UserOffsetStore.cpp 缺 kSampleOffsetNames[]")
    repo_names = re.findall(r'"([^"]+)"', m.group(1)) if m else []
    check(len(repo_names) == 80, f"kSampleOffsetNames 应 80 项，实际 {len(repo_names)}")
    check(len(set(repo_names)) == 80, "kSampleOffsetNames 有重复")

    # ---- 3. 样本 80 项（按行序）对拍 ----
    if STRINGS.exists():
        lines = STRINGS.read_text(encoding="utf-8", errors="replace").splitlines()
        sample = [l.strip() for l in lines if re.fullmatch(r"off_[a-z0-9_]+", l.strip())]
        check(len(sample) == 80, f"样本 off_* 应 80 项，实际 {len(sample)}")
        check(repo_names == sample, "kSampleOffsetNames 与样本 off_* 顺序/内容不一致")
        if repo_names != sample:
            for i, (a, b) in enumerate(zip(repo_names, sample)):
                if a != b:
                    print(f"  首个差异 #{i}: repo={a} sample={b}")
                    break
        # 行号锚点：首项在 :1312，第二段首项 :1365
        first_line = next(i + 1 for i, l in enumerate(lines) if l.strip() == "off_thread_t_tro")
        seg2_line = next(i + 1 for i, l in enumerate(lines)
                         if l.strip() == "off_inpcb_inp_list_le_next")
        check(first_line == 1312, f"off_thread_t_tro 应在 :1312，实际 :{first_line}")
        check(seg2_line == 1365, f"off_inpcb_inp_list_le_next 应在 :1365，实际 :{seg2_line}")
        # 两段首尾
        check(sample[0] == "off_thread_t_tro", "样本首项不是 off_thread_t_tro")
        check(sample[23] == "off_vm_object_ref_count", "样本第 24 项不是 off_vm_object_ref_count")
        check(sample[79] == "off_label_l_perpolicy_sandbox", "样本末项不是 off_label_l_perpolicy_sandbox")
        # 样本里没有 7 个「按语义造的名」（第 13 轮 IOffsetProvider 表）
        for fake in ("off_ucred_cr_uid", "off_ucred_cr_ruid", "off_ucred_cr_svuid",
                     "off_ucred_cr_gid", "off_ucred_cr_groups",
                     "off_ipc_port_ip_rights", "off_ipc_port_ip_nsrequest"):
            check(fake not in sample, f"样本不应出现语义造名 {fake}")
            check(fake not in repo_names, f"kSampleOffsetNames 不应出现语义造名 {fake}")
    else:
        print(f"SKIP  样本 strings 不存在: {STRINGS}")

    # ---- 4. 前缀 / 键名形态 ----
    for n in repo_names:
        check(n.startswith("off_"), f"不是 off_ 前缀: {n}")

    # ---- 5. 编译 + 运行 C++ 单测 ----
    exe = SCRATCH / "sample_offsets_test"
    cmd = [
        "g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-Iinclude",
        str(TEST_CPP.relative_to(ROOT)),
        "src/kernel/UserOffsetStore.cpp",
        "-ldl", "-o", str(exe.relative_to(ROOT)),
    ]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    check(r.returncode == 0, f"C++ 单测编译失败: {r.stderr[:400]}")
    if r.returncode == 0:
        run = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
        out = run.stdout + run.stderr
        m2 = re.search(r"\[sample_offsets_test\] checks=(\d+) fails=(\d+)", out)
        check(m2 is not None, "C++ 单测没有输出统计行")
        if m2:
            n_checks, n_fails = int(m2.group(1)), int(m2.group(2))
            print(f"[sample_offsets_test] checks={n_checks} fails={n_fails}")
            check(n_fails == 0, f"C++ 单测失败 {n_fails} 项")
            check(n_checks >= 150, f"C++ 断言数 {n_checks} < 150")

    print(f"[test_sample_offsets] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
