// KernelStructAccessor.cpp - 基于 IOffsetProvider 19 字段偏移的内核结构访问器
// 第 20 轮：把 IOffsetProvider 的 19 个偏移访问器（+ 80 项 SampleField）做成统一消费入口。
//
// 语义（与 KernelStructAccessor.h 一致）：
//   - 偏移 == 0 → 「该版本未解析」（OffsetProviderRuntimeXpf 全为 0）→ 直接返回 false
//   - base == 0 或 addr == 0 → 无效地址 → 直接返回 false
//   - 读成功判据：IKernelMemory::Read 返回字节数 == 期望长度（Write 同理）
#include "kernel/KernelStructAccessor.h"
#include "kernel/SampleStructGroups.h"   // 第 25 轮：80 项样本偏移按结构分组

namespace kernel {

namespace {
// 单次读写的统一入口：边界判定 + 期望长度校验
inline bool ReadBytes(IKernelMemory* km, uint64_t addr, void* buf, size_t len) {
    if (km == nullptr || addr == 0) return false;
    return km->Read(addr, buf, len) == (ssize_t)len;
}
inline bool WriteBytes(IKernelMemory* km, uint64_t addr, const void* buf, size_t len) {
    if (km == nullptr || addr == 0) return false;
    return km->Write(addr, buf, len) == (ssize_t)len;
}

// ---- 第 41 轮：按偏移读/写共享骨架（模板）----------------------------------
//   ReadU32/ReadU64/ReadSampleU32/ReadSampleU64 只差元素类型 T 与偏移来源；
//   WriteU32/WriteU64 只差元素类型 T。
//   off == 0 → 该版本未解析（不下发 base+0 的请求）；base == 0 / out == nullptr → false。
template <typename T>
inline bool ReadAtOffset(IKernelMemory* km, uint64_t base, uint64_t off, T* out) {
    if (out == nullptr || off == 0 || base == 0) return false;
    T v = 0;
    if (!ReadBytes(km, base + off, &v, sizeof(v))) return false;
    *out = v;
    return true;
}

template <typename T>
inline bool WriteAtOffset(IKernelMemory* km, uint64_t base, uint64_t off, T val) {
    if (off == 0 || base == 0) return false;
    return WriteBytes(km, base + off, &val, sizeof(val));
}

// ---- 第 41 轮：组内命中计数（SampleGroupResolved / SampleGroupResolvedCount 共用）----
//   g == nullptr / off == nullptr → 0；遍历 g->indices[0..g->count)，下标越界跳过，
//   命中数 = 命中 off->SampleFieldFound(idx) 的项数。
inline int CountResolvedInGroup(const SampleStructGroup* g, const IOffsetProvider* off) {
    if (g == nullptr || off == nullptr) return 0;
    int n = 0;
    for (int i = 0; i < g->count; i++) {
        int idx = g->indices[i];
        if (idx >= 0 && idx < 80 && off->SampleFieldFound(idx)) n++;
    }
    return n;
}

// ---- 第 44 轮：单字段读/写共享骨架（19 字段 getter / setter 共用）-----------
//   各结构 getter/setter 只差「IOffsetProvider 的哪一个 getter 取偏移 + 元素类型 T」，
//   统一收口成两个模板：
//     ReadFieldAt  : (off_->*getter)() 取偏移 → ReadAtOffset<T>（偏移 0 / base 0 早退）
//     WriteFieldAt : 同构写（WriteAtOffset<T>）
//   off == nullptr / getter == nullptr → false，不触达 km。
template <typename T>
inline bool ReadFieldAt(IKernelMemory* km, const IOffsetProvider* off, uint64_t base,
                        uint32_t (IOffsetProvider::*getter)() const, T* out) {
    if (off == nullptr || getter == nullptr) return false;
    return ReadAtOffset<T>(km, base, (off->*getter)(), out);
}

template <typename T>
inline bool WriteFieldAt(IKernelMemory* km, const IOffsetProvider* off, uint64_t base,
                         uint32_t (IOffsetProvider::*getter)() const, T val) {
    if (off == nullptr || getter == nullptr) return false;
    return WriteAtOffset<T>(km, base, (off->*getter)(), val);
}

// ---- 第 45 轮：绝对地址读共享骨架（ReadU64Abs / ReadU32Abs 共用）----------
//   addr == 0 / out == nullptr → false（不发读请求）；先读到临时量再回写，
//   读失败时不污染 *out（与原逐函数实现一致）。
template <typename T>
inline bool ReadAbsAt(IKernelMemory* km, uint64_t addr, T* out) {
    if (out == nullptr || addr == 0) return false;
    T v = 0;
    if (!ReadBytes(km, addr, &v, sizeof(v))) return false;
    *out = v;
    return true;
}

// ---- 第 45 轮：样本偏移键名 → 80 表下标 的统一入口 -------------------------
//   offset_key == nullptr → -1（SampleOffset / ReadSampleU64 / ReadSampleU32 均以 idx<0 早退）；
//   未知名 → SampleIndexForName 自身返回 -1。
inline int NamedSampleIndex(const char* offset_key) {
    if (offset_key == nullptr) return -1;
    return SampleIndexForName(offset_key);
}

// ---- 第 47 轮：19 字段下标 → 80 表下标 的统一入口 ---------------------------
//   SampleIndexForField 自身已对 field_index < 0 / >= 19 / 无同名键 返回 -1；
//   三个字段级入口（SampleOffsetForField / ReadSampleFieldU64 / ReadSampleFieldU32）
//   原先各自写 `int idx = SampleIndexForField(field_index); if (idx < 0) return 0/false;`，
//   本轮收口成直接传 FieldSampleIndex(field_index)：
//     SampleOffset(-1) == 0（idx < 0 守卫）→ SampleOffsetForField 返回 0
//     ReadSampleU64/ReadSampleU32(base, -1, out) → 偏移 0 → ReadAtOffset 早退 false
inline int FieldSampleIndex(int field_index) {
    return SampleIndexForField(field_index);
}

// ---- 第 49 轮：19 字段偏移 getter 表（UsableFieldCount 的 19 项直调收口）----
//   顺序 == IOffsetProvider.h 的 19 个 uint32_t 偏移 getter 声明顺序（== XpfOffsetField 序）：
//     0 ProcProcRO / 1 ProcROUcred / 2 ProcROTask / 3 ProcPid / 4 ProcListNext
//     5 UcredUID / 6 UcredRUID / 7 UcredSVUID / 8 UcredGID / 9 UcredGroups
//     10 LabelSandbox / 11 LabelAMFI / 12 TaskItkSpace / 13 TaskVMMap
//     14 IpcPortKObject / 15 IpcPortRights / 16 IpcPortNSRequests
//     17 VMMapHdr / 18 VMMapEntryLink
typedef uint32_t (IOffsetProvider::*FieldOffsetGetter)() const;
const FieldOffsetGetter kFieldOffsetGetters[19] = {
    &IOffsetProvider::ProcProcRO,        &IOffsetProvider::ProcROUcred,
    &IOffsetProvider::ProcROTask,        &IOffsetProvider::ProcPid,
    &IOffsetProvider::ProcListNext,
    &IOffsetProvider::UcredUID,          &IOffsetProvider::UcredRUID,
    &IOffsetProvider::UcredSVUID,        &IOffsetProvider::UcredGID,
    &IOffsetProvider::UcredGroups,
    &IOffsetProvider::LabelSandbox,      &IOffsetProvider::LabelAMFI,
    &IOffsetProvider::TaskItkSpace,      &IOffsetProvider::TaskVMMap,
    &IOffsetProvider::IpcPortKObject,    &IOffsetProvider::IpcPortRights,
    &IOffsetProvider::IpcPortNSRequests,
    &IOffsetProvider::VMMapHdr,          &IOffsetProvider::VMMapEntryLink,
};

// 第 52 轮：表长编译期约束 —— 与 TotalFieldCount() == 19 / IOffsetProvider 19 个
//   偏移 getter 对齐（差 1 项即编译失败，避免表与 19 字段口径漂移）。
static_assert(sizeof(kFieldOffsetGetters) / sizeof(kFieldOffsetGetters[0]) == 19,
              "kFieldOffsetGetters must have 19 entries (IOffsetProvider 19 offset getters)");

// ---- 第 50 轮：cr_groups 连续读写的公共守卫（UcredGroups / SetUcredGroups 共用）----
//   off == nullptr / count 不在 (0,16] / ucred == 0 → 0（调用方早退 false，不下发读写）；
//   否则返回 off->UcredGroups()（0 = 未解析 → 调用方同样早退 false）。
inline uint32_t UcredGroupsOffsetFor(const IOffsetProvider* off, uint64_t ucred, int count) {
    if (off == nullptr || count <= 0 || count > 16 || ucred == 0) return 0;
    return off->UcredGroups();
}
} // namespace

KernelStructAccessor::KernelStructAccessor(IKernelMemory* km, IOffsetProvider* off)
    : km_(km), off_(off) {}

// ---- 原始读写 ------------------------------------------------------------
// off == 0 视为未解析：不下发 base+0 的请求（避免读到结构体头部垃圾值）
// 第 41 轮：4 个按偏移读写函数统一走 ReadAtOffset / WriteAtOffset 模板（守卫在模板内）
bool KernelStructAccessor::ReadU32(uint64_t base, uint32_t off, uint32_t* out) const {
    return ReadAtOffset<uint32_t>(km_, base, off, out);
}

bool KernelStructAccessor::ReadU64(uint64_t base, uint32_t off, uint64_t* out) const {
    return ReadAtOffset<uint64_t>(km_, base, off, out);
}

bool KernelStructAccessor::WriteU32(uint64_t base, uint32_t off, uint32_t val) const {
    return WriteAtOffset<uint32_t>(km_, base, off, val);
}

bool KernelStructAccessor::WriteU64(uint64_t base, uint32_t off, uint64_t val) const {
    return WriteAtOffset<uint64_t>(km_, base, off, val);
}

bool KernelStructAccessor::ReadU64Abs(uint64_t addr, uint64_t* out) const {
    return ReadAbsAt<uint64_t>(km_, addr, out);
}

bool KernelStructAccessor::ReadU32Abs(uint64_t addr, uint32_t* out) const {
    return ReadAbsAt<uint32_t>(km_, addr, out);
}

// ---- proc_t --------------------------------------------------------------
bool KernelStructAccessor::ProcPid(uint64_t proc, uint32_t* out) const {
    return ReadFieldAt<uint32_t>(km_, off_, proc, &IOffsetProvider::ProcPid, out);
}

bool KernelStructAccessor::ProcProcRO(uint64_t proc, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, proc, &IOffsetProvider::ProcProcRO, out);
}

