// KernelStructLayout.h - 第 102 轮：从 XNU struct 布局反推 19 个内核结构偏移（候选 + 锚点门禁）
//
// 背景（第 101 轮结论）：libxpf 字典只有 1/19 项（kernelStruct.task.itk_space）可解析；
//   其余 18 项在 libxpf 里无字典项、无 finder。换路子：拿 XNU 开源源码的 struct 定义按
//   arm64 (AAPCS64) 布局规则反推字段偏移。
//
// 一手依据：apple-oss-distributions/xnu 的 main 分支（xnu-12377.x，2026-12-31 抓取）
//   落盘于 recovered/xnu-12377/（8 个头文件，SHA 见 recovered/xnu-12377/SOURCE.md）：
//     bsd_sys_proc_internal.h   struct proc
//     bsd_sys_proc_ro.h         struct proc_ro
//     bsd_sys_ucred.h           struct ucred / struct posix_cred
//     osfmk_kern_task.h         struct task
//     osfmk_kern_thread.h       struct thread
//     osfmk_ipc_ipc_port.h      struct ipc_port
//     osfmk_vm_vm_map.h         struct vm_map / struct vm_map_entry
//     security_mac_internal.h   struct label（l_perpolicy）
//
// 为什么只有 ucred 5 项能算（其余 14 项 status = config-dependent / no-layout）：
//   · struct ucred 的前导字段全是定长整型/指针，且 #if 分支（BSD_KERNEL_PRIVATE）只影响
//     前 16 字节；arm64 下 cr_uid / cr_ruid / cr_svuid / cr_groups 的偏移可唯一确定。
//   · struct proc / proc_ro / task / ipc_port / vm_map / vm_map_entry 的前导字段依赖
//     lck_mtx_t / decl_lck_mtx_data / os_refcnt_t / queue_chain_t / SM R_POINTER /
//     __xnu_struct_group / XNU_PTRAUTH_SIGNED_PTR 等宏与 CONFIG_PERSONAS / CONFIG_AUDIT /
//     CONFIG_DTRACE / CONFIG_MACF / DEVELOPMENT 等编译开关，本地无 xnu 构建环境（无 clang、
//     无 SDK），不能展开 → 不猜。
//   · struct label 的 l_perpolicy[] 需要 perpolicy 数组下标（sandbox / amfi 的 index），
//     XNU 头里数组元素无下标名映射 → 不能定值。
//   · 候选值都还需要 kernelcache 锚点（libxpf 的 kernelStruct.* 7 项）校验才算 verified；
//     本机没有 iOS 26 kernelcache 样本（全盘 find 无 kernelcache / im4p）→ anchor_verified
//     全 false，候选不写进 IOffsetProvider（provider 里仍是 0，交给运行时 libxpf 解析）。
#pragma once
#include <cstdint>
#include <cstddef>

namespace kernel {

class KernelStructLayout {
public:
    // 19 条（与 UserOffsetStore::OffsetNames / XpfOffsetField 同序）
    //   status:
    //     "candidate"        = 已按 xnu-12377 头文件布局算出候选值（未锚点校验）
    //     "config-dependent" = 前导字段依赖 xnu 构建宏 / 未展开类型（本地无 xnu 构建环境）
    //     "index-not-in-header" = 字段存在但数组下标在头文件里无名字映射（l_perpolicy）
    //     "field-not-in-header" = 样本键名在 xnu-12377 头里无同名字段（ipc_port.ip_rights）
    //     "direct"           = libxpf 已有同义字典项（第 101 轮 idx12），不走布局反推
    struct FieldSource {
        const char* sample_name;   // off_xxx（UserOffsetStore::OffsetNames 同序）
        const char* xnu_struct;    // proc / proc_ro / ucred / task / ipc_port / vm_map /
                                   // vm_map_entry / label
        const char* xnu_field;     // 字段路径（头文件里的原名）
        const char* header;        // recovered/xnu-12377/<file>:<行号>
        const char* status;        // candidate | config-dependent | index-not-in-header | field-not-in-header | direct
        const char* note;          // 中文说明
    };
    static const FieldSource* FieldSources(int* count);   // 19 条
    static const int kFieldSourceCount = 19;

    // arm64 (AAPCS64) 结构布局计算：sizes[i] / aligns[i] 依次排布，输出每字段偏移与总大小
    //   · 每个字段偏移向上对齐到 min(align, 8)（AAPCS64 自然对齐）
    //   · 结构总大小向上对齐到最大成员对齐（max 8）
    static bool ComputeOffsets(const uint16_t* sizes, const uint16_t* aligns, int n,
                               uint32_t* out_offsets, uint32_t* out_size);

    // 候选偏移（19 项；只有 status == "candidate" 的项返回 true）
    //   值来自 ComputeOffsets 对 xnu-12377 struct 字段序列的计算（ucred 5 项）
    static bool Candidate(int field_index, uint64_t* out_value);
    static int CandidateCount();
    static const char* Status(int field_index);   // 越界 nullptr

