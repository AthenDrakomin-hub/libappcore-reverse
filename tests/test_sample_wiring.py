#!/usr/bin/env python3
"""test_sample_wiring.py — 第 17 轮：80 项样本偏移表接入 OffsetProviderRuntimeXpf 对拍

做五件事：
  1. 断言符号已声明/实现（UserOffsetStore::FieldSampleName / LaraAuxKeys /
     IOffsetProvider::SampleOverrideCount / SampleField / SampleFieldFound）
  2. 从 src/kernel/UserOffsetStore.cpp 抽 kFieldSampleNames[19]，断言 12 非空 / 7 nullptr，
     且 12 项都能在样本 80 项表里找到同名
  3. 3 个 lara 辅助串 与 样本 strings 行号逐行对拍（:1154 / :2228 / :2646）
  4. 断言 OffsetProviderRuntimeXpf 构造函数里调用了 LoadSampleOffsets
  5. 编译并运行 tests/sample_wiring_test.cpp（C++ 单测）

运行: python3 tests/test_sample_wiring.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".slb-scratch"
SCRATCH.mkdir(exist_ok=True)
TEST_CPP = ROOT / "tests/sample_wiring_test.cpp"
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
    iop = read("include/kernel/IOffsetProvider.h")
    vop = read("src/kernel/VersionedOffsetProvider.cpp")
    t = read("tests/sample_wiring_test.cpp") if TEST_CPP.exists() else ""

    # ---- 1. 符号 ----
    for sym in ("FieldSampleName", "LaraAuxKeys"):
        check(sym in uos_h, f"UserOffsetStore.h 缺 {sym}")
        check(sym in uos_cpp, f"UserOffsetStore.cpp 缺 {sym}")
    for sym in ("SampleOverrideCount", "SampleField", "SampleFieldFound"):
        check(f"virtual int {sym}" in iop or f"virtual uint64_t {sym}" in iop
              or f"virtual bool {sym}" in iop, f"IOffsetProvider.h 缺 {sym} 虚方法")
    check("SampleOverrideCount() const override" in vop, "RuntimeXpf 未 override SampleOverrideCount")
    check("SampleField(int idx) const override" in vop, "RuntimeXpf 未 override SampleField")
    check("SampleFieldFound(int idx) const override" in vop, "RuntimeXpf 未 override SampleFieldFound")
    check("LoadSampleOffsets(sample_fields_, sample_found_)" in vop,
          "RuntimeXpf 构造函数未调用 LoadSampleOffsets")
    check("kSampleFieldMax" in vop, "RuntimeXpf 缺 80 项数组上限常量")
    for sym in ("SampleOverrideCount", "SampleField", "SampleFieldFound"):
        check(sym in t, f"C++ 单测未覆盖 {sym}")

    # ---- 2. kFieldSampleNames[19] ----
    m = re.search(r"kFieldSampleNames\[19\]\s*=\s*\{(.*?)\n\};", uos_cpp, re.S)
    check(m is not None, "UserOffsetStore.cpp 缺 kFieldSampleNames[19]")
    body = m.group(1) if m else ""
    # 去掉注释后再抽项
    body_nc = re.sub(r"//[^\n]*", "", body)
    entries = re.findall(r'"(off_[a-z0-9_]+)"|nullptr', body_nc)
    # entries 只取到字符串组，需重新按 token 切分
    toks = [t.strip() for t in body_nc.replace("\n", ",").split(",") if t.strip()]
    names = [t.strip('"') if t.startswith('"') else None for t in toks]
    check(len(names) == 19, f"kFieldSampleNames 应 19 项，实际 {len(names)}")
    nonnull = [n for n in names if n]
    nulls = [n for n in names if n is None]
    check(len(nonnull) == 12, f"kFieldSampleNames 非空应 12 项，实际 {len(nonnull)}")
    check(len(nulls) == 7, f"kFieldSampleNames nullptr 应 7 项，实际 {len(nulls)}")

    # 样本 80 项
    if STRINGS.exists():
        lines = STRINGS.read_text(encoding="utf-8", errors="replace").splitlines()
        sample = [l.strip() for l in lines if re.fullmatch(r"off_[a-z0-9_]+", l.strip())]
        check(len(sample) == 80, f"样本 off_* 应 80 项，实际 {len(sample)}")
        for n in nonnull:
            check(n in sample, f"FieldSampleName 映射 {n} 不在样本 80 项表里")
        # 19 字段表（kOffsetFieldNames）里非空的 12 项应与 FieldSampleName 一致
        m19 = re.search(r"kOffsetFieldNames\[\]\s*=\s*\{(.*?)\n\};", uos_cpp, re.S)
        check(m19 is not None, "UserOffsetStore.cpp 缺 kOffsetFieldNames[]")
        names19 = re.findall(r'"([^"]+)"', m19.group(1)) if m19 else []
        check(len(names19) == 19, f"kOffsetFieldNames 应 19 项，实际 {len(names19)}")
        for i, n in enumerate(names):
            if n:
                check(i < len(names19) and names19[i] == n,
                      f"字段 #{i} FieldSampleName={n} 与 OffsetNames[{i}] 不一致")
    else:
        print(f"SKIP  样本 strings 不存在: {STRINGS}")

    # ---- 3. 3 个 lara 辅助串 vs 样本行号 ----
    m3 = re.search(r"kLaraAuxKeys\[3\]\s*=\s*\{(.*?)\n\};", uos_cpp, re.S)
    check(m3 is not None, "UserOffsetStore.cpp 缺 kLaraAuxKeys[3]")
    aux = re.findall(r'"([^"]+)"', m3.group(1)) if m3 else []
    check(aux == ["lara.log", "com.lara.keychain", "lara.keychainaks"],
          f"kLaraAuxKeys 内容不对: {aux}")
    if STRINGS.exists():
        lines = STRINGS.read_text(encoding="utf-8", errors="replace").splitlines()
        for key, lineno in (("lara.log", 1154), ("com.lara.keychain", 2228),
                            ("lara.keychainaks", 2646)):
            got = lines[lineno - 1].strip() if lineno <= len(lines) else ""
            check(got == key, f":{lineno} 应为 {key}，实际 {got!r}")

    # ---- 4. C++ 单测存在性 ----
    check(TEST_CPP.exists(), "tests/sample_wiring_test.cpp 不存在")
    t = read("tests/sample_wiring_test.cpp")
    check("[sample_wiring_test] checks=" in t, "C++ 单测缺统计行")

    # ---- 5. 编译 + 运行 C++ 单测 ----
    exe = SCRATCH / "sample_wiring_test"
    cmd = [
        "g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
        f"-I{ROOT / 'include'}",
        str(TEST_CPP),
        str(ROOT / "src/kernel/XpfPatchfinder.cpp"),
        str(ROOT / "src/kernel/UserOffsetStore.cpp"),
        str(ROOT / "src/kernel/VersionSupport.cpp"),
        str(ROOT / "src/kernel/VersionedOffsetProvider.cpp"),
        "-ldl", "-o", str(exe),
    ]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    check(r.returncode == 0, f"C++ 单测编译失败: {r.stderr[:400]}")
    if r.returncode == 0:
        run = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
        out = run.stdout + run.stderr
        m2 = re.search(r"\[sample_wiring_test\] checks=(\d+) fails=(\d+)", out)
        check(m2 is not None, "C++ 单测没有输出统计行")
        if m2:
            n_checks, n_fails = int(m2.group(1)), int(m2.group(2))
            print(f"[sample_wiring_test] checks={n_checks} fails={n_fails}")
            check(n_fails == 0, f"C++ 单测失败 {n_fails} 项")
            check(n_checks >= 120, f"C++ 断言数 {n_checks} < 120")

    print(f"[test_sample_wiring] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