bool KernelStructAccessor::ProcListNext(uint64_t proc, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, proc, &IOffsetProvider::ProcListNext, out);
}

// ---- proc_ro -------------------------------------------------------------
bool KernelStructAccessor::ProcROUcred(uint64_t proc_ro, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, proc_ro, &IOffsetProvider::ProcROUcred, out);
}

bool KernelStructAccessor::ProcROTask(uint64_t proc_ro, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, proc_ro, &IOffsetProvider::ProcROTask, out);
}

// ---- ucred ---------------------------------------------------------------
bool KernelStructAccessor::UcredUID(uint64_t ucred, uint32_t* out) const {
    return ReadFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredUID, out);
}

bool KernelStructAccessor::UcredRUID(uint64_t ucred, uint32_t* out) const {
    return ReadFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredRUID, out);
}

bool KernelStructAccessor::UcredSVUID(uint64_t ucred, uint32_t* out) const {
    return ReadFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredSVUID, out);
}

bool KernelStructAccessor::UcredGID(uint64_t ucred, uint32_t* out) const {
    return ReadFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredGID, out);
}

bool KernelStructAccessor::SetUcredUID(uint64_t ucred, uint32_t uid) const {
    return WriteFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredUID, uid);
}

bool KernelStructAccessor::SetUcredGID(uint64_t ucred, uint32_t gid) const {
    return WriteFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredGID, gid);
}

