// VersionedOffsetProvider.cpp - 多版本内核偏移表实现
// 偏移值参考: Dopamine/libjailbreak, Fugu15, XNU 源码
// 注意: 具体偏移需按 iOS 版本和设备型号验证
#include "kernel/VersionedOffsetProvider.h"
#include "kernel/UserOffsetStore.h"
#include "kernel/XpfPatchfinder.h"
#include "kernel/KernelStructLayout.h"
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
// 第 53 轮：iOS 12-16 硬编码偏移表收口为单表 kIosOffsetTables[] + 单一 provider 类
//   原 5 个类（OffsetProvideriOS12..16）各 19 个单行 getter，共 95 个重复定义；
//   这里合并成一张表 + 一个 OffsetProviderStatic，数值逐项照原（语义完全等价）。
//   字段顺序 == IOffsetProvider.h 的 19 个虚函数声明顺序：
//     ProcProcRO, ProcROUcred, ProcROTask, ProcPid, ProcListNext,
//     UcredUID, UcredRUID, UcredSVUID, UcredGID, UcredGroups,
//     LabelSandbox, LabelAMFI, TaskItkSpace, TaskVMMap,
//     IpcPortKObject, IpcPortRights, IpcPortNSRequests, VMMapHdr, VMMapEntryLink
// ============================================================================
namespace {

struct IosOffsetTable {
    int major;
    const char* label;
    uint32_t proc_proc_ro;
    uint32_t proc_ro_ucred;
    uint32_t proc_ro_task;
    uint32_t proc_pid;
    uint32_t proc_list_next;
    uint32_t ucred_uid;
    uint32_t ucred_ruid;
    uint32_t ucred_svuid;
    uint32_t ucred_gid;
    uint32_t ucred_groups;
    uint32_t label_sandbox;
    uint32_t label_amfi;
    uint32_t task_itk_space;
    uint32_t task_vmmap;
    uint32_t ipc_port_kobject;
    uint32_t ipc_port_rights;
    uint32_t ipc_port_nsrequests;
    uint32_t vmmap_hdr;
    uint32_t vmmap_entry_link;
};

const IosOffsetTable kIosOffsetTables[] = {
    // iOS 15 偏移表 (基于 Dopamine libjailbreak, A12+)
    {15, "iOS 15.x", 0x20, 0x10, 0x18, 0x68, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28,
     0x78, 0x80,
     0x388, 0x28,
     0x48, 0x18, 0x58,
     0x10, 0x08},
    // iOS 16 偏移表 (基于 Dopamine 2, A12+)
    {16, "iOS 16.x", 0x20, 0x10, 0x18, 0x68, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28,
     0x78, 0x80,
     0x388, 0x28,
     0x48, 0x18, 0x58,
     0x10, 0x08},
    // iOS 14 偏移表 (基于 Taurine/unc0ver)
    {14, "iOS 14.x", 0x20, 0x10, 0x18, 0x60, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28,
     0x78, 0x80,
     0x380, 0x28,
     0x40, 0x18, 0x50,
     0x10, 0x08},
    // iOS 13 偏移表 (基于 checkra1n/unc0ver)
    {13, "iOS 13.x", 0x18, 0x10, 0x18, 0x60, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28,
     0x78, 0x80,
     0x380, 0x28,
     0x40, 0x18, 0x50,
     0x10, 0x08},
    // iOS 12 偏移表 (基于 unc0ver/checkra1n)
    {12, "iOS 12.x", 0x18, 0x10, 0x18, 0x60, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28,
     0x78, 0x80,
     0x380, 0x28,
     0x40, 0x18, 0x50,
     0x10, 0x08},
};

static_assert(sizeof(kIosOffsetTables) / sizeof(kIosOffsetTables[0]) == 5,
              "kIosOffsetTables must have 5 entries (iOS 12/13/14/15/16)");

const IosOffsetTable* IosTableForMajor(int major) {
    for (int i = 0; i < (int)(sizeof(kIosOffsetTables) / sizeof(kIosOffsetTables[0])); i++) {
        if (kIosOffsetTables[i].major == major) return &kIosOffsetTables[i];
    }
    return nullptr;
}

class OffsetProviderStatic : public IOffsetProvider {
public:
    explicit OffsetProviderStatic(const IosOffsetTable& t) : t_(t) {}

