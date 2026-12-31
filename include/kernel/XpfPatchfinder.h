// XpfPatchfinder.h - libxpf.dylib patchfinder 封装（iOS 15.0 - 26.0.99 运行时偏移解析）
// 样本: samples/gtgj_signed.ipa → Payload/OPEN.app/Frameworks/libxpf.dylib
//   fat universal arm64+arm64e, 540672 B, SHA256 见 reports/round11_four_item_audit.md
// 符号表证据: .slb-scratch/strings/Frameworks_libxpf.dylib.txt:1198-1211
//   _xpf_start_with_kernel_path / _xpf_construct_offset_dictionary / _xpf_item_resolve /
//   _xpf_offset_dictionary_add_set / _xpf_set_is_supported / _xpf_get_error / _xpf_stop
//   版本谓词: _xpf_supported_1516 / _15up / _15down / _16up / _16down / _always / _arm64
//            / _xpf_supported_arm64 / _xpf_arm64_kcall_supported / _xpf_trigon_supported
// 字典项（79 个唯一名，样本 :40-260 / :1763-1983）:
//   kernelSymbol.* / kernelStruct.* / kernelConstant.* / kernelGadget.*
//
// 作用: iOS 17 / 18 / 26 没有硬编码偏移表（libuiopsersvc:1436
//   "only supported offset for iOS 15.0 - 26.0.x"），全部偏移由本库在运行时从 kernelcache 解出。
#pragma once
#include <cstdint>
#include <cstddef>

namespace kernel {

class XpfPatchfinder {
public:
    // 进程级单例（dlopen 只做一次）
    static XpfPatchfinder& Shared();

    // dlopen libxpf.dylib（默认 @executable_path/Frameworks/libxpf.dylib）
    bool Load(const char* path = "@executable_path/Frameworks/libxpf.dylib");
    bool IsLoaded() const;
    const char* LoadedPath() const;

    // 版本谓词: 依次尝试 _xpf_supported_1516 / _15up / _15down / _16up / _16down / _always
    //   version 形如 "17.3.1" / "26.0.1"，只取主版本号判定
    bool SupportedByPredicate(const char* version) const;

    // _xpf_set_is_supported() —— 样本内部判断「本设备是否在支持范围」
    bool SetIsSupported() const;

    // _xpf_start_with_kernel_path(const char* kernelcache) —— 载入 kernelcache 并建立解析上下文
    // 返回 true 表示起点函数返回 0 / 非空
    bool StartWithKernelPath(const char* kernelcachePath);

    // _xpf_construct_offset_dictionary() —— 返回字典句柄（样本内部为 CFDictionary/指针）
    // 无 kernelcache 时返回 nullptr
    void* ConstructOffsetDictionary();

    // _xpf_item_resolve(dict, itemName, outValue) —— 解析单项
    bool ResolveItem(void* dict, const char* itemName, uint64_t* outValue);

    // 把 19 个 IOffsetProvider 字段对应的 xpf 项一口气解析出来
    //   out_values[19] 按 IOffsetProvider 的枚举顺序排布（见 XpfOffsetField）
    //   out_ok[19]     该项是否解析成功
    // 返回成功项数
    int ResolveOffsetSet(void* dict, uint64_t* out_values, bool* out_ok);

    // 把 libxpf 字典里 14 个全局符号 / 结构尺寸项解析出来（见 XpfGlobalField）
    //   对应样本 lara.* 里能用 xpf 直接得到的量（allproc / kernproc / rootvnode /
    //   pointer_mask / t1sz_boot / proc.struct_size / vm_map.pmap / thread.*）
    int ResolveGlobals(void* dict, uint64_t* out_values, bool* out_ok);

    // _xpf_get_error() —— 最近错误（样本里是 const char* / CFString 指针，返回 UTF8 视图）
    const char* LastError() const;

    // _xpf_stop() —— 释放解析上下文
    void Stop();

    // ---- 静态表 ----
    // xpf 字典里与 IOffsetProvider 19 字段对应的项名（按 IOffsetProvider 顺序）
    static const char* const* OffsetItemNames(int* count);

