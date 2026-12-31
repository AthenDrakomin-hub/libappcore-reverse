// kernel_struct_accessor_test.cpp - 第 20 轮单测：kernel::KernelStructAccessor
//   验证 IOffsetProvider 19 字段偏移统一消费入口：
//     硬编码表（iOS 15）读 / 写 / 组合链路 / 进程链表 / 80 项样本偏移；
//     占位表（iOS 17 RuntimeXpf，偏移全 0）必须一律返回 false（不下发 0 偏移读请求）。
// 可在 Linux 上编译运行（不需要 Darwin）：
//   g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/kernel_struct_accessor_test.cpp \
//       src/kernel/KernelStructAccessor.cpp src/kernel/XpfPatchfinder.cpp \
//       src/kernel/UserOffsetStore.cpp src/kernel/VersionSupport.cpp \
//       src/kernel/VersionedOffsetProvider.cpp -ldl -o .slb-scratch/kernel_struct_accessor_test
#include "kernel/IKernelMemory.h"
#include "kernel/IOffsetProvider.h"
#include "kernel/KernelStructAccessor.h"
#include "kernel/UserOffsetStore.h"
#include "kernel/VersionedOffsetProvider.h"
#include <cstdio>
#include <cstring>
#include <map>
#include <vector>

using namespace kernel;

static int g_fails = 0;
static int g_checks = 0;

#define CHECK(cond)                                                            \
    do {                                                                       \
        g_checks++;                                                            \
        if (!(cond)) {                                                         \
            printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond);             \
            g_fails++;                                                         \
        }                                                                      \
    } while (0)

// 稀疏内核内存桩：按字节存取，未写入地址 → 短读（触发失败分支）
class MockKernelMemory : public IKernelMemory {
public:
    std::map<uint64_t, uint8_t> mem;
    bool fail_read = false;
    bool fail_write = false;
    int read_calls = 0;
    int write_calls = 0;
    uint64_t last_read_addr = 0;
    uint64_t last_write_addr = 0;

    void Put(uint64_t addr, const void* p, size_t n) {
        const uint8_t* b = (const uint8_t*)p;
        for (size_t i = 0; i < n; i++) mem[addr + i] = b[i];
    }
    void PutU32(uint64_t addr, uint32_t v) { Put(addr, &v, sizeof(v)); }
    void PutU64(uint64_t addr, uint64_t v) { Put(addr, &v, sizeof(v)); }

    ssize_t Read(uint64_t addr, void* buf, size_t len) override {
        read_calls++;
        last_read_addr = addr;
        if (fail_read) return -1;
        uint8_t* b = (uint8_t*)buf;
        for (size_t i = 0; i < len; i++) {
            auto it = mem.find(addr + i);
            if (it == mem.end()) return (ssize_t)i;   // 短读：只读到 i 字节
            b[i] = it->second;
        }
        return (ssize_t)len;
    }
    ssize_t Write(uint64_t addr, const void* buf, size_t len) override {
        write_calls++;
        last_write_addr = addr;
        if (fail_write) return -1;
        const uint8_t* b = (const uint8_t*)buf;
        for (size_t i = 0; i < len; i++) mem[addr + i] = b[i];
        return (ssize_t)len;
    }
    ssize_t ReadUnsafe(uint64_t a, void* b, size_t l) override { return Read(a, b, l); }
    ssize_t WriteUnsafe(uint64_t a, const void* b, size_t l) override { return Write(a, b, l); }
    bool CanRead(uint64_t) const override { return !fail_read; }
    bool CanWrite(uint64_t) const override { return !fail_write; }
};