// 第 23 轮：cr_ruid / cr_svuid 的写入口（偏移 0 → WriteU32 早退，不写）
bool KernelStructAccessor::SetUcredRUID(uint64_t ucred, uint32_t ruid) const {
    return WriteFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredRUID, ruid);
}

bool KernelStructAccessor::SetUcredSVUID(uint64_t ucred, uint32_t svuid) const {
    return WriteFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredSVUID, svuid);
}

// cr_groups[0..count)：连续 count 个 uint32（count 上限 16，见头文件）
// 第 50 轮：off == nullptr / count 上下界 / ucred == 0 / 偏移 0 守卫收口到 UcredGroupsOffsetFor
bool KernelStructAccessor::UcredGroups(uint64_t ucred, uint32_t* out, int count) const {
    if (out == nullptr) return false;
    uint32_t off = UcredGroupsOffsetFor(off_, ucred, count);
    if (off == 0) return false;
    return ReadBytes(km_, ucred + off, out, (size_t)count * sizeof(uint32_t));
}

// cr_groups[0..count) 连续写（count 上限 16，见头文件）
// 第 50 轮：守卫走 UcredGroupsOffsetFor 共享骨架
bool KernelStructAccessor::SetUcredGroups(uint64_t ucred, const uint32_t* groups, int count) const {
    if (groups == nullptr) return false;
    uint32_t off = UcredGroupsOffsetFor(off_, ucred, count);
    if (off == 0) return false;
    return WriteBytes(km_, ucred + off, groups, (size_t)count * sizeof(uint32_t));
}

