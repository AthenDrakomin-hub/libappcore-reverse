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
  osfmk_ipc_ipc_object.h:220    struct ipc_object（第 104 轮已展开，见下）
  osfmk_kern_waitq.h:103-143,200-330  WQ_OPAQUE_SIZE / WAITQ_FLAGS / WAITQ_HDR

第 104 轮补抓的头（recovered/xnu-12377/round104/）
-----------------------------------------------------------
  osfmk/ipc/ipc_types.h:219          ipc_object_type_t = __enum_decl(..., uint8_t, ...)
  osfmk/kern/ticket_lock.h:116-131   hw_lck_ticket_t（union，uint32_t lck_value → 4B）
  osfmk/kern/priority_queue.h:271    struct priority_queue_sched_max（循环队列，指针 8B）
  osfmk/kern/mpsc_queue.h:50-56      struct mpsc_queue_chain（1 指针 8B）
  bsd/sys/event.h:375                SLIST_HEAD(klist, knote) → struct klist { struct knote *slh_first; } = 8B
  osfmk/arm/lock.h                   deprecated stub（hw_lck_ticket_t 不在 osfmk/arm/lock_types.h，
                                     在 osfmk/kern/ticket_lock.h:116-131；该路径 404）
  本地 gcc 13.3.0 探针：.slb-scratch/round104_layout_probe.c
      gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 round104_layout_probe.c -o round104_layout_probe
      → sizeof(ipc_object)=16 align8 / sizeof(waitq)=32 align16 / sizeof(ipc_mqueue)=32 /
        offsetof(ipc_port, ip_kobject)=0x58 = offsetof(ipc_port, ip_nsrequest)（同一 union）
      （WQ_OPAQUE_ALIGN 宏来自 osfmk/kern/waitq.h：#define WQ_OPAQUE_ALIGN 16，arm64 下 align 16）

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
    # ---- 第 104 轮：ipc_port 前导链（ipc_object / waitq / ipc_mqueue）----
    "struct ipc_object": [                     # osfmk_ipc_ipc_object.h:220-249
        f("io_bits (union{struct{io_type; io_state:3|io_filtered:1|__io_unused1:4}; io_bits})",
          4, 4, "io_type = ipc_object_type_t = __enum_decl(...,uint8_t) 1B; 位域 3+1+4 共用 1B; "
                "io_label_lock bool 1B; __io_unused2 1B → 4B；io_bits = natural_t 4B → union 4B"),
        f("io_references (os_ref_atomic_t)", 4, 4, "= _Atomic(uint32_t) 4B（同 os_refcnt_t）"),
        f("iol_pointer (union{iol_pointer; iol_value; iol_service; ...})", 8, 8,
          "6 个成员全为 8B 指针/unsigned long → union 8B align 8"),
    ],
    "hw_lck_ticket_t": [                       # osfmk_kern_ticket_lock.h:116-131
        f("lck_value (union{struct; uint32_t})", 4, 4,
          "union{ struct{ uint8 lck_type; uint8 lck_valid:1|lck_is_pv:1|lck_unused:6; "
          "union{struct{uint8 cticket;uint8 nticket;}; uint16 tcurnext;} }; uint32_t lck_value; } = 4B align 4"),
    ],
    "struct waitq": [                          # osfmk_kern_waitq.h:272-283 WAITQ_HDR + :305-308 struct waitq
        f("WAITQ_FLAGS (waitq_type:3|waitq_fifo:1|waitq_preposted:1|waitq_eventmask:27)", 4, 4,
          "arm64 waitq_flags_t=uint32_t → 位域存储单元 4B（waitq_type 由 waitq_type_t=uint32 定义，可放同一单元）"),
        f("waitq_interlock (hw_lck_ticket_t)", 4, 4, "4B"),
        f("waitq_padding[sizeof(waitq_flags_t)-sizeof(hw_lck_ticket_t)]", 0, 1,
          "4 - 4 = 0 → 0 长度数组，不占偏移（GCC 探针 offsetof(waitq_queue)=0x08 证实）"),
        f("waitq_queue (union{circle_queue_head_t; priority_queue_sched_max; turnstile*})", 8, 8,
          "circle_queue_head_t = struct{queue_entry_t head} 1 指针 8B；priority_queue_sched_max "
          "= struct{pq_root} 1 指针 8B（priority_queue.h:271）→ 8B"),
        f("waitq_links (union{circle_queue_head_t; waitq_link_list_t; void*; mpsc_queue_chain})", 8, 8,
          "waitq_link_list_t / mpsc_queue_chain = 1 指针 8B（mpsc_queue.h:50-56）→ 8B"),
    ],
    "struct klist": [                           # bsd_sys_event.h:375 SLIST_HEAD(klist, knote)
        f("slh_first", 8, 8, "SLIST_HEAD(klist, knote) → struct klist { struct knote *slh_first; } "
                             "（bsd/sys/queue.h:242-249 SLIST_HEAD 宏）"),
    ],
    "struct ipc_mqueue": [                      # osfmk_ipc_ipc_mqueue.h:83-116
        f("imq_messages (circle_queue_head_t)", 8, 8, "1 指针 8B"),
        f("imq_seqno (mach_port_seqno_t)", 4, 4, "uint32"),
        f("imq_receiver_name (mach_port_name_t)", 4, 4, "uint32"),
        f("imq_msgcount", 2, 2, "uint16"),
        f("imq_qlimit", 2, 2, "uint16"),
        f("imq_context", 4, 4, "uint32（注释：填 32-bit padding gap）"),
        f("imq_klist (union{struct klist; knote*; turnstile*; thread_t; thread_t})", 8, 8,
          "struct klist = 8B；其余 4 个成员都是 8B 指针 → union 8B"),
    ],
}