int main() {
    // 用户偏移存储隔离到 scratch 文件（避免读到本机真实配置）
    UserOffsetStore::SetFilePathForTesting(".slb-scratch/kernel_struct_accessor_offsets.txt");
    UserOffsetStore::Remove("off_task_itk_space");
    UserOffsetStore::Remove("off_proc_p_pid");
    UserOffsetStore::Remove("off_proc_p_proc_ro");

    // ========================================================================
    // 1. 构造与基础判定
    // ========================================================================
    CHECK(KernelStructAccessor::TotalFieldCount() == 19);
    {
        KernelStructAccessor bad1(nullptr, nullptr);
        CHECK(!bad1.Valid());
        CHECK(bad1.UsableFieldCount() == 0);
        CHECK(bad1.SampleOffset(0) == 0);
        CHECK(bad1.SampleOffsetCount() == 0);
        uint64_t v = 0;
        CHECK(!bad1.ReadU64Abs(0x1000, &v));

        MockKernelMemory km;
        KernelStructAccessor only_km(&km, nullptr);
        CHECK(!only_km.Valid());
        uint32_t d = 0;
        CHECK(!only_km.ProcPid(0x1000, &d));       // off_ == nullptr → false
        CHECK(!only_km.ReadU32(0x1000, 0x10, &d));  // 有 km 无 off 也能做原始读
    }

    auto p15 = VersionedOffsetProvider::SelectOffsetTable(15);
    auto p17 = VersionedOffsetProvider::SelectOffsetTable(17);
    auto p26 = VersionedOffsetProvider::SelectOffsetTable(26);
    CHECK(p15 != nullptr);
    CHECK(p17 != nullptr);
    CHECK(p26 != nullptr);
    CHECK(p15->MajorVersion() == 15);
    CHECK(p17->RequiresRuntimeResolve());
    CHECK(!p15->RequiresRuntimeResolve());

    // 全局地址常量（跨测试段共用）
    const uint64_t PROC = 0x10000, PROC_RO = 0x20000, UCRED = 0x30000, TASK = 0x40000;
    const uint64_t PORT = 0x50000, VMAP = 0x60000, ENTRY = 0x70000;

    MockKernelMemory km;
    KernelStructAccessor acc(&km, p15.get());
    CHECK(acc.Valid());
    CHECK(acc.Memory() == &km);
    CHECK(acc.Offsets() == p15.get());
    CHECK(acc.UsableFieldCount() == 19);           // 硬编码表 19 项全非 0

    // ========================================================================
    // 2. 原始读写：base==0 / off==0 / 短读 / 写失败
    // ========================================================================
    {
        uint32_t u32 = 0;
        uint64_t u64 = 0;
        km.PutU32(0x1000 + 0x68, 0x2a);            // 0x1068 = 42
        CHECK(acc.ReadU32(0x1000, 0x68, &u32));
        CHECK(u32 == 0x2a);
        CHECK(!acc.ReadU32(0, 0x68, &u32));        // base == 0
        CHECK(!acc.ReadU32(0x1000, 0, &u32));      // off == 0 → 视为未解析
        CHECK(!acc.ReadU32(0x1000, 0x68, nullptr)); // out == nullptr
        CHECK(!acc.ReadU32(0x1000, 0x108, &u32));  // 未写入 → 短读

        km.PutU64(0x1000 + 0x20, 0x2000);
        CHECK(acc.ReadU64(0x1000, 0x20, &u64));
        CHECK(u64 == 0x2000);
        CHECK(!acc.ReadU64(0x1000, 0, &u64));
        CHECK(!acc.ReadU64(0x1000, 0x20, nullptr));

        CHECK(acc.WriteU32(0x2000, 0x10, 0xdeadbeef));
        uint32_t back = 0;
        CHECK(acc.ReadU32(0x2000, 0x10, &back));
        CHECK(back == 0xdeadbeef);
        CHECK(!acc.WriteU32(0x2000, 0, 1));
        CHECK(!acc.WriteU32(0, 0x10, 1));

        CHECK(acc.WriteU64(0x3000, 0x10, 0x1122334455667788ULL));
        uint64_t back64 = 0;
        CHECK(acc.ReadU64(0x3000, 0x10, &back64));
        CHECK(back64 == 0x1122334455667788ULL);

        // 绝对地址读写
        km.PutU64(0x5000, 0xfeedface);
        CHECK(acc.ReadU64Abs(0x5000, &u64));
        CHECK(u64 == 0xfeedface);
        CHECK(!acc.ReadU64Abs(0, &u64));
        km.PutU32(0x5010, 0xcafe);
        CHECK(acc.ReadU32Abs(0x5010, &u32));
        CHECK(u32 == 0xcafe);
        CHECK(!acc.ReadU32Abs(0, &u32));
        CHECK(!acc.ReadU32Abs(0x5010, nullptr));

        // 读/写失败传播
        km.fail_read = true;
        CHECK(!acc.ReadU32(0x2000, 0x10, &u32));
        km.fail_read = false;
        km.fail_write = true;
        CHECK(!acc.WriteU32(0x2000, 0x10, 7));
        CHECK(!acc.WriteU64(0x2000, 0x10, 7));
        km.fail_write = false;
    }

    // ========================================================================
    // 3. proc_t / proc_ro / ucred / task（iOS 15 硬编码偏移）
    //    0x20 proc->p_proc_ro | 0x10 proc_ro->p_ucred | 0x18 proc_ro->task
    //    0x68 proc->p_pid | 0x08 proc->p_list_next
    //    0x18/0x1c/0x20/0x24  uid/ruid/svuid/gid | 0x28 groups | 0x78/0x80 label
    //    0x388 task->itk_space | 0x28 task->map
    // ========================================================================
    km.PutU64(PROC + 0x20, PROC_RO);
    km.PutU32(PROC + 0x68, 1);
    km.PutU64(PROC_RO + 0x10, UCRED);
    km.PutU64(PROC_RO + 0x18, TASK);
    km.PutU32(UCRED + 0x18, 0);        // uid
    km.PutU32(UCRED + 0x1c, 501);      // ruid
    km.PutU32(UCRED + 0x20, 502);      // svuid
    km.PutU32(UCRED + 0x24, 20);       // gid
    km.PutU32(UCRED + 0x28, 0);        // cr_groups[0]
    km.PutU32(UCRED + 0x2c, 5);        // cr_groups[1]
    km.PutU32(UCRED + 0x30, 501);      // cr_groups[2]
    km.PutU64(UCRED + 0x78, 0xaa00);   // label sandbox
    km.PutU64(UCRED + 0x80, 0xbb00);   // label amfi
    km.PutU64(TASK + 0x388, 0xcc00);   // itk_space
    km.PutU64(TASK + 0x28, 0xdd00);    // map
    {
        uint64_t v = 0;
        uint32_t d = 0;
        CHECK(acc.ProcPid(PROC, &d) && d == 1);
        CHECK(acc.ProcProcRO(PROC, &v) && v == PROC_RO);
        km.PutU64(PROC + 0x08, 0x11000);
        CHECK(acc.ProcListNext(PROC, &v) && v == 0x11000);
        CHECK(acc.ProcROUcred(PROC_RO, &v) && v == UCRED);
        CHECK(acc.ProcROTask(PROC_RO, &v) && v == TASK);

        CHECK(acc.UcredUID(UCRED, &d) && d == 0);
        CHECK(acc.UcredRUID(UCRED, &d) && d == 501);
        CHECK(acc.UcredSVUID(UCRED, &d) && d == 502);
        CHECK(acc.UcredGID(UCRED, &d) && d == 20);
        CHECK(acc.UcredLabelSandbox(UCRED, &v) && v == 0xaa00);
        CHECK(acc.UcredLabelAMFI(UCRED, &v) && v == 0xbb00);

        uint32_t groups[4] = {0xffff, 0xffff, 0xffff, 0xffff};
        CHECK(acc.UcredGroups(UCRED, groups, 3));
        CHECK(groups[0] == 0 && groups[1] == 5 && groups[2] == 501);
        CHECK(groups[3] == 0xffff);                 // 未越界写
        CHECK(!acc.UcredGroups(UCRED, groups, 0));
        CHECK(!acc.UcredGroups(UCRED, groups, -1));
        CHECK(!acc.UcredGroups(UCRED, groups, 17));  // 上限 16
        CHECK(!acc.UcredGroups(UCRED, nullptr, 3));

        // 第 21 轮：SetUcredGroups（cr_groups 连续写，count 上限 16）
        {
            uint32_t ng[16] = {0};
            CHECK(acc.SetUcredGroups(UCRED, ng, 16));
            uint32_t back_g[3] = {0xffff, 0xffff, 0xffff};
            CHECK(acc.UcredGroups(UCRED, back_g, 3));
            CHECK(back_g[0] == 0 && back_g[1] == 0 && back_g[2] == 0);
            CHECK(!acc.SetUcredGroups(UCRED, nullptr, 3));
            CHECK(!acc.SetUcredGroups(UCRED, ng, 0));
            CHECK(!acc.SetUcredGroups(UCRED, ng, -1));
            CHECK(!acc.SetUcredGroups(UCRED, ng, 17));     // 上限 16
            CHECK(!acc.SetUcredGroups(0, ng, 3));          // base == 0
            // 还原 groups[0..2] = 0,5,501（不影响后续断言）
            uint32_t orig_g[3] = {0, 5, 501};
            CHECK(acc.SetUcredGroups(UCRED, orig_g, 3));
        }

        // 写 uid/gid 再读回
        CHECK(acc.SetUcredUID(UCRED, 0));
        CHECK(acc.SetUcredGID(UCRED, 0));
        CHECK(acc.UcredUID(UCRED, &d) && d == 0);
        CHECK(acc.UcredGID(UCRED, &d) && d == 0);
        // 第 23 轮：SetUcredRUID / SetUcredSVUID（写后读回 0）
        CHECK(acc.SetUcredRUID(UCRED, 0));
        CHECK(acc.SetUcredSVUID(UCRED, 0));
        CHECK(acc.UcredRUID(UCRED, &d) && d == 0);
        CHECK(acc.UcredSVUID(UCRED, &d) && d == 0);
        // 写非 0 值再读回（防退化：setter 不能忽略入参）
        CHECK(acc.SetUcredRUID(UCRED, 777));
        CHECK(acc.SetUcredSVUID(UCRED, 888));
        CHECK(acc.UcredRUID(UCRED, &d) && d == 777);
        CHECK(acc.UcredSVUID(UCRED, &d) && d == 888);
        CHECK(acc.SetUcredRUID(UCRED, 0));
        CHECK(acc.SetUcredSVUID(UCRED, 0));
        CHECK(!acc.SetUcredRUID(0, 1));          // base == 0 → false，不写
        CHECK(!acc.SetUcredSVUID(0, 1));
        {
            KernelStructAccessor accNullOff(nullptr, nullptr);
            CHECK(!accNullOff.SetUcredRUID(UCRED, 1));   // off_ == nullptr → false
            CHECK(!accNullOff.SetUcredSVUID(UCRED, 1));
        }
        // 第 26 轮：SetLabelSandbox / SetLabelAMFI（label setter 族补齐）
        CHECK(acc.SetLabelSandbox(UCRED, 0));
        CHECK(acc.SetLabelAMFI(UCRED, 0));
        CHECK(acc.UcredLabelSandbox(UCRED, &v) && v == 0);
        CHECK(acc.UcredLabelAMFI(UCRED, &v) && v == 0);
        // 写非 0 值再读回（防退化：setter 不能忽略入参）
        CHECK(acc.SetLabelSandbox(UCRED, 0x1234000000ULL));
        CHECK(acc.SetLabelAMFI(UCRED, 0x5678000000ULL));
        CHECK(acc.UcredLabelSandbox(UCRED, &v) && v == 0x1234000000ULL);
        CHECK(acc.UcredLabelAMFI(UCRED, &v) && v == 0x5678000000ULL);
        CHECK(!acc.SetLabelSandbox(0, 1));          // base == 0 → false，不写
        CHECK(!acc.SetLabelAMFI(0, 1));
        {
            KernelStructAccessor accNullOff(nullptr, nullptr);
            CHECK(!accNullOff.SetLabelSandbox(UCRED, 1));   // off_ == nullptr → false
            CHECK(!accNullOff.SetLabelAMFI(UCRED, 1));
        }
        CHECK(acc.SetLabelSandbox(UCRED, 0xaa00));   // 还原（不影响后续断言）
        CHECK(acc.SetLabelAMFI(UCRED, 0xbb00));
        CHECK(acc.UcredLabelSandbox(UCRED, &v) && v == 0xaa00);
        CHECK(acc.UcredLabelAMFI(UCRED, &v) && v == 0xbb00);

        CHECK(acc.TaskItkSpace(TASK, &v) && v == 0xcc00);
        CHECK(acc.TaskVMMap(TASK, &v) && v == 0xdd00);

        // 组合链路
        CHECK(acc.UcredOfProc(PROC) == UCRED);
        CHECK(acc.TaskOfProc(PROC) == TASK);
        CHECK(acc.UcredOfProc(0) == 0);
        CHECK(acc.UcredOfProc(0x99999) == 0);       // 未映射 → 读失败 → 0
        CHECK(acc.TaskOfProc(0x99999) == 0);
    }

    // ========================================================================
    // 4. ipc_port / vm_map
    //    0x48 ip_kobject | 0x18 ip_rights | 0x58 ip_nsrequest
    //    0x10 vm_map->hdr | 0x08 vm_map_entry->links
    // ========================================================================
    {
        const uint64_t PORT = 0x50000, VMAP = 0x60000, ENTRY = 0x70000;
        km.PutU64(PORT + 0x48, 0x11a);
        km.PutU64(PORT + 0x18, 0x11b);
        km.PutU64(PORT + 0x58, 0x11c);
        km.PutU64(VMAP + 0x10, 0x11d);
        km.PutU64(ENTRY + 0x08, 0x11e);
        uint64_t v = 0;
        CHECK(acc.IpcPortKObject(PORT, &v) && v == 0x11a);
        CHECK(acc.IpcPortRights(PORT, &v) && v == 0x11b);
        CHECK(acc.IpcPortNSRequests(PORT, &v) && v == 0x11c);
        CHECK(acc.VMMapHdr(VMAP, &v) && v == 0x11d);
        CHECK(acc.VMMapEntryLink(ENTRY, &v) && v == 0x11e);
    }

    // ========================================================================
    // 5. 进程链表：FindProcByPid / WalkProcPids（含自环终止）
    // ========================================================================
    {
        // 3 个节点：0x80000 (pid 1) → 0x81000 (pid 42) → 0x82000 (pid 100) → 0
        const uint64_t P1 = 0x80000, P2 = 0x81000, P3 = 0x82000;
        km.PutU32(P1 + 0x68, 1);
        km.PutU64(P1 + 0x08, P2);
        km.PutU32(P2 + 0x68, 42);
        km.PutU64(P2 + 0x08, P3);
        km.PutU32(P3 + 0x68, 100);
        km.PutU64(P3 + 0x08, 0);

        CHECK(acc.FindProcByPid(P1, 1) == P1);
        CHECK(acc.FindProcByPid(P1, 42) == P2);
        CHECK(acc.FindProcByPid(P1, 100) == P3);
        CHECK(acc.FindProcByPid(P1, 999) == 0);
        CHECK(acc.FindProcByPid(0, 1) == 0);
        CHECK(acc.FindProcByPid(P1, 42, 0) == 0);   // max_walk <= 0
        CHECK(acc.FindProcByPid(P1, 100, 2) == 0);  // 限 2 步走不到第 3 个

        uint32_t pids[8] = {0};
        int n = acc.WalkProcPids(P1, pids, 8);
        CHECK(n == 3);
        CHECK(pids[0] == 1 && pids[1] == 42 && pids[2] == 100);
        int n2 = acc.WalkProcPids(P1, pids, 2);     // max_count 截断
        CHECK(n2 == 2 && pids[0] == 1 && pids[1] == 42);
        CHECK(acc.WalkProcPids(P1, nullptr, 8) == 0);
        CHECK(acc.WalkProcPids(0, pids, 8) == 0);

        // 自环：P4 -> P4
        const uint64_t P4 = 0x83000;
        km.PutU32(P4 + 0x68, 7);
        km.PutU64(P4 + 0x08, P4);
        CHECK(acc.FindProcByPid(P4, 777) == 0);     // 找不到，第 2 步发现自环即停
        CHECK(acc.FindProcByPid(P4, 7) == P4);
        uint32_t one[4] = {0};
        CHECK(acc.WalkProcPids(P4, one, 4) == 1 && one[0] == 7);

        // 中途短读（P2 的 next 缺失）→ 停在已读到的那一个
        km.PutU32(P2 + 0x68, 42);
        km.mem.erase(P2 + 0x08);
        uint32_t two[4] = {0};
        CHECK(acc.WalkProcPids(P1, two, 4) == 2 && two[0] == 1 && two[1] == 42);
        km.PutU64(P2 + 0x08, P3);                   // 还原
    }

    // ========================================================================
    // 6. 占位表（iOS 17 RuntimeXpf，偏移全 0）→ 所有偏移读写必须 false，
    //    且不得向内存发起读请求（用 read_calls 计数验证）
    // ========================================================================
    {
        MockKernelMemory km17;
        KernelStructAccessor acc17(&km17, p17.get());
        CHECK(acc17.Valid());
        CHECK(acc17.UsableFieldCount() == 0);       // 19 项全 0
        uint64_t v = 0;
        uint32_t d = 0;
        int before = km17.read_calls;
        CHECK(!acc17.ProcPid(PROC, &d));
        CHECK(!acc17.ProcProcRO(PROC, &v));
        CHECK(!acc17.ProcListNext(PROC, &v));
        CHECK(!acc17.ProcROUcred(PROC_RO, &v));
        CHECK(!acc17.ProcROTask(PROC_RO, &v));
        CHECK(!acc17.UcredUID(UCRED, &d));
        CHECK(!acc17.UcredRUID(UCRED, &d));
        CHECK(!acc17.UcredSVUID(UCRED, &d));
        CHECK(!acc17.UcredGID(UCRED, &d));
        CHECK(!acc17.UcredGroups(UCRED, &d, 1));
        CHECK(!acc17.UcredLabelSandbox(UCRED, &v));
        CHECK(!acc17.UcredLabelAMFI(UCRED, &v));
        CHECK(!acc17.TaskItkSpace(TASK, &v));
        CHECK(!acc17.TaskVMMap(TASK, &v));
        CHECK(!acc17.IpcPortKObject(PORT, &v));
        CHECK(!acc17.IpcPortRights(PORT, &v));
        CHECK(!acc17.IpcPortNSRequests(PORT, &v));
        CHECK(!acc17.VMMapHdr(VMAP, &v));
        CHECK(!acc17.VMMapEntryLink(ENTRY, &v));
        CHECK(km17.read_calls == before);           // 0 偏移不下发读请求
        CHECK(!acc17.SetUcredUID(UCRED, 0));
        // 第 23 轮：占位表（RUID/SVUID 偏移 0）→ setter 返回 false 且不下发写请求
        {
            int wbefore = km17.write_calls;
            CHECK(!acc17.SetUcredRUID(UCRED, 0));
            CHECK(!acc17.SetUcredSVUID(UCRED, 0));
            CHECK(km17.write_calls == wbefore);
        }
        // 第 26 轮：占位表（label 两个 perpolicy 偏移 0）→ setter false 且零写请求
        {
            int wbefore = km17.write_calls;
            CHECK(!acc17.SetLabelSandbox(UCRED, 0));
            CHECK(!acc17.SetLabelAMFI(UCRED, 0));
            CHECK(km17.write_calls == wbefore);
        }
        {
            uint32_t zg[4] = {0};
            int wbefore = km17.write_calls;
            CHECK(!acc17.SetUcredGroups(UCRED, zg, 4));
            CHECK(km17.write_calls == wbefore);
        }
        CHECK(km17.write_calls == 0);
        CHECK(acc17.UcredOfProc(PROC) == 0);
        CHECK(acc17.TaskOfProc(PROC) == 0);
        CHECK(acc17.FindProcByPid(PROC, 1) == 0);
        CHECK(acc17.SampleOffsetCount() == 0);

        // iOS 26 同样全 0
        KernelStructAccessor acc26(&km17, p26.get());
        CHECK(acc26.UsableFieldCount() == 0);
        CHECK(!acc26.ProcPid(PROC, &d));
    }

    // ========================================================================
    // 7. 80 项样本偏移（第 17 轮 SampleField）的消费
    //    先落盘 lara.offset.off_task_itk_space（#20）与 lara.offset.off_proc_p_pid（#13），
    //    再建 provider（构造时读回）。
    // ========================================================================
    {
        CHECK(UserOffsetStore::Save("off_task_itk_space", 0x388));
        CHECK(UserOffsetStore::Save("off_proc_p_pid", 0x68));
        UserOffsetStore::Save("off_proc_p_proc_ro", 0x20);
        auto p17b = VersionedOffsetProvider::SelectOffsetTable(17);
        CHECK(p17b != nullptr);
        MockKernelMemory kmb;
        kmb.PutU64(TASK + 0x388, 0xabc000);
        kmb.PutU32(PROC + 0x68, 4242);
        kmb.PutU64(PROC + 0x20, 0x777000);
        KernelStructAccessor a(&kmb, p17b.get());

        CHECK(a.SampleOffsetCount() == 3);
        CHECK(a.SampleOffset(20) == 0x388);         // off_task_itk_space
        CHECK(a.SampleOffset(13) == 0x68);          // off_proc_p_pid
        CHECK(a.SampleOffset(12) == 0x20);          // off_proc_p_proc_ro
        CHECK(a.SampleOffset(0) == 0);              // 未命中项
        CHECK(a.SampleOffset(-1) == 0);
        CHECK(a.SampleOffset(80) == 0);             // 越界

        uint64_t v = 0;
        uint32_t d = 0;
        CHECK(a.ReadSampleU64(TASK, 20, &v) && v == 0xabc000);
        CHECK(a.ReadSampleU32(PROC, 13, &d) && d == 4242);
        CHECK(a.ReadSampleU64(PROC, 12, &v) && v == 0x777000);
        CHECK(!a.ReadSampleU64(TASK, 0, &v));       // 未命中项 → false
        CHECK(!a.ReadSampleU64(0, 20, &v));         // base == 0
        CHECK(!a.ReadSampleU64(TASK, 20, nullptr));
        CHECK(!a.ReadSampleU32(TASK, 80, &d));      // 越界
        CHECK(!a.ReadSampleU64(PROC, 13, &v));      // 0x68 只有 4 字节，8 字节读 → 短读

        // 同键共读（第 17 轮映射）：
        //   该 3 个 off_* 键同时也是 19 字段表里 3 项的存储键（kXpfProcProcRO=0 /
        //   kXpfProcPid=3 / kXpfTaskItkSpace=12），所以 19 字段表也有 3 项非 0，
        //   其余 16 项仍为 0（= 未解析）。
        CHECK(a.UsableFieldCount() == 3);
        CHECK(a.ProcPid(PROC, &d) && d == 4242);
        uint64_t procro = 0;
        CHECK(a.ProcProcRO(PROC, &procro) && procro == 0x777000);
        CHECK(a.TaskItkSpace(TASK, &v) && v == 0xabc000);
        // 未覆盖的 19 字段仍走「偏移 0 不读」：UcredOfProc 里 ProcROUcred 为 0 → 0
        CHECK(a.UcredOfProc(PROC) == 0);
        CHECK(a.TaskOfProc(PROC) == 0);

        // 还原
        UserOffsetStore::Remove("off_task_itk_space");
        UserOffsetStore::Remove("off_proc_p_pid");
        UserOffsetStore::Remove("off_proc_p_proc_ro");
    }

    printf("[kernel_struct_accessor_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
