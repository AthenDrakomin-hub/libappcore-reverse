// IOffsetProvider.h - 内核结构偏移提供器接口
// 逆向自 libappcore.dylib (kernel::IOffsetProvider)
#pragma once
#include <cstdint>

namespace kernel {

// 内核结构体偏移表接口
// 不同 iOS 版本的内核结构体布局不同，需要对应版本的偏移表
class IOffsetProvider {
public:
    virtual ~IOffsetProvider() = default;

    // proc_t 结构体偏移
    virtual uint32_t ProcProcRO() const = 0;           // proc->p_proc_ro
    virtual uint32_t ProcROUcred() const = 0;          // proc_ro->p_ucred
    virtual uint32_t ProcROTask() const = 0;           // proc_ro->task
    virtual uint32_t ProcPid() const = 0;              // proc->p_pid
    virtual uint32_t ProcListNext() const = 0;         // proc->p_list_next

    // ucred 结构体偏移
    virtual uint32_t UcredUID() const = 0;             // ucred->cr_uid
    virtual uint32_t UcredRUID() const = 0;            // ucred->cr_ruid
    virtual uint32_t UcredSVUID() const = 0;           // ucred->cr_svuid
    virtual uint32_t UcredGID() const = 0;             // ucred->cr_gid
    virtual uint32_t UcredGroups() const = 0;          // ucred->cr_groups
    virtual uint32_t LabelSandbox() const = 0;         // ucred->cr_label (sandbox)
    virtual uint32_t LabelAMFI() const = 0;            // ucred->cr_label (AMFI)

    // task 结构体偏移
    virtual uint32_t TaskItkSpace() const = 0;         // task->itk_space
    virtual uint32_t TaskVMMap() const = 0;            // task->map

    // ipc_port 结构体偏移
    virtual uint32_t IpcPortKObject() const = 0;       // ipc_port->ip_kobject
    virtual uint32_t IpcPortRights() const = 0;        // ipc_port->ip_rights
    virtual uint32_t IpcPortNSRequests() const = 0;    // ipc_port->ip_nsrequest

    // vm_map 偏移
    virtual uint32_t VMMapHdr() const = 0;             // vm_map->hdr
    virtual uint32_t VMMapEntryLink() const = 0;       // vm_map_entry->links

    // 内核全局符号
    virtual uint64_t KernelTextBase() const = 0;       // 内核代码基址 (运行时确定)
    virtual uint64_t Allproc() const = 0;              // allproc 全局变量
    virtual uint64_t KernelSlide() const = 0;          // KASLR slide

    // iOS 版本信息
    virtual int MajorVersion() const = 0;
    virtual const char* VersionString() const = 0;

    // 本偏移表是否为「运行时解析」占位表（iOS 17 / 18 / 26）
    // true 表示表内数值全为 0，真实偏移由 libxpf.dylib 的 patchfinder 从 kernelcache 解出
    virtual bool RequiresRuntimeResolve() const { return false; }

    // ---- 样本 80 个 off_* 偏移键（第 17 轮）----------------------------------
    // 只有 OffsetProviderRuntimeXpf（17/18/26）会读回 lara.offset.off_* 的 80 项，
    // 其余硬编码表不读，默认返回 0 / false。
    //   SampleOverrideCount() : 80 项里用户落盘后命中（有值）的个数
    //   SampleField(idx)      : 第 idx 项（0..79，顺序 = 样本出现顺序）的值，未命中为 0
    //   SampleFieldFound(idx) : 第 idx 项是否命中
    virtual int SampleOverrideCount() const { return 0; }
    virtual uint64_t SampleField(int idx) const { (void)idx; return 0; }
    virtual bool SampleFieldFound(int idx) const { (void)idx; return false; }
};

} // namespace kernel
