// VersionedOffsetProvider.cpp - 多版本内核偏移表实现
// 偏移值参考: Dopamine/libjailbreak, Fugu15, XNU 源码
// 注意: 具体偏移需按 iOS 版本和设备型号验证
#include "kernel/VersionedOffsetProvider.h"
#include "kernel/UserOffsetStore.h"
#include "kernel/XpfPatchfinder.h"
#include <stddef.h>
#if defined(__APPLE__)
#include <sys/sysctl.h>
#else
// 非 Darwin（Linux 单测）：没有 sysctlbyname，统一返回失败
static inline int sysctlbyname(const char* name, void* oldp, size_t* oldlenp, void* newp,
                               size_t newlen) {
    (void)name; (void)oldp; (void)oldlenp; (void)newp; (void)newlen;
    return -1;
}
#endif
#include <stdio.h>
#include <string.h>
#include <memory>

namespace kernel {

// ============================================================================
// iOS 15 偏移表 (基于 Dopamine libjailbreak, A12+)
// ============================================================================
class OffsetProvideriOS15 : public IOffsetProvider {
public:
    uint32_t ProcProcRO() const override { return 0x20; }
    uint32_t ProcROUcred() const override { return 0x10; }
    uint32_t ProcROTask() const override { return 0x18; }
    uint32_t ProcPid() const override { return 0x68; }
    uint32_t ProcListNext() const override { return 0x08; }

    uint32_t UcredUID() const override { return 0x18; }
    uint32_t UcredRUID() const override { return 0x1c; }
    uint32_t UcredSVUID() const override { return 0x20; }
    uint32_t UcredGID() const override { return 0x24; }
    uint32_t UcredGroups() const override { return 0x28; }
    uint32_t LabelSandbox() const override { return 0x78; }
    uint32_t LabelAMFI() const override { return 0x80; }

    uint32_t TaskItkSpace() const override { return 0x388; }
    uint32_t TaskVMMap() const override { return 0x28; }

    uint32_t IpcPortKObject() const override { return 0x48; }
    uint32_t IpcPortRights() const override { return 0x18; }
    uint32_t IpcPortNSRequests() const override { return 0x58; }

    uint32_t VMMapHdr() const override { return 0x10; }
    uint32_t VMMapEntryLink() const override { return 0x08; }

    uint64_t KernelTextBase() const override { return 0; }  // 运行时确定
    uint64_t Allproc() const override { return 0; }         // 运行时确定
    uint64_t KernelSlide() const override { return 0; }     // 运行时确定

    int MajorVersion() const override { return 15; }
    const char* VersionString() const override { return "iOS 15.x"; }
};

// ============================================================================
// iOS 16 偏移表 (基于 Dopamine 2, A12+)
// ============================================================================
class OffsetProvideriOS16 : public IOffsetProvider {
public:
    uint32_t ProcProcRO() const override { return 0x20; }
    uint32_t ProcROUcred() const override { return 0x10; }
    uint32_t ProcROTask() const override { return 0x18; }
    uint32_t ProcPid() const override { return 0x68; }
    uint32_t ProcListNext() const override { return 0x08; }

    uint32_t UcredUID() const override { return 0x18; }
    uint32_t UcredRUID() const override { return 0x1c; }
    uint32_t UcredSVUID() const override { return 0x20; }
    uint32_t UcredGID() const override { return 0x24; }
    uint32_t UcredGroups() const override { return 0x28; }
    uint32_t LabelSandbox() const override { return 0x78; }
    uint32_t LabelAMFI() const override { return 0x80; }

    uint32_t TaskItkSpace() const override { return 0x388; }
    uint32_t TaskVMMap() const override { return 0x28; }

    uint32_t IpcPortKObject() const override { return 0x48; }
    uint32_t IpcPortRights() const override { return 0x18; }
    uint32_t IpcPortNSRequests() const override { return 0x58; }

    uint32_t VMMapHdr() const override { return 0x10; }
    uint32_t VMMapEntryLink() const override { return 0x08; }

    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }

    int MajorVersion() const override { return 16; }
    const char* VersionString() const override { return "iOS 16.x"; }
};

