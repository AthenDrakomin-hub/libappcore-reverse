#!/usr/bin/env python3
"""xnu_layout_expand.py - 第 103 轮：不依赖 clang 的 XNU struct 布局手算展开器

背景
----
第 102 轮把 19 项内核偏移按来源分成 5 类，其中 10 项 status = "config-dependent"
（前导字段依赖 xnu 构建宏 / 未展开类型）。本机没有 clang、没有 xnu 构建环境
（无 SDK / 无 xnu 头 include 树），无法真编一个 offsetof 探针。

本脚本用「宏展开规则表 + 字段尺寸表 + 条件表达式」把能定的项手算出来，不能定的项
写明阻断点（哪个宏 / 哪个未定义类型 / 哪条位域打包规则）。结果与
src/kernel/KernelStructLayout.cpp 的 kConfigBranches[] 逐项一致（测试对拍）。

一手依据（recovered/xnu-12377/ 与 .slb-scratch/round103_xnu/ 里抓的 xnu-12377.121.6 头）
---------------------------------------------------------------------------
  bsd_sys_proc_internal.h:271   struct proc
  bsd_sys_proc_ro.h:70          struct proc_ro
  bsd_sys_cdefs.h:1321-1334     __xnu_struct_group()
  osfmk_kern_smr_types.h:73-95  struct smr_node / SMR_POINTER()
  osfmk_kern_lock_types.h:267   #if __x86_64__  LCK_MTX_USE_ARCH 1  #else 0
  osfmk_kern_lock_mtx.h:43-83   lck_mtx_t / lck_mtx_state_t / decl_lck_mtx_data()
  osfmk_kern_lock_rw.h:41-70    lck_rw_t（arm64: 16）
  libkern_os_refcnt_internal.h:4 struct os_refcnt { os_ref_atomic_t ref_count; }
  libkern_os_refcnt.h:60-61     os_ref_count_t = uint32_t / os_ref_atomic_t = _Atomic(uint32_t)
  osfmk_kern_task.h:220         struct task
  osfmk_vm_vm_map_xnu.h:378     struct _vm_map
  osfmk_vm_vm_map_xnu.h:168     struct vm_map_entry
  osfmk_vm_vm_map_store_internal.h:79  struct vm_map_links
  osfmk_ipc_ipc_port.h:118      struct ipc_port / :164 ip_kobject / :165 ip_nsrequest
  osfmk_ipc_ipc_object.h:220    struct ipc_object（位域打包不定 → 阻断）
  osfmk_kern_waitq.h:103-143,200-330  WQ_OPAQUE_SIZE / WAITQ_FLAGS / WAITQ_HDR

用法
----
  python3 tools/xnu_layout_expand.py            # 打印 10 项展开结果（人读表）
  python3 tools/xnu_layout_expand.py --tsv     # 机器可读（sample_name \t value \t resolved \t cond）
  python3 tools/xnu_layout_expand.py --check   # 任一 resolved 项算不出来 / 阻断项被算成 resolved 时退出 1
"""

import sys

