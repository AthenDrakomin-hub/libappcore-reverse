// KernelStructLayout.cpp - 第 102 轮：XNU struct 布局反推 19 个内核结构偏移（候选 + 原因码）
//
// 依据：apple-oss-distributions/xnu main 分支（xnu-12377.121.6，2026-12-31 抓取）
//   落盘 recovered/xnu-12377/*.h，逐文件 SHA256 见 recovered/xnu-12377/SOURCE.md。
//   arm64 (AAPCS64) 布局规则：字段偏移向上对齐到 min(align, 8)，结构总大小向上对齐到最大成员对齐。
//
// 结论（19 项）：
//   candidate 5            ucred: cr_uid / cr_ruid / cr_svuid / cr_gid / cr_groups
//   direct 1               task.itk_space（libxpf 同义字典项，第 101 轮，不走布局反推）
//   index-not-in-header 2  label.l_perpolicy[sandbox] / [amfi]（数组下标在头文件里无名字映射）
//   field-not-in-header 1  ipc_port.ip_rights（头里只有 ip_srights / ip_sorights，无 ip_rights）
//   config-dependent 10    proc / proc_ro / task / ipc_port / vm_map / vm_map_entry 的前导字段依赖
//                           xnu 构建宏（lck_mtx_t / SMR_POINTER / __xnu_struct_group /
//                           XNU_PTRAUTH_SIGNED_PTR / CONFIG_PERSONAS / CONFIG_AUDIT /
//                           CONFIG_DTRACE / CONFIG_MACF / DEVELOPMENT 等），本地无 xnu 构建环境
//                           （无 clang、无 SDK）不能展开 → 不猜。
//
// 候选值都不写进 IOffsetProvider：必须有 kernelcache 锚点校验才算 verified（VerifiedCount）；
//   本机没有 iOS kernelcache 样本，且 libxpf 的 7 个 kernelStruct.* 锚点里没有 ucred 字段
//   → verified = 0，运行时仍走 libxpf（第 100/101 轮链路）。
#include "kernel/KernelStructLayout.h"

#include <cstring>