# 第 104 轮：ipc_port 只展开到 ip_kobject / ip_nsrequest 为止（前导 5 段）
IPC_PORT_PREFIX = [
    f("ip_object", "struct ipc_object", 8, "16B align 8（ipc_port.h:119）"),
    f("ip_waitq (union{WAITQ_FLAGS(ip_waitq,...); struct waitq})", "struct waitq", 16,
      "union = max(WAITQ_FLAGS 4B, struct waitq 32B) = 32B align 16（waitq.h:305 "
      "__attribute__((aligned(WQ_OPAQUE_ALIGN)))，WQ_OPAQUE_ALIGN=16）"),
    f("ip_messages (struct ipc_mqueue)", "struct ipc_mqueue", 8, "32B align 8（ipc_port.h:151）"),
    f("ip_receiver (union{ip_receiver; ip_destination; ip_timestamp})", 8, 8,
      "3 个 8B 成员 → 8B（ipc_port.h:157-161）"),
    f("ip_kobject (union{uintptr_t ip_kobject; struct ipc_port* ip_nsrequest})", 8, 8,
      "目标字段（ipc_port.h:163-166，同一 union → ip_nsrequest 同偏移）"),
]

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

# 第 104 轮：原先 3 个「阻断结构」已用补抓的 xnu-12377 头 + 本地 gcc 探针全部展开（不再阻断）
RESOLVED_104 = {
    "struct ipc_object": "osfmk_ipc_ipc_object.h:220-249：union1 4B（io_type=ipc_object_type_t=__enum_decl(...,uint8_t) "
                         "1B；io_state:3|io_filtered:1|__io_unused1:4 共用 1B；io_label_lock bool 1B；__io_unused2 1B；"
                         "io_bits natural_t 4B）→ union 4B；io_references os_ref_atomic_t 4B @0x04；"
                         "iol_pointer union 8B @0x08 → sizeof=16 align 8",
    "struct waitq": "osfmk_kern_waitq.h:272-283 WAITQ_HDR + :305-308 struct waitq（aligned(WQ_OPAQUE_ALIGN)=16）："
                    "WAITQ_FLAGS 4B（arm64 waitq_flags_t=uint32 → 位域存储单元 4B）@0x00；"
                    "hw_lck_ticket_t 4B @0x04（osfmk/kern/ticket_lock.h:116-131，不是 osfmk/arm/lock_types.h，"
                    "该路径 404）；waitq_padding[4-4]=0 长度数组 @0x08 不占位；"
                    "union{circle_queue_head_t; priority_queue_sched_max; turnstile*} 8B @0x08；"
                    "union{circle_queue_head_t; waitq_link_list_t; void*; mpsc_queue_chain} 8B @0x10 → 24B 向上对齐 16 → 32B",
    "struct ipc_mqueue": "osfmk/ipc/ipc_mqueue.h:83-116：imq_messages 8B@0x00；imq_seqno 4B@0x08；imq_receiver_name 4B@0x0c；"
                         "imq_msgcount 2B@0x10；imq_qlimit 2B@0x12；imq_context 4B@0x14；"
                         "union{struct klist; 4×指针} 8B@0x18 → sizeof=32 align 8；"
                         "struct klist = SLIST_HEAD(klist, knote)（bsd/sys/event.h:375 + bsd/sys/queue.h:242-249）"
                         "= struct { struct knote *slh_first; } = 8B",
}