    // ---- 第 101 轮：19 字段的 libxpf 符号依据表（逐项，不猜）----
    //   对 kOffsetItemNames 里 18 个 nullptr 项逐个排查 libxpf 的导出面：
    //     · 79 个字典名（kernelSymbol.* / kernelStruct.* / kernelConstant.* / kernelGadget.*）
    //     · 158 个 _xpf_find_<...> 导出（与 79 个名字一一对应）
    //   有同义字典项 → xpf_item 非空、reason_code = "direct"；
    //   无依据 → xpf_item = nullptr，reason_code 记缺口类别，reason_text 写明为什么不能换算。
    struct OffsetItemSpec {
        const char* sample_name;   // 与 UserOffsetStore::OffsetNames 同序（off_task_itk_space …）
        const char* xpf_item;      // libxpf 字典项名（无依据 = nullptr），与 OffsetItemNames() 逐项一致
        const char* xpf_finder;    // 对应 _xpf_find_<...> 导出名（无依据 = nullptr）
        const char* reason_code;   // direct | no-struct-field | no-struct-in-xpf |
                                   // symbol-not-offset | sibling-field-only
        const char* reason_text;   // 中文依据 / 缺口说明
    };
    static const OffsetItemSpec* OffsetItemSpecs(int* count);   // 19 条
    static const char* OffsetItemReasonCode(int idx);           // 越界返回 nullptr
    static const char* OffsetItemReasonText(int idx);           // 越界返回 nullptr

    // xpf 字典的 4 类前缀（kernelSymbol/kernelStruct/kernelConstant/kernelGadget）
    static const char* const* ItemPrefixes(int* count);

    // 14 个全局符号 / 结构尺寸项名（与 XpfGlobalField 同序）
    static const char* const* GlobalItemNames(int* count);

    // 第 15 轮：lara.kernelcache_path（样本 libuiopsersvc:1304）—— 用户保存的 kernelcache 路径
    //   裸键（不带 lara.offset. 前缀），值按字符串存于 UserOffsetStore；
    //   读不到返回 false
    static bool StoredKernelPath(char* out, size_t out_size);

    // Load() → 读 lara.kernelcache_path → StartWithKernelPath(路径)
    //   任何一步失败返回 false（未设路径 / libxpf 未加载 / start 失败）
    bool StartWithStoredKernelPath();

private:
    XpfPatchfinder() = default;
    XpfPatchfinder(const XpfPatchfinder&) = delete;
    XpfPatchfinder& operator=(const XpfPatchfinder&) = delete;

    void* handle_ = nullptr;
    const char* loaded_path_ = nullptr;
    void* dict_ = nullptr;
    bool started_ = false;
    bool load_attempted_ = false;

    // 解析出的函数指针（dlsym 结果，签名见注释：按调用点推断，真机需验证）
    void* fn_start_ = nullptr;        // int  (*)(const char*)
    void* fn_construct_ = nullptr;    // void*(*)(void)
    void* fn_item_resolve_ = nullptr; // int  (*)(void*, const char*, void*)
    void* fn_set_supported_ = nullptr;// int  (*)(void)
    void* fn_get_error_ = nullptr;    // const char* (*)(void)
    void* fn_stop_ = nullptr;         // void (*)(void)
};

// IOffsetProvider 19 字段在 xpf 项数组里的下标（与 ResolveOffsetSet 的输出顺序一致）
enum XpfOffsetField {
    kXpfProcProcRO = 0,
    kXpfProcROUcred,
    kXpfProcROTask,
    kXpfProcPid,
    kXpfProcListNext,
    kXpfUcredUID,
    kXpfUcredRUID,
    kXpfUcredSVUID,
    kXpfUcredGID,
    kXpfUcredGroups,
    kXpfLabelSandbox,
    kXpfLabelAMFI,
    kXpfTaskItkSpace,
    kXpfTaskVMMap,
    kXpfIpcPortKObject,
    kXpfIpcPortRights,
    kXpfIpcPortNSRequests,
    kXpfVMMapHdr,
    kXpfVMMapEntryLink,
    kXpfFieldCount
};

// libxpf 字典里的全局符号 / 结构尺寸项（14 项，名称均为样本 libxpf strings 里的原名）
enum XpfGlobalField {
    kXpfGlobalAllproc = 0,              // kernelSymbol.allproc
    kXpfGlobalKernproc,                 // kernelSymbol.kernproc
    kXpfGlobalRootvnode,                // kernelSymbol.rootvnode
    kXpfGlobalPointerMask,              // kernelConstant.pointer_mask
    kXpfGlobalT1szBoot,                 // kernelConstant.T1SZ_BOOT
    kXpfGlobalProcStructSize,           // kernelStruct.proc.struct_size
    kXpfGlobalVMMapPmap,                // kernelStruct.vm_map.pmap
    kXpfGlobalThreadMachineContextData, // kernelStruct.thread.machine_contextData
    kXpfGlobalThreadMachineCpuDatap,    // kernelStruct.thread.machine_CpuDatap
    kXpfGlobalThreadMachineKstackptr,   // kernelStruct.thread.machine_kstackptr
    kXpfGlobalThreadRecover,            // kernelStruct.thread.recover
    kXpfGlobalMacLabelSet,              // kernelSymbol.mac_label_set
    kXpfGlobalProcApplySandbox,         // kernelSymbol.proc_apply_sandbox
    kXpfGlobalExceptionReturn,          // kernelSymbol.exception_return
    kXpfGlobalCount
};

} // namespace kernel