namespace kernel {

// ============================================================================
// 19 条布局依据（顺序 == UserOffsetStore::OffsetNames == XpfOffsetField）
// ============================================================================
static const KernelStructLayout::FieldSource kFieldSources[KernelStructLayout::kFieldSourceCount] = {
    {"off_proc_p_proc_ro", "proc", "p_proc_ro",
     "recovered/xnu-12377/bsd_sys_proc_internal.h:277", "config-dependent",
     "struct proc 前导为 union{ LIST_ENTRY(proc) p_list; ... } + 多组锁/引用计数宏（lck_mtx_t / "
     "decl_lck_mtx_data / os_refcnt_t），偏移依赖 xnu 构建宏，本地无 xnu 构建环境不能展开"},
    {"off_proc_ro_p_ucred", "proc_ro", "p_ucred",
     "recovered/xnu-12377/bsd_sys_proc_ro.h:84", "config-dependent",
     "p_ucred 在 __xnu_struct_group(proc_ro_data, proc_data, {...}) 里，前导有 pr_proc/pr_task 与 "
     "SMR_POINTER / __xnu_struct_group 宏；struct proc_ro 起始字段 pr_proc 也依赖宏展开"},
    {"off_proc_ro_pr_task", "proc_ro", "pr_task",
     "recovered/xnu-12377/bsd_sys_proc_ro.h:76", "config-dependent",
     "p_ucred 见上；struct proc_ro 起始字段 pr_proc 也依赖宏展开"},
    {"off_proc_p_pid", "proc", "p_pid",
     "recovered/xnu-12377/bsd_sys_proc_internal.h:290", "config-dependent",
     "p_pid 在 struct proc 内，前导 union/list/锁/引用计数宏不能展开"},
    {"off_proc_p_list_le_next", "proc", "p_list.le_next",
     "recovered/xnu-12377/bsd_sys_proc_internal.h:273", "config-dependent",
     "p_list 在 struct proc 首字段 union 内，可确定 union 起始但 union 本身的对齐/大小依赖宏"},
    {"off_ucred_cr_uid", "ucred", "cr_uid",
     "recovered/xnu-12377/bsd_sys_ucred.h:160", "candidate",
     "cr_rw(8)+cr_unused(8)+cr_ref(8) 后接 posix_cred.cr_uid：偏移 0x18（arm64 / BSD_KERNEL_PRIVATE 分支）"},
    {"off_ucred_cr_ruid", "ucred", "cr_ruid",
     "recovered/xnu-12377/bsd_sys_ucred.h:161", "candidate",
     "posix_cred 内 cr_uid(4) 之后：偏移 0x1c"},
    {"off_ucred_cr_svuid", "ucred", "cr_svuid",
     "recovered/xnu-12377/bsd_sys_ucred.h:162", "candidate",
     "posix_cred 内 cr_ruid(4) 之后：偏移 0x20"},
    {"off_ucred_cr_gid", "ucred", "cr_gid (== cr_groups[0])",
     "recovered/xnu-12377/bsd_sys_ucred.h:211", "candidate",
     "头里 #define cr_gid cr_groups[0] → 与 cr_groups 同址 0x28；与 iOS 12-16 硬编码表 ucred_gid=0x24 "
     "不一致（0x24 恰为 cr_ngroups 偏移），不改硬编码表，差异见 round102 报告"},
    {"off_ucred_cr_groups", "ucred", "cr_groups[NGROUPS]",
     "recovered/xnu-12377/bsd_sys_ucred.h:167", "candidate",
     "cr_uid/ruid/svuid 各 4B 后 cr_ngroups(2B)+__cr_padding(2B) → cr_groups 偏移 0x28；"
     "NGROUPS=16（16*4=64B，数组末 0x68）"},
    {"off_label_l_perpolicy_sandbox", "label", "l_perpolicy[...]",
     "recovered/xnu-12377/security_label.h:88", "index-not-in-header",
     "struct label { struct label **l_owner; long l_perpolicy[MAC_MAX_SLOTS]; } 结构可展开，"
     "但 sandbox 的插槽下标（perpolicy index）在头文件里无名字映射（运行时由运行策略注册表分配）"},
    {"off_label_l_perpolicy_amfi", "label", "l_perpolicy[...]",
     "recovered/xnu-12377/security_label.h:88", "index-not-in-header",
     "同上，amfi 的 perpolicy 下标头文件无映射"},
    {"off_task_itk_space", "task", "itk_space",
     "recovered/xnu-12377/osfmk_kern_task.h:305", "direct",
     "libxpf 同义字典项 kernelStruct.task.itk_space（第 101 轮 idx12），不走布局反推"},
    {"off_task_map", "task", "map",
     "recovered/xnu-12377/osfmk_kern_task.h:243", "config-dependent",
     "struct task 前导为 lck_mtx_t / decl_lck_mtx_data / os_refcnt_t 等宏；map 之前还有 thread list"
     "等字段不能展开"},
    {"off_ipc_port_ip_kobject", "ipc_port", "ip_kobject",
     "recovered/xnu-12377/osfmk_ipc_ipc_port.h:164", "config-dependent",
     "struct ipc_port 前导为 os_refcnt_t / ipc_object 宏（ip_object_data）等，不能展开"},
    {"off_ipc_port_ip_rights", "ipc_port", "(no ip_rights in header)",
     "recovered/xnu-12377/osfmk_ipc_ipc_port.h:192", "field-not-in-header",
     "xnu-12377 struct ipc_port 里无 ip_rights 字段，只有 ip_srights(:192) / ip_sorights(:193)；"
     "样本键 ip_rights 对应哪一个 / 是否为旧版本字段名不明，不猜"},
    {"off_ipc_port_ip_nsrequest", "ipc_port", "ip_nsrequest",
     "recovered/xnu-12377/osfmk_ipc_ipc_port.h:165", "config-dependent",
     "字段存在但偏移依赖 struct ipc_port 前导宏"},
    {"off_vm_map_hdr", "vm_map", "hdr",
     "recovered/xnu-12377/osfmk_vm_vm_map_xnu.h:380", "config-dependent",
     "struct vm_map 实际定义名 struct _vm_map（vm_map_xnu.h:378，公开 vm_map.h 里只有 API 声明）；"
     "前导 lck_rw_t lock 依赖 lck 宏（CONFIG_LOCK_STAT 等），不能展开"},
    {"off_vm_map_entry_links_next", "vm_map_entry", "links.next",
     "recovered/xnu-12377/osfmk_vm_vm_map_xnu.h:169", "config-dependent",
     "struct vm_map_entry 首字段 vm_map_links links（:169），但 struct vm_map_links 定义依赖 "
     "vm_map_store / MACH_KERNEL_PRIVATE 宏，不能展到 next 偏移"},
};

static_assert(sizeof(kFieldSources) / sizeof(kFieldSources[0]) ==
              KernelStructLayout::kFieldSourceCount,
              "kFieldSources must have 19 entries (same order as UserOffsetStore::OffsetNames)");

// ============================================================================
// 候选值：由 struct ucred 字段序列按 AAPCS64 规则真算（不写死）
//   BSD_KERNEL_PRIVATE 分支：ucred_rw* cr_rw; void* cr_unused; u_long cr_ref;
//   struct posix_cred { uid_t cr_uid; uid_t cr_ruid; uid_t cr_svuid;
//                       u_short cr_ngroups; u_short __cr_padding;
//                       gid_t cr_groups[16]; gid_t cr_rgid; gid_t cr_svgid;
//                       uid_t cr_gmuid; int cr_flags; } cr_posix;
// ============================================================================
namespace {

struct CandidateTable {
    bool ok[KernelStructLayout::kFieldSourceCount];
    uint64_t value[KernelStructLayout::kFieldSourceCount];
    int count;

