// SampleStructGroups.cpp - 第 25 轮：80 项样本偏移（off_*）按内核结构分组
//
// kGroups[27] 是分组口径的唯一来源；indices 每项都是
// UserOffsetStore::SampleOffsetNames() 的 0-based 下标（顺序 = 样本出现顺序）。
// 80 项全覆盖、无重复、无越界 —— 由 tests/sample_struct_groups_test.cpp 与
// tests/test_sample_struct_groups.py 双向对拍。
#include "kernel/SampleStructGroups.h"
#include "kernel/UserOffsetStore.h"
#include <cstring>

namespace kernel {

namespace {

// ---- 27 组下标表（静态存储）----------------------------------------------
#define COUNT_OF(a) ((int)(sizeof(a) / sizeof((a)[0])))

// thread: off_thread_*（0-11 + 35-39，共 17）
static const int kIdxThread[] = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
                                 35, 36, 37, 38, 39};
// proc: off_proc_p_*（12-17 + 40-41，共 8）
static const int kIdxProc[] = {12, 13, 14, 15, 16, 17, 40, 41};
// proc_ro: off_proc_ro_*（18 / 42，共 2）
static const int kIdxProcRO[] = {18, 42};
// ucred: off_ucred_cr_label（19，共 1）
static const int kIdxUcred[] = {19};
// task: off_task_*（20-22 + 43，共 4）
static const int kIdxTask[] = {20, 21, 22, 43};
// vm_object: off_vm_object_*（23 / 75，共 2）
static const int kIdxVmObject[] = {23, 75};
// inpcb: off_inpcb_inp_*（24-28，共 5）
static const int kIdxInpcb[] = {24, 25, 26, 27, 28};
// inpcbinfo: off_inpcbinfo_ipi_zone（29，共 1）
static const int kIdxInpcbinfo[] = {29};
// socket: off_socket_so_*（30-32，共 3）
static const int kIdxSocket[] = {30, 31, 32};
// protosw: off_protosw_pr_input（33，共 1）
static const int kIdxProtosw[] = {33};
// kalloc_type_view: off_kalloc_type_view_kt_zv_zv_name（34，共 1）
static const int kIdxKallocTypeView[] = {34};
// filedesc: off_filedesc_fd_*（44-45，共 2）
static const int kIdxFiledesc[] = {44, 45};
// fileproc: off_fileproc_fp_glob（46，共 1）
static const int kIdxFileproc[] = {46};
// fileglob: off_fileglob_fg_*（47-48，共 2）
static const int kIdxFileglob[] = {47, 48};
// vnode: off_vnode_v_*（49-58，共 10）
static const int kIdxVnode[] = {49, 50, 51, 52, 53, 54, 55, 56, 57, 58};
// mount: off_mount_mnt_flag（59，共 1）
static const int kIdxMount[] = {59};
// namecache: off_namecache_nc_*（60-61，共 2）
static const int kIdxNamecache[] = {60, 61};
// arm_saved_state: off_arm_saved_state64_* / off_arm_saved_state_uss_ss_64（62-64，共 3）
static const int kIdxArmSavedState[] = {62, 63, 64};
// ipc_space: off_ipc_space_is_table（65，共 1）
static const int kIdxIpcSpace[] = {65};
// ipc_entry: off_ipc_entry_ie_object（66，共 1）
static const int kIdxIpcEntry[] = {66};
// ipc_port: off_ipc_port_ip_kobject（67，共 1）
static const int kIdxIpcPort[] = {67};
// arm_kernel_saved_state: off_arm_kernel_saved_state_sp（68，共 1）
static const int kIdxArmKernelSavedState[] = {68};
// vm_map: off_vm_map_hdr（69，共 1）
static const int kIdxVmMap[] = {69};
// vm_map_header: off_vm_map_header_*（70 / 74，共 2）
static const int kIdxVmMapHeader[] = {70, 74};
// vm_map_entry: off_vm_map_entry_*（71-73，共 3）
static const int kIdxVmMapEntry[] = {71, 72, 73};
// vm_named_entry: off_vm_named_entry_*（76-77，共 2）
static const int kIdxVmNamedEntry[] = {76, 77};
// label: off_label_l_perpolicy_*（78-79，共 2）
static const int kIdxLabel[] = {78, 79};

#undef COUNT_OF
#define GRP(id, nm, arr) { SampleStructId::id, nm, arr, (int)(sizeof(arr) / sizeof((arr)[0])) }

static const SampleStructGroup kGroups[] = {
    GRP(kThread,              "thread",               kIdxThread),
    GRP(kProc,                "proc",                 kIdxProc),
    GRP(kProcRO,              "proc_ro",              kIdxProcRO),
    GRP(kUcred,               "ucred",                kIdxUcred),
    GRP(kTask,                "task",                 kIdxTask),
    GRP(kVmObject,            "vm_object",            kIdxVmObject),
    GRP(kInpcb,               "inpcb",                kIdxInpcb),
    GRP(kInpcbinfo,           "inpcbinfo",            kIdxInpcbinfo),
    GRP(kSocket,              "socket",               kIdxSocket),
    GRP(kProtosw,             "protosw",              kIdxProtosw),
    GRP(kKallocTypeView,      "kalloc_type_view",     kIdxKallocTypeView),
    GRP(kFiledesc,            "filedesc",             kIdxFiledesc),
    GRP(kFileproc,            "fileproc",             kIdxFileproc),
    GRP(kFileglob,            "fileglob",             kIdxFileglob),
    GRP(kVnode,               "vnode",                kIdxVnode),
    GRP(kMount,               "mount",                kIdxMount),
    GRP(kNamecache,           "namecache",            kIdxNamecache),
    GRP(kArmSavedState,       "arm_saved_state",      kIdxArmSavedState),
    GRP(kIpcSpace,            "ipc_space",            kIdxIpcSpace),
    GRP(kIpcEntry,            "ipc_entry",            kIdxIpcEntry),
    GRP(kIpcPort,             "ipc_port",             kIdxIpcPort),
    GRP(kArmKernelSavedState, "arm_kernel_saved_state", kIdxArmKernelSavedState),
    GRP(kVmMap,               "vm_map",               kIdxVmMap),
    GRP(kVmMapHeader,         "vm_map_header",        kIdxVmMapHeader),
    GRP(kVmMapEntry,          "vm_map_entry",         kIdxVmMapEntry),
    GRP(kVmNamedEntry,        "vm_named_entry",       kIdxVmNamedEntry),
    GRP(kLabel,               "label",                kIdxLabel),
};

#undef GRP

static const int kGroupCount = (int)(sizeof(kGroups) / sizeof(kGroups[0]));

// ---- 第 48 轮：80 表下标 → 所属组（SampleStructGroupForName / ForField 共用）----
//   idx < 0 → nullptr（SampleIndexForName / SampleIndexForField 的 -1 直接命中此分支）；
//   遍历 27 组，命中 kGroups[g].indices[j] == idx 即返回该组；无 → nullptr。
const SampleStructGroup* GroupContainingIndex(int idx) {
    if (idx < 0) return nullptr;
    for (int g = 0; g < kGroupCount; g++) {
        for (int j = 0; j < kGroups[g].count; j++) {
            if (kGroups[g].indices[j] == idx) return &kGroups[g];
        }
    }
    return nullptr;
}

} // namespace

