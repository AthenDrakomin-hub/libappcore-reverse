#!/usr/bin/env python3
"""test_sample_struct_groups.py — 第 25 轮：80 项样本偏移按 27 个内核结构分组 对拍

做六件事：
  1. include/kernel/SampleStructGroups.h：27 个枚举项 + 6 个函数声明 + struct SampleStructGroup 字段
  2. src/kernel/SampleStructGroups.cpp：kGroups[27] 表 27 行、组名顺序 == 枚举顺序；
     27 个 kIdx* 下标数组从源码里解析出来，与 UserOffsetStore.cpp 的 kSampleOffsetNames[80]
     双向对拍：80 项全覆盖、无重复、无越界、每项名字以 "off_" + 组名 开头
  3. KernelStructAccessor.h/.cpp：5 个新方法（SampleOffsetForName / ReadSampleNamedU64 /
     ReadSampleNamedU32 / SampleGroupResolved / ReadSampleGroupU64）声明 + 实现 + 守卫存在
  4. CMakeLists.txt 已收录 src/kernel/SampleStructGroups.cpp
  5. README 头文件计数 == include/ 下 .h 实际个数（45）
  6. 编译 + 运行 tests/sample_struct_groups_test.cpp（断言数 >= 295，fails == 0）

运行: python3 tests/test_sample_struct_groups.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".slb-scratch"
SCRATCH.mkdir(exist_ok=True)
TEST_CPP = ROOT / "tests/sample_struct_groups_test.cpp"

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


# 27 个组：枚举名, 组名, 字段数（与 SampleStructGroups.h/.cpp 一致）
EXPECT_GROUPS = [
    ("kThread", "thread", 17),
    ("kProc", "proc", 8),
    ("kProcRO", "proc_ro", 2),
    ("kUcred", "ucred", 1),
    ("kTask", "task", 4),
    ("kVmObject", "vm_object", 2),
    ("kInpcb", "inpcb", 5),
    ("kInpcbinfo", "inpcbinfo", 1),
    ("kSocket", "socket", 3),
    ("kProtosw", "protosw", 1),
    ("kKallocTypeView", "kalloc_type_view", 1),
    ("kFiledesc", "filedesc", 2),
    ("kFileproc", "fileproc", 1),
    ("kFileglob", "fileglob", 2),
    ("kVnode", "vnode", 10),
    ("kMount", "mount", 1),
    ("kNamecache", "namecache", 2),
    ("kArmSavedState", "arm_saved_state", 3),
    ("kIpcSpace", "ipc_space", 1),
    ("kIpcEntry", "ipc_entry", 1),
    ("kIpcPort", "ipc_port", 1),
    ("kArmKernelSavedState", "arm_kernel_saved_state", 1),
    ("kVmMap", "vm_map", 1),
    ("kVmMapHeader", "vm_map_header", 2),
    ("kVmMapEntry", "vm_map_entry", 3),
    ("kVmNamedEntry", "vm_named_entry", 2),
    ("kLabel", "label", 2),
]

EXPECT_FUNCS = [
    "SampleStructGroupCount", "SampleStructGroupAt", "FindSampleStructGroup",
    "SampleStructName", "SampleIndexForName", "SampleStructGroupForName",
    "SampleGroupedIndexTotal",
]

EXPECT_ACC_METHODS = [
    "SampleOffsetForName", "ReadSampleNamedU64", "ReadSampleNamedU32",
    "SampleGroupResolved", "ReadSampleGroupU64",
]


def func_body(src, name):
    """截取 <name>(...) { ... } 的函数体（按大括号配平）。"""
    m = re.search(r"KernelStructAccessor::" + re.escape(name) + r"\s*\(", src)
    if not m:
        return ""
    i = src.find("{", m.end())
    if i < 0:
        return ""
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    return ""


def main():
    h = read("include/kernel/SampleStructGroups.h")
    cpp = read("src/kernel/SampleStructGroups.cpp")
    acc_h = read("include/kernel/KernelStructAccessor.h")
    acc_cpp = read("src/kernel/KernelStructAccessor.cpp")
    uos_cpp = read("src/kernel/UserOffsetStore.cpp")
    cmake = read("CMakeLists.txt")

    # ---- 1. 头文件：枚举 / struct / 函数声明 ----
    check("enum class SampleStructId : int {" in h, "SampleStructGroups.h 缺 SampleStructId 枚举")
    check("kCount" in h, "SampleStructGroups.h 枚举缺 kCount 哨兵")
    for enum_name, group_name, _ in EXPECT_GROUPS:
        check(enum_name in h, f"SampleStructGroups.h 枚举缺 {enum_name}")
        check(f'"{group_name}"' in h or f"//" in h, f"SampleStructGroups.h 未提及组名 {group_name}")
    check("struct SampleStructGroup {" in h, "SampleStructGroups.h 缺 struct SampleStructGroup")
    for field in ("SampleStructId id;", "const char* name;", "const int* indices;", "int count;"):
        check(field in h, f"SampleStructGroup 缺字段 {field}")
    for fn in EXPECT_FUNCS:
        check(fn in h, f"SampleStructGroups.h 缺函数声明 {fn}")
        check(f"{fn}(" in cpp, f"SampleStructGroups.cpp 缺实现 {fn}")

    # ---- 2. 源文件：kGroups[27] 表 + 27 个 kIdx* 下标数组 ----
    idx_arrays = {}
    for m in re.finditer(r"static const int (kIdx\w+)\[\]\s*=\s*\{([^}]*)\}", cpp):
        name, body = m.group(1), m.group(2)
        nums = [int(x) for x in re.findall(r"-?\d+", body)]
        idx_arrays[name] = nums
    check(len(idx_arrays) == 27, f"应解析出 27 个 kIdx* 数组，实际 {len(idx_arrays)}")

    rows = re.findall(r"GRP\(\s*(\w+)\s*,\s*\"([^\"]+)\"\s*,\s*(kIdx\w+)\s*\)", cpp)
    check(len(rows) == 27, f"kGroups 表应有 27 行，实际 {len(rows)}")
    got = [(r[0], r[1], r[2]) for r in rows]
    exp = [(e[0], e[1], None) for e in EXPECT_GROUPS]
    check([(g[0], g[1]) for g in got] == [(e[0], e[1]) for e in exp],
          "kGroups 表的 (枚举, 组名) 顺序与期望不符")

    # 27 组下标：范围 / 无重复 / 总数 80 / 每组字段数
    all_idx = []
    bad_range = []
    for gi, (enum_name, group_name, arr_name) in enumerate(got):
        arr = idx_arrays.get(arr_name)
        if arr is None:
            check(False, f"组 {group_name} 的数组 {arr_name} 未解析到")
            continue
        check(len(arr) == EXPECT_GROUPS[gi][2],
              f"组 {group_name} 字段数 {len(arr)} != 期望 {EXPECT_GROUPS[gi][2]}")
        for i in arr:
            if i < 0 or i >= 80:
                bad_range.append((group_name, i))
        all_idx.extend(arr)
    check(not bad_range, f"组下标越界: {bad_range}")
    check(len(all_idx) == 80, f"27 组下标总数应为 80，实际 {len(all_idx)}")
    check(len(set(all_idx)) == 80, f"27 组下标有重复 / 缺漏: {len(set(all_idx))} 个唯一")
    check(sorted(all_idx) == list(range(80)),
          "27 组下标不构成 0..79 的完整划分")

    # 与 UserOffsetStore.cpp 的 kSampleOffsetNames[80] 对拍
    m_names = re.search(r"static const char\* const kSampleOffsetNames\[\]\s*=\s*\{(.*?)\n\};",
                        uos_cpp, re.S)
    check(m_names is not None, "UserOffsetStore.cpp 找不到 kSampleOffsetNames[]")
    names = re.findall(r'"(off_[A-Za-z0-9_]+)"', m_names.group(1)) if m_names else []
    check(len(names) == 80, f"kSampleOffsetNames 应有 80 项，实际 {len(names)}")

    # 反向映射：idx → 组名
    idx_to_group = {}
    for gi, (enum_name, group_name, arr_name) in enumerate(got):
        for i in idx_arrays.get(arr_name, []):
            idx_to_group[i] = group_name
    bad_prefix = []
    for i, nm in enumerate(names):
        g = idx_to_group.get(i)
        if g is None or not nm.startswith("off_" + g):
            bad_prefix.append((i, nm, g))
    check(not bad_prefix, f"有名字不以 off_<组名> 开头: {bad_prefix[:8]}")

    # 关键对拍点（与 C++ 单测一致）
    def idx_of(name):
        return names.index(name) if name in names else -1

    check(idx_of("off_proc_p_proc_ro") == 12 and idx_to_group.get(12) == "proc",
          "off_proc_p_proc_ro 应属 proc 组且下标 12")
    check(idx_of("off_proc_ro_p_ucred") == 42 and idx_to_group.get(42) == "proc_ro",
          "off_proc_ro_p_ucred 应属 proc_ro 组且下标 42")
    check(idx_of("off_inpcbinfo_ipi_zone") == 29 and idx_to_group.get(29) == "inpcbinfo",
          "off_inpcbinfo_ipi_zone 应属 inpcbinfo 组（不是 inpcb）")
    check(idx_of("off_vm_map_hdr") == 69 and idx_to_group.get(69) == "vm_map",
          "off_vm_map_hdr 应属 vm_map 组")
    check(idx_of("off_vm_map_header_nentries") == 70 and
          idx_to_group.get(70) == "vm_map_header",
          "off_vm_map_header_nentries 应属 vm_map_header 组")
    check(idx_of("off_vm_map_entry_links_next") == 71 and
          idx_to_group.get(71) == "vm_map_entry",
          "off_vm_map_entry_links_next 应属 vm_map_entry 组")
    check(idx_of("off_arm_saved_state64_lr") == 62 and
          idx_to_group.get(62) == "arm_saved_state",
          "off_arm_saved_state64_lr 应属 arm_saved_state 组")
    check(idx_of("off_label_l_perpolicy_amfi") == 78 and idx_to_group.get(78) == "label",
          "off_label_l_perpolicy_amfi 应属 label 组")

    # ---- 3. KernelStructAccessor 新方法 ----
    for mth in EXPECT_ACC_METHODS:
        check(mth in acc_h, f"KernelStructAccessor.h 缺声明 {mth}")
        check(f"KernelStructAccessor::{mth}(" in acc_cpp, f"KernelStructAccessor.cpp 缺实现 {mth}")
    check('#include "kernel/SampleStructGroups.h"' in acc_cpp,
          "KernelStructAccessor.cpp 未 include SampleStructGroups.h")

    b = func_body(acc_cpp, "SampleOffsetForName")
    check("offset_key == nullptr" in b and "SampleOffset(SampleIndexForName(offset_key))" in b,
          "SampleOffsetForName 未走 SampleIndexForName + SampleOffset 或缺少空指针守卫")
    for nm in ("ReadSampleNamedU64", "ReadSampleNamedU32"):
        b = func_body(acc_cpp, nm)
        check("offset_key == nullptr" in b, f"{nm} 缺空指针守卫")
        check(f"ReadSample{'U64' if nm.endswith('U64') else 'U32'}(base, SampleIndexForName(offset_key), out)" in b,
              f"{nm} 未走 SampleIndexForName 转发")
    b = func_body(acc_cpp, "SampleGroupResolved")
    check("off_ == nullptr" in b and "FindSampleStructGroup(struct_name)" in b,
          "SampleGroupResolved 缺 off_ 守卫或未查组")
    check("idx >= 0 && idx < 80" in b and "off_->SampleFieldFound(idx)" in b,
          "SampleGroupResolved 未做 idx 守卫 / 未用 SampleFieldFound")
    b = func_body(acc_cpp, "ReadSampleGroupU64")
    check("max_count <= 0" in b, "ReadSampleGroupU64 缺 max_count <= 0 守卫")
    check("FindSampleStructGroup(struct_name)" in b, "ReadSampleGroupU64 未查组")
    check("g->count < max_count ? g->count : max_count" in b,
          "ReadSampleGroupU64 未按 group.count 截断")
    check("ReadSampleU64(base, g->indices[i], &v)" in b,
          "ReadSampleGroupU64 未按组内下标走 ReadSampleU64")
    check("out_values != nullptr" in b and "out_found != nullptr" in b,
          "ReadSampleGroupU64 未给 out_values/out_found 判空（允许传 nullptr）")

    # ---- 4. CMakeLists ----
    check("src/kernel/SampleStructGroups.cpp" in cmake,
          "CMakeLists.txt 未收录 src/kernel/SampleStructGroups.cpp")

    # ---- 5. README 头文件计数 == include/ 下 .h 实际数 ----
    readme = read("README.md")
    mh = re.search(r"头文件\s*\((\d+)个\)", readme)
    actual_h = len(list((ROOT / "include").rglob("*.h")))
    check(mh is not None, "README 缺「头文件 (N个)」")
    if mh:
        check(int(mh.group(1)) == actual_h,
              f"README 头文件数 {mh.group(1)} != 实际 {actual_h}")

    # ---- 6. 编译 + 运行 C++ 单测 ----
    exe = SCRATCH / "sample_struct_groups_test"
    cmd = [
        "g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-Iinclude",
        str(TEST_CPP),
        "src/kernel/SampleStructGroups.cpp",
        "src/kernel/KernelStructAccessor.cpp",
        "src/kernel/XpfPatchfinder.cpp",
        "src/kernel/UserOffsetStore.cpp",
        "src/kernel/VersionSupport.cpp",
        "src/kernel/VersionedOffsetProvider.cpp",
        "-ldl", "-o", str(exe),
    ]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
    check(r.returncode == 0, f"C++ 单测编译失败: {r.stderr[:400]}")
    if r.returncode == 0:
        r2 = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True, timeout=120)
        out = (r2.stdout or "") + (r2.stderr or "")
        m = re.search(r"\[sample_struct_groups_test\] checks=(\d+) fails=(\d+)", out)
        check(m is not None, f"C++ 单测输出缺统计行: {out[:200]}")
        if m:
            n, fcount = int(m.group(1)), int(m.group(2))
            check(n >= 295, f"C++ 断言数 {n} < 295")
            check(fcount == 0, f"C++ 断言失败 {fcount} 条: {out[:400]}")
            check(r2.returncode == 0, f"C++ 单测退出码 {r2.returncode}")

    print(f"[test_sample_struct_groups] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