    CandidateTable() : count(0) {
        for (int i = 0; i < KernelStructLayout::kFieldSourceCount; i++) {
            ok[i] = false;
            value[i] = 0;
        }
        // struct ucred 字段尺寸表（arm64）：{size, align}
        struct SzAl { uint16_t size; uint16_t align; };
        const SzAl ucred[] = {
            {8, 8},    // 0  cr_rw
            {8, 8},    // 1  cr_unused
            {8, 8},    // 2  cr_ref
            {4, 4},    // 3  cr_posix.cr_uid
            {4, 4},    // 4  cr_posix.cr_ruid
            {4, 4},    // 5  cr_posix.cr_svuid
            {2, 2},    // 6  cr_posix.cr_ngroups
            {2, 2},    // 7  cr_posix.__cr_padding
            {64, 4},   // 8  cr_posix.cr_groups[NGROUPS=16]  (16 * 4B)
            {4, 4},    // 9  cr_posix.cr_rgid
            {4, 4},    // 10 cr_posix.cr_svgid
            {4, 4},    // 11 cr_posix.cr_gmuid
            {4, 4},    // 12 cr_posix.cr_flags
            {8, 8},    // 13 cr_label
        };
        const int n = (int)(sizeof(ucred) / sizeof(ucred[0]));
        uint16_t sizes[16];
        uint16_t aligns[16];
        uint32_t offs[16];
        uint32_t total = 0;
        for (int i = 0; i < n; i++) {
            sizes[i] = ucred[i].size;
            aligns[i] = ucred[i].align;
        }
        if (!KernelStructLayout::ComputeOffsets(sizes, aligns, n, offs, &total)) return;

        // 5 个 candidate 项（下标与 kFieldSources 同序）：uid=3, ruid=4, svuid=5, gid=8, groups=8
        const int kIdxUid = 5, kIdxRuid = 6, kIdxSvuid = 7, kIdxGid = 8, kIdxGroups = 9;
        const uint64_t uid = offs[3];
        const uint64_t ruid = offs[4];
        const uint64_t svuid = offs[5];
        const uint64_t groups = offs[8];   // cr_groups
        const uint64_t gid = offs[8];      // #define cr_gid cr_groups[0]
        ok[kIdxUid] = true; value[kIdxUid] = uid; count++;
        ok[kIdxRuid] = true; value[kIdxRuid] = ruid; count++;
        ok[kIdxSvuid] = true; value[kIdxSvuid] = svuid; count++;
        ok[kIdxGid] = true; value[kIdxGid] = gid; count++;
        ok[kIdxGroups] = true; value[kIdxGroups] = groups; count++;
    }
};

const CandidateTable& CandTable() {
    static const CandidateTable t;
    return t;
}

// ============================================================================
// 第 103 轮：候选验证状态表（进程级）
//   初始：candidate → kVerifyUnverified，其余 → kVerifyNoCandidate
//   AnchorCheck() 按 sample_name 比对锚点：一致 → Anchored，不一致 → Conflict
//   VerifiedCount() 只统计 Anchored（未校验 / 冲突都不计入）
// ============================================================================
struct VerifyStateTable {
    int state[KernelStructLayout::kFieldSourceCount];