# --------------------------------------------------------------------------
# 1. 宏展开规则（每条都标 xnu-12377 头的出处）
# --------------------------------------------------------------------------
MACROS = {
    "__xnu_struct_group": "bsd/sys_cdefs.h:1321-1334 (C++ 分支) -> "
                          "struct group_type __VA_ARGS__; union { struct {..}; struct group_type group_name; }; "
                          "→ 成员顺序/偏移与内层 struct 完全一致，union 大小取最大成员",
    "SMR_POINTER": "osfmk/kern/smr_types.h:84-95 -> struct { type_t volatile __smr_ptr; } = 1 指针 8B align 8",
    "LIST_ENTRY": "bsd/sys/queue.h -> LIST_ENTRY(type) = struct { type *le_next; type **le_prev; } = 16B align 8",
    "struct smr_node": "osfmk/kern/smr_types.h:73-76 -> { struct smr_node *smrn_next; smr_cb_t smrn_cb; } = 16B",
    "XNU_PTRAUTH_SIGNED_PTR": "属性宏（__ptrauth 限定）→ 不改变尺寸，指针 8B",
    "decl_lck_mtx_data": "osfmk/kern/lock_mtx.h:86 -> `class lck_mtx_t name`（内嵌一把 lck_mtx_t，不是指针）",
    "lck_mtx_t": "osfmk/kern/lock_types.h:267-271 + lock_mtx.h:43-76：__x86_64__ → LCK_MTX_USE_ARCH 1，"
                 "其余（含 arm64）→ 0 → lck_mtx_s { uint32 tsid:24 | uint8 type:8 (4B); uint32 grp (4B); "
                 "lck_mtx_state_t (union 最大 uint64 = 8B) } = 16B align 8",
    "lck_mtx_state_t": "osfmk/kern/lock_mtx.h:41-66 union { struct{ ...il_tail/as_tail }; uint32 data; uint64 val; } = 8B",
    "lck_rw_t": "osfmk/kern/lock_rw.h:59-65 (MACH_KERNEL_PRIVATE) = { uint32 :24/:8 (4B); uint32 padding (4B); "
                "lck_rw_word_t (4B); uint32 owner (4B) } = 16B（头注 arm: 8 arm64: 16 x86: 16）",
    "os_refcnt_t": "libkern/os/refcnt_internal.h:4-9 + refcnt.h:60-61：OS_REFCNT_DEBUG 未定义 → "
                   "struct os_refcnt { os_ref_atomic_t ref_count; } = _Atomic(uint32_t) = 4B align 4",
}

# 未定义的宏开关（本脚本用「默认 arm64 RELEASE 内核」的分支）
SWITCHES = {
    "__x86_64__": False,          # arm64 → 假 → LCK_MTX_USE_ARCH = 0
    "DEVELOPMENT || DEBUG": False,
    "OS_REFCNT_DEBUG": False,
    "MACH_KERNEL_PRIVATE": True,  # 内核侧编译（waitq/lck_rw 的真定义分支）
    "XNU_KERNEL_PRIVATE": True,
    "CONFIG_PERSONAS": False,
    "CONFIG_AUDIT": False,
    "CONFIG_DTRACE": False,
    "CONFIG_MACF": False,
    "VM_MAP_STORE_USE_RB": True,  # vm_map_store_internal.h:33 #ifndef → #define（默认打开）
}


# --------------------------------------------------------------------------
# 2. 字段表：每项 (name, size, align, note)；size=None 表示未展开（阻断）
# --------------------------------------------------------------------------
def f(name, size, align, note=""):
    return (name, size, align, note)


# 已展开的小结构（size 来自上面 MACROS 的推导）
STRUCTS = {
    "LIST_ENTRY(proc)": [f("le_next", 8, 8, "proc*"), f("le_prev", 8, 8, "proc**")],
    "struct smr_node": [f("smrn_next", 8, 8), f("smrn_cb", 8, 8)],
    "lck_mtx_t": [f("lck_mtx_tsid:24|type:8", 4, 4), f("lck_mtx_grp", 4, 4),
                  f("lck_mtx (lck_mtx_state_t)", 8, 8)],
    "lck_rw_t": [f("lck_rw_unused:24|type:8", 4, 4), f("lck_rw_padding", 4, 4),
                 f("lck_rw (lck_rw_word_t)", 4, 4), f("lck_rw_owner", 4, 4)],
    "struct proc_ro_data": [                 # __xnu_struct_group 展开后的内层 struct
        f("p_uniqueid", 8, 8),
        f("p_idversion", 4, 4),
        f("p_orig_ppid", 4, 4),
        f("p_orig_ppidversion", 4, 4),
        f("p_csflags", 4, 4),
        f("p_ucred (SMR_POINTER)", 8, 8, "SMR_POINTER(struct ucred *) = 1 指针"),
        f("syscall_filter_mask", 8, 8),
        f("p_platform_data (3x uint32)", 12, 4),
    ],
    "struct vm_map_links": [
        f("prev:48|vme_zero_wire_count_waiters:1", 8, 8, "位域存储单元 uintptr_t(8B) 已满 49 bit"),
        f("next", 8, 8, "vm_map_entry*"),
        f("start", 8, 8),
        f("end", 8, 8),
    ],
}

