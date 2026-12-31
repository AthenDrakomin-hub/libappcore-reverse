// XpfPatchfinder.cpp - libxpf.dylib patchfinder 封装实现
// 符号来源: .slb-scratch/strings/Frameworks_libxpf.dylib.txt:1198-1211、1478-1480、1763-1983
// 说明: 函数签名按调用点推断（dlsym 拿到的都是 C 符号），真机上可能需要按实际 ABI 调整；
//       所有调用都做了空指针保护，dlopen 失败时退化为「未加载」状态。
#include "kernel/XpfPatchfinder.h"
#include "kernel/VersionSupport.h"
#include "kernel/UserOffsetStore.h"
#include <dlfcn.h>
#include <cstdio>
#include <cstring>
#include <cstdlib>

namespace kernel {

// ----------------------------------------------------------------------------
// IOffsetProvider 19 字段 → xpf 字典项名
// libxpf 的 79 个唯一名里，直接与 19 字段同义的是 kernelStruct.task.itk_space；
// 其余 18 项在 xpf 字典里没有同名项（样本靠 patchfinder 解析 kernelSymbol/kernelStruct
// 后再换算，或由 lara.offset.* 用户覆盖），因此置 nullptr，ResolveOffsetSet 会跳过。
// ----------------------------------------------------------------------------
static const char* const kOffsetItemNames[kXpfFieldCount] = {
    nullptr,                                  // kXpfProcProcRO
    nullptr,                                  // kXpfProcROUcred
    nullptr,                                  // kXpfProcROTask
    nullptr,                                  // kXpfProcPid
    nullptr,                                  // kXpfProcListNext
    nullptr,                                  // kXpfUcredUID
    nullptr,                                  // kXpfUcredRUID
    nullptr,                                  // kXpfUcredSVUID
    nullptr,                                  // kXpfUcredGID
    nullptr,                                  // kXpfUcredGroups
    nullptr,                                  // kXpfLabelSandbox
    nullptr,                                  // kXpfLabelAMFI
    "kernelStruct.task.itk_space",            // kXpfTaskItkSpace
    nullptr,                                  // kXpfTaskVMMap
    nullptr,                                  // kXpfIpcPortKObject
    nullptr,                                  // kXpfIpcPortRights
    nullptr,                                  // kXpfIpcPortNSRequests
    nullptr,                                  // kXpfVMMapHdr
    nullptr,                                  // kXpfVMMapEntryLink
};

// ----------------------------------------------------------------------------
// 第 101 轮：19 字段的 libxpf 符号依据表（逐项，不猜）
//   排查面（样本 samples/unpacked/Payload/OPEN.app/Frameworks/libxpf.dylib 实测）：
//     · 79 个字典唯一名：kernelSymbol.* 60? / kernelStruct.* 7 / kernelConstant.* 7 / kernelGadget.* 11
//       kernelStruct.* 7 项 = proc.struct_size、task.itk_space、vm_map.pmap、
//       thread.machine_contextData / machine_CpuDatap / machine_kstackptr / recover
//     · 158 个 _xpf_find_* 导出与 79 个名字一一对应（无 proc / ucred / ipc_port / vm_map_entry 系）
//   实测计数（strings -a libxpf.dylib | grep -ci <k>）：
//     ucred 0 · ipc_port 0 · vm_map_entry 0 · proc_ro 0 · p_pid 0 · p_ucred 0
//     pr_task 0 · p_list 0 · l_perpolicy 0
//   → 19 项里只有 idx 12（kXpfTaskItkSpace）有同义字典项，其余 18 项无 libxpf 依据
//     （逐项原因：no-struct-field / no-struct-in-xpf / symbol-not-offset / sibling-field-only）。
// ----------------------------------------------------------------------------
static const XpfPatchfinder::OffsetItemSpec kOffsetItemSpecs[kXpfFieldCount] = {
    {"off_proc_p_proc_ro", nullptr, nullptr, "no-struct-field",
     "proc 结构在 libxpf 只有 kernelStruct.proc.struct_size（结构大小，非字段偏移）；无 p_proc_ro 项 / finder"},
    {"off_proc_ro_p_ucred", nullptr, nullptr, "no-struct-field",
     "proc_ro 结构在 libxpf 79 名里 0 次；无 p_ucred 项 / finder"},
    {"off_proc_ro_pr_task", nullptr, nullptr, "no-struct-field",
     "proc_ro 结构 0 次；无 pr_task 项 / finder"},
    {"off_proc_p_pid", nullptr, nullptr, "no-struct-field",
     "proc 只有 struct_size；无 p_pid 项；struct_size 不能换算字段偏移"},
    {"off_proc_p_list_le_next", nullptr, nullptr, "no-struct-field",
     "proc.p_list 在 libxpf 0 次；无 le_next 项 / finder"},
    {"off_ucred_cr_uid", nullptr, nullptr, "no-struct-in-xpf",
     "ucred 在 libxpf strings 出现 0 次（字典名 / finder 均无）"},
    {"off_ucred_cr_ruid", nullptr, nullptr, "no-struct-in-xpf",
     "ucred 0 次；无 cr_ruid 项"},
    {"off_ucred_cr_svuid", nullptr, nullptr, "no-struct-in-xpf",
     "ucred 0 次；无 cr_svuid 项"},
    {"off_ucred_cr_gid", nullptr, nullptr, "no-struct-in-xpf",
     "ucred 0 次；无 cr_gid 项"},
    {"off_ucred_cr_groups", nullptr, nullptr, "no-struct-in-xpf",
     "ucred 0 次；无 cr_groups 项"},
    {"off_label_l_perpolicy_sandbox", nullptr, nullptr, "symbol-not-offset",
     "libxpf 有 kernelSymbol.mac_label_set / proc_apply_sandbox：函数符号不是 label 字段偏移；l_perpolicy 0 次"},
    {"off_label_l_perpolicy_amfi", nullptr, nullptr, "symbol-not-offset",
     "同上；无 l_perpolicy_amfi 偏移项 / finder"},
    {"off_task_itk_space", "kernelStruct.task.itk_space", "_xpf_find_task_itk_space", "direct",
     "同义字典项（XpfPatchfinder.cpp kOffsetItemNames 第 12 项）+ 对应 finder 导出"},
    {"off_task_map", nullptr, nullptr, "sibling-field-only",
     "libxpf 只有 kernelStruct.vm_map.pmap（vm_map 内 pmap 字段），不是 task.map；无换算公式"},
    {"off_ipc_port_ip_kobject", nullptr, nullptr, "no-struct-in-xpf",
     "ipc_port 在 libxpf strings 出现 0 次（字典名 / finder 均无）"},
    {"off_ipc_port_ip_rights", nullptr, nullptr, "no-struct-in-xpf",
     "ipc_port 0 次；无 ip_rights 项"},
    {"off_ipc_port_ip_nsrequest", nullptr, nullptr, "no-struct-in-xpf",
     "ipc_port 0 次；无 ip_nsrequest 项"},
    {"off_vm_map_hdr", nullptr, nullptr, "sibling-field-only",
     "vm_map 结构只有 kernelStruct.vm_map.pmap 一项；无 hdr 字段项与换算依据"},
    {"off_vm_map_entry_links_next", nullptr, nullptr, "no-struct-in-xpf",
     "vm_map_entry 在 libxpf strings 出现 0 次；无 links.next 项"},
};
static_assert(sizeof(kOffsetItemSpecs) / sizeof(kOffsetItemSpecs[0]) == kXpfFieldCount,
              "kOffsetItemSpecs 必须 19 条（与 XpfOffsetField 同序）");

// 第 101 轮：19 字段表的未命中项逐项打符号依据（有字典名但解析失败 / 无字典名 → 原因码 + 说明）
//   抽成独立 helper，由 ResolveNamesInto 以 tag 判别后调用：
//   ResolveOffsetSet 保持「空指针守卫 + 两条 memset + 一行转调」的干净形态（第 62 轮重构口径）。
static void LogOffsetGaps(int count, const bool* out_ok) {
    if (!out_ok) return;
    for (int i = 0; i < count && i < (int)kXpfFieldCount; i++) {
        if (out_ok[i]) continue;
        const char* sn = kOffsetItemSpecs[i].sample_name;
        const char* item = kOffsetItemSpecs[i].xpf_item;
        if (item) {
            printf("[*] XpfPatchfinder: offset[%d] %s item '%s' resolve failed\n",
                   i, sn, item);
        } else {
            printf("[*] XpfPatchfinder: offset[%d] %s no xpf symbol → %s (%s)\n",
                   i, sn, kOffsetItemSpecs[i].reason_code, kOffsetItemSpecs[i].reason_text);
        }
    }
}

static const char* const kItemPrefixes[] = {
    "kernelSymbol.",
    "kernelStruct.",
    "kernelConstant.",
    "kernelGadget.",
    nullptr
};

// ----------------------------------------------------------------------------
// XpfGlobalField 14 项 → libxpf 字典项名（全部来自样本 libxpf strings 的原名）
// ----------------------------------------------------------------------------
static const char* const kGlobalItemNames[kXpfGlobalCount] = {
    "kernelSymbol.allproc",                       // kXpfGlobalAllproc
    "kernelSymbol.kernproc",                      // kXpfGlobalKernproc
    "kernelSymbol.rootvnode",                     // kXpfGlobalRootvnode
    "kernelConstant.pointer_mask",                // kXpfGlobalPointerMask
    "kernelConstant.T1SZ_BOOT",                   // kXpfGlobalT1szBoot
    "kernelStruct.proc.struct_size",              // kXpfGlobalProcStructSize
    "kernelStruct.vm_map.pmap",                   // kXpfGlobalVMMapPmap
    "kernelStruct.thread.machine_contextData",    // kXpfGlobalThreadMachineContextData
    "kernelStruct.thread.machine_CpuDatap",       // kXpfGlobalThreadMachineCpuDatap
    "kernelStruct.thread.machine_kstackptr",      // kXpfGlobalThreadMachineKstackptr
    "kernelStruct.thread.recover",                // kXpfGlobalThreadRecover
    "kernelSymbol.mac_label_set",                 // kXpfGlobalMacLabelSet
    "kernelSymbol.proc_apply_sandbox",            // kXpfGlobalProcApplySandbox
    "kernelSymbol.exception_return",              // kXpfGlobalExceptionReturn
};

// ----------------------------------------------------------------------------
// dlsym 辅助
// ----------------------------------------------------------------------------
static void* xpf_dlsym(void* handle, const char* name) {
    if (!handle || !name) return nullptr;
    void* p = dlsym(handle, name);
    if (!p) {
        // 有些版本导出名不带前导下划线
        char alt[160];
        snprintf(alt, sizeof(alt), "%s", name);
        if (alt[0] == '_') {
            p = dlsym(handle, alt + 1);
        }
    }
    return p;
}

// ----------------------------------------------------------------------------

XpfPatchfinder& XpfPatchfinder::Shared() {
    static XpfPatchfinder inst;
    return inst;
}

bool XpfPatchfinder::Load(const char* path) {
    if (handle_) return true;
    if (load_attempted_) return false;
    load_attempted_ = true;

    const char* p = (path && *path) ? path : "@executable_path/Frameworks/libxpf.dylib";
    handle_ = dlopen(p, RTLD_NOW | RTLD_GLOBAL);
    if (!handle_) {
        // 退一步：直接按库名找（已加载或 dyld 搜索路径命中）
        handle_ = dlopen("libxpf.dylib", RTLD_NOW | RTLD_GLOBAL);
        if (handle_) {
            loaded_path_ = "libxpf.dylib";
        } else {
            printf("[-] XpfPatchfinder: dlopen(%s) failed\n", p);
            return false;
        }
    } else {
        loaded_path_ = p;
    }

    fn_start_        = xpf_dlsym(handle_, "_xpf_start_with_kernel_path");
    fn_construct_    = xpf_dlsym(handle_, "_xpf_construct_offset_dictionary");
    fn_item_resolve_ = xpf_dlsym(handle_, "_xpf_item_resolve");
    fn_set_supported_= xpf_dlsym(handle_, "_xpf_set_is_supported");
    fn_get_error_    = xpf_dlsym(handle_, "_xpf_get_error");
    fn_stop_         = xpf_dlsym(handle_, "_xpf_stop");

    printf("[+] XpfPatchfinder: loaded %s (start=%s construct=%s item_resolve=%s)\n",
           loaded_path_,
           fn_start_ ? "ok" : "-",
           fn_construct_ ? "ok" : "-",
           fn_item_resolve_ ? "ok" : "-");
    return true;
}

bool XpfPatchfinder::IsLoaded() const {
    return handle_ != nullptr;
}

const char* XpfPatchfinder::LoadedPath() const {
    return loaded_path_ ? loaded_path_ : "";
}

// 版本谓词符号（样本 libxpf 导出的 7 个 supported_* + arm64/kcall/trigon 谓词）
static const char* const kSupportPredicates[] = {
    "_xpf_supported_always",
    "_xpf_supported_1516",
    "_xpf_supported_15up",
    "_xpf_supported_15down",
    "_xpf_supported_16up",
    "_xpf_supported_16down",
    "_xpf_supported_arm64",
    nullptr
};

bool XpfPatchfinder::SupportedByPredicate(const char* version) const {
    if (!handle_ || !version || !*version) return false;

    // 只用于打印/兜底：主判定走 kernel::versionsupport::FlavorSupported
    int major = versionsupport::ParseVersion(version).major;
    (void)major;

    typedef int (*pred_fn_t)(void);
    for (int i = 0; kSupportPredicates[i]; i++) {
        void* fn = xpf_dlsym(handle_, kSupportPredicates[i]);
        if (fn && ((pred_fn_t)fn)() != 0) {
            return true;
        }
    }
    return false;
}

bool XpfPatchfinder::SetIsSupported() const {
    if (!handle_ || !fn_set_supported_) return false;
    typedef int (*fn_t)(void);
    return ((fn_t)fn_set_supported_)() != 0;
}

bool XpfPatchfinder::StartWithKernelPath(const char* kernelcachePath) {
    if (!handle_ || !fn_start_ || !kernelcachePath || !*kernelcachePath) return false;
    typedef int (*fn_t)(const char*);
    int ret = ((fn_t)fn_start_)(kernelcachePath);
    started_ = (ret == 0);
    printf("[*] XpfPatchfinder: start_with_kernel_path(%s) → %d\n", kernelcachePath, ret);
    return started_;
}

void* XpfPatchfinder::ConstructOffsetDictionary() {
    if (!handle_ || !fn_construct_) return nullptr;
    typedef void* (*fn_t)(void);
    dict_ = ((fn_t)fn_construct_)();
    printf("[*] XpfPatchfinder: construct_offset_dictionary → %p\n", dict_);
    return dict_;
}

bool XpfPatchfinder::ResolveItem(void* dict, const char* itemName, uint64_t* outValue) {
    if (!handle_ || !fn_item_resolve_ || !dict || !itemName || !outValue) return false;
    typedef int (*fn_t)(void*, const char*, void*);
    uint64_t value = 0;
    int ret = ((fn_t)fn_item_resolve_)(dict, itemName, &value);
    if (ret != 0) return false;
    *outValue = value;
    return true;
}

// 把 names[0..count) 里非空项逐个用 pf.ResolveItem 解析, 命中则写 out_values[i] / out_ok[i];
// 返回命中数（ResolveOffsetSet 19 项 / ResolveGlobals 14 项共用）
static int ResolveNamesInto(XpfPatchfinder& pf, void* dict,
                            const char* const* names, int count,
                            uint64_t* out_values, bool* out_ok,
                            const char* tag) {
    int resolved = 0;
    for (int i = 0; i < count; i++) {
        const char* name = names[i];
        if (!name) continue;                       // xpf 字典无同名项 → 留给 lara.offset 覆盖
        uint64_t v = 0;
        if (pf.ResolveItem(dict, name, &v)) {
            out_values[i] = v;
            out_ok[i] = true;
            resolved++;
        }
    }
    printf("[*] XpfPatchfinder: %s → %d/%d\n", tag, resolved, count);
    // 第 101 轮：19 字段表未命中项打符号依据（tag 判别只对 "resolve_offset_set" 生效）
    if (tag && strcmp(tag, "resolve_offset_set") == 0) LogOffsetGaps(count, out_ok);
    return resolved;
}

int XpfPatchfinder::ResolveOffsetSet(void* dict, uint64_t* out_values, bool* out_ok) {
    if (!out_values || !out_ok) return 0;
    memset(out_values, 0, sizeof(uint64_t) * kXpfFieldCount);
    memset(out_ok, 0, sizeof(bool) * kXpfFieldCount);
    return ResolveNamesInto(*this, dict, kOffsetItemNames, (int)kXpfFieldCount,
                            out_values, out_ok, "resolve_offset_set");
}

int XpfPatchfinder::ResolveGlobals(void* dict, uint64_t* out_values, bool* out_ok) {
    if (!out_values || !out_ok) return 0;
    memset(out_values, 0, sizeof(uint64_t) * kXpfGlobalCount);
    memset(out_ok, 0, sizeof(bool) * kXpfGlobalCount);
    return ResolveNamesInto(*this, dict, kGlobalItemNames, (int)kXpfGlobalCount,
                            out_values, out_ok, "resolve_globals");
}

const char* XpfPatchfinder::LastError() const {
    if (!handle_ || !fn_get_error_) return nullptr;
    typedef const char* (*fn_t)(void);
    return ((fn_t)fn_get_error_)();
}

void XpfPatchfinder::Stop() {
    if (handle_ && fn_stop_) {
        typedef void (*fn_t)(void);
        ((fn_t)fn_stop_)();
    }
    started_ = false;
    dict_ = nullptr;
}

const char* const* XpfPatchfinder::OffsetItemNames(int* count) {
    if (count) *count = kXpfFieldCount;
    return kOffsetItemNames;
}

// 第 101 轮：19 字段的 libxpf 符号依据表（19 条，与 OffsetItemNames() 同序）
const XpfPatchfinder::OffsetItemSpec* XpfPatchfinder::OffsetItemSpecs(int* count) {
    if (count) *count = (int)kXpfFieldCount;
    return kOffsetItemSpecs;
}

const char* XpfPatchfinder::OffsetItemReasonCode(int idx) {
    if (idx < 0 || idx >= (int)kXpfFieldCount) return nullptr;
    return kOffsetItemSpecs[idx].reason_code;
}

const char* XpfPatchfinder::OffsetItemReasonText(int idx) {
    if (idx < 0 || idx >= (int)kXpfFieldCount) return nullptr;
    return kOffsetItemSpecs[idx].reason_text;
}

const char* const* XpfPatchfinder::ItemPrefixes(int* count) {
    if (count) {
        int n = 0;
        while (kItemPrefixes[n]) n++;
        *count = n;
    }
    return kItemPrefixes;
}

const char* const* XpfPatchfinder::GlobalItemNames(int* count) {
    if (count) *count = (int)kXpfGlobalCount;
    return kGlobalItemNames;
}

// ----------------------------------------------------------------------------
// 第 15 轮：lara.kernelcache_path（样本 libuiopsersvc:1304 "lara.kernelcache_path"）
//   样本在 lara.* 一组里把 kernelcache 的路径保存为字符串（不是数值），
//   这里从 UserOffsetStore 裸键读回，交给 _xpf_start_with_kernel_path()。
// ----------------------------------------------------------------------------
bool XpfPatchfinder::StoredKernelPath(char* out, size_t out_size) {
    return UserOffsetStore::LoadStringRaw("lara.kernelcache_path", out, out_size);
}

bool XpfPatchfinder::StartWithStoredKernelPath() {
    // 先确保 libxpf 已 dlopen（失败时 Load 打日志并返回 false，后续 Start 也会因 !handle_ 返回）
    Load();
    char path[512] = {0};
    if (!StoredKernelPath(path, sizeof(path)) || !path[0]) {
        printf("[-] XpfPatchfinder: lara.kernelcache_path not set\n");
        return false;
    }
    printf("[*] XpfPatchfinder: lara.kernelcache_path = %s\n", path);
    return StartWithKernelPath(path);
}

} // namespace kernel
