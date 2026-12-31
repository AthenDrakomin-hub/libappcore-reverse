// KernelStructAccessor.h - 基于 IOffsetProvider 19 字段偏移的内核结构访问器
// 第 20 轮：把 IOffsetProvider 的 19 个偏移访问器（+ 80 项 SampleField）做成统一消费入口，
//          供 KernelUcredStealer / 其它内核原语复用，避免各处重复手写「读 + 偏移」并各自漏判 0。
//
// 语义约定：
//   - 偏移 == 0 视为「该版本未解析」（iOS 17/18/26 的 OffsetProviderRuntimeXpf 全为 0），
//     所有读/写直接返回 false，不下发 0 偏移的读请求（避免读到结构头部垃圾值）。
//   - base == 0 视为无效地址，直接返回 false。
//   - 读成功判据：IKernelMemory::Read 返回的字节数 == sizeof(T)。
#pragma once
#include "IKernelMemory.h"
#include "IOffsetProvider.h"
#include <cstdint>

namespace kernel {

class KernelStructAccessor {
public:
    KernelStructAccessor(IKernelMemory* km, IOffsetProvider* off);

    bool Valid() const { return km_ != nullptr && off_ != nullptr; }
    IKernelMemory* Memory() const { return km_; }
    IOffsetProvider* Offsets() const { return off_; }

    // ---- 原始读写（偏移/地址为 0 直接失败）----
    bool ReadU32(uint64_t base, uint32_t off, uint32_t* out) const;
    bool ReadU64(uint64_t base, uint32_t off, uint64_t* out) const;
    bool WriteU32(uint64_t base, uint32_t off, uint32_t val) const;
    bool WriteU64(uint64_t base, uint32_t off, uint64_t val) const;
    bool ReadU64Abs(uint64_t addr, uint64_t* out) const;
    bool ReadU32Abs(uint64_t addr, uint32_t* out) const;

    // ---- proc_t ----
    bool ProcPid(uint64_t proc, uint32_t* out) const;          // ProcPid()
    bool ProcProcRO(uint64_t proc, uint64_t* out) const;       // ProcProcRO()
    bool ProcListNext(uint64_t proc, uint64_t* out) const;     // ProcListNext()

    // ---- proc_ro ----
    bool ProcROUcred(uint64_t proc_ro, uint64_t* out) const;   // ProcROUcred()
    bool ProcROTask(uint64_t proc_ro, uint64_t* out) const;    // ProcROTask()

    // ---- ucred ----
    bool UcredUID(uint64_t ucred, uint32_t* out) const;
    bool UcredRUID(uint64_t ucred, uint32_t* out) const;
    bool UcredSVUID(uint64_t ucred, uint32_t* out) const;
    bool UcredGID(uint64_t ucred, uint32_t* out) const;
    bool SetUcredUID(uint64_t ucred, uint32_t uid) const;
    bool SetUcredGID(uint64_t ucred, uint32_t gid) const;
    // 第 23 轮：cr_ruid / cr_svuid 的写入口（此前 PatchUID / RestoreUcred 走
    //   acc.WriteU32(ucred, offsets->UcredRUID(), …)，仍先把偏移取到外面）
    bool SetUcredRUID(uint64_t ucred, uint32_t ruid) const;
    bool SetUcredSVUID(uint64_t ucred, uint32_t svuid) const;
    // 读 cr_groups[0..count)（count 上限 16）
    bool UcredGroups(uint64_t ucred, uint32_t* out, int count) const;
    // 写 cr_groups[0..count)（第 21 轮：KernelUcredStealer::PatchGroups 的消费入口）
    bool SetUcredGroups(uint64_t ucred, const uint32_t* groups, int count) const;
    // cr_label 的两个 perpolicy 偏移（LabelSandbox / LabelAMFI）
    bool UcredLabelSandbox(uint64_t ucred, uint64_t* out) const;
    bool UcredLabelAMFI(uint64_t ucred, uint64_t* out) const;
    // 第 26 轮：cr_label 两个 perpolicy 指针的写入口（label setter 族补齐；
    //   偏移 0 / base 0 → WriteU64 早退不写）
    bool SetLabelSandbox(uint64_t ucred, uint64_t label) const;
    bool SetLabelAMFI(uint64_t ucred, uint64_t label) const;

    // ---- task ----
    bool TaskItkSpace(uint64_t task, uint64_t* out) const;
    bool TaskVMMap(uint64_t task, uint64_t* out) const;

    // ---- ipc_port ----
    bool IpcPortKObject(uint64_t port, uint64_t* out) const;
    bool IpcPortRights(uint64_t port, uint64_t* out) const;
    bool IpcPortNSRequests(uint64_t port, uint64_t* out) const;

    // ---- vm_map ----
    bool VMMapHdr(uint64_t vm_map, uint64_t* out) const;
    bool VMMapEntryLink(uint64_t entry, uint64_t* out) const;