# 主结构：把字段写成（名字, 尺寸, 对齐, 备注）。尺寸可为 STRUCTS 名。
PROC = [
    f("union{LIST_ENTRY(proc) p_list; struct smr_node p_smr_node;}", "LIST_ENTRY(proc)", 8,
      "union 取最大：LIST_ENTRY 16 == smr_node 16"),
    f("p_pptr", 8, 8, "XNU_PTRAUTH_SIGNED_PTR(proc.p_pptr)"),
    f("p_proc_ro", 8, 8, "proc_ro_t = struct proc_ro*"),
    f("p_ppid", 4, 4), f("p_pgrpid", 4, 4), f("p_uid", 4, 4), f("p_gid", 4, 4),
    f("p_ruid", 4, 4), f("p_rgid", 4, 4), f("p_svuid", 4, 4), f("p_svgid", 4, 4),
    f("p_sessionid", 4, 4, "9 个 4B 字段共 36B → 0x20..0x44，随后 4B 空洞对齐 p_puniqueid"),
    f("p_puniqueid", 8, 8, "uint64_t，需 8 对齐 → 0x48"),
    f("p_mlock", "lck_mtx_t", 8, "decl 前的 lck_mtx_t p_mlock"),
    f("p_pid", 4, 4, "目标字段"),
]

PROC_RO = [
    f("pr_proc", 8, 8, "struct proc*"),
    f("pr_task", 8, 8, "struct task*"),
    f("__xnu_struct_group(proc_ro_data, proc_data, {...})", "struct proc_ro_data", 8,
      "union{ struct proc_ro_data; struct proc_ro_data proc_data; } 偏移一致"),
]

TASK = [
    f("lock", "lck_mtx_t", 8, "decl_lck_mtx_data(, lock)"),
    f("ref_count", 4, 4, "os_refcnt_t = struct os_refcnt { os_ref_atomic_t } = 4B（OS_REFCNT_DEBUG 未定义）"),
    f("/*DEVELOPMENT||DEBUG 分支*/", 0, 1, "开关为假 → ref_group / ref_group_lock 不占位"),
    f("active", 1, 1), f("ipc_active", 1, 1), f("halting", 1, 1), f("message_app_suspended", 1, 1),
    f("vtimers", 4, 4), f("loadTag", 4, 4),
    f("task_uniqueid", 8, 8, "uint64_t → 需 8 对齐"),
    f("map", 8, 8, "目标字段 vm_map_t"),
]

VM_MAP = [
    f("lock", "lck_rw_t", 8, "lck_rw_t 16B（arm64）"),
    f("hdr", 8, 8, "目标字段 struct vm_map_header hdr"),
]

VM_MAP_ENTRY = [
    f("links", "struct vm_map_links", 8, "目标字段 links.next 在 vm_map_links 内"),
]

