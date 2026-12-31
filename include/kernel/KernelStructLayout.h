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

    // 候选偏移的锚点校验门禁：候选值是「未验证」的，只有拿到 libxpf 的 kernelStruct.*
    // 锚点（ResolveGlobals / ResolveOffsetSet）并且与布局算出的 anchor 字段一致时才算 verified。
    //   本机没有 kernelcache 样本 → 返回 0（verified 数 0）。
    //   anchor_globals = ResolveGlobals 的 14 项（XpfGlobalField 顺序）+ anchor_ok
    static int VerifiedCount();
};

} // namespace kernel