// ============================================================================
// iOS 14 偏移表 (基于 Taurine/unc0ver)
// ============================================================================
class OffsetProvideriOS14 : public IOffsetProvider {
public:
    uint32_t ProcProcRO() const override { return 0x20; }
    uint32_t ProcROUcred() const override { return 0x10; }
    uint32_t ProcROTask() const override { return 0x18; }
    uint32_t ProcPid() const override { return 0x60; }
    uint32_t ProcListNext() const override { return 0x08; }

    uint32_t UcredUID() const override { return 0x18; }
    uint32_t UcredRUID() const override { return 0x1c; }
    uint32_t UcredSVUID() const override { return 0x20; }
    uint32_t UcredGID() const override { return 0x24; }
    uint32_t UcredGroups() const override { return 0x28; }
    uint32_t LabelSandbox() const override { return 0x78; }
    uint32_t LabelAMFI() const override { return 0x80; }

    uint32_t TaskItkSpace() const override { return 0x380; }
    uint32_t TaskVMMap() const override { return 0x28; }

    uint32_t IpcPortKObject() const override { return 0x40; }
    uint32_t IpcPortRights() const override { return 0x18; }
    uint32_t IpcPortNSRequests() const override { return 0x50; }

    uint32_t VMMapHdr() const override { return 0x10; }
    uint32_t VMMapEntryLink() const override { return 0x08; }

    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }

    int MajorVersion() const override { return 14; }
    const char* VersionString() const override { return "iOS 14.x"; }
};

// ============================================================================
// iOS 13 偏移表 (基于 checkra1n/unc0ver)
// ============================================================================
class OffsetProvideriOS13 : public IOffsetProvider {
public:
    uint32_t ProcProcRO() const override { return 0x18; }
    uint32_t ProcROUcred() const override { return 0x10; }
    uint32_t ProcROTask() const override { return 0x18; }
    uint32_t ProcPid() const override { return 0x60; }
    uint32_t ProcListNext() const override { return 0x08; }

    uint32_t UcredUID() const override { return 0x18; }
    uint32_t UcredRUID() const override { return 0x1c; }
    uint32_t UcredSVUID() const override { return 0x20; }
    uint32_t UcredGID() const override { return 0x24; }
    uint32_t UcredGroups() const override { return 0x28; }
    uint32_t LabelSandbox() const override { return 0x78; }
    uint32_t LabelAMFI() const override { return 0x80; }

    uint32_t TaskItkSpace() const override { return 0x380; }
    uint32_t TaskVMMap() const override { return 0x28; }

    uint32_t IpcPortKObject() const override { return 0x40; }
    uint32_t IpcPortRights() const override { return 0x18; }
    uint32_t IpcPortNSRequests() const override { return 0x50; }

    uint32_t VMMapHdr() const override { return 0x10; }
    uint32_t VMMapEntryLink() const override { return 0x08; }

    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }

    int MajorVersion() const override { return 13; }
    const char* VersionString() const override { return "iOS 13.x"; }
};

// ============================================================================
// iOS 12 偏移表 (基于 unc0ver/checkra1n)
// ============================================================================
class OffsetProvideriOS12 : public IOffsetProvider {
public:
    uint32_t ProcProcRO() const override { return 0x18; }
    uint32_t ProcROUcred() const override { return 0x10; }
    uint32_t ProcROTask() const override { return 0x18; }
    uint32_t ProcPid() const override { return 0x60; }
    uint32_t ProcListNext() const override { return 0x08; }

    uint32_t UcredUID() const override { return 0x18; }
    uint32_t UcredRUID() const override { return 0x1c; }
    uint32_t UcredSVUID() const override { return 0x20; }
    uint32_t UcredGID() const override { return 0x24; }
    uint32_t UcredGroups() const override { return 0x28; }
    uint32_t LabelSandbox() const override { return 0x78; }
    uint32_t LabelAMFI() const override { return 0x80; }

    uint32_t TaskItkSpace() const override { return 0x380; }
    uint32_t TaskVMMap() const override { return 0x28; }

    uint32_t IpcPortKObject() const override { return 0x40; }
    uint32_t IpcPortRights() const override { return 0x18; }
    uint32_t IpcPortNSRequests() const override { return 0x50; }

    uint32_t VMMapHdr() const override { return 0x10; }
    uint32_t VMMapEntryLink() const override { return 0x08; }

    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }

    int MajorVersion() const override { return 12; }
    const char* VersionString() const override { return "iOS 12.x"; }
};