    uint32_t ProcProcRO() const override { return t_.proc_proc_ro; }
    uint32_t ProcROUcred() const override { return t_.proc_ro_ucred; }
    uint32_t ProcROTask() const override { return t_.proc_ro_task; }
    uint32_t ProcPid() const override { return t_.proc_pid; }
    uint32_t ProcListNext() const override { return t_.proc_list_next; }

    uint32_t UcredUID() const override { return t_.ucred_uid; }
    uint32_t UcredRUID() const override { return t_.ucred_ruid; }
    uint32_t UcredSVUID() const override { return t_.ucred_svuid; }
    uint32_t UcredGID() const override { return t_.ucred_gid; }
    uint32_t UcredGroups() const override { return t_.ucred_groups; }
    uint32_t LabelSandbox() const override { return t_.label_sandbox; }
    uint32_t LabelAMFI() const override { return t_.label_amfi; }

    uint32_t TaskItkSpace() const override { return t_.task_itk_space; }
    uint32_t TaskVMMap() const override { return t_.task_vmmap; }

    uint32_t IpcPortKObject() const override { return t_.ipc_port_kobject; }
    uint32_t IpcPortRights() const override { return t_.ipc_port_rights; }
    uint32_t IpcPortNSRequests() const override { return t_.ipc_port_nsrequests; }

    uint32_t VMMapHdr() const override { return t_.vmmap_hdr; }
    uint32_t VMMapEntryLink() const override { return t_.vmmap_entry_link; }

    // 第 103 轮查证（硬编码表 iOS 12-16 分支）：text base / slide 是内核内存里的变量值，
    //   xnu-12377 osfmk/arm64/arm_vm_init.c:105 `SECURITY_READ_ONLY_LATE(vm_offset_t) vm_kernel_slide;`
    //   :125-127 `SECURITY_READ_ONLY_LATE(unsigned long) gVirtBase / gPhysBase / gPhysSize;`
    //   phystokv(pa) = pa - gPhysBase + gVirtBase（:395/:420）→ KernelTextBase == gVirtBase 值，
    //   KernelSlide == vm_kernel_slide 值（machine_routines.c:1913 `slid_vaddr = vaddr + vm_kernel_slide`）。
    //   二者都是变量内容不是符号地址/结构偏移，头文件里没有常量可推 → 仍 0（需 kernel rw 读内存）
    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }

    int MajorVersion() const override { return t_.major; }
    const char* VersionString() const override { return t_.label; }

private:
    const IosOffsetTable& t_;
};

} // namespace