bool KernelStructAccessor::UcredLabelSandbox(uint64_t ucred, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, ucred, &IOffsetProvider::LabelSandbox, out);
}

bool KernelStructAccessor::UcredLabelAMFI(uint64_t ucred, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, ucred, &IOffsetProvider::LabelAMFI, out);
}

// 第 26 轮：cr_label 两个 perpolicy 指针的写入口（偏移 0 → WriteU64 早退，不写）
bool KernelStructAccessor::SetLabelSandbox(uint64_t ucred, uint64_t label) const {
    return WriteFieldAt<uint64_t>(km_, off_, ucred, &IOffsetProvider::LabelSandbox, label);
}

bool KernelStructAccessor::SetLabelAMFI(uint64_t ucred, uint64_t label) const {
    return WriteFieldAt<uint64_t>(km_, off_, ucred, &IOffsetProvider::LabelAMFI, label);
}

// ---- task ----------------------------------------------------------------
bool KernelStructAccessor::TaskItkSpace(uint64_t task, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, task, &IOffsetProvider::TaskItkSpace, out);
}

bool KernelStructAccessor::TaskVMMap(uint64_t task, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, task, &IOffsetProvider::TaskVMMap, out);
}

// ---- ipc_port ------------------------------------------------------------
bool KernelStructAccessor::IpcPortKObject(uint64_t port, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, port, &IOffsetProvider::IpcPortKObject, out);
}

bool KernelStructAccessor::IpcPortRights(uint64_t port, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, port, &IOffsetProvider::IpcPortRights, out);
}

bool KernelStructAccessor::IpcPortNSRequests(uint64_t port, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, port, &IOffsetProvider::IpcPortNSRequests, out);
}

// ---- vm_map --------------------------------------------------------------
bool KernelStructAccessor::VMMapHdr(uint64_t vm_map, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, vm_map, &IOffsetProvider::VMMapHdr, out);
}

bool KernelStructAccessor::VMMapEntryLink(uint64_t entry, uint64_t* out) const {
    return ReadFieldAt<uint64_t>(km_, off_, entry, &IOffsetProvider::VMMapEntryLink, out);
}

// ---- 组合读取 ------------------------------------------------------------
// proc -> p_proc_ro -> p_ucred
uint64_t KernelStructAccessor::UcredOfProc(uint64_t proc) const {
    uint64_t proc_ro = 0;
    if (!ProcProcRO(proc, &proc_ro)) return 0;
    uint64_t ucred = 0;
    if (!ProcROUcred(proc_ro, &ucred)) return 0;
    return ucred;
}

// proc -> p_proc_ro -> task
uint64_t KernelStructAccessor::TaskOfProc(uint64_t proc) const {
    uint64_t proc_ro = 0;
    if (!ProcProcRO(proc, &proc_ro)) return 0;
    uint64_t task = 0;
    if (!ProcROTask(proc_ro, &task)) return 0;
    return task;
}

// ---- 进程链表 ------------------------------------------------------------
// allproc -> p_list_le_next 链（防自环，最多 max_walk 步）
uint64_t KernelStructAccessor::FindProcByPid(uint64_t allproc, uint32_t pid, int max_walk) const {
    if (allproc == 0 || max_walk <= 0) return 0;
    uint64_t cur = allproc;
    for (int i = 0; i < max_walk; i++) {
        if (cur == 0) return 0;
        uint32_t cur_pid = 0;
        if (!ProcPid(cur, &cur_pid)) return 0;
        if (cur_pid == pid) return cur;
        uint64_t next = 0;
        if (!ProcListNext(cur, &next)) return 0;
        if (next == cur) return 0;   // 自环 → 停止
        cur = next;
    }
    return 0;
}