// ============================================================================
// iOS 17 / 18 / 26 运行时解析表
//   样本 libuiopsersvc 字符串 :1436 "only supported offset for iOS 15.0 - 26.0.x"
//   样本内没有任何 iOS 17+/26 的硬编码偏移数值表；偏移全部由 libxpf.dylib 在运行时
//   从 kernelcache 解析（_xpf_construct_offset_dictionary 等 79 个 kernelSymbol.* 项）。
//   因此本表所有字段返回 0，并以 RequiresRuntimeResolve() == true 标记「待填充」。
// ============================================================================
class OffsetProviderRuntimeXpf : public IOffsetProvider {
public:
    explicit OffsetProviderRuntimeXpf(int major) : major_(major) {
        // 19 个结构偏移字段：默认 0（= 待 libxpf 运行时解析）
        // 若用户曾在样本里手工量过偏移并落盘（lara.offset.<name>），这里优先读回。
        // 证据: libuiopsersvc:1421 "lara.offset.%s" / :1425 "(offs) (user-set) %s = 0x%x"
        //       / :1437 "(offs) loaded user-saved offsets above"
        int n = 0;
        const char* const* names = UserOffsetStore::OffsetNames(&n);
        if (n > (int)kXpfFieldCount) n = (int)kXpfFieldCount;
        uint64_t vals[kXpfFieldCount] = {0};
        bool found[kXpfFieldCount] = {false};
        user_override_count_ = UserOffsetStore::LoadAll(names, n, vals, found);
        for (int i = 0; i < n; i++) {
            if (found[i]) {
                fields_[i] = vals[i];
                printf("[+] RuntimeXpf: user-set offset %s = 0x%llx\n", names[i],
                       (unsigned long long)vals[i]);
            }
        }
        if (user_override_count_ > 0) {
            printf("[+] RuntimeXpf: loaded %d user-saved offset(s) (lara.offset.*)\n",
                   user_override_count_);
        }

        // 第 17 轮：样本全部 80 个 off_* 偏移键（:1312-1335 + :1365-1420）
        //   与上面 19 项同一存储前缀 lara.offset.<name>；
        //   同名的 12 个字段在上面已经读回，这里把 80 项整表读出来供后续消费。
        int sn = 0;
        UserOffsetStore::SampleOffsetNames(&sn);
        if (sn > (int)kSampleFieldMax) sn = (int)kSampleFieldMax;
        sample_override_count_ = UserOffsetStore::LoadSampleOffsets(sample_fields_, sample_found_);
        if (sample_override_count_ > 0) {
            printf("[+] RuntimeXpf: loaded %d sample offset(s) (lara.offset.off_*, 80-key table)\n",
                   sample_override_count_);
        }
    }

    uint32_t ProcProcRO() const override { return (uint32_t)fields_[kXpfProcProcRO]; }
    uint32_t ProcROUcred() const override { return (uint32_t)fields_[kXpfProcROUcred]; }
    uint32_t ProcROTask() const override { return (uint32_t)fields_[kXpfProcROTask]; }
    uint32_t ProcPid() const override { return (uint32_t)fields_[kXpfProcPid]; }
    uint32_t ProcListNext() const override { return (uint32_t)fields_[kXpfProcListNext]; }

    uint32_t UcredUID() const override { return (uint32_t)fields_[kXpfUcredUID]; }
    uint32_t UcredRUID() const override { return (uint32_t)fields_[kXpfUcredRUID]; }
    uint32_t UcredSVUID() const override { return (uint32_t)fields_[kXpfUcredSVUID]; }
    uint32_t UcredGID() const override { return (uint32_t)fields_[kXpfUcredGID]; }
    uint32_t UcredGroups() const override { return (uint32_t)fields_[kXpfUcredGroups]; }
    uint32_t LabelSandbox() const override { return (uint32_t)fields_[kXpfLabelSandbox]; }
    uint32_t LabelAMFI() const override { return (uint32_t)fields_[kXpfLabelAMFI]; }

    uint32_t TaskItkSpace() const override { return (uint32_t)fields_[kXpfTaskItkSpace]; }
    uint32_t TaskVMMap() const override { return (uint32_t)fields_[kXpfTaskVMMap]; }

    uint32_t IpcPortKObject() const override { return (uint32_t)fields_[kXpfIpcPortKObject]; }
    uint32_t IpcPortRights() const override { return (uint32_t)fields_[kXpfIpcPortRights]; }
    uint32_t IpcPortNSRequests() const override { return (uint32_t)fields_[kXpfIpcPortNSRequests]; }