    // ---- 组合读取（任一步失败返回 0）----
    uint64_t UcredOfProc(uint64_t proc) const;   // proc -> proc_ro -> ucred
    uint64_t TaskOfProc(uint64_t proc) const;    // proc -> proc_ro -> task

    // ---- 进程链表（allproc -> p_list_le_next）----
    // 最多走 max_walk 步（防坏链/自环）；找到返回 proc 地址，否则 0
    uint64_t FindProcByPid(uint64_t allproc, uint32_t pid, int max_walk = 4096) const;
    // 把链上的 pid 依次写入 out，返回写入个数（最多 max_count 个，max_walk 步内）
    int WalkProcPids(uint64_t allproc, uint32_t* pids, int max_count, int max_walk = 4096) const;

    // ---- 80 项样本偏移（第 17 轮 SampleField，只对 17/18/26 有值）----
    // SampleOffset(idx): idx 越界或未命中返回 0
    uint64_t SampleOffset(int idx) const;
    bool ReadSampleU64(uint64_t base, int idx, uint64_t* out) const;
    bool ReadSampleU32(uint64_t base, int idx, uint32_t* out) const;
    int SampleOffsetCount() const { return off_ ? off_->SampleOverrideCount() : 0; }

    // ---- 按结构分组的样本偏移访问（第 25 轮，见 kernel/SampleStructGroups.h）----
    // 80 项 off_* 键按 27 个内核结构分组（thread/proc/proc_ro/ucred/task/.../label），
    // 这里给出「按键名 / 按结构名」两个入口，免得调用方硬记 80 表下标。
    // SampleOffsetForName("off_proc_p_pid") == SampleOffset(13)
    uint64_t SampleOffsetForName(const char* offset_key) const;
    bool ReadSampleNamedU64(uint64_t base, const char* offset_key, uint64_t* out) const;
    bool ReadSampleNamedU32(uint64_t base, const char* offset_key, uint32_t* out) const;
    // 该结构组在 80 表里已命中（SampleFieldFound）的项数；未知组名 / off_ == nullptr → 0
    int SampleGroupResolved(const char* struct_name) const;
    // 第 36 轮：27 组里「至少有一项命中」的组数（0..27）。
    //   AcqViewCntrlr 的 status / version 以 `samplegroups=<n>/27` 暴露该值。
    //   off_ == nullptr / 无命中的组不计数 → 0。
    int SampleGroupResolvedCount() const;
    // 把组内字段按 u64 依次读出（最多 max_count 项，按组表 indices 顺序）
    //   out_values[i] = 读到的值（失败为 0）；out_found[i] = 是否成功（可传 nullptr）
    //   返回成功读出的个数（未知组名 / max_count <= 0 → 0）
    int ReadSampleGroupU64(uint64_t base, const char* struct_name,
                           uint64_t* out_values, bool* out_found, int max_count) const;
    // 第 31 轮：把组内字段按 u32 依次读出（4 字节字段用，如 proc 组的 off_proc_p_pid）
    //   语义与 ReadSampleGroupU64 同构：out_values[i] / out_found[i] 可传 nullptr；
    //   返回成功读出的个数（未知组名 / max_count <= 0 → 0）
    int ReadSampleGroupU32(uint64_t base, const char* struct_name,
                           uint32_t* out_values, bool* out_found, int max_count) const;

    // 第 27 轮：转发 IOffsetProvider::RequiresRuntimeResolve()（off_ == nullptr → false）。
    //   硬编码表（iOS 11–16）→ false；OffsetProviderRuntimeXpf 占位表（iOS 17/18/26）→ true。
    //   AcqViewCntrlr 的 status / version 输出以 `runtime=<0|1>` 暴露该值。
    bool RequiresRuntimeResolve() const;

    // ---- 19 字段（XpfOffsetField 序）↔ 80 项样本偏移的桥接（第 29 轮）----
    //   field_index 取 XpfOffsetField（kXpfProcProcRO=0 … kXpfVMMapEntryLink=18）。
    //   12 项在样本里有同名 off_* 键；7 项（ucred 5 项 + ipc_port 2 项）是语义造名，
    //   样本无同名键 → SampleIndexForField 为 -1 → 下面三个入口返回 0 / false。
    uint64_t SampleOffsetForField(int field_index) const;   // → SampleOffset(SampleIndexForField(field_index))
    bool ReadSampleFieldU64(uint64_t base, int field_index, uint64_t* out) const;
    bool ReadSampleFieldU32(uint64_t base, int field_index, uint32_t* out) const;  // 第 30 轮：4 字节字段（如 proc_p_pid）
    int SampleFieldResolved(int field_index) const;         // 0/1（off_ 的 SampleFieldFound(idx)）

    // 19 字段里非 0 的个数（硬编码表 = 19，RuntimeXpf 占位表 = 0）
    int UsableFieldCount() const;
    // 字段总数（IOffsetProvider 的 19 个偏移访问器）
    static int TotalFieldCount();

private:
    IKernelMemory* km_;
    IOffsetProvider* off_;
};

} // namespace kernel
