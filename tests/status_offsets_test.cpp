// status_offsets_test.cpp - 第 22 轮单测：AcqViewCntrlr 的 offsets=N/19 输出依赖的
//   kernel::KernelStructAccessor::UsableFieldCount() / TotalFieldCount() 语义。
//
// 验证点：
//   1. UsableFieldCount() 只读 offset_，不碰 memory_ —— IKernelMemory* 传 nullptr 仍能算出值
//      （AcqViewCntrlr::RefreshOffsetSummary 就是 `KernelStructAccessor acc(nullptr, offsets.get())`）
//   2. TotalFieldCount() 恒 19，与 IOffsetProvider 的 19 个偏移访问器一一对应
//   3. 硬编码表（19 项全非 0）→ 19；RuntimeXpf 占位表（全 0）→ 0
//   4. 部分解析（把 3 项抹 0）→ 16（逐项计数，不是「全有或全无」）
//   5. 拼接串 `offsets=<usable>/19` 的格式化结果（与 AcqViewCntrlr::ServerGetOffsetStatus 一致）
//   6. offsets == nullptr → 0（不崩）
//   7. 第 24 轮：SampleOverrideCount() → SampleOffsetCount() 的透传（km 为 nullptr 也可用）
//      + `offsets=%d/%d sample=%d/80` 拼接格式
//   8. 第 27 轮：RequiresRuntimeResolve() 转发（硬编码表 false / RuntimeXpf 占位表 true；
//      off_ == nullptr → false）+ `runtime=<0|1>` 拼接格式
//
// 可在 Linux 上编译运行（不需要 Darwin）：
//   g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/status_offsets_test.cpp \
//       src/kernel/KernelStructAccessor.cpp src/kernel/XpfPatchfinder.cpp \
//       src/kernel/UserOffsetStore.cpp src/kernel/VersionSupport.cpp \
//       src/kernel/VersionedOffsetProvider.cpp -ldl -o .slb-scratch/status_offsets_test
#include "kernel/IKernelMemory.h"
#include "kernel/IOffsetProvider.h"
#include "kernel/KernelStructAccessor.h"
#include <cstdio>
#include <cstring>
#include <string>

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

// 测试用偏移表：值为 iOS 15 硬编码表（与 OffsetProvideriOS15 一致）
class TestOffsetProvider : public IOffsetProvider {
public:
    bool zero = false;              // 全 0（模拟 iOS 17/18/26 RuntimeXpf 未解析）
    bool zero_task = false;         // 把 3 个 task 偏移单独抹 0（部分解析）
    bool zero_ipc = false;          // 把 3 个 ipc_port 偏移单独抹 0
    int sample_hits = 0;            // 第 24 轮：80 项样本偏移命中数（SampleOverrideCount）
    bool runtime_resolve = false;   // 第 27 轮：RequiresRuntimeResolve（true = RuntimeXpf 占位表）
    uint32_t f(uint32_t v) const { return zero ? 0 : v; }