int KernelStructAccessor::WalkProcPids(uint64_t allproc, uint32_t* pids, int max_count,
                                        int max_walk) const {
    if (allproc == 0 || pids == nullptr || max_count <= 0 || max_walk <= 0) return 0;
    int written = 0;
    uint64_t cur = allproc;
    for (int i = 0; i < max_walk && written < max_count; i++) {
        if (cur == 0) break;
        uint32_t cur_pid = 0;
        if (!ProcPid(cur, &cur_pid)) break;
        pids[written++] = cur_pid;
        uint64_t next = 0;
        if (!ProcListNext(cur, &next)) break;
        if (next == cur) break;      // 自环 → 停止
        cur = next;
    }
    return written;
}

// ---- 80 项样本偏移 --------------------------------------------------------
uint64_t KernelStructAccessor::SampleOffset(int idx) const {
    if (off_ == nullptr) return 0;
    if (idx < 0 || idx >= 80) return 0;              // 80 项表越界
    if (!off_->SampleFieldFound(idx)) return 0;
    return off_->SampleField(idx);
}

// 第 41 轮：走 ReadAtOffset<T> 模板（SampleOffset(idx) == 0 → 模板内 off == 0 守卫）
// 第 52 轮：`out == nullptr || base == 0` 与 ReadAtOffset 内守卫重复，去掉冗余前置判断直接转发
//   （SampleOffset(idx) 为纯 const 读，无副作用；模板内 `out == nullptr || off == 0 || base == 0` 同判）
bool KernelStructAccessor::ReadSampleU64(uint64_t base, int idx, uint64_t* out) const {
    return ReadAtOffset<uint64_t>(km_, base, SampleOffset(idx), out);
}

bool KernelStructAccessor::ReadSampleU32(uint64_t base, int idx, uint32_t* out) const {
    return ReadAtOffset<uint32_t>(km_, base, SampleOffset(idx), out);
}

// ---- 按结构分组的样本偏移访问（第 25 轮）----------------------------------
uint64_t KernelStructAccessor::SampleOffsetForName(const char* offset_key) const {
    return SampleOffset(NamedSampleIndex(offset_key));
}

bool KernelStructAccessor::ReadSampleNamedU64(uint64_t base, const char* offset_key, uint64_t* out) const {
    return ReadSampleU64(base, NamedSampleIndex(offset_key), out);
}

bool KernelStructAccessor::ReadSampleNamedU32(uint64_t base, const char* offset_key, uint32_t* out) const {
    return ReadSampleU32(base, NamedSampleIndex(offset_key), out);
}

// 该结构组在 80 表里已命中的项数（未知组名 / off_ == nullptr → 0）
// 第 41 轮：组内计数走 CountResolvedInGroup 共享骨架
int KernelStructAccessor::SampleGroupResolved(const char* struct_name) const {
    if (off_ == nullptr || struct_name == nullptr) return 0;
    return CountResolvedInGroup(FindSampleStructGroup(struct_name), off_);
}

// 第 36 轮：27 组里「至少有一项命中（SampleFieldFound）」的组数（0..27）
//   口径与 SampleGroupResolved 一致：逐组走 SampleStructGroupAt(i) 的 indices，
//   组内任一 idx 命中即计 1 组；off_ == nullptr → 0。
// 第 41 轮：组内命中计数走 CountResolvedInGroup 共享骨架
int KernelStructAccessor::SampleGroupResolvedCount() const {
    if (off_ == nullptr) return 0;
    int n = 0;
    const int gn = SampleStructGroupCount();
    for (int g = 0; g < gn; g++) {
        if (CountResolvedInGroup(SampleStructGroupAt(g), off_) > 0) n++;
    }
    return n;
}

// ---- 第 40 轮：ReadSampleGroupU64 / ReadSampleGroupU32 的共享骨架 ----
//   g      = FindSampleStructGroup(struct_name) 的结果（可为 nullptr）
//   read_fn(i, &v) = 读组内第 i 项（调用方传 ReadSampleU64 / ReadSampleU32 的 lambda 包装）
//   out_values[i]  = 读到的值（失败为 0）；out_found[i] = 是否成功（均可传 nullptr）
//   返回成功读出的个数；g == nullptr / max_count <= 0 → 0
namespace {

template <typename T, typename ReadFn>
int ReadSampleGroupImpl(const SampleStructGroup* g, int max_count, ReadFn read_fn,
                        T* out_values, bool* out_found) {
    if (g == nullptr || max_count <= 0) return 0;
    int n = g->count < max_count ? g->count : max_count;
    int ok = 0;
    for (int i = 0; i < n; i++) {
        T v = 0;
        bool got = read_fn(g->indices[i], &v);
        if (out_values != nullptr) out_values[i] = got ? v : 0;
        if (out_found != nullptr) out_found[i] = got;
        if (got) ok++;
    }
    return ok;
}

} // namespace