    // ---- 第 103 轮：候选验证状态 + 锚点校验接口 --------------------------------
    // 每项一个状态（进程级，默认：candidate → Unverified，其余 → NoCandidate）：
    //   kVerifyNoCandidate = 非 candidate 项（无候选值，不参与校验）
    //   kVerifyUnverified  = 有候选值但未通过锚点校验（**不计入 VerifiedCount**）
    //   kVerifyAnchored    = 锚点校验通过（锚点值与候选值一致）
    //   kVerifyConflict    = 锚点值冲突（不一致，同样不计入 VerifiedCount）
    enum VerifyState {
        kVerifyNoCandidate = 0,
        kVerifyUnverified = 1,
        kVerifyAnchored = 2,
        kVerifyConflict = 3,
    };
    static const char* VerifyStateName(int state);   // 越界 nullptr

    // 锚点：外部来源的「同名 sample_name → 已知值」
    //   例：kIosOffsetTables（iOS 12-16 硬编码表）的 ucred 5 项；
    //       将来到 libxpf 字典里补上 kernelStruct.ucred.* 时也可直接喂进来。
    struct AnchorValue {
        const char* sample_name;   // 与 kFieldSources[].sample_name 同名比对
        uint64_t value;
    };

    // 锚点校验接口：按 sample_name 同名比对 candidate 项
    //   · 先重置全部状态（candidate → Unverified，其余 NoCandidate）
    //   · 锚点里无同名项 → 保持 kVerifyUnverified
    //   · 同名且值 == 候选值 → kVerifyAnchored；值 != 候选值 → kVerifyConflict
    //   · out_states[19] 可为 nullptr（按 kFieldSources 顺序写状态）
    //   · 返回 Anchored 项数（== 校验后的 VerifiedCount()）
    static int AnchorCheck(const AnchorValue* anchors, int n, int* out_states);

    static int VerifyStateOf(int field_index);   // 越界返回 kVerifyNoCandidate
    static int UnverifiedCount();                // 当前 state == Unverified 的项数（默认 5）
    static void ResetVerifyState();              // 回到初始：candidate=Unverified / 其它=NoCandidate

    // ---- 第 103 轮任务 2 / 第 104 轮补齐：config-dependent 10 项的宏展开（不依赖 clang）----
    // 第 104 轮：补抓 xnu-12377 缺失头（osfmk/kern/ticket_lock.h 的 hw_lck_ticket_t、
    //   bsd/sys/event.h 的 struct klist、osfmk/kern/priority_queue.h、osfmk/kern/mpsc_queue.h、
    //   osfmk/ipc/ipc_types.h）后用本地 gcc 探针把 ipc_port 前导链展开：
    //   ip_kobject / ip_nsrequest = 0x58（同一 union）→ resolved 10 / 10，无阻断项。
    // 做法：把 xnu-12377 头里的宏条件逐条列出（__xnu_struct_group / SMR_POINTER /
    //   LIST_ENTRY / lck_mtx_t(LCK_MTX_USE_ARCH) / lck_rw_t / os_refcnt_t / WAITQ_* 等），
    //   按 arm64 (AAPCS64) 手算字段排布；可复现工具 = tools/xnu_layout_expand.py
    //   （本表的 value/basis 与脚本 --tsv 输出逐项一致，测试对拍）。
    // 条件基线（arm64 RELEASE 内核）：__x86_64__ 未定义 → LCK_MTX_USE_ARCH 0；
    //   DEVELOPMENT||DEBUG 未定义；OS_REFCNT_DEBUG 未定义；MACH_KERNEL_PRIVATE=1。
    struct ConfigBranch {
        const char* sample_name;   // == kFieldSources[].sample_name（10 条 config-dependent）
        const char* condition;     // 该值成立所依赖的 xnu 宏条件
        uint64_t value;            // 展开算出的字段偏移（resolved == false 时为 0）
        bool resolved;             // false = 展开被阻断（依赖未展开类型 / 位域打包规则）
        const char* basis;         // 依据：recovered/xnu-12377/<header>:<line> + 展开算式
    };
    static const ConfigBranch* ConfigBranches(int* count);   // 10 条（与 kFieldSources 同序）
    static const int kConfigBranchCount = 10;
    // 仅 resolved == true 的项返回 true 并写 out_value（不碰 VerifyState / VerifiedCount）
    static bool ConfigResolved(int field_index, uint64_t* out_value);
    static int ConfigResolvedCount();               // 当前头可算出 = 10 / 10（第 104 轮补齐 ipc_port 两项）
    static const char* ConfigCondition(int field_index);   // 越界 nullptr

    // 候选偏移的锚点校验门禁：**只有 state == kVerifyAnchored 的项才计入**
    //   默认（未调 AnchorCheck）→ 0（5 个 ucred 候选全是 Unverified）
    //   本机没有 iOS kernelcache 样本；libxpf 的 14 项 globals（ResolveGlobals）里也没有
    //   ucred 字段 → AnchorVerifyWithGlobals() 仍是 0；只有拿外部同名锚点（如 kIosOffsetTables）
    //   比对通过的那部分（4 项一致 / gid 冲突）才会变成非 0。
    static int VerifiedCount();
};

} // namespace kernel