    VerifyStateTable() {
        const CandidateTable& c = CandTable();
        for (int i = 0; i < KernelStructLayout::kFieldSourceCount; i++) {
            state[i] = c.ok[i] ? (int)KernelStructLayout::kVerifyUnverified
                               : (int)KernelStructLayout::kVerifyNoCandidate;
        }
    }
};

VerifyStateTable& VState() {
    static VerifyStateTable t;
    return t;
}

} // namespace

// ============================================================================
// 类静态 API
// ============================================================================
const KernelStructLayout::FieldSource* KernelStructLayout::FieldSources(int* count) {
    if (count) *count = kFieldSourceCount;
    return kFieldSources;
}

bool KernelStructLayout::ComputeOffsets(const uint16_t* sizes, const uint16_t* aligns, int n,
                                        uint32_t* out_offsets, uint32_t* out_size) {
    if (!sizes || !aligns || !out_offsets || !out_size || n < 0) return false;
    uint32_t off = 0;
    uint32_t max_align = 1;
    for (int i = 0; i < n; i++) {
        uint32_t a = aligns[i] ? (uint32_t)aligns[i] : 1u;
        if (a > 8u) a = 8u;   // AAPCS64 自然对齐上限按 8 处理
        off = (off + a - 1u) / a * a;
        out_offsets[i] = off;
        off += (uint32_t)sizes[i];
        if (a > max_align) max_align = a;
    }
    *out_size = (off + max_align - 1u) / max_align * max_align;
    return true;
}

bool KernelStructLayout::Candidate(int field_index, uint64_t* out_value) {
    if (field_index < 0 || field_index >= kFieldSourceCount) return false;
    const CandidateTable& t = CandTable();
    if (!t.ok[field_index]) return false;
    if (out_value) *out_value = t.value[field_index];
    return true;
}

int KernelStructLayout::CandidateCount() {
    return CandTable().count;
}

const char* KernelStructLayout::Status(int field_index) {
    if (field_index < 0 || field_index >= kFieldSourceCount) return nullptr;
    return kFieldSources[field_index].status;
}

// ============================================================================
// 第 103 轮：验证状态 + 锚点校验
// ============================================================================
const char* KernelStructLayout::VerifyStateName(int state) {
    switch (state) {
        case kVerifyNoCandidate: return "no-candidate";
        case kVerifyUnverified: return "unverified";
        case kVerifyAnchored: return "anchored";
        case kVerifyConflict: return "conflict";
        default: return nullptr;
    }
}

int KernelStructLayout::AnchorCheck(const AnchorValue* anchors, int n, int* out_states) {
    const CandidateTable& c = CandTable();
    VerifyStateTable& vs = VState();
    // 每次校验先回到初始状态（candidate → Unverified，其余 → NoCandidate）
    for (int i = 0; i < kFieldSourceCount; i++) {
        vs.state[i] = c.ok[i] ? (int)kVerifyUnverified : (int)kVerifyNoCandidate;
    }
    int anchored = 0;
    if (anchors && n > 0) {
        for (int i = 0; i < kFieldSourceCount; i++) {
            if (!c.ok[i]) continue;   // 非 candidate 项不参与锚点校验
            for (int j = 0; j < n; j++) {
                if (!anchors[j].sample_name) continue;
                if (strcmp(anchors[j].sample_name, kFieldSources[i].sample_name) != 0) continue;
                vs.state[i] = (anchors[j].value == c.value[i]) ? (int)kVerifyAnchored
                                                              : (int)kVerifyConflict;
                break;   // 同名锚点只取第一条
            }
            if (vs.state[i] == kVerifyAnchored) anchored++;
        }
    }
    if (out_states) {
        for (int i = 0; i < kFieldSourceCount; i++) out_states[i] = vs.state[i];
    }
    return anchored;
}

int KernelStructLayout::VerifyStateOf(int field_index) {
    if (field_index < 0 || field_index >= kFieldSourceCount) return kVerifyNoCandidate;
    return VState().state[field_index];
}

int KernelStructLayout::UnverifiedCount() {
    int n = 0;
    for (int i = 0; i < kFieldSourceCount; i++) {
        if (VState().state[i] == kVerifyUnverified) n++;
    }
    return n;
}

void KernelStructLayout::ResetVerifyState() {
    const CandidateTable& c = CandTable();
    VerifyStateTable& vs = VState();
    for (int i = 0; i < kFieldSourceCount; i++) {
        vs.state[i] = c.ok[i] ? (int)kVerifyUnverified : (int)kVerifyNoCandidate;
    }
}

// ============================================================================
// 第 103 轮任务 2：config-dependent 10 项的宏展开（不依赖 clang）
//   与 tools/xnu_layout_expand.py 的 --tsv 输出逐项一致（测试对拍）。
//   基线：arm64 (AAPCS64)、xnu-12377.121.6、RELEASE 内核
//     __x86_64__ 未定义 → LCK_MTX_USE_ARCH 0（lock_types.h:267-271）
//     DEVELOPMENT||DEBUG 未定义；OS_REFCNT_DEBUG 未定义；MACH_KERNEL_PRIVATE=1
// ============================================================================
static const KernelStructLayout::ConfigBranch
    kConfigBranches[KernelStructLayout::kConfigBranchCount] = {
    {"off_proc_p_proc_ro",
     "arm64 __x86_64__=0; 只用 union/LIST_ENTRY 尺寸，不依赖 lck_mtx_t",
     0x18, true,
     "bsd_sys_proc_internal.h:271-277 union{LIST_ENTRY(proc) 16B; smr_node 16B}@0x00 + p_pptr 8B@0x10 -> p_proc_ro@0x18"},
    {"off_proc_ro_p_ucred",
     "__xnu_struct_group C++ 分支（bsd_sys_cdefs.h:1321-1334）：union 成员偏移同内层 struct",
     0x28, true,
     "bsd_sys_proc_ro.h:70-85 pr_proc 8B@0x00 + pr_task 8B@0x08 -> union@0x10; "
     "p_uniqueid 8@+0x00 p_idversion 4@+0x08 p_orig_ppid 4@+0x0c p_orig_ppidversion 4@+0x10 "
     "p_csflags 4@+0x14 p_ucred(SMR_POINTER 指针 8B align8)@+0x18 -> 0x10+0x18=0x28"},
    {"off_proc_ro_pr_task",
     "无条件（pr_proc / pr_task 都是裸指针）",
     0x08, true,
     "bsd_sys_proc_ro.h:74-76 pr_proc 8B@0x00 -> pr_task@0x08"},
    {"off_proc_p_pid",
     "arm64 LCK_MTX_USE_ARCH=0 -> lck_mtx_t=16B；CONFIG_PERSONAS/CONFIG_AUDIT 在 p_pid 之后不影响",
     0x60, true,
     "bsd_sys_proc_internal.h:271-290 union 16@0x00 p_pptr@0x10 p_proc_ro@0x18 "
     "9x4B(p_ppid..p_sessionid)@0x20..0x44 pad@0x44 p_puniqueid 8B@0x48 "
     "p_mlock(lck_mtx_t 16B, lock_mtx.h:69-76)@0x50 -> p_pid@0x60（硬编码表 iOS12-16=0x68，头版本差异）"},
    {"off_proc_p_list_le_next",
     "union 首成员即 p_list；LIST_ENTRY(proc)={le_next 8B, le_prev 8B}",
     0x00, true,
     "bsd_sys_proc_internal.h:272-273 p_list 在 struct proc 首址 0x00 -> le_next@0x00"
     "（硬编码表 iOS12-16=0x08，差 8B，头版本差异，如实记录不改表）"},
    {"off_task_map",
     "DEVELOPMENT||DEBUG 为假（RELEASE）；OS_REFCNT_DEBUG 未定义 -> os_refcnt_t=4B",
     0x28, true,
     "osfmk_kern_task.h:220-243 lock(lck_mtx_t 16B)@0x00 ref_count(os_refcnt_t 4B, "
     "libkern/os/refcnt_internal.h:4-9)@0x10 active/ipc_active/halting/message_app_suspended "
     "4x1B@0x14 vtimers 4@0x18 loadTag 4@0x1c task_uniqueid 8B@0x20 -> map@0x28"},
    {"off_ipc_port_ip_kobject",
     "arm64 RELEASE（__x86_64__=0；MACH_KERNEL_PRIVATE=1；WQ_OPAQUE_ALIGN=16）："
     "ipc_object 16B align8 → ip_waitq union 32B align16 → ipc_mqueue 32B → ip_receiver union 8B",
     0x58, true,
     "ipc_port.h:119-166 前导：ip_object 16B@0x00 + union{WAITQ_FLAGS; struct waitq} 32B align16@0x10 "
     "+ ip_messages 32B@0x30 + ip_receiver union 8B@0x50 → ip_kobject@0x58。"
     "ipc_object.h:220-249 = union1 4B（io_type=ipc_object_type_t=__enum_decl(...,uint8_t) 1B; "
     "io_state:3|io_filtered:1|__io_unused1:4 共用 1B; io_label_lock bool 1B; __io_unused2 1B; "
     "io_bits natural_t 4B）+ io_references os_ref_atomic_t 4B@0x04 + iol_pointer union 8B@0x08 → 16B align8；"
     "waitq.h:272-283 WAITQ_HDR + :305-308 struct waitq（aligned(WQ_OPAQUE_ALIGN)=16）= "
     "WAITQ_FLAGS 4B@0x00（arm64 waitq_flags_t=uint32）+ hw_lck_ticket_t 4B@0x04"
     "（osfmk/kern/ticket_lock.h:116-131；osfmk/arm/lock_types.h 不存在，路径 404）"
     "+ waitq_padding[4-4]=0 长度数组@0x08 + queue union 8B@0x08 + links union 8B@0x10 → 24B 向上对齐 16 = 32B；"
     "ipc_mqueue.h:83-116 = imq_messages 8B@0x00 + imq_seqno 4B@0x08 + imq_receiver_name 4B@0x0c "
     "+ imq_msgcount 2B@0x10 + imq_qlimit 2B@0x12 + imq_context 4B@0x14 + union{struct klist; 4×指针} 8B@0x18 → 32B；"
     "struct klist = SLIST_HEAD(klist, knote)（bsd/sys/event.h:375 + bsd/sys/queue.h:242-249）"
     "= struct { struct knote* slh_first; } = 8B。"
     "本地 gcc 13.3.0 探针：gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 round104_layout_probe.c "
     "→ sizeof(ipc_object)=16 align8 / sizeof(waitq)=32 align16 / sizeof(ipc_mqueue)=32 / "
     "offsetof(ipc_port, ip_kobject)=0x58"},
    {"off_ipc_port_ip_nsrequest",
     "同 ip_kobject（xnu-12377 ipc_port.h:163-166 同一 union：uintptr_t ip_kobject / "
     "struct ipc_port* ip_nsrequest）",
     0x58, true,
     "ipc_port.h:163-166 union 两成员同址 → ip_nsrequest@0x58 == ip_kobject@0x58；"
     "前导链同一：ipc_object 16B + waitq 32B（hw_lck_ticket_t 4B @ticket_lock.h:116-131、"
     "struct klist 8B @bsd/sys/event.h:375）+ ipc_mqueue 32B + ip_receiver 8B；"
     "gcc 探针实测 offsetof(ipc_port, ip_nsrequest)=0x58"},
    {"off_vm_map_hdr",
     "MACH_KERNEL_PRIVATE -> lck_rw_t 真定义；arm64 sizeof(lck_rw_t)=16（lock_rw.h:65 头注）",
     0x10, true,
     "osfmk_vm_vm_map_xnu.h:378-380 struct _vm_map{ lck_rw_t lock (16B, lock_rw.h:59-65); "
     "struct vm_map_header hdr } -> hdr@0x10"},
    {"off_vm_map_entry_links_next",
     "VM_MAP_STORE_USE_RB 开关不影响 links（首字段早于 store）；prev:48|waiters:1 用 uintptr_t 单元 8B",
     0x08, true,
     "osfmk_vm_vm_map_xnu.h:168-169 + vm_map_store_internal.h:79-86 "
     "vm_map_entry.links@0x00 -> vm_map_links{prev:48|waiters:1 8B@0x00; next 8B@0x08}"},
};

static_assert(sizeof(kConfigBranches) / sizeof(kConfigBranches[0]) ==
              KernelStructLayout::kConfigBranchCount,
              "kConfigBranches must have 10 entries (the 10 config-dependent field sources)");

const KernelStructLayout::ConfigBranch* KernelStructLayout::ConfigBranches(int* count) {
    if (count) *count = kConfigBranchCount;
    return kConfigBranches;
}

bool KernelStructLayout::ConfigResolved(int field_index, uint64_t* out_value) {
    // 参数是 kFieldSources 的 19 项下标（不是 kConfigBranches 的 10 项下标）；
    // 只有 status == config-dependent 且 resolved == true 的项返回 true。
    if (field_index < 0 || field_index >= kFieldSourceCount) return false;
    if (strcmp(kFieldSources[field_index].status, "config-dependent") != 0) return false;
    for (int i = 0; i < kConfigBranchCount; i++) {
        if (strcmp(kConfigBranches[i].sample_name, kFieldSources[field_index].sample_name) != 0) {
            continue;
        }
        if (!kConfigBranches[i].resolved) return false;
        if (out_value) *out_value = kConfigBranches[i].value;
        return true;
    }
    return false;
}

int KernelStructLayout::ConfigResolvedCount() {
    int n = 0;
    for (int i = 0; i < kConfigBranchCount; i++) {
        if (kConfigBranches[i].resolved) n++;
    }
    return n;
}

const char* KernelStructLayout::ConfigCondition(int field_index) {
    if (field_index < 0 || field_index >= kFieldSourceCount) return nullptr;
    for (int i = 0; i < kConfigBranchCount; i++) {
        if (strcmp(kConfigBranches[i].sample_name, kFieldSources[field_index].sample_name) == 0) {
            return kConfigBranches[i].condition;
        }
    }
    return nullptr;
}

int KernelStructLayout::VerifiedCount() {
    // 只统计 state == kVerifyAnchored 的项：
    //   · 默认未调 AnchorCheck → 5 个 ucred 候选全是 Unverified → 0；
    //   · 本机没有 iOS kernelcache 样本；libxpf 的 7 个 kernelStruct.* 锚点
    //     （proc.struct_size / task.itk_space / thread.machine_contextData /
    //     machine_CpuDatap / machine_kstackptr / thread.recover / vm_map.pmap）里没有
    //     ucred 字段 → AnchorVerifyWithGlobals() 仍为 0；
    //   · 只有 AnchorCheck() 拿到同名锚点并比对一致（如 kIosOffsetTables 的 4 项）才计入。
    int n = 0;
    for (int i = 0; i < kFieldSourceCount; i++) {
        if (VState().state[i] == kVerifyAnchored) n++;
    }
    return n;
}

} // namespace kernel
