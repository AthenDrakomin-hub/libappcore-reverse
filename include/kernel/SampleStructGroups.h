// SampleStructGroups.h - 第 25 轮：80 项样本偏移（off_*）按内核结构分组
//
// 背景：
//   第 16 轮已把样本 libuiopsersvc 的 80 个 off_* 键全表落进
//   UserOffsetStore::SampleOffsetNames()（顺序 = 样本出现顺序）；
//   第 17 轮把这 80 项接到 OffsetProviderRuntimeXpf / IOffsetProvider::SampleField；
//   第 20 轮 kernel::KernelStructAccessor 有了「按 idx 读」的 SampleOffset /
//   ReadSampleU64 / ReadSampleU32。
//   但按结构组织调用时仍得记「第 12 项是 proc->p_proc_ro」这类下标。
//   本轮把 80 项按所属内核结构分成 27 组，给「按结构名 / 按键名」两个入口：
//     - 名字 → 80 表下标：SampleIndexForName("off_proc_p_pid") == 13
//     - 组名 → 组定义（indices/count）：FindSampleStructGroup("vnode")
//     - 分组口径唯一来源：SampleStructGroups.cpp 的 kGroups[27]，
//       与 UserOffsetStore::SampleOffsetNames() 一一对拍（80 项全覆盖、无重复）
//
// 分组的时长前缀规则（测试对拍用）：
//   每项名字都以 "off_" + <组名> 开头（含特例：off_arm_saved_state64_* 属
//   arm_saved_state 组、off_vm_map_header_* 属 vm_map_header 组、
//   off_inpcbinfo_* 属 inpcbinfo 组——按最长结构名优先归属）。
#pragma once
#include <cstdint>

namespace kernel {

// 27 个内核结构分组（顺序 = SampleStructGroupAt(i) 的表序）
enum class SampleStructId : int {
    kThread = 0,            // 17 项：off_thread_*（0-11 + 35-39）
    kProc,                  //  8 项：off_proc_p_*（12-17 + 40-41）
    kProcRO,                //  2 项：off_proc_ro_*（18 / 42）
    kUcred,                 //  1 项：off_ucred_cr_label（19）
    kTask,                  //  4 项：off_task_*（20-22 + 43）
    kVmObject,              //  2 项：off_vm_object_*（23 / 75）
    kInpcb,                 //  5 项：off_inpcb_inp_*（24-28）
    kInpcbinfo,             //  1 项：off_inpcbinfo_ipi_zone（29）
    kSocket,                //  3 项：off_socket_so_*（30-32）
    kProtosw,               //  1 项：off_protosw_pr_input（33）
    kKallocTypeView,        //  1 项：off_kalloc_type_view_kt_zv_zv_name（34）
    kFiledesc,              //  2 项：off_filedesc_fd_*（44-45）
    kFileproc,              //  1 项：off_fileproc_fp_glob（46）
    kFileglob,              //  2 项：off_fileglob_fg_*（47-48）
    kVnode,                 // 10 项：off_vnode_v_*（49-58）
    kMount,                 //  1 项：off_mount_mnt_flag（59）
    kNamecache,             //  2 项：off_namecache_nc_*（60-61）
    kArmSavedState,         //  3 项：off_arm_saved_state64/uss（62-64）
    kIpcSpace,              //  1 项：off_ipc_space_is_table（65）
    kIpcEntry,              //  1 项：off_ipc_entry_ie_object（66）
    kIpcPort,               //  1 项：off_ipc_port_ip_kobject（67）
    kArmKernelSavedState,   //  1 项：off_arm_kernel_saved_state_sp（68）
    kVmMap,                 //  1 项：off_vm_map_hdr（69）
    kVmMapHeader,           //  2 项：off_vm_map_header_*（70 / 74）
    kVmMapEntry,            //  3 项：off_vm_map_entry_*（71-73）
    kVmNamedEntry,          //  2 项：off_vm_named_entry_*（76-77）
    kLabel,                 //  2 项：off_label_l_perpolicy_*（78-79）
    kCount
};

// 一个结构分组的描述：
//   id      : 枚举
//   name    : 结构名（"thread" / "proc" / ... / "label"，共 27 个）
//   indices : 指向该组在 80 表内的下标数组（静态存储，无需释放）
//   count   : 下标个数
struct SampleStructGroup {
    SampleStructId id;
    const char* name;
    const int* indices;
    int count;
};

// 组数（恒 27）
int SampleStructGroupCount();
// 第 i 组（i 越界 → nullptr）
const SampleStructGroup* SampleStructGroupAt(int i);
// 按结构名查找（精确匹配；找不到 → nullptr）
const SampleStructGroup* FindSampleStructGroup(const char* name);
// 枚举 → 结构名（越界 → nullptr）
const char* SampleStructName(SampleStructId id);

// 偏移键名（"off_proc_p_pid"）→ 80 表下标（0..79）；找不到 / nullptr → -1
int SampleIndexForName(const char* offset_key);
// 偏移键名 → 所属结构组（找不到 → nullptr）
const SampleStructGroup* SampleStructGroupForName(const char* offset_key);

// 27 组下标总数（== 80 当且仅当 80 项全覆盖且无重复）
int SampleGroupedIndexTotal();

// ---- 第 29 轮：19 字段 IOffsetProvider（XpfOffsetField 序）↔ 80 项样本偏移的桥接 ----
// 19 字段里 12 项在样本里有同名 off_* 键（UserOffsetStore::FieldSampleName 非空），
// 另外 7 项（ucred 的 cr_uid/ruid/svuid/gid/groups、ipc_port 的 ip_rights/ip_nsrequest）
// 是第 13 轮按语义造的名，样本里没有同名键 → 下标 -1 / 组 nullptr。
//   field_index 取 XpfOffsetField（kXpfProcProcRO=0 … kXpfVMMapEntryLink=18）
int SampleFieldCount();                                              // 恒 19
int SampleIndexForField(int field_index);                            // 19 字段 → 80 表下标；无同名键/越界 → -1
const SampleStructGroup* SampleStructGroupForField(int field_index); // 19 字段 → 所属组；无 → nullptr
const char* SampleStructGroupNameForField(int field_index);          // 19 字段 → 组名；无 → nullptr
int SampleFieldKeyedCount();                                         // 有同名样本键的字段数（恒 12）

} // namespace kernel