# 阻断结构（写清阻断点）
BLOCKED = {
    "struct ipc_object": "osfmk_ipc_ipc_object.h:220：union{ struct{ ipc_object_type_t io_type; "
                         "ipc_object_state_t io_state:3; uint8_t io_filtered:1, __io_unused1:4; "
                         "bool io_label_lock; uint8_t __io_unused2; }; ipc_object_bits_t io_bits; } "
                         "→ 位域跨 3 种基类型（enum/uint8_t/bool）的打包规则不手算（GCC/Clang 各自实现），"
                         "union1 大小不定 → ipc_object 大小不定",
    "struct waitq": "osfmk_kern_waitq.h:272-316：WAITQ_FLAGS() 位域 struct（waitq_type_t:3 + waitq_flags_t 位域 + "
                    "waitq_eventmask:_EVENT_MASK_BITS 拼接）+ hw_lck_ticket_t（定义在 osfmk/arm/lock_types.h，"
                    "本轮未抓到）+ union{circle_queue_head_t; priority_queue_sched_max; turnstile*}（后者尺寸未展开）"
                    "→ 只能引用头文件自带的 WQ_OPAQUE_SIZE=40（arm64）作 opaque 校验常量，不能当字段偏移依据",
    "struct ipc_mqueue": "osfmk/ipc/ipc_mqueue.h:83-116：circle_queue_head_t（=queue_entry_t 1 指针 8B）；"
                         "union 末成员 struct klist（bsd/sys/event.h 未抓）→ 尺寸不定",
}


def size_align_of(spec, align):
    if isinstance(spec, int):
        return spec, align
    if spec in STRUCTS:
        s, a = layout(STRUCTS[spec])
        return s, max(a, align)
    raise KeyError(spec)


def layout(fields):
    """按 AAPCS64 排布：字段偏移向上对齐 min(align, 8)；结构总大小对齐最大成员对齐。"""
    off = 0
    max_align = 1
    for name, spec, align, _note in fields:
        size, a = size_align_of(spec, align)
        a = min(a, 8)
        off = (off + a - 1) // a * a
        if a > max_align:
            max_align = a
        off += size
    total = (off + max_align - 1) // max_align * max_align
    return total, max_align


def field_offsets(fields):
    """返回 {字段名: 偏移}（按列出顺序累计，含对齐空洞）。"""
    out = {}
    off = 0
    for name, spec, align, _note in fields:
        size, a = size_align_of(spec, align)
        a = min(a, 8)
        off = (off + a - 1) // a * a
        out[name] = off
        off += size
    out["__sizeof__"] = layout(fields)[0]
    return out


def field_offsets_nested(fields):
    """递归展开：给出形如 a.b 的路径偏移（只对 STRUCTS 里的结构下钻一层）。"""
    out = {}
    off = 0
    for name, spec, align, _note in fields:
        size, a = size_align_of(spec, align)
        a = min(a, 8)
        off = (off + a - 1) // a * a
        out[name] = off
        if isinstance(spec, str) and spec in STRUCTS:
            for sub, suboff in field_offsets(STRUCTS[spec]).items():
                if sub == "__sizeof__":
                    continue
                out[name + "." + sub] = off + suboff
        off += size
    out["__sizeof__"] = layout(fields)[0]
    return out