int SampleStructGroupCount() { return kGroupCount; }

const SampleStructGroup* SampleStructGroupAt(int i) {
    if (i < 0 || i >= kGroupCount) return nullptr;
    return &kGroups[i];
}

const SampleStructGroup* FindSampleStructGroup(const char* name) {
    if (name == nullptr) return nullptr;
    for (int i = 0; i < kGroupCount; i++) {
        if (std::strcmp(kGroups[i].name, name) == 0) return &kGroups[i];
    }
    return nullptr;
}

const char* SampleStructName(SampleStructId id) {
    int v = (int)id;
    if (v < 0 || v >= kGroupCount) return nullptr;
    if (kGroups[v].id != id) return nullptr;   // 表序与枚举序不一致 → 不猜
    return kGroups[v].name;
}

int SampleIndexForName(const char* offset_key) {
    if (offset_key == nullptr) return -1;
    int n = 0;
    const char* const* names = UserOffsetStore::SampleOffsetNames(&n);
    if (names == nullptr) return -1;
    for (int i = 0; i < n; i++) {
        if (names[i] != nullptr && std::strcmp(names[i], offset_key) == 0) return i;
    }
    return -1;
}

// 第 48 轮：按 idx 找组的嵌套循环走匿名命名空间 GroupContainingIndex
const SampleStructGroup* SampleStructGroupForName(const char* offset_key) {
    return GroupContainingIndex(SampleIndexForName(offset_key));
}

int SampleGroupedIndexTotal() {
    int n = 0;
    for (int g = 0; g < kGroupCount; g++) n += kGroups[g].count;
    return n;
}

// ---- 第 29 轮：19 字段 IOffsetProvider ↔ 80 项样本偏移的桥接 ----------------

int SampleFieldCount() { return 19; }

int SampleIndexForField(int field_index) {
    if (field_index < 0 || field_index >= 19) return -1;
    // 19 字段 → 样本同名键（12 项有；7 项语义造名 → nullptr）
    const char* key = UserOffsetStore::FieldSampleName(field_index);
    if (key == nullptr) return -1;
    return SampleIndexForName(key);
}

// 第 48 轮：按 idx 找组的嵌套循环走匿名命名空间 GroupContainingIndex
const SampleStructGroup* SampleStructGroupForField(int field_index) {
    return GroupContainingIndex(SampleIndexForField(field_index));
}

const char* SampleStructGroupNameForField(int field_index) {
    const SampleStructGroup* g = SampleStructGroupForField(field_index);
    return g != nullptr ? g->name : nullptr;
}

int SampleFieldKeyedCount() {
    int n = 0;
    for (int f = 0; f < 19; f++) {
        if (UserOffsetStore::FieldSampleName(f) != nullptr) n++;
    }
    return n;
}

} // namespace kernel