// ============================================================================
// 第 100 轮：libxpf 运行时解析链路接线
//   接线前：XpfPatchfinder 只在 VersionedOffsetProvider.cpp 被 #include，全仓零调用点
//   → OffsetProviderRuntimeXpf 的 19 字段除 lara.offset.* 用户覆盖外恒为 0（iOS 17/18/26 只是占位）。
//   接线后：provider 构造时真跑一遍 libxpf 链路：
//     XpfPatchfinder::Shared()
//       → StartWithStoredKernelPath()  （dlopen libxpf + lara.kernelcache_path + _xpf_start_with_kernel_path）
//       → ConstructOffsetDictionary()   （_xpf_construct_offset_dictionary）
//       → ResolveOffsetSet(dict, ...)   （_xpf_item_resolve；kOffsetItemNames 19 项里仅 1 项有字典名）
//   解析结果进程级缓存（kernelcache 解析很重；RefreshOffsetSummary / Sploit 会重复构造 provider）。
//   优先级：用户覆盖（lara.offset.*）> libxpf 解析值；解析值只填 fields_[i] == 0 的空位。
//   未设 lara.kernelcache_path 时直接跳过（不 dlopen、不锁死 → 之后设上仍可重试）。
// ============================================================================
namespace {

struct XpfResolveCache {
    bool attempted = false;     // 已用 kernelcache_path 试过（成功或失败）
    bool started = false;       // _xpf_start_with_kernel_path 成功
    void* dict = nullptr;       // _xpf_construct_offset_dictionary 句柄
    int resolved = 0;           // ResolveOffsetSet 命中项数
    uint64_t values[kXpfFieldCount] = {0};
    bool ok[kXpfFieldCount] = {false};
    // 第 102 轮：ResolveGlobals 14 项（libxpf 全有字典名，与 19 字段的 18 个 nullptr 不同）
    int global_resolved = 0;
    uint64_t global_values[kXpfGlobalCount] = {0};
    bool global_ok[kXpfGlobalCount] = {false};
};

XpfResolveCache& XpfCache() {
    static XpfResolveCache cache;
    return cache;
}

bool EnsureXpfResolved() {
    XpfResolveCache& c = XpfCache();
    if (c.started) return true;

    // 先看 lara.kernelcache_path 是否已设置（未设就跳过：既不 dlopen 也不锁死缓存）
    char kpath[512] = {0};
    if (!XpfPatchfinder::StoredKernelPath(kpath, sizeof(kpath)) || !kpath[0]) {
        printf("[-] RuntimeXpf: lara.kernelcache_path not set; skip libxpf runtime resolve\n");
        return false;
    }
    if (c.attempted) return false;
    c.attempted = true;

    XpfPatchfinder& pf = XpfPatchfinder::Shared();
    c.started = pf.StartWithStoredKernelPath();
    if (!c.started) {
        printf("[-] RuntimeXpf: libxpf start failed (libxpf.dylib 未加载或 kernelcache 无法解析)\n");
        return false;
    }
    c.dict = pf.ConstructOffsetDictionary();
    if (!c.dict) {
        printf("[-] RuntimeXpf: libxpf offset dictionary is null\n");
        return false;
    }
    c.resolved = pf.ResolveOffsetSet(c.dict, c.values, c.ok);
    printf("[+] RuntimeXpf: libxpf resolved %d/%d offset field(s)\n",
           c.resolved, (int)kXpfFieldCount);
    for (int i = 0; i < (int)kXpfFieldCount; i++) {
        if (c.ok[i]) {
            printf("[+] RuntimeXpf: libxpf field[%d] = 0x%llx\n",
                   i, (unsigned long long)c.values[i]);
        }
    }
    // 第 102 轮：ResolveGlobals 14 项（kGlobalItemNames 全非空 → 全部会真正走 _xpf_item_resolve）
    c.global_resolved = pf.ResolveGlobals(c.dict, c.global_values, c.global_ok);
    printf("[+] RuntimeXpf: libxpf resolved %d/%d global item(s)\n",
           c.global_resolved, (int)kXpfGlobalCount);
    for (int i = 0; i < (int)kXpfGlobalCount; i++) {
        if (c.global_ok[i]) {
            printf("[+] RuntimeXpf: libxpf global[%d] = 0x%llx\n",
                   i, (unsigned long long)c.global_values[i]);
        }
    }
    return true;
}

} // namespace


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

        // 第 100 轮：libxpf 运行时解析接线（用户覆盖优先；解析值只填 fields_[i] == 0 的空位）
        xpf_started_ = EnsureXpfResolved();
        if (xpf_started_) {
            XpfResolveCache& xc = XpfCache();
            xpf_resolved_count_ = xc.resolved;
            for (int i = 0; i < (int)kXpfFieldCount; i++) {
                if (xc.ok[i] && fields_[i] == 0) {
                    fields_[i] = xc.values[i];
                    xpf_applied_count_++;
                }
            }
            if (xpf_applied_count_ > 0) {
                printf("[+] RuntimeXpf: applied %d libxpf-resolved offset(s)\n", xpf_applied_count_);
            }

            // 第 102 轮：ResolveGlobals 14 项接入（全局符号 / 结构尺寸）
            //   与 19 字段不同：kGlobalItemNames 14 项全非空，全部真走 _xpf_item_resolve；
            //   fake libxpf 实测命中 kXpfGlobalAllproc / proc.struct_size / vm_map.pmap /
            //   mac_label_set 4 项。Allproc() 直接消费 kXpfGlobalAllproc。
            xpf_global_resolved_count_ = xc.global_resolved;
            for (int i = 0; i < (int)kXpfGlobalCount; i++) {
                if (xc.global_ok[i]) {
                    global_fields_[i] = xc.global_values[i];
                    global_found_[i] = true;   // 第 102 轮：GlobalFieldFound() 的标记
                    xpf_global_applied_count_++;
                }
            }
            if (xpf_global_applied_count_ > 0) {
                printf("[+] RuntimeXpf: applied %d libxpf-resolved global item(s)\n",
                       xpf_global_applied_count_);
            }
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

    // 第 102 轮：14 项 globals 里没有 kernel text base / kernel slide 项（kGlobalItemNames 见
    //   XpfPatchfinder.cpp：allproc / kernproc / rootvnode / pointer_mask / T1SZ_BOOT /
    //   proc.struct_size / vm_map.pmap / thread.machine_contextData / machine_CpuDatap /
    //   machine_kstackptr / thread.recover / mac_label_set / proc_apply_sandbox / exception_return）；
    //   kernelSymbol.gVirtBase / gPhysBase 不在 14 项里且语义不是 text base → 不猜，仍为 0。
    // 第 103 轮补查（libxpf 侧）：样本 libxpf.dylib strings 里有 kernelSymbol.gVirtBase /
    //   kernelSymbol.gPhysBase / gPhysSize / phystokv / ptov_table / pmap_bootstrap / arm_vm_init，
    //   但 (a) 它们不在 kGlobalItemNames 14 项里，(b) kernelSymbol.* 经 ResolveItem 拿的是
    //   **符号地址**（不是变量值），(c) 没有内核内存读 → 拿不到 gVirtBase/vm_kernel_slide 的内容。
    //   xnu 侧依据同上一分支（arm_vm_init.c:105/125-127/1826-1827）。仍为 0，不猜。
    uint64_t KernelTextBase() const override { return 0; }
    // 第 102 轮：kernelSymbol.allproc → 真值（ResolveGlobals 命中才非 0）
    uint64_t Allproc() const override { return global_fields_[kXpfGlobalAllproc]; }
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

    // 第 100 轮：libxpf 运行时解析状态（诊断用；0 项 = 未解析成功）
    bool XpfStarted() const { return xpf_started_; }
    int XpfResolvedCount() const { return xpf_resolved_count_; }
    int XpfAppliedCount() const { return xpf_applied_count_; }

    // 第 102 轮：ResolveGlobals 14 项的诊断 getter
    //   XpfGlobalResolvedCount() : ResolveGlobals 命中项数（0..14）
    //   XpfGlobalAppliedCount()  : 实际落进 global_fields_ 的项数
    //   GlobalField(idx)         : 第 idx 项值（未命中 / 越界 = 0），顺序 = XpfGlobalField
    //   GlobalFieldFound(idx)    : 第 idx 项是否解析成功
    int XpfGlobalResolvedCount() const { return xpf_global_resolved_count_; }
    int XpfGlobalAppliedCount() const { return xpf_global_applied_count_; }
    uint64_t GlobalField(int idx) const {
        if (idx < 0 || idx >= (int)kXpfGlobalCount) return 0;
        return global_fields_[idx];
    }
    bool GlobalFieldFound(int idx) const {
        if (idx < 0 || idx >= (int)kXpfGlobalCount) return false;
        return global_found_[idx];
    }

    // ---- 第 103 轮：ucred 5 项「未校验候选」接入 ---------------------------------
    // 候选来源：KernelStructLayout::Candidate()（xnu-12377 头布局算出的 5 个 ucred 字段）
    // 硬约束：
    //   · 候选**不写 fields_、不走 19 个 getter 外露**（UcredUID() 等仍是 0 / libxpf 值）
    //   · 每项带验证状态（KernelStructLayout::VerifyState，进程级）：
    //       Unverified（默认）/ Anchored（锚点一致）/ Conflict（锚点不一致）
    //   · 只有 Anchored 计入 VerifiedCount()；Unverified / Conflict 都不计
    //   · 锚点校验口：AnchorVerify（通用）/ AnchorVerifyWithGlobals（libxpf 14 项）/
    //     AnchorVerifyWithStaticTable（kIosOffsetTables 的 ucred 5 项）
    int CandidateFieldCount() const { return KernelStructLayout::CandidateCount(); }
    bool CandidateOffset(int idx, uint64_t* out_value) const {
        return KernelStructLayout::Candidate(idx, out_value);
    }
    int CandidateState(int idx) const { return KernelStructLayout::VerifyStateOf(idx); }
    const char* CandidateStateName(int idx) const {
        return KernelStructLayout::VerifyStateName(KernelStructLayout::VerifyStateOf(idx));
    }
    int UnverifiedCandidateCount() const { return KernelStructLayout::UnverifiedCount(); }
    // 锚点校验通过（state == Anchored）的候选数；没校验通过的不算
    int VerifiedCount() const { return KernelStructLayout::VerifiedCount(); }

    // 锚点校验口（通用）：anchors 按 sample_name 与 19 项同名比对；返回 Anchored 数
    int AnchorVerify(const KernelStructLayout::AnchorValue* anchors, int n) {
        return KernelStructLayout::AnchorCheck(anchors, n, nullptr);
    }

    // 锚点校验口（libxpf）：用本 provider 已解析的 ResolveGlobals 14 项当锚点
    //   14 项全是 kernelSymbol.* / kernelStruct.* / kernelConstant.*，没有 ucred 字段
    //   → 名称匹配 0 项 → 全部保持 Unverified，返回 0
    int AnchorVerifyWithGlobals() {
        const char* const* gnames = XpfPatchfinder::GlobalItemNames(nullptr);
        KernelStructLayout::AnchorValue anchors[kXpfGlobalCount];
        int n = 0;
        for (int i = 0; i < (int)kXpfGlobalCount; i++) {
            if (!global_found_[i] || !gnames || !gnames[i]) continue;
            anchors[n].sample_name = gnames[i];
            anchors[n].value = global_fields_[i];
            n++;
        }
        return KernelStructLayout::AnchorCheck(anchors, n, nullptr);
    }

    // 锚点校验口（硬编码表）：拿 kIosOffsetTables 的 ucred 5 项（iOS 12-16）当锚点
    //   iOS 15/16 表 → uid/ruid/svuid/groups 4 项一致（Anchored）+ gid 冲突（表 0x24 vs 候选 0x28）
    //   未知 major → 重置为 Unverified，返回 0
    int AnchorVerifyWithStaticTable(int major) {
        const IosOffsetTable* t = IosTableForMajor(major);
        if (!t) return KernelStructLayout::AnchorCheck(nullptr, 0, nullptr);
        int n = 0;
        const char* const* names = UserOffsetStore::OffsetNames(&n);
        struct Item { int idx; uint64_t v; } a[5] = {
            {(int)kXpfUcredUID, t->ucred_uid},
            {(int)kXpfUcredRUID, t->ucred_ruid},
            {(int)kXpfUcredSVUID, t->ucred_svuid},
            {(int)kXpfUcredGID, t->ucred_gid},
            {(int)kXpfUcredGroups, t->ucred_groups},
        };
        KernelStructLayout::AnchorValue anchors[5];
        int k = 0;
        for (int i = 0; i < 5; i++) {
            if (!names || a[i].idx >= n || !names[a[i].idx]) continue;
            anchors[k].sample_name = names[a[i].idx];
            anchors[k].value = a[i].v;
            k++;
        }
        return KernelStructLayout::AnchorCheck(anchors, k, nullptr);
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
    bool xpf_started_ = false;        // 第 100 轮：libxpf start 是否成功
    int xpf_resolved_count_ = 0;      // 第 100 轮：ResolveOffsetSet 命中项数
    int xpf_applied_count_ = 0;       // 第 100 轮：实际填进 fields_ 的解析项数（空位）
    // 第 102 轮：ResolveGlobals 14 项（顺序 = XpfGlobalField）
    int xpf_global_resolved_count_ = 0;
    int xpf_global_applied_count_ = 0;
    uint64_t global_fields_[kXpfGlobalCount] = {0};
    bool global_found_[kXpfGlobalCount] = {false};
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
    // 第 53 轮：12/13/14/15/16 走 kIosOffsetTables[] 表查（原 5 个 switch 分支）
    if (const IosOffsetTable* t = IosTableForMajor(major_version)) {
        return std::make_unique<OffsetProviderStatic>(*t);
    }
    switch (major_version) {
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