    uint32_t ProcProcRO() const override { return f(0x20); }
    uint32_t ProcROUcred() const override { return f(0x10); }
    uint32_t ProcROTask() const override { return f(0x18); }
    uint32_t ProcPid() const override { return f(0x68); }
    uint32_t ProcListNext() const override { return f(0x08); }
    uint32_t UcredUID() const override { return f(0x18); }
    uint32_t UcredRUID() const override { return f(0x1c); }
    uint32_t UcredSVUID() const override { return f(0x20); }
    uint32_t UcredGID() const override { return f(0x24); }
    uint32_t UcredGroups() const override { return f(0x28); }
    uint32_t LabelSandbox() const override { return f(0x78); }
    uint32_t LabelAMFI() const override { return f(0x80); }
    uint32_t TaskItkSpace() const override { return zero_task ? 0 : f(0x388); }
    uint32_t TaskVMMap() const override { return zero_task ? 0 : f(0x28); }
    uint32_t IpcPortKObject() const override { return zero_ipc ? 0 : f(0x48); }
    uint32_t IpcPortRights() const override { return zero_ipc ? 0 : f(0x18); }
    uint32_t IpcPortNSRequests() const override { return zero_ipc ? 0 : f(0x58); }
    uint32_t VMMapHdr() const override { return f(0x10); }
    uint32_t VMMapEntryLink() const override { return f(0x08); }
    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0x90000; }
    uint64_t KernelSlide() const override { return 0; }
    int MajorVersion() const override { return 15; }
    const char* VersionString() const override { return "iOS 15.x (test provider)"; }
    bool RequiresRuntimeResolve() const override { return runtime_resolve; }
    // 第 24 轮：80 项样本偏移命中数（AcqViewCntrlr 的 sample= 段取这个值）
    int SampleOverrideCount() const override { return sample_hits; }
    // 第 36 轮：80 项样本偏移的逐项命中（samplegroups=<resolved>/27 靠它统计）
    bool found[80] = {false};
    bool SampleFieldFound(int idx) const override { return idx >= 0 && idx < 80 && found[idx]; }
};

// 与 AcqViewCntrlr::ServerGetOffsetStatus 相同的格式化：
//   offsets=<usable>/19 sample=<hits>/80 runtime=<0|1>（第 27 轮追加 runtime=）
//   第 36 轮追加 samplegroups=<resolved>/27（27 个样本结构分组里至少一项命中的组数）
static std::string OffsetStatusLine(int usable, int sample_hits, int runtime, int sample_groups = 0) {
    char buf[160] = {0};
    snprintf(buf, sizeof(buf), "offsets=%d/%d sample=%d/80 runtime=%d samplegroups=%d/%d",
             usable, KernelStructAccessor::TotalFieldCount(), sample_hits, runtime,
             sample_groups, 27);
    return std::string(buf);
}

