#!/usr/bin/env python3
"""test_ucred_stealer_accessor.py — 第 21 轮：KernelUcredStealer 迁到 kernel::KernelStructAccessor 对拍

做五件事：
  1. 头文件开关：SetUseAccessor / UseAccessor / use_accessor_ 已声明，构造函数初始化 true
  2. 源文件：include "kernel/KernelStructAccessor.h"；6 个函数（FindCurrentProc / Steal /
     BackupUcred / RestoreUcred / PatchUID / PatchGroups）都有 `if (use_accessor_)` 分支，
     且每个分支都构造 `kernel::KernelStructAccessor acc(km, offsets)`
  3. 旧路径保留可回滚：6 处「旧路径（SetUseAccessor(false) 时回滚使用）」注释 +
     旧直读 km->Read/km->Write + offsets-> 仍在（备份/回滚不丢）
  4. Steal 的 accessor 分支有 `UsableFieldCount() == 0` 拒绝（0 偏移不读）；
     PatchGroups 走 SetUcredGroups(ucred, groups, 16)
  5. 编译 + 运行 tests/ucred_stealer_accessor_test.cpp（断言数 >= 48，fails == 0）

运行: python3 tests/test_ucred_stealer_accessor.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".slb-scratch"
SCRATCH.mkdir(exist_ok=True)
TEST_CPP = ROOT / "tests/ucred_stealer_accessor_test.cpp"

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


def func_body(src, name):
    """截取 functions::<name>(...) { ... } 的函数体（按大括号配平）。"""
    m = re.search(r"KernelUcredStealer::" + re.escape(name) + r"\s*\(", src)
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


FUNCS = ["FindCurrentProc", "Steal", "BackupUcred", "RestoreUcred", "PatchUID", "PatchGroups",
         # 第 33 轮：cr_label 两个 perpolicy 指针（消费 SetLabelSandbox / SetLabelAMFI）
         "BackupLabel", "PatchLabel", "RestoreLabel"]


def free_func_body(src, name):
    """截取自由函数（可带 inline / bool / int 返回）的函数体（按大括号配平）。"""
    m = re.search(r"^(?:inline\s+)?(?:bool|int|void|uint64_t|const\s+\w+\*?)\s+" +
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
    h = read("include/permissions/KernelUcredStealer.h")
    cpp = read("src/permissions/KernelUcredStealer.cpp")
    acc_h = read("include/kernel/KernelStructAccessor.h")
    acc_cpp = read("src/kernel/KernelStructAccessor.cpp")

    # ---- 1. 头文件开关 ----
    check("void SetUseAccessor(bool on)" in h, "KernelUcredStealer.h 缺 SetUseAccessor")
    check("bool UseAccessor() const" in h, "KernelUcredStealer.h 缺 UseAccessor")
    check("bool use_accessor_;" in h, "KernelUcredStealer.h 缺 use_accessor_ 成员")
    check("第 21 轮" in h, "KernelUcredStealer.h 缺第 21 轮注释")
    m = re.search(r"KernelUcredStealer::KernelUcredStealer\(\)\s*:\s*([^{]*)\{", cpp, re.S)
    check(m is not None, "找不到 KernelUcredStealer 构造函数初始化列表")
    if m:
        check("use_accessor_(true)" in m.group(1),
              f"构造函数未初始化 use_accessor_(true): {m.group(1)!r}")

    # ---- 2. include + 6 个函数的 accessor 分支 ----
    check('#include "kernel/KernelStructAccessor.h"' in cpp,
          'KernelUcredStealer.cpp 未 include "kernel/KernelStructAccessor.h"')

    for fn in FUNCS:
        b = func_body(cpp, fn)
        check(b != "", f"找不到 KernelUcredStealer::{fn}")
        if not b:
            continue
        check("if (use_accessor_)" in b, f"{fn} 缺 `if (use_accessor_)` 分支")
        check("kernel::KernelStructAccessor acc(km, offsets)" in b,
              f"{fn} 的 accessor 分支未构造 `kernel::KernelStructAccessor acc(km, offsets)`")
        check("// 旧路径（SetUseAccessor(false) 时回滚使用" in b,
              f"{fn} 未保留 `// 旧路径（SetUseAccessor(false) 时回滚使用…）` 分支")

    # ---- 3. 旧路径仍在（回滚不丢） ----
    for old_pat in (
        "km->Read<uint32_t>(proc + offsets->ProcPid())",
        "km->Read<uint64_t>(proc + offsets->ProcListNext())",
        "km->Read<uint64_t>(proc + offsets->ProcProcRO())",
        "km->Read<uint64_t>(proc_ro + offsets->ProcROUcred())",
        "km->Write(ucred + offsets->UcredGroups(), groups, sizeof(groups))",
    ):
        check(old_pat in cpp, f"旧直读路径丢失: {old_pat}")
    # 第 60 轮：ucred 4 个 id 字段的旧路径直读/直写收口到偏移 getter 表 + ReadUcredIdRaw / WriteUcredIdRaw
    for raw_pat in (
        "ReadUcredIdRaw(km, offsets, ucred, ids)",
        "WriteUcredIdRaw(km, offsets, ucred, ids)",
        "WriteUcredIdRaw(km, offsets, ucred, zeros)",
    ):
        check(raw_pat in cpp, f"第 60 轮旧路径收口丢失: {raw_pat}")
    # 反向：旧的 4 行直调已清零
    check("km->Read<uint32_t>(ucred + offsets->UcredUID())" not in cpp,
          "第 60 轮：ucred id 旧直读仍在（应已收口到 ReadUcredIdRaw）")
    check("km->Write<uint32_t>(ucred + offsets->UcredUID()," not in cpp,
          "第 60 轮：ucred id 旧直写仍在（应已收口到 WriteUcredIdRaw）")
    n_legacy = cpp.count("// 旧路径（SetUseAccessor(false) 时回滚使用")
    check(n_legacy == 9, f"回滚注释数应为 9（第 33 轮 +3=label 三函数），实际 {n_legacy}")

    # ---- 4. Steal 的 0 偏移拒绝 + PatchGroups 走 SetUcredGroups ----
    sb = func_body(cpp, "Steal")
    check("UsableFieldCount() == 0" in sb, "Steal 缺 UsableFieldCount()==0 拒绝")
    check("acc.ProcProcRO(proc, &proc_ro)" in sb, "Steal 的 accessor 分支未用 acc.ProcProcRO")
    check("acc.ProcROUcred(proc_ro, &ucred)" in sb, "Steal 的 accessor 分支未用 acc.ProcROUcred")
    pg = func_body(cpp, "PatchGroups")
    check("acc.SetUcredGroups(ucred, groups, 16)" in pg, "PatchGroups 未走 SetUcredGroups(ucred, groups, 16)")
    # 第 43 轮：ucred 4 个 id 字段（UID/RUID/SVUID/GID）的 getter/setter 收口到
    #           kUcredIdFields 字段表 + BackupUcredIdFields / WriteUcredIdFields 共享骨架
    bu = func_body(cpp, "BackupUcred")
    check("BackupUcredIdFields(acc, ucred, ids)" in bu,
          "BackupUcred 未走 BackupUcredIdFields 共享骨架（第 43 轮）")
    for slot, var in ((0, "orig_uid_"), (1, "orig_ruid_"), (2, "orig_svuid_"), (3, "orig_gid_")):
        check(f"{var} = ids[{slot}];" in bu,
              f"BackupUcred 未把 ids[{slot}] 写回 {var}（第 43 轮）")
    pu = func_body(cpp, "PatchUID")
    check("WriteUcredIdFields(acc, ucred, zeros)" in pu,
          "PatchUID 未走 WriteUcredIdFields 共享骨架（第 43 轮）")
    check("const uint32_t zeros[4] = {0, 0, 0, 0};" in pu,
          "PatchUID 的 zeros 未初始化为 4 个 0（第 43 轮）")
    check("acc.WriteU32(ucred, offsets->UcredRUID(), 0)" not in pu,
          "PatchUID 仍残留 offsets->UcredRUID() 外取偏移写法")
    check("acc.WriteU32(ucred, offsets->UcredSVUID(), 0)" not in pu,
          "PatchUID 仍残留 offsets->UcredSVUID() 外取偏移写法")
    ru = func_body(cpp, "RestoreUcred")
    check("WriteUcredIdFields(acc, ucred, ids)" in ru,
          "RestoreUcred 未走 WriteUcredIdFields 共享骨架（第 43 轮）")
    check("const uint32_t ids[4] = {orig_uid_, orig_ruid_, orig_svuid_, orig_gid_};" in ru,
          "RestoreUcred 的 ids 未取 4 个备份值（第 43 轮）")
    # 第 43 轮：kUcredIdFields 字段表（4 项 getter + 4 项 setter）+ 两个共享骨架
    check("struct UcredIdField {" in cpp, "KernelUcredStealer.cpp 缺 UcredIdField 结构体（第 43 轮）")
    check("const UcredIdField kUcredIdFields[4] = {" in cpp,
          "KernelUcredStealer.cpp 缺 kUcredIdFields[4] 字段表（第 43 轮）")
    for g in ("UcredUID", "UcredRUID", "UcredSVUID", "UcredGID"):
        check(f"&kernel::KernelStructAccessor::{g}," in cpp,
              f"kUcredIdFields 缺 getter {g}（第 43 轮）")
    for s in ("SetUcredUID", "SetUcredSVUID", "SetUcredRUID", "SetUcredGID"):
        check(f"&kernel::KernelStructAccessor::{s}" in cpp,
              f"kUcredIdFields 缺 setter {s}（第 43 轮）")
    bk = free_func_body(cpp, "BackupUcredIdFields")
    check(bk != "", "找不到 BackupUcredIdFields 共享骨架（第 43 轮）")
    if bk:
        check("ucred == 0" in bk, "BackupUcredIdFields 缺 ucred == 0 守卫（第 43 轮）")
        check("for (int i = 0; i < 4; i++)" in bk,
              "BackupUcredIdFields 未按 4 项循环（第 43 轮）")
        check("kUcredIdFields[i].get" in bk,
              "BackupUcredIdFields 未走 kUcredIdFields[i].get（第 43 轮）")
        check("io[i] = v;" in bk, "BackupUcredIdFields 读成功才覆写 io[i]（第 43 轮）")
        check("return n;" in bk, "BackupUcredIdFields 未返回成功个数（第 43 轮）")
    wr = free_func_body(cpp, "WriteUcredIdFields")
    check(wr != "", "找不到 WriteUcredIdFields 共享骨架（第 43 轮）")
    if wr:
        check("ucred == 0" in wr, "WriteUcredIdFields 缺 ucred == 0 守卫（第 43 轮）")
        check("for (int i = 0; i < 4; i++)" in wr,
              "WriteUcredIdFields 未按 4 项循环（第 43 轮）")
        check("kUcredIdFields[i].set" in wr,
              "WriteUcredIdFields 未走 kUcredIdFields[i].set（第 43 轮）")
        check("&& ok" in wr, "WriteUcredIdFields 未把 4 个 setter 的结果累积进 ok（第 43 轮）")

    # ---- 4b. 第 33 轮：KernelUcredStealer 消费 label setter ----
    bh = read("include/permissions/KernelUcredStealer.h")
    check("void BackupLabel(kernel::IKernelMemory* km, uint64_t ucred," in bh,
          "KernelUcredStealer.h 缺 BackupLabel 声明（第 33 轮）")
    check("void PatchLabel(kernel::IKernelMemory* km, uint64_t ucred," in bh,
          "KernelUcredStealer.h 缺 PatchLabel 声明（第 33 轮）")
    check("void RestoreLabel(kernel::IKernelMemory* km, uint64_t ucred," in bh,
          "KernelUcredStealer.h 缺 RestoreLabel 声明（第 33 轮）")
    check("uint64_t OrigLabelSandbox() const" in bh, "缺 OrigLabelSandbox 访问器")
    check("uint64_t OrigLabelAMFI() const" in bh, "缺 OrigLabelAMFI 访问器")
    check("bool LabelBacked() const" in bh, "缺 LabelBacked 访问器")
    check("uint64_t orig_label_sandbox_;" in bh, "缺 orig_label_sandbox_ 成员")
    check("uint64_t orig_label_amfi_;" in bh, "缺 orig_label_amfi_ 成员")
    check("bool label_backed_;" in bh, "缺 label_backed_ 成员")
    check("orig_label_sandbox_(0)" in m.group(1) if m else False,
          "构造函数未初始化 orig_label_sandbox_(0)")
    check("orig_label_amfi_(0)" in m.group(1) if m else False,
          "构造函数未初始化 orig_label_amfi_(0)")
    check("label_backed_(false)" in m.group(1) if m else False,
          "构造函数未初始化 label_backed_(false)")

    bl = func_body(cpp, "BackupLabel")
    check("BackupLabelFields(acc, ucred, labels)" in bl,
          "BackupLabel 未走 BackupLabelFields 共享骨架（第 46 轮）")
    check("uint64_t labels[2] = {orig_label_sandbox_, orig_label_amfi_};" in bl,
          "BackupLabel 缺 labels[2] 初值（第 46 轮）")
    check("orig_label_sandbox_ = labels[0];" in bl and "orig_label_amfi_ = labels[1];" in bl,
          "BackupLabel 未回写 labels[0..1]（第 46 轮）")
    check("label_backed_ = n > 0;" in bl,
          "BackupLabel 未把 label_backed_ 置为 (成功个数 > 0)（第 46 轮）")
    # 第 60 轮：BackupLabel 旧路径收口到 ReadLabelRaw + labels[0..1] 回写
    check("ReadLabelRaw(km, offsets, ucred, labels)" in bl,
          "BackupLabel 未走 ReadLabelRaw 共享骨架（第 60 轮）")
    check("orig_label_sandbox_ = labels[0];" in bl and "orig_label_amfi_ = labels[1];" in bl,
          "BackupLabel 旧路径未回写 labels[0..1]（第 60 轮）")

    pl = func_body(cpp, "PatchLabel")
    check("WriteLabelFields(acc, ucred, labels)" in pl,
          "PatchLabel 未走 WriteLabelFields 共享骨架（第 46 轮）")
    check("const uint64_t labels[2] = {sandbox_label, amfi_label};" in pl,
          "PatchLabel 缺 labels[2] 初值（第 46 轮）")
    # 第 60 轮：PatchLabel 旧路径收口到 WriteLabelRaw
    check("WriteLabelRaw(km, offsets, ucred, labels)" in pl,
          "PatchLabel 未走 WriteLabelRaw 共享骨架（第 60 轮）")
    check(pl.count("const uint64_t labels[2] = {sandbox_label, amfi_label};") == 2,
          "PatchLabel 的 labels[2] 应在 accessor 与旧路径各一处（第 60 轮）")

    rl = func_body(cpp, "RestoreLabel")
    check("if (!label_backed_)" in rl, "RestoreLabel 缺未备份跳过判断")
    check("WriteLabelFields(acc, ucred, labels)" in rl,
          "RestoreLabel 未走 WriteLabelFields 共享骨架（第 46 轮）")
    check("const uint64_t labels[2] = {orig_label_sandbox_, orig_label_amfi_};" in rl,
          "RestoreLabel 缺 labels[2] 初值（第 46 轮）")
    # 第 60 轮：RestoreLabel 旧路径收口到 WriteLabelRaw
    check("WriteLabelRaw(km, offsets, ucred, labels)" in rl,
          "RestoreLabel 未走 WriteLabelRaw 共享骨架（第 60 轮）")
    check(rl.count("const uint64_t labels[2] = {orig_label_sandbox_, orig_label_amfi_};") == 2,
          "RestoreLabel 的 labels[2] 应在 accessor 与旧路径各一处（第 60 轮）")

    # ---- 4b2. 第 46 轮：kUcredLabelFields 字段表（2 项 getter + 2 项 setter）+ 两个共享骨架 ----
    check("struct UcredLabelField {" in cpp,
          "KernelUcredStealer.cpp 缺 UcredLabelField 结构（第 46 轮）")
    check("const UcredLabelField kUcredLabelFields[2] = {" in cpp,
          "KernelUcredStealer.cpp 缺 kUcredLabelFields[2] 字段表（第 46 轮）")
    for g in ("UcredLabelSandbox", "UcredLabelAMFI"):
        check(f"&kernel::KernelStructAccessor::{g}," in cpp,
              f"kUcredLabelFields 缺 getter {g}（第 46 轮）")
    for s in ("SetLabelSandbox", "SetLabelAMFI"):
        check(f"&kernel::KernelStructAccessor::{s}" in cpp,
              f"kUcredLabelFields 缺 setter {s}（第 46 轮）")
    lb = free_func_body(cpp, "BackupLabelFields")
    check(lb != "", "找不到 BackupLabelFields 共享骨架（第 46 轮）")
    if lb:
        check("ucred == 0" in lb, "BackupLabelFields 缺 ucred == 0 守卫（第 46 轮）")
        check("for (int i = 0; i < 2; i++)" in lb,
              "BackupLabelFields 未按 2 项循环（第 46 轮）")
        check("kUcredLabelFields[i].get" in lb,
              "BackupLabelFields 未走 kUcredLabelFields[i].get（第 46 轮）")
        check("io[i] = v;" in lb, "BackupLabelFields 读成功才覆写 io[i]（第 46 轮）")
        check("return n;" in lb, "BackupLabelFields 未返回成功个数（第 46 轮）")
    lw = free_func_body(cpp, "WriteLabelFields")
    check(lw != "", "找不到 WriteLabelFields 共享骨架（第 46 轮）")
    if lw:
        check("ucred == 0" in lw, "WriteLabelFields 缺 ucred == 0 守卫（第 46 轮）")
        check("for (int i = 0; i < 2; i++)" in lw,
              "WriteLabelFields 未按 2 项循环（第 46 轮）")
        check("kUcredLabelFields[i].set" in lw,
              "WriteLabelFields 未走 kUcredLabelFields[i].set（第 46 轮）")
        check("&& ok" in lw, "WriteLabelFields 未把 2 个 setter 的结果累积进 ok（第 46 轮）")
    # 反向：三个 accessor 分支里不得再出现手写 acc.UcredLabel* / acc.SetLabel*
    for fn in ("BackupLabel", "PatchLabel", "RestoreLabel"):
        b = func_body(cpp, fn)
        check("acc.UcredLabelSandbox(" not in b and "acc.UcredLabelAMFI(" not in b and
              "acc.SetLabelSandbox(" not in b and "acc.SetLabelAMFI(" not in b,
              f"{fn} 仍手写 label getter/setter 调用（应走表驱动，第 46 轮）")

    # ---- 4c. 第 35 轮：Steal 的 patch_label_ 开关（默认关） ----
    check("void SetPatchLabel(bool on)" in bh, "KernelUcredStealer.h 缺 SetPatchLabel（第 35 轮）")
    check("bool PatchLabelOn() const" in bh, "KernelUcredStealer.h 缺 PatchLabelOn（第 35 轮）")
    check("bool patch_label_;" in bh, "KernelUcredStealer.h 缺 patch_label_ 成员（第 35 轮）")
    check("第 35 轮" in bh, "KernelUcredStealer.h 缺第 35 轮注释")
    check("patch_label_(false)" in m.group(1) if m else False,
          "构造函数未初始化 patch_label_(false)")
    sb35 = func_body(cpp, "Steal")
    check(sb35.count("if (patch_label_)") == 2,
          f"Steal 的 accessor 分支与旧路径应各有一处 if (patch_label_)，实际 {sb35.count('if (patch_label_)')}")
    check(sb35.count("PatchLabel(km, ucred, offsets, 0, 0);") == 2,
          f"Steal 应各有一处 PatchLabel(km, ucred, offsets, 0, 0)，实际 {sb35.count('PatchLabel(km, ucred, offsets, 0, 0);')}")

    # 第 26 轮的 label setter 现在有了消费方（此前只有 KernelStructAccessor 内部测试）
    check("SetLabelSandbox" in acc_h and "KernelStructAccessor::SetLabelSandbox(" in acc_cpp,
          "KernelStructAccessor 的 SetLabelSandbox 丢失")
    check("SetLabelAMFI" in acc_h and "KernelStructAccessor::SetLabelAMFI(" in acc_cpp,
          "KernelStructAccessor 的 SetLabelAMFI 丢失")

    # KernelStructAccessor 新增 SetUcredGroups（第 21 轮）+ SetUcredRUID/SVUID（第 23 轮）
    check("SetUcredGroups" in acc_h, "KernelStructAccessor.h 缺 SetUcredGroups")
    check("KernelStructAccessor::SetUcredGroups(" in acc_cpp,
          "KernelStructAccessor.cpp 缺 SetUcredGroups 实现")
    for setter in ("SetUcredRUID", "SetUcredSVUID"):
        check(setter in acc_h, f"KernelStructAccessor.h 缺 {setter}")
        check(f"KernelStructAccessor::{setter}(" in acc_cpp,
              f"KernelStructAccessor.cpp 缺 {setter} 实现")

    # ---- 5. 编译 + 运行 C++ 单测 ----
    check(TEST_CPP.exists(), "tests/ucred_stealer_accessor_test.cpp 不存在")
    if TEST_CPP.exists():
        t = read("tests/ucred_stealer_accessor_test.cpp")
        check("[ucred_stealer_accessor_test] checks=" in t, "C++ 单测缺统计行")
        check("SetUseAccessor(false)" in t, "C++ 单测缺回滚开关断言")
        check("w.km.read_calls == 0" in t, "C++ 单测缺「0 偏移不下发读请求」断言")
        check("第 33 轮：消费 label setter" in t, "C++ 单测缺第 33 轮 label 段")
        check("st.BackupLabel(&w.km, U, &w.off)" in t, "C++ 单测缺 BackupLabel 调用")
        check("st.PatchLabel(&w.km, U, &w.off," in t, "C++ 单测缺 PatchLabel 调用")
        check("st.RestoreLabel(&w.km, U, &w.off)" in t, "C++ 单测缺 RestoreLabel 调用")
        check("uint64_t GetU64(uint64_t addr) const" in t, "C++ 单测的 MockKernelMemory 缺 GetU64")
        check("st3.LabelBacked()" in t or "st3.LabelBacked()" in t, "C++ 单测缺空指针用例")
        check("第 35 轮：Steal 的 patch_label_ 开关" in t, "C++ 单测缺第 35 轮 label 开关段")
        check("st2.SetPatchLabel(true)" in t, "C++ 单测缺 SetPatchLabel(true) 调用")
        check("st.PatchLabelOn()" in t and "!st.PatchLabelOn()" in t, "C++ 单测缺 PatchLabelOn 默认关断言")

        exe = SCRATCH / "ucred_stealer_accessor_test"
        cmd = [
            "g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
            f"-I{ROOT / 'include'}",
            str(TEST_CPP),
            str(ROOT / "src/permissions/KernelUcredStealer.cpp"),
            str(ROOT / "src/permissions/SecuritydFirstPath.cpp"),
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
            m2 = re.search(r"\[ucred_stealer_accessor_test\] checks=(\d+) fails=(\d+)", out)
            check(m2 is not None, "C++ 单测没有输出统计行")
            if m2:
                n_checks, n_fails = int(m2.group(1)), int(m2.group(2))
                print(f"[ucred_stealer_accessor_test] checks={n_checks} fails={n_fails}")
                check(n_fails == 0, f"C++ 单测失败 {n_fails} 项")
                check(n_checks >= 89, f"C++ 断言数 {n_checks} < 89")

    print(f"[test_ucred_stealer_accessor] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