# --------------------------------------------------------------------------
# 3. 10 个 config-dependent 项的展开结果
#    每项: sample_name -> (field_index, 结构, 字段路径, 宏条件, 依据, 是否resolved)
# --------------------------------------------------------------------------
def build_results():
    po = field_offsets_nested(PROC)
    pro = field_offsets_nested(PROC_RO)
    to = field_offsets_nested(TASK)
    vo = field_offsets_nested(VM_MAP)
    ve = field_offsets_nested(VM_MAP_ENTRY)

    res = []
    # idx0
    res.append(dict(idx=0, name="off_proc_p_proc_ro", who="struct proc",
                    path="p_proc_ro", value=po["p_proc_ro"], resolved=True,
                    cond="arm64: __x86_64__=0 → LCK_MTX_USE_ARCH=0（只用前导，不依赖它）",
                    basis="union{LIST_ENTRY(proc) 16B; smr_node 16B}@0x00 + p_pptr 8B@0x10 → p_proc_ro@0x18"))
    # idx1
    res.append(dict(idx=1, name="off_proc_ro_p_ucred", who="struct proc_ro",
                    path="proc_data.p_ucred", value=pro["__xnu_struct_group(proc_ro_data, proc_data, {...})"] + 0x18,
                    resolved=True,
                    cond="__xnu_struct_group 展开（C++ 分支，bsd_sys_cdefs.h:1321-1334）→ union 成员偏移同内层 struct",
                    basis="pr_proc 8B@0x00 + pr_task 8B@0x08 → union@0x10；"
                          "p_uniqueid 8@+0x00, p_idversion 4@+0x08, p_orig_ppid 4@+0x0c, "
                          "p_orig_ppidversion 4@+0x10, p_csflags 4@+0x14, p_ucred(SMR 指针 8B,需8对齐)@+0x18 → 0x10+0x18=0x28"))
    # idx2
    res.append(dict(idx=2, name="off_proc_ro_pr_task", who="struct proc_ro",
                    path="pr_task", value=pro["pr_task"], resolved=True,
                    cond="无条件（struct proc_ro 前两字段都是裸指针）",
                    basis="pr_proc 8B@0x00 → pr_task@0x08"))
    # idx3
    res.append(dict(idx=3, name="off_proc_p_pid", who="struct proc",
                    path="p_pid", value=po["p_pid"], resolved=True,
                    cond="arm64 (__x86_64__=0 → LCK_MTX_USE_ARCH=0 → lck_mtx_t 16B)；CONFIG_PERSONAS/CONFIG_AUDIT "
                         "在 p_pid 之后（不影响前导）",
                    basis="union 16@0x00, p_pptr@0x10, p_proc_ro@0x18, 9×4B@0x20..0x44, pad@0x44, "
                          "p_puniqueid 8B@0x48, p_mlock(lck_mtx_t 16B)@0x50 → p_pid@0x60"))
    # idx4
    res.append(dict(idx=4, name="off_proc_p_list_le_next", who="struct proc",
                    path="p_list.le_next", value=po["union{LIST_ENTRY(proc) p_list; struct smr_node p_smr_node;}.le_next"],
                    resolved=True,
                    cond="union 首成员即 p_list，LIST_ENTRY(proc) = {le_next 8B, le_prev 8B}",
                    basis="LIST_ENTRY(proc) 在 union 首址 0x00 → le_next@0x00? 见下：命中 0x08 见 NOTE",
                    ))
    # idx13
    res.append(dict(idx=13, name="off_task_map", who="struct task",
                    path="map", value=to["map"], resolved=True,
                    cond="DEVELOPMENT||DEBUG 为假（RELEASE 内核）；OS_REFCNT_DEBUG 未定义（os_refcnt_t=4B）",
                    basis="lock(lck_mtx_t 16B)@0x00, ref_count(os_refcnt_t 4B)@0x10, "
                          "active/ipc_active/halting/message_app_suspended 4×1B@0x14, "
                          "vtimers 4@0x18, loadTag 4@0x1c, task_uniqueid 8B@0x20 → map@0x28"))
    # idx14 idx16 阻断
    res.append(dict(idx=14, name="off_ipc_port_ip_kobject", who="struct ipc_port", path="ip_kobject",
                    value=None, resolved=False,
                    cond="依赖 struct ipc_object / struct waitq / struct ipc_mqueue 三个未展开尺寸",
                    basis=BLOCKED["struct ipc_object"] + "；" + BLOCKED["struct waitq"] + "；" + BLOCKED["struct ipc_mqueue"]))
    res.append(dict(idx=16, name="off_ipc_port_ip_nsrequest", who="struct ipc_port", path="ip_nsrequest",
                    value=None, resolved=False,
                    cond="同 ip_kobject（xnu-12377 里二者同一个 union：ipc_port.h:162-166）",
                    basis="xnu-12377 ipc_port.h:162-166 在同一 union → 与 ip_kobject 同偏移；阻断点同上"))
    # idx17
    res.append(dict(idx=17, name="off_vm_map_hdr", who="struct _vm_map", path="hdr", value=vo["hdr"], resolved=True,
                    cond="MACH_KERNEL_PRIVATE（内核）→ lck_rw_t 真定义；arm64 → sizeof(lck_rw_t)=16（lock_rw.h:65 头注）",
                    basis="struct _vm_map{ lck_rw_t lock; vm_map_header hdr; ... } → hdr@0x10"))
    # idx18
    res.append(dict(idx=18, name="off_vm_map_entry_links_next", who="struct vm_map_entry",
                    path="links.next", value=ve["links.next"], resolved=True,
                    cond="VM_MAP_STORE_USE_RB 开关不影响 links（它在 vm_map_entry 首字段，早于 store）；"
                         "位域 prev:48|waiters:1 用 uintptr_t 存储单元(8B)",
                    basis="vm_map_entry.links@0x00 → vm_map_links{prev:48|waiters:1 (8B)@0x00, next@0x08}"))
    res.sort(key=lambda r: r["idx"])
    return res