// 把组内字段按 u64 依次读出（最多 max_count 项）；返回成功读出的个数
// 第 40 轮：实现走 ReadSampleGroupImpl<uint64_t>（与 ReadSampleGroupU32 共用骨架）
int KernelStructAccessor::ReadSampleGroupU64(uint64_t base, const char* struct_name,
                                             uint64_t* out_values, bool* out_found,
                                             int max_count) const {
    if (struct_name == nullptr || max_count <= 0) return 0;
    const SampleStructGroup* g = FindSampleStructGroup(struct_name);
    return ReadSampleGroupImpl<uint64_t>(g, max_count,
        [this, base](int idx, uint64_t* v) { return ReadSampleU64(base, idx, v); },
        out_values, out_found);
}

// 第 31 轮：把组内字段按 u32 依次读出（与 ReadSampleGroupU64 同构）
// 第 40 轮：实现走 ReadSampleGroupImpl<uint32_t>
int KernelStructAccessor::ReadSampleGroupU32(uint64_t base, const char* struct_name,
                                             uint32_t* out_values, bool* out_found,
                                             int max_count) const {
    if (struct_name == nullptr || max_count <= 0) return 0;
    const SampleStructGroup* g = FindSampleStructGroup(struct_name);
    return ReadSampleGroupImpl<uint32_t>(g, max_count,
        [this, base](int idx, uint32_t* v) { return ReadSampleU32(base, idx, v); },
        out_values, out_found);
}

// 第 27 轮：转发 IOffsetProvider::RequiresRuntimeResolve()（off_ == nullptr → false）
bool KernelStructAccessor::RequiresRuntimeResolve() const {
    if (off_ == nullptr) return false;
    return off_->RequiresRuntimeResolve();
}

// ---- 第 29 轮：19 字段（XpfOffsetField 序）↔ 80 项样本偏移的桥接 ----

// field_index → 80 表下标 → SampleOffset(idx)；无同名键 / 越界 / 未命中 → 0
uint64_t KernelStructAccessor::SampleOffsetForField(int field_index) const {
    return SampleOffset(FieldSampleIndex(field_index));
}

// 按 19 字段下标读样本 U64（走 ReadSampleU64）；无同名键 → false
bool KernelStructAccessor::ReadSampleFieldU64(uint64_t base, int field_index, uint64_t* out) const {
    return ReadSampleU64(base, FieldSampleIndex(field_index), out);
}

// 第 30 轮：按 19 字段下标读样本 U32（走 ReadSampleU32）；无同名键 → false
//   4 字节字段用（如 field 3 = kXpfProcPid → off_proc_p_pid，8 字节读会短读失败）
bool KernelStructAccessor::ReadSampleFieldU32(uint64_t base, int field_index, uint32_t* out) const {
    return ReadSampleU32(base, FieldSampleIndex(field_index), out);
}

// 该字段对应的样本键是否命中（0/1）；无同名键 / off_ == nullptr / 越界 → 0
// 第 51 轮：19 字段下标 → 80 表下标走 FieldSampleIndex（与第 47 轮三个字段级入口同入口）；
//   SampleIndexForField 只会返回 -1 或 0..79（SampleIndexForName 上限 = 80 项），`idx >= 80` 恒假已去掉。
int KernelStructAccessor::SampleFieldResolved(int field_index) const {
    if (off_ == nullptr) return 0;
    int idx = FieldSampleIndex(field_index);
    if (idx < 0) return 0;
    return off_->SampleFieldFound(idx) ? 1 : 0;
}

// 19 字段里非 0 的个数（硬编码表 = 19，RuntimeXpf 占位表未覆盖 = 0）
// 第 49 轮：19 个 getter 直调收口到 kFieldOffsetGetters[19] 表 + 循环（顺序 == IOffsetProvider.h）
int KernelStructAccessor::UsableFieldCount() const {
    if (off_ == nullptr) return 0;
    int n = 0;
    for (int i = 0; i < 19; i++) {
        if ((off_->*(kFieldOffsetGetters[i]))() != 0) n++;
    }
    return n;
}

int KernelStructAccessor::TotalFieldCount() { return 19; }

} // namespace kernel