# 结构级 __attribute__((aligned(N)))：struct waitq 带 aligned(WQ_OPAQUE_ALIGN)=16（waitq.h:305-308）
STRUCT_ALIGNMENTS = {
    "struct waitq": 16,
}


def size_align_of(spec, align):
    if isinstance(spec, int):
        return spec, align
    if spec in STRUCTS:
        s, a = layout(STRUCTS[spec])
        a = max(a, STRUCT_ALIGNMENTS.get(spec, 1))
        s = (s + a - 1) // a * a          # 结构总大小也要向上对齐到 aligned(N)
        return s, max(a, align)
    raise KeyError(spec)


def layout(fields):
    """按 AAPCS64 排布：字段偏移向上对齐 min(align, 16)；结构总大小对齐最大成员对齐。
    第 104 轮：上限从 8 提到 16 —— struct waitq 带 __attribute__((aligned(WQ_OPAQUE_ALIGN)))、
    WQ_OPAQUE_ALIGN=16（waitq.h），→ sizeof(waitq) 由 24 变 32（gcc 探针实测 sizeof=32 align=16）。"""
    off = 0
    max_align = 1
    for name, spec, align, _note in fields:
        size, a = size_align_of(spec, align)
        a = min(a, 16)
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
        a = min(a, 16)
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
        a = min(a, 16)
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
    # idx14 / idx16：第 104 轮展开 ipc_port 前导链（ipc_object -> waitq union -> ipc_mqueue -> receiver union）
    ip_off = field_offsets_nested(IPC_PORT_PREFIX)
    kobj = ip_off["ip_kobject (union{uintptr_t ip_kobject; struct ipc_port* ip_nsrequest})"]
    res.append(dict(idx=14, name="off_ipc_port_ip_kobject", who="struct ipc_port", path="ip_kobject",
                    value=kobj, resolved=True,
                    cond="arm64 RELEASE（__x86_64__=0；MACH_KERNEL_PRIVATE=1；WQ_OPAQUE_ALIGN=16）："
                         "ipc_object 16B align8 → ip_waitq union 32B align16 → ipc_mqueue 32B → ip_receiver union 8B",
                    basis="ipc_port.h:119-166 前导：ip_object 16B@0x00 + "
                          "union{WAITQ_FLAGS; struct waitq} 32B align16@0x10 + ip_messages 32B@0x30 + "
                          "ip_receiver union 8B@0x50 → ip_kobject@0x58。"
                          "分结构：" + RESOLVED_104["struct ipc_object"] + "；" +
                          RESOLVED_104["struct waitq"] + "；" + RESOLVED_104["struct ipc_mqueue"] +
                          "。gcc 13.3.0 探针 .slb-scratch/round104_layout_probe.c offsetof(ipc_port,ip_kobject)=0x58"))
    res.append(dict(idx=16, name="off_ipc_port_ip_nsrequest", who="struct ipc_port", path="ip_nsrequest",
                    value=kobj, resolved=True,
                    cond="同 ip_kobject（xnu-12377 ipc_port.h:163-166 同一 union：uintptr_t ip_kobject / "
                         "struct ipc_port* ip_nsrequest）",
                    basis="ipc_port.h:163-166 union 两成员同址 → ip_nsrequest@0x58 == ip_kobject@0x58；"
                          "前导链同一：ipc_object 16B + waitq 32B（hw_lck_ticket_t 4B @ticket_lock.h:116-131、"
                          "struct klist 8B @bsd/sys/event.h:375）+ ipc_mqueue 32B + ip_receiver 8B；"
                          "gcc 探针实测 offsetof(ipc_port,ip_nsrequest)=0x58"))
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
        # 只用来自检：resolved 项必须有值、unresolved 项必须无值、第 104 轮起数量 10/10
        bad = []
        for r in res:
            if r["resolved"] and r["value"] is None:
                bad.append(r["name"] + ": resolved but no value")
            if (not r["resolved"]) and r["value"] is not None:
                bad.append(r["name"] + ": unresolved but has value")
        if n_res != 10 or len(res) != 10:
            bad.append("count mismatch: resolved=%d total=%d (expect 10/10)" % (n_res, len(res)))
        for b in bad:
            print("CHECK FAIL: " + b)
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