int main() {
    TestOffsetProvider off;

    // ---- 1. TotalFieldCount() 恒 19 ----
    CHECK(KernelStructAccessor::TotalFieldCount() == 19);

    // ---- 2. km == nullptr（RefreshOffsetSummary 的用法）：UsableFieldCount 仍可用 ----
    KernelStructAccessor accNoMem(nullptr, &off);
    CHECK(accNoMem.Valid() == false);              // 没有内存 → 不是有效 accessor
    CHECK(accNoMem.Memory() == nullptr);
    CHECK(accNoMem.Offsets() == &off);
    CHECK(accNoMem.UsableFieldCount() == 19);      // 只读 offset_ → 仍是 19
    CHECK(OffsetStatusLine(accNoMem.UsableFieldCount(), accNoMem.SampleOffsetCount(), accNoMem.RequiresRuntimeResolve() ? 1 : 0) == "offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27");

    // ---- 3. 占位表（全 0）→ 0，拼接 offsets=0/19 ----
    off.zero = true;
    CHECK(accNoMem.UsableFieldCount() == 0);
    CHECK(OffsetStatusLine(accNoMem.UsableFieldCount(), accNoMem.SampleOffsetCount(), accNoMem.RequiresRuntimeResolve() ? 1 : 0) == "offsets=0/19 sample=0/80 runtime=0 samplegroups=0/27");
    off.zero = false;
    CHECK(accNoMem.UsableFieldCount() == 19);

    // ---- 4. 部分解析：task 2 项（ItkSpace/VMMap）抹 0 → 17；ipc_port 3 项抹 0 → 16；两组都抹 → 14 ----
    off.zero_task = true;
    CHECK(accNoMem.UsableFieldCount() == 17);
    CHECK(OffsetStatusLine(accNoMem.UsableFieldCount(), accNoMem.SampleOffsetCount(), accNoMem.RequiresRuntimeResolve() ? 1 : 0) == "offsets=17/19 sample=0/80 runtime=0 samplegroups=0/27");
    off.zero_task = false;
    off.zero_ipc = true;
    CHECK(accNoMem.UsableFieldCount() == 16);
    CHECK(OffsetStatusLine(accNoMem.UsableFieldCount(), accNoMem.SampleOffsetCount(), accNoMem.RequiresRuntimeResolve() ? 1 : 0) == "offsets=16/19 sample=0/80 runtime=0 samplegroups=0/27");
    off.zero_task = true;
    CHECK(accNoMem.UsableFieldCount() == 14);
    off.zero_task = false;
    off.zero_ipc = false;
    CHECK(accNoMem.UsableFieldCount() == 19);

    // ---- 5. offsets == nullptr → 0（不崩）----
    KernelStructAccessor accNoOff(nullptr, nullptr);
    CHECK(accNoOff.UsableFieldCount() == 0);
    CHECK(OffsetStatusLine(accNoOff.UsableFieldCount(), accNoOff.SampleOffsetCount(), accNoOff.RequiresRuntimeResolve() ? 1 : 0) == "offsets=0/19 sample=0/80 runtime=0 samplegroups=0/27");

    // ---- 6. 同样的 counts 与 UsableFieldCount 无关内存；加一个非空 km 结果不变 ----
    //      （用一个空实现的内存桩确认「memory_ 不参与计数」）
    class NullMem : public IKernelMemory {
    public:
        ssize_t Read(uint64_t, void*, size_t) override { return -1; }
        ssize_t Write(uint64_t, const void*, size_t) override { return -1; }
        ssize_t ReadUnsafe(uint64_t, void*, size_t) override { return -1; }
        ssize_t WriteUnsafe(uint64_t, const void*, size_t) override { return -1; }
        bool CanRead(uint64_t) const override { return false; }
        bool CanWrite(uint64_t) const override { return false; }
    };
    NullMem nm;
    KernelStructAccessor accWithMem(&nm, &off);
    CHECK(accWithMem.Valid() == true);
    CHECK(accWithMem.UsableFieldCount() == 19);
    CHECK(accWithMem.UsableFieldCount() == accNoMem.UsableFieldCount());

    // ---- 7. 第 24 轮：SampleOverrideCount() → SampleOffsetCount() 透传 ----
    {
        // 样本命中 0（默认）/ 5 / 80；km == nullptr 也能取到（只读 offset_）
        CHECK(KernelStructAccessor(nullptr, &off).SampleOffsetCount() == 0);
        off.sample_hits = 5;
        CHECK(KernelStructAccessor(nullptr, &off).SampleOffsetCount() == 5);
        CHECK(OffsetStatusLine(19, 5, 0) == "offsets=19/19 sample=5/80 runtime=0 samplegroups=0/27");
        off.sample_hits = 80;
        CHECK(KernelStructAccessor(nullptr, &off).SampleOffsetCount() == 80);
        CHECK(OffsetStatusLine(19, 80, 0) == "offsets=19/19 sample=80/80 runtime=0 samplegroups=0/27");
        off.sample_hits = 0;
        CHECK(KernelStructAccessor(nullptr, &off).SampleOffsetCount() == 0);
        // off_ == nullptr → SampleOffsetCount() == 0（不崩）
        CHECK(KernelStructAccessor(nullptr, nullptr).SampleOffsetCount() == 0);
        // 非空 km 结果一致（memory_ 不参与）
        CHECK(accWithMem.SampleOffsetCount() == 0);
        off.zero = true;
        off.sample_hits = 7;
        CHECK(KernelStructAccessor(nullptr, &off).SampleOffsetCount() == 7);  // 与 19 项是否全 0 无关
        off.zero = false;
        off.sample_hits = 0;
    }


    // ---- 8. 第 27 轮：RequiresRuntimeResolve() 转发 ----
    {
        // 默认 runtime_resolve=false（硬编码表语义）→ false → runtime=0
        off.runtime_resolve = false;
        CHECK(accNoMem.RequiresRuntimeResolve() == false);
        CHECK(KernelStructAccessor(nullptr, nullptr).RequiresRuntimeResolve() == false);
        // 占位表（RuntimeXpf 语义）→ true → runtime=1
        off.runtime_resolve = true;
        CHECK(accNoMem.RequiresRuntimeResolve() == true);
        CHECK(OffsetStatusLine(accNoMem.UsableFieldCount(), accNoMem.SampleOffsetCount(),
                               accNoMem.RequiresRuntimeResolve() ? 1 : 0)
              == "offsets=19/19 sample=0/80 runtime=1 samplegroups=0/27");
        // memory_ 不参与：带 km 的 accessor 与不带 km 的结论一致
        CHECK(accWithMem.RequiresRuntimeResolve() == true);
        // 与 19 项是否全 0 / 样本命中数无关（三个段互相独立）
        off.zero = true;
        off.sample_hits = 3;
        CHECK(accNoMem.UsableFieldCount() == 0);
        CHECK(accNoMem.SampleOffsetCount() == 3);
        CHECK(accNoMem.RequiresRuntimeResolve() == true);
        CHECK(OffsetStatusLine(accNoMem.UsableFieldCount(), accNoMem.SampleOffsetCount(),
                               accNoMem.RequiresRuntimeResolve() ? 1 : 0)
              == "offsets=0/19 sample=3/80 runtime=1 samplegroups=0/27");
        off.zero = false;
        off.sample_hits = 0;
        off.runtime_resolve = false;
        CHECK(accNoMem.RequiresRuntimeResolve() == false);
        // 占位表回到 runtime=0 的整串
        CHECK(OffsetStatusLine(accNoMem.UsableFieldCount(), accNoMem.SampleOffsetCount(),
                               accNoMem.RequiresRuntimeResolve() ? 1 : 0)
              == "offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27");
    }

    // ---- 9. 第 36 轮：SampleGroupResolvedCount()（27 组里至少一项命中的组数）----
    {
        KernelStructAccessor a(nullptr, &off);
        for (int i = 0; i < 80; i++) off.found[i] = false;
        CHECK(a.SampleGroupResolvedCount() == 0);                       // 无命中 → 0
        CHECK(KernelStructAccessor(nullptr, nullptr).SampleGroupResolvedCount() == 0);
        // 只命中 idx 13（off_proc_p_pid → proc 组）→ 1 组
        off.found[13] = true;
        CHECK(a.SampleGroupResolvedCount() == 1);
        // 再命中 idx 42（off_proc_ro_p_ucred → proc_ro 组）→ 2 组
        off.found[42] = true;
        CHECK(a.SampleGroupResolvedCount() == 2);
        // 同组再落一项（idx 12 off_proc_p_proc_ro 仍属 proc 组）→ 仍 2 组（按组去重）
        off.found[12] = true;
        CHECK(a.SampleGroupResolvedCount() == 2);
        // 80 项全命中 → 27 组全中
        for (int i = 0; i < 80; i++) off.found[i] = true;
        CHECK(a.SampleGroupResolvedCount() == 27);
        for (int i = 0; i < 80; i++) off.found[i] = false;
        // 与 usable 互相独立：zero（19 项全 0）时样本命中照样统计
        off.zero = true;
        off.found[0] = true;
        CHECK(a.UsableFieldCount() == 0);
        CHECK(a.SampleGroupResolvedCount() == 1);
        off.zero = false;
        off.found[0] = false;
        CHECK(a.SampleGroupResolvedCount() == 0);
        // 整串格式化：samplegroups=5/27
        CHECK(OffsetStatusLine(19, 0, 0, 5) == "offsets=19/19 sample=0/80 runtime=0 samplegroups=5/27");
        // 带样本命中数 + 组数 + runtime 的整串
        CHECK(OffsetStatusLine(0, 80, 1, 27) == "offsets=0/19 sample=80/80 runtime=1 samplegroups=27/27");
    }

    printf("[status_offsets_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