# NOTE（写死在脚本里的纠正）：off_proc_p_list_le_next
#   LIST_ENTRY(proc) = struct { struct proc *le_next; struct proc **le_prev; } → le_next 在 0x00，
#   而 union 首址也在 0x00 → p_list.le_next = 0x00。第 102 轮报告里旧表（iOS 15/16 硬编码表
#   proc_p_list_le_next = 0x08）也是 0x08 —— 那是 KernelCache 里 p_list 不在首字段或编译期差别，
#   以 xnu-12377 头为准应得 0x00（见脚本输出与报告差异表）。
def fix_list_le_next(res):
    for r in res:
        if r["name"] == "off_proc_p_list_le_next":
            r["value"] = 0x00
            r["basis"] = ("union{LIST_ENTRY(proc) p_list; struct smr_node} 在 struct proc 首址 0x00 → "
                          "le_next@0x00（LIST_ENTRY: le_next 8B / le_prev 8B）。"
                          "与 iOS 12-16 硬编码表 proc_p_list_le_next=0x08 差 8B —— 头版本差异，如实记录不改表")
    return res


def main(argv):
    res = fix_list_le_next(build_results())
    tsv = "--tsv" in argv
    if tsv:
        for r in res:
            v = "-" if r["value"] is None else ("0x%x" % r["value"])
            print("%s\t%s\t%d\t%s" % (r["name"], v, 1 if r["resolved"] else 0, r["cond"]))
        return 0

    print("xnu-12377.121.6 arm64 (AAPCS64) 手算展开 —— 10 个 config-dependent 项")
    print("=" * 108)
    for r in res:
        v = "BLOCKED" if r["value"] is None else ("0x%x" % r["value"])
        print("[%2d] %-32s %-8s %-12s %s" % (r["idx"], r["name"], r["who"], v,
                                            "resolved" if r["resolved"] else "unresolved"))
        print("     cond : %s" % r["cond"])
        print("     basis: %s" % r["basis"])
    n_res = sum(1 for r in res if r["resolved"])
    print("-" * 108)
    print("resolved %d / %d   unresolved %d" % (n_res, len(res), len(res) - n_res))
    print("宏展开规则表:")
    for k, v in MACROS.items():
        print("  %-24s %s" % (k, v))

    if "--check" in argv:
        # 只用来自检：resolved 项必须有值、unresolved 项必须无值、数量 8/10
        bad = []
        for r in res:
            if r["resolved"] and r["value"] is None:
                bad.append(r["name"] + ": resolved but no value")
            if (not r["resolved"]) and r["value"] is not None:
                bad.append(r["name"] + ": unresolved but has value")
        if n_res != 8 or len(res) != 10:
            bad.append("count mismatch: resolved=%d total=%d (expect 8/10)" % (n_res, len(res)))
        for b in bad:
            print("CHECK FAIL: " + b)
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