    uint32_t VMMapHdr() const override { return (uint32_t)fields_[kXpfVMMapHdr]; }
    uint32_t VMMapEntryLink() const override { return (uint32_t)fields_[kXpfVMMapEntryLink]; }

    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }

    int MajorVersion() const override { return major_; }
    const char* VersionString() const override {
        switch (major_) {
            case 17: return "iOS 17.x (runtime patchfinder, libxpf)";
            case 18: return "iOS 18.x (runtime patchfinder, libxpf)";
            case 26: return "iOS 26.x (runtime patchfinder, libxpf)";
            default: return "iOS (runtime patchfinder, libxpf)";
        }
    }

    // 偏移需由 libxpf 的 patchfinder 在运行时解析后填充
    //（用户手工覆盖项只是其中一部分，其余仍待解析）
    bool RequiresRuntimeResolve() const override { return true; }

    // 覆盖项个数 + 直接取字段（供测试 / 诊断用）
    int UserOverrideCount() const { return user_override_count_; }
    uint64_t Field(int idx) const {
        if (idx < 0 || idx >= (int)kXpfFieldCount) return 0;
        return fields_[idx];
    }

    // 第 17 轮：样本 80 个 off_* 偏移键（lara.offset.off_*）
    int SampleOverrideCount() const override { return sample_override_count_; }
    uint64_t SampleField(int idx) const override {
        if (idx < 0 || idx >= (int)kSampleFieldMax) return 0;
        return sample_fields_[idx];
    }
    bool SampleFieldFound(int idx) const override {
        if (idx < 0 || idx >= (int)kSampleFieldMax) return false;
        return sample_found_[idx];
    }

private:
    // 80 = kSampleOffsetNames 项数（UserOffsetStore.cpp，第 16 轮）
    static const int kSampleFieldMax = 80;
    int major_;
    uint64_t fields_[kXpfFieldCount] = {0};
    int user_override_count_ = 0;
    uint64_t sample_fields_[kSampleFieldMax] = {0};
    bool sample_found_[kSampleFieldMax] = {false};
    int sample_override_count_ = 0;
};

// ============================================================================
// VersionedOffsetProvider 实现
// ============================================================================

int VersionedOffsetProvider::DetectIOSVersion() {
    // 优先读 kern.osproductversion（形如 "17.3.1"，iOS 12+ 提供）
    char product[64] = {0};
    size_t psize = sizeof(product) - 1;
    if (sysctlbyname("kern.osproductversion", product, &psize, nullptr, 0) == 0 && product[0]) {
        int major = 0;
        if (sscanf(product, "%d", &major) == 1) {
            printf("[+] Detected iOS version: %s (major=%d)\n", product, major);
            return major;
        }
    }

    // 退回 kern.osversion（build 号，如 "21E5184i"）无法直接得出主版本时返回 0
    char build[64] = {0};
    size_t bsize = sizeof(build) - 1;
    if (sysctlbyname("kern.osversion", build, &bsize, nullptr, 0) != 0 || !build[0]) {
        printf("[-] Cannot detect iOS version\n");
        return 0;
    }
    printf("[-] Only build string available: %s\n", build);
    return 0;
}

std::unique_ptr<IOffsetProvider> VersionedOffsetProvider::SelectOffsetTable(int major_version) {
    switch (major_version) {
        case 12: return std::make_unique<OffsetProvideriOS12>();
        case 13: return std::make_unique<OffsetProvideriOS13>();
        case 14: return std::make_unique<OffsetProvideriOS14>();
        case 15: return std::make_unique<OffsetProvideriOS15>();
        case 16: return std::make_unique<OffsetProvideriOS16>();
        case 17:
        case 18:
        case 26:
            // iOS 17 / 18 / 26：无硬编码偏移表，返回运行时解析占位表
            return std::make_unique<OffsetProviderRuntimeXpf>(major_version);
        default:
            printf("[-] Unsupported iOS version: %d\n", major_version);
            return nullptr;
    }
}

std::unique_ptr<IOffsetProvider> VersionedOffsetProvider::MakeOffsetProvider() {
    int major = DetectIOSVersion();
    if (major == 0) return nullptr;
    return SelectOffsetTable(major);
}

} // namespace kernel
