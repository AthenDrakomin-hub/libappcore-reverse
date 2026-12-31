#!/usr/bin/env python3
"""test_ucred_stealer_raw_paths.py — 第 60 轮：KernelUcredStealer 旧路径偏移读写收口对拍

做五件事：
  1. 断言匿名命名空间里 kUcredIdOffsetGetters[4] / kUcredLabelOffsetGetters[2] 偏移 getter 表
     的字段序 == 第 43 / 46 轮 accessor 字段表 kUcredIdFields[4] / kUcredLabelFields[2] 的字段序
  2. 断言 ReadUcredIdRaw / WriteUcredIdRaw / ReadLabelRaw / WriteLabelRaw 四个 helper 的形态
  3. 断言 6 个函数旧路径（SetUseAccessor(false) 回滚用）全部改走 helper：
       BackupUcred → ReadUcredIdRaw + ids[0..3] 回写
       RestoreUcred → WriteUcredIdRaw（ids 取 4 个备份值）
       PatchUID → WriteUcredIdRaw（zeros）→
       BackupLabel → ReadLabelRaw + labels[0..1] 回写
       PatchLabel / RestoreLabel → WriteLabelRaw
  4. 反向断言：全文件 km->Read/Write<uint32_t>(ucred / <uint64_t>(ucred 直调已清零
     （proc / proc_ro 旧路径仍保留：ProcPid / ProcListNext / ProcProcRO / ProcROUcred / UcredGroups）
  5. Linux 探针：抽两张偏移 getter 表 + 4 个 helper 原文，自写 kernel::IKernelMemory /
     kernel::IOffsetProvider 最小 stub 真编译真跑，验证读/写地址序列与值、顺序 4 项 / 2 项

该文件依赖 <mach/mach.h> 等，Linux 上无法整体编译，故主体为源码级静态对拍 + 片段探针。

运行: python3 tests/test_ucred_stealer_raw_paths.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/permissions/KernelUcredStealer.cpp"
HEADER = ROOT / "include/permissions/KernelUcredStealer.h"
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
    """截 `... sig ... { ... }` 的花括号体（按嵌套深度配对）。"""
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
    """从 sig 起截到配对的花括号结束（含签名与函数体）。"""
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


def block_from(src, start_marker, end_marker):
    i = src.find(start_marker)
    if i < 0:
        return None
    j = src.find(end_marker, i)
    if j < 0:
        return None
    return src[i:j + len(end_marker)]


def main():
    src = CPP.read_text(encoding="utf-8")
    code = strip_comments(src)

    # ---------- 0. 前提 ----------
    check(CPP.exists(), "KernelUcredStealer.cpp 存在")
    check('#include "permissions/KernelUcredStealer.h"' in code,
          "仍 include permissions/KernelUcredStealer.h")
    check('#include "kernel/KernelStructAccessor.h"' in code,
          "仍 include kernel/KernelStructAccessor.h")
    check("namespace permissions {" in code, "仍 namespace permissions")

    # ---------- 1. 偏移 getter 表形态与字段序 ----------
    check("struct UcredIdOffsetGetter {" in code, "缺 UcredIdOffsetGetter 结构（第 60 轮）")
    check("uint32_t (kernel::IOffsetProvider::*get)() const;" in code,
          "UcredIdOffsetGetter 的成员指针类型应为 `uint32_t (kernel::IOffsetProvider::*get)() const`")
    check("const UcredIdOffsetGetter kUcredIdOffsetGetters[4] = {" in code,
          "缺 kUcredIdOffsetGetters[4] 表（第 60 轮）")
    check("struct UcredLabelOffsetGetter {" in code, "缺 UcredLabelOffsetGetter 结构（第 60 轮）")
    check("const UcredLabelOffsetGetter kUcredLabelOffsetGetters[2] = {" in code,
          "缺 kUcredLabelOffsetGetters[2] 表（第 60 轮）")

    id_tbl = block_from(code, "const UcredIdOffsetGetter kUcredIdOffsetGetters[4] = {", "};")
    check(id_tbl is not None, "能切出 kUcredIdOffsetGetters 表")
    if id_tbl:
        got = re.findall(r"&kernel::IOffsetProvider::(\w+)", id_tbl)
        check(got == ["UcredUID", "UcredRUID", "UcredSVUID", "UcredGID"],
              f"kUcredIdOffsetGetters 字段序应为 UcredUID/UcredRUID/UcredSVUID/UcredGID，实际 {got}")

    lab_tbl = block_from(code, "const UcredLabelOffsetGetter kUcredLabelOffsetGetters[2] = {", "};")
    check(lab_tbl is not None, "能切出 kUcredLabelOffsetGetters 表")
    if lab_tbl:
        got = re.findall(r"&kernel::IOffsetProvider::(\w+)", lab_tbl)
        check(got == ["LabelSandbox", "LabelAMFI"],
              f"kUcredLabelOffsetGetters 字段序应为 LabelSandbox/LabelAMFI，实际 {got}")

    # 字段序 == 第 43 / 46 轮 accessor 字段表
    acc_id = block_from(code, "const UcredIdField kUcredIdFields[4] = {", "};")
    check(acc_id is not None, "能切出 kUcredIdFields 表（第 43 轮）")
    if acc_id and id_tbl:
        acc_got = re.findall(r"&kernel::KernelStructAccessor::(Ucred\w+),", acc_id)
        raw_got = re.findall(r"&kernel::IOffsetProvider::(\w+)", id_tbl)
        check(acc_got == raw_got,
              f"id 字段表序不一致：accessor={acc_got} vs offset={raw_got}")
    acc_lab = block_from(code, "const UcredLabelField kUcredLabelFields[2] = {", "};")
    check(acc_lab is not None, "能切出 kUcredLabelFields 表（第 46 轮）")
    if acc_lab and lab_tbl:
        acc_got = re.findall(r"&kernel::KernelStructAccessor::(\w+),", acc_lab)
        # accessor 侧为 UcredLabelSandbox / UcredLabelAMFI，offset 侧为 LabelSandbox / LabelAMFI
        norm = [g.replace("UcredLabel", "Label") for g in acc_got]
        raw_got = re.findall(r"&kernel::IOffsetProvider::(\w+)", lab_tbl)
        check(norm == raw_got, f"label 字段表序不一致：accessor={norm} vs offset={raw_got}")

    # 表都在匿名命名空间内（第一个 } // namespace 之前；位置在原文 src 上比）
    i_ns_end = src.find("} // namespace")
    check(i_ns_end > 0, "能找到匿名命名空间结束 } // namespace")
    for t in ("const UcredIdOffsetGetter kUcredIdOffsetGetters[4]",
              "const UcredLabelOffsetGetter kUcredLabelOffsetGetters[2]"):
        i = src.find(t)
        check(0 < i < i_ns_end, f"{t} 应在匿名命名空间内")

    # ---------- 2. 四个 helper 形态 ----------
    ru = func_body(code, "void ReadUcredIdRaw(kernel::IKernelMemory* km, kernel::IOffsetProvider* offsets,")
    check(ru is not None, "ReadUcredIdRaw 定义存在")
    if ru:
        check("for (int i = 0; i < 4; i++)" in ru, "ReadUcredIdRaw 未按 4 项循环")
        check("io[i] = km->Read<uint32_t>(ucred + (offsets->*(kUcredIdOffsetGetters[i].get))());" in ru,
              "ReadUcredIdRaw 未走 km->Read<uint32_t> + 偏移 getter 表")
        check("ucred == 0" not in ru, "ReadUcredIdRaw 不应加 ucred==0 守卫（旧路径原本不判）")
    wu = func_body(code, "void WriteUcredIdRaw(kernel::IKernelMemory* km, kernel::IOffsetProvider* offsets,")
    check(wu is not None, "WriteUcredIdRaw 定义存在")
    if wu:
        check("for (int i = 0; i < 4; i++)" in wu, "WriteUcredIdRaw 未按 4 项循环")
        check("km->Write<uint32_t>(ucred + (offsets->*(kUcredIdOffsetGetters[i].get))(), in[i]);" in wu,
              "WriteUcredIdRaw 未走 km->Write<uint32_t> + 偏移 getter 表")
        check("ucred == 0" not in wu, "WriteUcredIdRaw 不应加 ucred==0 守卫（旧路径原本不判）")
    rl = func_body(code, "void ReadLabelRaw(kernel::IKernelMemory* km, kernel::IOffsetProvider* offsets,")
    check(rl is not None, "ReadLabelRaw 定义存在")
    if rl:
        check("for (int i = 0; i < 2; i++)" in rl, "ReadLabelRaw 未按 2 项循环")
        check("io[i] = km->Read<uint64_t>(ucred + (offsets->*(kUcredLabelOffsetGetters[i].get))());" in rl,
              "ReadLabelRaw 未走 km->Read<uint64_t> + 偏移 getter 表")
    wl = func_body(code, "void WriteLabelRaw(kernel::IKernelMemory* km, kernel::IOffsetProvider* offsets,")
    check(wl is not None, "WriteLabelRaw 定义存在")
    if wl:
        check("for (int i = 0; i < 2; i++)" in wl, "WriteLabelRaw 未按 2 项循环")
        check("km->Write<uint64_t>(ucred + (offsets->*(kUcredLabelOffsetGetters[i].get))(), in[i]);" in wl,
              "WriteLabelRaw 未走 km->Write<uint64_t> + 偏移 getter 表")

    for h in ("void ReadUcredIdRaw(", "void WriteUcredIdRaw(", "void ReadLabelRaw(", "void WriteLabelRaw("):
        i = src.find(h)
        check(0 < i < i_ns_end, f"{h} 应在匿名命名空间内")

    # ---------- 3. 6 个函数的旧路径 ----------
    bu = func_body(code, "KernelUcredStealer::BackupUcred")
    check(bu is not None, "BackupUcred 存在")
    if bu:
        check("ReadUcredIdRaw(km, offsets, ucred, ids)" in bu,
              "BackupUcred 旧路径未走 ReadUcredIdRaw")
        check("uint32_t ids[4] = {0, 0, 0, 0};" in bu,
              "BackupUcred 旧路径缺 ids[4] 零初始化")
        for slot, var in ((0, "orig_uid_"), (1, "orig_ruid_"), (2, "orig_svuid_"), (3, "orig_gid_")):
            check(f"{var} = ids[{slot}];" in bu,
                  f"BackupUcred 旧路径未回写 {var} = ids[{slot}]（第 60 轮）")

    ru2 = func_body(code, "KernelUcredStealer::RestoreUcred")
    check(ru2 is not None, "RestoreUcred 存在")
    if ru2:
        check("WriteUcredIdRaw(km, offsets, ucred, ids)" in ru2,
              "RestoreUcred 旧路径未走 WriteUcredIdRaw")
        check(ru2.count("const uint32_t ids[4] = {orig_uid_, orig_ruid_, orig_svuid_, orig_gid_};") == 2,
              "RestoreUcred 的 ids[4] 应在 accessor 与旧路径各一处（第 60 轮）")

    pu = func_body(code, "KernelUcredStealer::PatchUID")
    check(pu is not None, "PatchUID 存在")
    if pu:
        check("WriteUcredIdRaw(km, offsets, ucred, zeros)" in pu,
              "PatchUID 旧路径未走 WriteUcredIdRaw")
        check(pu.count("const uint32_t zeros[4] = {0, 0, 0, 0};") == 2,
              "PatchUID 的 zeros[4] 应在 accessor 与旧路径各一处（第 60 轮）")

    bl = func_body(code, "KernelUcredStealer::BackupLabel")
    check(bl is not None, "BackupLabel 存在")
    if bl:
        check("ReadLabelRaw(km, offsets, ucred, labels)" in bl,
              "BackupLabel 旧路径未走 ReadLabelRaw")
        check("uint64_t labels[2] = {0, 0};" in bl,
              "BackupLabel 旧路径缺 labels[2] 零初始化")
        check("orig_label_sandbox_ = labels[0];" in bl and "orig_label_amfi_ = labels[1];" in bl,
              "BackupLabel 旧路径未回写 labels[0..1]")
        check("label_backed_ = true;" in bl, "BackupLabel 旧路径缺 label_backed_ = true")

    pl = func_body(code, "KernelUcredStealer::PatchLabel")
    check(pl is not None, "PatchLabel 存在")
    if pl:
        check("WriteLabelRaw(km, offsets, ucred, labels)" in pl,
              "PatchLabel 旧路径未走 WriteLabelRaw")
        check(pl.count("const uint64_t labels[2] = {sandbox_label, amfi_label};") == 2,
              "PatchLabel 的 labels[2] 应在 accessor 与旧路径各一处（第 60 轮）")

    rlab = func_body(code, "KernelUcredStealer::RestoreLabel")
    check(rlab is not None, "RestoreLabel 存在")
    if rlab:
        check("WriteLabelRaw(km, offsets, ucred, labels)" in rlab,
              "RestoreLabel 旧路径未走 WriteLabelRaw")
        check(rlab.count("const uint64_t labels[2] = {orig_label_sandbox_, orig_label_amfi_};") == 2,
              "RestoreLabel 的 labels[2] 应在 accessor 与旧路径各一处（第 60 轮）")

    # ---- 3b. 6 个函数的「旧路径」注释仍在（在原文 src 上查，code 已剥注释） ----
    for fn in ("BackupUcred", "RestoreUcred", "PatchUID", "BackupLabel", "PatchLabel", "RestoreLabel"):
        b = func_body(src, f"KernelUcredStealer::{fn}")
        check(b is not None and "// 旧路径（SetUseAccessor(false) 时回滚使用" in b,
              f"{fn} 未保留旧路径注释")

    # ---------- 4. 反向断言 ----------
    # 刨掉 4 个 helper 本体后，全文件不应再有 ucred 的 km->Read/Write 直调
    stripped = code
    for sig in ("void ReadUcredIdRaw(", "void WriteUcredIdRaw(",
                "void ReadLabelRaw(", "void WriteLabelRaw("):
        blk = func_full(code, sig)
        check(blk is not None, f"能切出 {sig.split('(')[0]} 全文")
        if blk:
            stripped = stripped.replace(blk, "")
    for pat in ("km->Read<uint32_t>(ucred", "km->Write<uint32_t>(ucred",
                "km->Read<uint64_t>(ucred", "km->Write<uint64_t>(ucred"):
        check(pat not in stripped, f"helper 外仍残留 ucred 旧直调: {pat}")
    for pat in ("offsets->UcredUID()", "offsets->UcredRUID()", "offsets->UcredSVUID()",
                "offsets->UcredGID()", "offsets->LabelSandbox()", "offsets->LabelAMFI()"):
        check(pat not in code, f"旧偏移直取仍残留: {pat}")
    # 未收口的旧路径仍在（proc / proc_ro / groups）
    for keep in ("km->Read<uint32_t>(proc + offsets->ProcPid())",
                 "km->Read<uint64_t>(proc + offsets->ProcListNext())",
                 "km->Read<uint64_t>(proc + offsets->ProcProcRO())",
                 "km->Read<uint64_t>(proc_ro + offsets->ProcROUcred())",
                 "km->Write(ucred + offsets->UcredGroups(), groups, sizeof(groups))"):
        check(keep in code, f"未收口旧路径丢失: {keep}")
    # 计数：每个 helper 各 1 定义 + 调用（Read 1 / Write 2 / Read 1 / Write 2）
    check(code.count("ReadUcredIdRaw(") == 2,
          f"ReadUcredIdRaw( 计数应为 2（1 定义 + 1 调用），实际 {code.count('ReadUcredIdRaw(')}")
    check(code.count("WriteUcredIdRaw(") == 3,
          f"WriteUcredIdRaw( 计数应为 3（1 定义 + 2 调用），实际 {code.count('WriteUcredIdRaw(')}")
    check(code.count("ReadLabelRaw(") == 2,
          f"ReadLabelRaw( 计数应为 2（1 定义 + 1 调用），实际 {code.count('ReadLabelRaw(')}")
    check(code.count("WriteLabelRaw(") == 3,
          f"WriteLabelRaw( 计数应为 3（1 定义 + 2 调用），实际 {code.count('WriteLabelRaw(')}")

    # ---------- 5. Linux 探针 ----------
    if ru and wu and rl and wl and id_tbl and lab_tbl:
        probe = SCRATCH / "ucred_stealer_raw_paths_probe.cpp"
        SCRATCH.mkdir(parents=True, exist_ok=True)
        # 抽出两张表 + 4 个 helper 原文（去掉头注释，保留代码本体）
        id_struct_tbl = block_from(code, "struct UcredIdOffsetGetter {", "};")
        lab_struct_tbl = block_from(code, "struct UcredLabelOffsetGetter {", "};")
        # 两张 struct 与其后表分别抽：struct 块 + 表块
        id_tbl_blocks = (id_struct_tbl or "") + "\n" + (id_tbl or "")
        lab_tbl_blocks = (lab_struct_tbl or "") + "\n" + (lab_tbl or "")
        helpers = "\n\n".join([
            func_full(code, "void ReadUcredIdRaw("),
            func_full(code, "void WriteUcredIdRaw("),
            func_full(code, "void ReadLabelRaw("),
            func_full(code, "void WriteLabelRaw("),
        ])
        probe_src = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstddef>
#include <sys/types.h>

namespace kernel {

// 最小 stub：只保留 helper 用到的那部分（Read<T>/Write<T> 模板 + 虚 Read/Write）
class IKernelMemory {
public:
    virtual ~IKernelMemory() = default;
    virtual ssize_t Read(uint64_t addr, void* buf, size_t len) = 0;
    virtual ssize_t Write(uint64_t addr, const void* buf, size_t len) = 0;

    template<typename T>
    T Read(uint64_t addr) {
        T val{};
        Read(addr, &val, sizeof(T));
        return val;
    }
    template<typename T>
    void Write(uint64_t addr, const T& val) {
        Write(addr, &val, sizeof(T));
    }
};

class IOffsetProvider {
public:
    virtual ~IOffsetProvider() = default;
    virtual uint32_t UcredUID() const = 0;
    virtual uint32_t UcredRUID() const = 0;
    virtual uint32_t UcredSVUID() const = 0;
    virtual uint32_t UcredGID() const = 0;
    virtual uint32_t LabelSandbox() const = 0;
    virtual uint32_t LabelAMFI() const = 0;
};

} // namespace kernel

struct Rec { int kind; uint64_t addr; uint64_t val; };
static Rec g_rec[32];
static int g_rec_n = 0;

class FakeKm : public kernel::IKernelMemory {
public:
    ssize_t Read(uint64_t addr, void* buf, size_t len) override {
        if (g_rec_n < 32) g_rec[g_rec_n++] = Rec{0, addr, (uint64_t)len};
        uint64_t v = (addr * 3ULL + 7ULL);
        if (len == 4) {
            uint32_t w = (uint32_t)v;
            memcpy(buf, &w, 4);
        } else {
            memcpy(buf, &v, 8);
        }
        return (ssize_t)len;
    }
    ssize_t Write(uint64_t addr, const void* buf, size_t len) override {
        uint64_t v = 0;
        memcpy(&v, buf, len < 8 ? len : 8);
        if (g_rec_n < 32) g_rec[g_rec_n++] = Rec{1, addr, v};
        return (ssize_t)len;
    }
};

class FakeOffsets : public kernel::IOffsetProvider {
public:
    uint32_t UcredUID() const override { return 0x18; }
    uint32_t UcredRUID() const override { return 0x1c; }
    uint32_t UcredSVUID() const override { return 0x20; }
    uint32_t UcredGID() const override { return 0x24; }
    uint32_t LabelSandbox() const override { return 0x78; }
    uint32_t LabelAMFI() const override { return 0x80; }
};

''' + id_tbl_blocks + "\n\n" + lab_tbl_blocks + "\n\n" + helpers + r'''

static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}
static void reset(void) { g_rec_n = 0; }

int main(void) {
    FakeKm km;
    FakeOffsets off;
    const uint64_t ucred = 0xfffffff000000000ULL;

    // ---- ReadUcredIdRaw：4 项、按 UcredUID/RUID/SVUID/GID 序、只读 4 字节 ----
    uint32_t ids[4] = {0, 0, 0, 0};
    reset();
    ReadUcredIdRaw(&km, &off, ucred, ids);
    chk(g_rec_n == 4, "ReadUcredIdRaw 读 4 次");
    {
        const uint64_t exp_off[4] = {0x18, 0x1c, 0x20, 0x24};
        for (int i = 0; i < 4 && i < g_rec_n; i++) {
            chk(g_rec[i].kind == 0, "ReadUcredIdRaw 是读");
            chk(g_rec[i].addr == ucred + exp_off[i], "ReadUcredIdRaw 地址 == ucred + 偏移");
            chk(g_rec[i].val == 4, "ReadUcredIdRaw 读 4 字节");
            uint32_t expect = (uint32_t)((ucred + exp_off[i]) * 3ULL + 7ULL);
            chk(ids[i] == expect, "ReadUcredIdRaw io[i] == 读回值");
        }
    }

    // ---- WriteUcredIdRaw：4 项、按同一序、值照传 ----
    const uint32_t in[4] = {11, 22, 33, 44};
    reset();
    WriteUcredIdRaw(&km, &off, ucred, in);
    chk(g_rec_n == 4, "WriteUcredIdRaw 写 4 次");
    {
        const uint64_t exp_off[4] = {0x18, 0x1c, 0x20, 0x24};
        for (int i = 0; i < 4 && i < g_rec_n; i++) {
            chk(g_rec[i].kind == 1, "WriteUcredIdRaw 是写");
            chk(g_rec[i].addr == ucred + exp_off[i], "WriteUcredIdRaw 地址 == ucred + 偏移");
            chk(g_rec[i].val == in[i], "WriteUcredIdRaw 值 == in[i]");
        }
    }

    // ---- zeros 场景（PatchUID 旧路径）----
    const uint32_t zeros[4] = {0, 0, 0, 0};
    reset();
    WriteUcredIdRaw(&km, &off, ucred, zeros);
    chk(g_rec_n == 4, "WriteUcredIdRaw(zeros) 写 4 次");
    for (int i = 0; i < 4 && i < g_rec_n; i++)
        chk(g_rec[i].val == 0, "WriteUcredIdRaw(zeros) 值全 0");

    // ---- ReadLabelRaw：2 项、8 字节 ----
    uint64_t labels[2] = {0, 0};
    reset();
    ReadLabelRaw(&km, &off, ucred, labels);
    chk(g_rec_n == 2, "ReadLabelRaw 读 2 次");
    {
        const uint64_t exp_off[2] = {0x78, 0x80};
        for (int i = 0; i < 2 && i < g_rec_n; i++) {
            chk(g_rec[i].kind == 0, "ReadLabelRaw 是读");
            chk(g_rec[i].addr == ucred + exp_off[i], "ReadLabelRaw 地址 == ucred + 偏移");
            chk(g_rec[i].val == 8, "ReadLabelRaw 读 8 字节");
            uint64_t expect = (ucred + exp_off[i]) * 3ULL + 7ULL;
            chk(labels[i] == expect, "ReadLabelRaw io[i] == 读回值");
        }
    }

    // ---- WriteLabelRaw：2 项 ----
    const uint64_t lab_in[2] = {0x1111222233334444ULL, 0x5555666677778888ULL};
    reset();
    WriteLabelRaw(&km, &off, ucred, lab_in);
    chk(g_rec_n == 2, "WriteLabelRaw 写 2 次");
    {
        const uint64_t exp_off[2] = {0x78, 0x80};
        for (int i = 0; i < 2 && i < g_rec_n; i++) {
            chk(g_rec[i].kind == 1, "WriteLabelRaw 是写");
            chk(g_rec[i].addr == ucred + exp_off[i], "WriteLabelRaw 地址 == ucred + 偏移");
            chk(g_rec[i].val == lab_in[i], "WriteLabelRaw 值 == in[i]");
        }
    }

    // ---- 旧路径不判 ucred==0：ucred=0 也照调（与原语义一致：不短路）----
    uint32_t ids2[4] = {0, 0, 0, 0};
    reset();
    ReadUcredIdRaw(&km, &off, 0, ids2);
    chk(g_rec_n == 4, "ucred==0 时 ReadUcredIdRaw 仍照读 4 次（旧路径原本不判）");

    printf("ucred_stealer_raw_paths_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "ucred_stealer_raw_paths_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            str(probe), "-o", str(exe)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译通过（rc={r.returncode}）\n{r.stderr[:800]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check("ucred_stealer_raw_paths_probe OK" in rr.stdout,
                  f"探针运行 OK（out={rr.stdout[-400:]}）")
            check("PROBE-FAIL" not in rr.stdout,
                  f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check(rr.returncode == 0, f"探针退出码 0（实际 {rr.returncode}）")
    else:
        check(False, "helper/表 抽取失败，探针未执行")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("RESULT: FAIL")
        for f in fails:
            print(" -", f)
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
