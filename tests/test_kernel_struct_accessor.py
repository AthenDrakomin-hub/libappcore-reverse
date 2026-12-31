#!/usr/bin/env python3
"""test_kernel_struct_accessor.py — 第 20 轮：kernel::KernelStructAccessor 对拍

做六件事：
  1. 头文件 / 源文件方法集合对拍（35 个成员声明，逐个在 .cpp 有实现）
  2. IOffsetProvider 的 19 个偏移访问器在 KernelStructAccessor.cpp 里全部被消费，
     且 UsableFieldCount() 的 vals[19] 顺序 == IOffsetProvider.h 声明顺序（逐项）
  3. 「偏移 0 视为未解析」守卫：ReadU32/ReadU64/WriteU32/WriteU64/ReadU64Abs/ReadU32Abs
     都有 off==0 / base==0 / addr==0 早退；SampleOffset 有 idx<0 || idx>=80 越界守卫
  4. 组合链路：UcredOfProc / TaskOfProc 都走 ProcProcRO → ProcROUcred/ProcROTask
  5. CMakeLists.txt 已收录 src/kernel/KernelStructAccessor.cpp
  6. 编译 + 运行 tests/kernel_struct_accessor_test.cpp（断言数 >= 151）

运行: python3 tests/test_kernel_struct_accessor.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".slb-scratch"
SCRATCH.mkdir(exist_ok=True)
TEST_CPP = ROOT / "tests/kernel_struct_accessor_test.cpp"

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


# 头文件里声明的非内联成员（第 31 轮：构造 + 52 个方法，共 53）
EXPECT_METHODS = [
    "KernelStructAccessor",          # 构造
    "ReadU32", "ReadU64", "WriteU32", "WriteU64", "ReadU64Abs", "ReadU32Abs",
    "ProcPid", "ProcProcRO", "ProcListNext",
    "ProcROUcred", "ProcROTask",
    "UcredUID", "UcredRUID", "UcredSVUID", "UcredGID",
    "SetUcredUID", "SetUcredGID", "SetUcredRUID", "SetUcredSVUID", "UcredGroups", "SetUcredGroups",
    "UcredLabelSandbox", "UcredLabelAMFI",
    # 第 26 轮：label setter 族（cr_label 两个 perpolicy 指针的写入口）
    "SetLabelSandbox", "SetLabelAMFI",
    "TaskItkSpace", "TaskVMMap",
    "IpcPortKObject", "IpcPortRights", "IpcPortNSRequests",
    "VMMapHdr", "VMMapEntryLink",
    "UcredOfProc", "TaskOfProc",
    "FindProcByPid", "WalkProcPids",
    "SampleOffset", "ReadSampleU64", "ReadSampleU32",
    # 第 25 轮：按结构分组的样本偏移访问（SampleStructGroups.h）
    "SampleOffsetForName", "ReadSampleNamedU64", "ReadSampleNamedU32",
    "SampleGroupResolved", "ReadSampleGroupU64",
    # 第 36 轮：27 组里至少一项命中的组数（samplegroups=<n>/27）
    "SampleGroupResolvedCount",
    # 第 27 轮：IOffsetProvider::RequiresRuntimeResolve() 的转发
    "RequiresRuntimeResolve",
    # 第 29 轮：19 字段（XpfOffsetField 序）↔ 80 项样本偏移桥接
    "SampleOffsetForField", "ReadSampleFieldU64", "SampleFieldResolved",
    # 第 30 轮：字段级 4 字节读
    "ReadSampleFieldU32",
    # 第 31 轮：结构组级 4 字节读
    "ReadSampleGroupU32",
    "UsableFieldCount", "TotalFieldCount",
]

# IOffsetProvider 的 19 个偏移访问器（声明顺序）
OFFSET_GETTERS = [
    "ProcProcRO", "ProcROUcred", "ProcROTask", "ProcPid", "ProcListNext",
    "UcredUID", "UcredRUID", "UcredSVUID", "UcredGID", "UcredGroups",
    "LabelSandbox", "LabelAMFI",
    "TaskItkSpace", "TaskVMMap",
    "IpcPortKObject", "IpcPortRights", "IpcPortNSRequests",
    "VMMapHdr", "VMMapEntryLink",
]


def func_body(src, name):
    """截取 KernelStructAccessor::<name>(...) { ... } 的函数体（按大括号配平）。"""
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


def free_func_body(src, name):
    """截取自由函数（可带 inline / bool 返回 / 前一行 template）的函数体。"""
    m = re.search(r"^(?:inline\s+)?(?:bool|int|void|uint(?:32|64)_t|const\s+\w+\*?)\s+" +
                  re.escape(name) + r"\s*\(", src, re.M)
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
    h = read("include/kernel/KernelStructAccessor.h")
    cpp = read("src/kernel/KernelStructAccessor.cpp")
    iop = read("include/kernel/IOffsetProvider.h")
    cmake = read("CMakeLists.txt")

    # ---- 1. 头 / 源 方法集合对拍 ----
    for m in EXPECT_METHODS:
        # 头文件：函数声明（去内联：Valid/Memory/Offsets/SampleOffsetCount 是内联的不在表里）
        check(m in h, f"KernelStructAccessor.h 缺成员 {m}")
        # 源文件：KernelStructAccessor::<name>
        check(f"KernelStructAccessor::{m}(" in cpp, f"KernelStructAccessor.cpp 缺实现 {m}")

    # 反向：.cpp 里出现的 KernelStructAccessor::xxx( 不得有头文件之外的（除命名空间）
    impl = set(re.findall(r"KernelStructAccessor::(\w+)\s*\(", cpp))
    check(impl == set(EXPECT_METHODS),
          f".cpp 方法集合与期望不符: 多 {sorted(impl - set(EXPECT_METHODS))} / "
          f"少 {sorted(set(EXPECT_METHODS) - impl)}")
    check(len(EXPECT_METHODS) == 54, f"成员数应为 54，脚本内是 {len(EXPECT_METHODS)}")

    # ---- 2. 19 个偏移访问器全部被消费 + UsableFieldCount 顺序对拍 ----
    # 第 49 轮：19 个 getter 直调收口到 kFieldOffsetGetters[19] 表（成员函数指针），
    #   成员函数取址形如 f"&IOffsetProvider::{g}"（不再是 f"off_->{g}()" 直调）
    for g in OFFSET_GETTERS:
        check(f"&IOffsetProvider::{g}" in cpp,
              f"KernelStructAccessor.cpp 未消费 IOffsetProvider::{g}（第 49 轮表取址）")

    # IOffsetProvider.h 里 19 个 getter 的声明顺序
    hdr_decl = re.findall(r"virtual uint32_t (\w+)\(\) const = 0;", iop)
    hdr_decl_19 = [x for x in hdr_decl if x in OFFSET_GETTERS]
    check(hdr_decl_19 == OFFSET_GETTERS,
          f"IOffsetProvider.h 19 getter 声明顺序变了: {hdr_decl_19}")

    body = func_body(cpp, "UsableFieldCount")
    check(body != "", "找不到 UsableFieldCount 函数体")
    # 第 49 轮：表声明（匿名命名空间）+ 19 项顺序 == IOffsetProvider.h 声明顺序
    mt = re.search(r"kFieldOffsetGetters\[19\]\s*=\s*\{(.*?)\};", cpp, re.S)
    check(mt is not None, "KernelStructAccessor.cpp 缺 kFieldOffsetGetters[19] 表（第 49 轮）")
    if mt:
        used = re.findall(r"&IOffsetProvider::(\w+)", mt.group(1))
        check(len(used) == 19, f"kFieldOffsetGetters[19] 只列了 {len(used)} 项")
        check(used == OFFSET_GETTERS,
              f"kFieldOffsetGetters[19] 顺序与 IOffsetProvider 不一致: {used}")
    check("typedef uint32_t (IOffsetProvider::*FieldOffsetGetter)() const;" in cpp,
          "缺 FieldOffsetGetter 成员函数指针类型定义（第 49 轮）")
    check("(off_->*(kFieldOffsetGetters[i]))() != 0" in body,
          "UsableFieldCount 未走 kFieldOffsetGetters 表取偏移（第 49 轮）")
    check("vals[19]" not in body and "off_->ProcProcRO()" not in body,
          "UsableFieldCount 仍是 19 个 getter 直调的 vals[19]（第 49 轮应走表）")
    check("for (int i = 0; i < 19; i++)" in body, "UsableFieldCount 循环上限不是 19")
    tb = func_body(cpp, "TotalFieldCount")
    check("return 19;" in tb, "TotalFieldCount 应返回 19")

    # ---- 3. 零偏移 / 零地址 守卫 ----
    # 第 41 轮：ReadU32/ReadU64/WriteU32/WriteU64 收口到 ReadAtOffset<T> / WriteAtOffset<T> 模板
    for fn, tpl in (
        ("ReadU32", "ReadAtOffset<uint32_t>(km_, base, off, out)"),
        ("ReadU64", "ReadAtOffset<uint64_t>(km_, base, off, out)"),
        ("WriteU32", "WriteAtOffset<uint32_t>(km_, base, off, val)"),
        ("WriteU64", "WriteAtOffset<uint64_t>(km_, base, off, val)"),
    ):
        b = func_body(cpp, fn)
        check(b != "", f"找不到 {fn}")
        check(tpl in b, f"{fn} 未走共享模板（第 41 轮）: 期望 {tpl}")
    rb = free_func_body(cpp, "ReadAtOffset")
    check(rb != "", "找不到 ReadAtOffset 模板（第 41 轮）")
    if rb:
        check("template <typename T>" in cpp, "缺 template <typename T> 声明（第 41 轮）")
        check("out == nullptr || off == 0 || base == 0" in rb,
              "ReadAtOffset 缺 out/off/base 零值守卫（第 41 轮）")
        check("ReadBytes(km, base + off, &v, sizeof(v))" in rb,
              "ReadAtOffset 未走 ReadBytes 统一读入口（第 41 轮）")
    wb = free_func_body(cpp, "WriteAtOffset")
    check(wb != "", "找不到 WriteAtOffset 模板（第 41 轮）")
    if wb:
        check("off == 0 || base == 0" in wb,
              "WriteAtOffset 缺 off/base 零值守卫（第 41 轮）")
        check("WriteBytes(km, base + off, &val, sizeof(val))" in wb,
              "WriteAtOffset 未走 WriteBytes 统一写入口（第 41 轮）")
    # 第 45 轮：ReadU64Abs / ReadU32Abs 收口到 ReadAbsAt<T>（addr == 0 守卫在模板内）
    for fn, t in (("ReadU64Abs", "uint64_t"), ("ReadU32Abs", "uint32_t")):
        b = func_body(cpp, fn)
        check(f"ReadAbsAt<{t}>(km_, addr, out)" in b,
              f"{fn} 未走 ReadAbsAt<{t}> 转发（第 45 轮）")
    ab = free_func_body(cpp, "ReadAbsAt")
    check(ab != "", "找不到 ReadAbsAt 模板（第 45 轮）")
    if ab:
        check("out == nullptr || addr == 0" in ab,
              "ReadAbsAt 缺 out/addr 零值守卫（第 45 轮）")
        check("ReadBytes(km, addr, &v, sizeof(v))" in ab,
              "ReadAbsAt 未走 ReadBytes 统一读入口（第 45 轮）")
        check("*out = v;" in ab, "ReadAbsAt 未回写 *out（第 45 轮）")
        check("template <typename T>\ninline bool ReadAbsAt(" in cpp,
              "ReadAbsAt 缺 template <typename T> 声明（第 45 轮）")
    # 统一字节读写：km == nullptr / addr == 0 / 长度校验
    m = re.search(r"inline bool ReadBytes\(.*?\n\}", cpp, re.S)
    check(m is not None, "缺 ReadBytes 辅助函数")
    if m:
        rb = m.group(0)
        check("km == nullptr" in rb and "addr == 0" in rb, "ReadBytes 缺空指针/零地址守卫")
        check("== (ssize_t)len" in rb, "ReadBytes 未校验读回字节数 == len")
    m = re.search(r"inline bool WriteBytes\(.*?\n\}", cpp, re.S)
    check(m is not None, "缺 WriteBytes 辅助函数")
    if m:
        wb = m.group(0)
        check("km == nullptr" in wb and "addr == 0" in wb, "WriteBytes 缺空指针/零地址守卫")
        check("== (ssize_t)len" in wb, "WriteBytes 未校验写入字节数 == len")

    # UcredGroups 上限 16；SampleOffset 越界 80
    # 第 50 轮：count 上下界 / ucred == 0 / 偏移 0 守卫收口到 UcredGroupsOffsetFor（两函数共用）
    ug = free_func_body(cpp, "UcredGroupsOffsetFor")
    check(ug != "", "KernelStructAccessor.cpp 缺 UcredGroupsOffsetFor 共享守卫（第 50 轮）")
    check("count <= 0 || count > 16" in ug, "UcredGroupsOffsetFor 缺 count 上下界守卫")
    check("ucred == 0" in ug, "UcredGroupsOffsetFor 缺 ucred == 0 守卫")
    check("off->UcredGroups()" in ug, "UcredGroupsOffsetFor 未取 off->UcredGroups() 偏移")
    bg = func_body(cpp, "UcredGroups")
    check("UcredGroupsOffsetFor(off_, ucred, count)" in bg,
          "UcredGroups 未走 UcredGroupsOffsetFor（第 50 轮）")
    check("out == nullptr" in bg, "UcredGroups 缺空指针守卫")
    check("count <= 0" not in bg, "UcredGroups 仍内联 count 守卫（第 50 轮应收口）")
    bgw = func_body(cpp, "SetUcredGroups")
    check("UcredGroupsOffsetFor(off_, ucred, count)" in bgw,
          "SetUcredGroups 未走 UcredGroupsOffsetFor（第 50 轮）")
    check("groups == nullptr" in bgw, "SetUcredGroups 缺空指针守卫")
    check("WriteBytes(" in bgw, "SetUcredGroups 未走 WriteBytes 统一写入口")
    check("count <= 0" not in bgw, "SetUcredGroups 仍内联 count 守卫（第 50 轮应收口）")
    bs = func_body(cpp, "SampleOffset")
    check("idx < 0 || idx >= 80" in bs, "SampleOffset 缺 idx 越界守卫")
    check("SampleFieldFound(idx)" in bs and "SampleField(idx)" in bs,
          "SampleOffset 未同时查 Found 与取 Field")

    # 链表防自环
    bf = func_body(cpp, "FindProcByPid")
    check("if (next == cur) return 0;" in bf, "FindProcByPid 缺自环守卫")
    check("max_walk <= 0" in bf, "FindProcByPid 缺 max_walk 守卫")
    bw = func_body(cpp, "WalkProcPids")
    check("if (next == cur) break;" in bw, "WalkProcPids 缺自环守卫")
    check("written < max_count" in bw, "WalkProcPids 缺 max_count 截断")
    check("i < max_walk" in bw, "WalkProcPids 缺 max_walk 上限")

    # ---- 3b. 第 44 轮：单字段 getter/setter 收口到 ReadFieldAt / WriteFieldAt 模板 ----
    rf = free_func_body(cpp, "ReadFieldAt")
    check(rf != "", "找不到 ReadFieldAt 模板（第 44 轮）")
    if rf:
        check("off == nullptr || getter == nullptr" in rf,
              "ReadFieldAt 缺 off/getter 空指针守卫（第 44 轮）")
        check("ReadAtOffset<T>(km, base, (off->*getter)(), out)" in rf,
              "ReadFieldAt 未转发到 ReadAtOffset<T>（第 44 轮）")
    wf = free_func_body(cpp, "WriteFieldAt")
    check(wf != "", "找不到 WriteFieldAt 模板（第 44 轮）")
    if wf:
        check("off == nullptr || getter == nullptr" in wf,
              "WriteFieldAt 缺 off/getter 空指针守卫（第 44 轮）")
        check("WriteAtOffset<T>(km, base, (off->*getter)(), val)" in wf,
              "WriteFieldAt 未转发到 WriteAtOffset<T>（第 44 轮）")
    # 签名（在函数体之外）：两个模板都吃 IOffsetProvider 的 const 成员函数指针
    check(cpp.count("uint32_t (IOffsetProvider::*getter)() const") >= 2,
          "ReadFieldAt/WriteFieldAt 签名缺 IOffsetProvider 成员函数指针参数（第 44 轮）")
    check(cpp.count("template <typename T>\ninline bool ReadFieldAt(") >= 1 and
          cpp.count("template <typename T>\ninline bool WriteFieldAt(") >= 1,
          "ReadFieldAt/WriteFieldAt 缺 template <typename T> 声明（第 44 轮）")

    # (成员函数名, 基址参数名, 类型, IOffsetProvider::getter 名)
    FIELD_GETTERS = [
        ("ProcPid",          "proc",    "uint32_t", "ProcPid"),
        ("ProcProcRO",       "proc",    "uint64_t", "ProcProcRO"),
        ("ProcListNext",     "proc",    "uint64_t", "ProcListNext"),
        ("ProcROUcred",      "proc_ro", "uint64_t", "ProcROUcred"),
        ("ProcROTask",       "proc_ro", "uint64_t", "ProcROTask"),
        ("UcredUID",         "ucred",   "uint32_t", "UcredUID"),
        ("UcredRUID",        "ucred",   "uint32_t", "UcredRUID"),
        ("UcredSVUID",       "ucred",   "uint32_t", "UcredSVUID"),
        ("UcredGID",         "ucred",   "uint32_t", "UcredGID"),
        ("UcredLabelSandbox","ucred",   "uint64_t", "LabelSandbox"),
        ("UcredLabelAMFI",   "ucred",   "uint64_t", "LabelAMFI"),
        ("TaskItkSpace",     "task",    "uint64_t", "TaskItkSpace"),
        ("TaskVMMap",        "task",    "uint64_t", "TaskVMMap"),
        ("IpcPortKObject",   "port",    "uint64_t", "IpcPortKObject"),
        ("IpcPortRights",    "port",    "uint64_t", "IpcPortRights"),
        ("IpcPortNSRequests", "port",   "uint64_t", "IpcPortNSRequests"),
        ("VMMapHdr",         "vm_map",  "uint64_t", "VMMapHdr"),
        ("VMMapEntryLink",   "entry",   "uint64_t", "VMMapEntryLink"),
    ]
    check(len(FIELD_GETTERS) == 18, f"字段 getter 应为 18 个，脚本内是 {len(FIELD_GETTERS)}")
    for fn, base, t, g in FIELD_GETTERS:
        b = func_body(cpp, fn)
        want = f"ReadFieldAt<{t}>(km_, off_, {base}, &IOffsetProvider::{g}, out)"
        check(want in b, f"{fn} 未走 ReadFieldAt 转发（第 44 轮）: 期望 {want}")

    # (setter 名, 基址参数名, 类型, 值参数名, getter 名)
    FIELD_SETTERS = [
        ("SetUcredUID",      "ucred", "uint32_t", "uid",   "UcredUID"),
        ("SetUcredGID",      "ucred", "uint32_t", "gid",   "UcredGID"),
        ("SetUcredRUID",     "ucred", "uint32_t", "ruid",  "UcredRUID"),
        ("SetUcredSVUID",    "ucred", "uint32_t", "svuid", "UcredSVUID"),
        ("SetLabelSandbox",  "ucred", "uint64_t", "label", "LabelSandbox"),
        ("SetLabelAMFI",     "ucred", "uint64_t", "label", "LabelAMFI"),
    ]
    check(len(FIELD_SETTERS) == 6, f"字段 setter 应为 6 个，脚本内是 {len(FIELD_SETTERS)}")
    for fn, base, t, val, g in FIELD_SETTERS:
        b = func_body(cpp, fn)
        want = f"WriteFieldAt<{t}>(km_, off_, {base}, &IOffsetProvider::{g}, {val})"
        check(want in b, f"{fn} 未走 WriteFieldAt 转发（第 44 轮）: 期望 {want}")

    # 反向：24 个转发体里不得再出现手写的 off_->（偏移取用已交给 getter 指针）
    hand = [fn for fn, *_ in FIELD_GETTERS if "off_->" in func_body(cpp, fn)]
    check(not hand, f"这些 getter 仍是手写 off_-> 取偏移: {hand}")
    hand = [fn for fn, *_ in FIELD_SETTERS if "off_->" in func_body(cpp, fn)]
    check(not hand, f"这些 setter 仍是手写 off_-> 取偏移: {hand}")
    # 数组型 UcredGroups / SetUcredGroups 仍走 ReadBytes / WriteBytes（不走单字段模板）
    check("ReadBytes(km_, ucred + off" in func_body(cpp, "UcredGroups"),
          "UcredGroups 应仍走 ReadBytes 连续读（第 44 轮）")
    check("WriteBytes(km_, ucred + off" in func_body(cpp, "SetUcredGroups"),
          "SetUcredGroups 应仍走 WriteBytes 连续写（第 44 轮）")

    # ---- 3c. 第 52 轮：ReadSampleU64/U32 冗余守卫去除 + kFieldOffsetGetters 表长 static_assert ----
    for fn, t in (("ReadSampleU64", "uint64_t"), ("ReadSampleU32", "uint32_t")):
        b = func_body(cpp, fn)
        check(f"ReadAtOffset<{t}>(km_, base, SampleOffset(idx), out)" in b,
              f"{fn} 未走 ReadAtOffset<{t}> 转发（第 52 轮）")
        check("out == nullptr" not in b and "base == 0" not in b,
              f"{fn} 仍保留与 ReadAtOffset 重复的 out/base 前置守卫（第 52 轮）")
    check("static_assert(sizeof(kFieldOffsetGetters) / sizeof(kFieldOffsetGetters[0]) == 19," in cpp,
          "缺 kFieldOffsetGetters 表长 static_assert == 19（第 52 轮）")
    check("kFieldOffsetGetters must have 19 entries" in cpp,
          "static_assert 断言消息缺失（第 52 轮）")

    # ---- 4. 组合链路 ----
    bu = func_body(cpp, "UcredOfProc")
    check("ProcProcRO(proc, &proc_ro)" in bu and "ProcROUcred(proc_ro, &ucred)" in bu,
          "UcredOfProc 未走 proc -> proc_ro -> ucred")
    bt = func_body(cpp, "TaskOfProc")
    check("ProcProcRO(proc, &proc_ro)" in bt and "ProcROTask(proc_ro, &task)" in bt,
          "TaskOfProc 未走 proc -> proc_ro -> task")

    # ---- 5. CMakeLists 收录 ----
    check("src/kernel/KernelStructAccessor.cpp" in cmake,
          "CMakeLists.txt SOURCES 未收录 src/kernel/KernelStructAccessor.cpp")
    check("第 20 轮" in cmake, "CMakeLists.txt 缺第 20 轮注释")

    # 头文件存在 + 单测存在
    check((ROOT / "include/kernel/KernelStructAccessor.h").exists(), "头文件不存在")
    check((ROOT / "src/kernel/KernelStructAccessor.cpp").exists(), "源文件不存在")
    check(TEST_CPP.exists(), "tests/kernel_struct_accessor_test.cpp 不存在")
    if TEST_CPP.exists():
        t = read("tests/kernel_struct_accessor_test.cpp")
        check("[kernel_struct_accessor_test] checks=" in t, "C++ 单测缺统计行")
        # 单测必须覆盖：17/26 占位表 + 0 偏移不下发读请求
        check("read_calls == before" in t, "C++ 单测缺「0 偏移不下发读请求」断言")
        check("UsableFieldCount() == 0" in t, "C++ 单测缺占位表 UsableFieldCount==0 断言")

    # ---- 6. 编译 + 运行 C++ 单测 ----
    exe = SCRATCH / "kernel_struct_accessor_test"
    cmd = [
        "g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
        f"-I{ROOT / 'include'}",
        str(TEST_CPP),
        str(ROOT / "src/kernel/KernelStructAccessor.cpp"),
        str(ROOT / "src/kernel/SampleStructGroups.cpp"),   # 第 25 轮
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
        m2 = re.search(r"\[kernel_struct_accessor_test\] checks=(\d+) fails=(\d+)", out)
        check(m2 is not None, "C++ 单测没有输出统计行")
        if m2:
            n_checks, n_fails = int(m2.group(1)), int(m2.group(2))
            print(f"[kernel_struct_accessor_test] checks={n_checks} fails={n_fails}")
            check(n_fails == 0, f"C++ 单测失败 {n_fails} 项")
            check(n_checks >= 151, f"C++ 断言数 {n_checks} < 151")

    print(f"[test_kernel_struct_accessor] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
