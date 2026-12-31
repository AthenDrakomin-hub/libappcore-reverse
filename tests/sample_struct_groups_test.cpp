// sample_struct_groups_test.cpp - 第 25 轮单测：kernel::SampleStructGroups
//   （80 项样本偏移 off_* 按 27 个内核结构分组）+ KernelStructAccessor 的
//   按名字 / 按结构组 访问入口。
//
// 验证点：
//   1. 组数 27；SampleStructGroupAt 越界 → nullptr；SampleStructName 越界 → nullptr
//   2. 分组全覆盖 80 项：每组 indices 都在 [0,80)、无重复、总计 == 80
//      （SampleGroupedIndexTotal() == 80）
//   3. 组名 / 枚举一致性：SampleStructName(g->id) == g->name；FindSampleStructGroup 往返
//   4. 80 项逐项：SampleIndexForName(names[i]) == i；
//      SampleStructGroupForName(names[i]) 非空且包含 i；
//      名字以 "off_" + 组名 开头（最长结构名优先归属，如 inpcbinfo / vm_map_header）
//   5. 关键下标对拍：proc=12..17,40,41；proc_ro=18,42；vnode=49..58；
//      label=78,79；arm_saved_state=62,63,64；vm_map=69；vm_map_header=70,74
//   6. 负向：nullptr / 未知名 → -1 或 nullptr
//   7. KernelStructAccessor：SampleOffsetForName / ReadSampleNamedU64 / ReadSampleNamedU32
//      / SampleGroupResolved / ReadSampleGroupU64（含 max_count 截断、未知组名、空指针）
//   8. 第 29 轮：19 字段 IOffsetProvider（XpfOffsetField 序）↔ 80 项样本偏移桥接
//      SampleFieldCount()==19 / SampleFieldKeyedCount()==12；
//      12 项有同名键（下标 12,42,18,13,40,79,78,20,43,67,69,71）；
//      7 项语义造名（field 5-9,15,16）→ SampleIndexForField==-1 / 组 nullptr；
//      KernelStructAccessor：SampleOffsetForField / ReadSampleFieldU64 / ReadSampleFieldU32
//      / SampleFieldResolved
//   9. 第 31 轮：ReadSampleGroupU32（按结构组的 4 字节读；与 ReadSampleGroupU64 同构）
//
// 可在 Linux 上编译运行（不需要 Darwin）：
//   g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/sample_struct_groups_test.cpp \
//       src/kernel/SampleStructGroups.cpp src/kernel/KernelStructAccessor.cpp \
//       src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
//       src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
//       -ldl -o .slb-scratch/sample_struct_groups_test
#include "kernel/IKernelMemory.h"
#include "kernel/IOffsetProvider.h"
#include "kernel/KernelStructAccessor.h"
#include "kernel/SampleStructGroups.h"
#include "kernel/UserOffsetStore.h"
#include <cstdio>
#include <cstring>
#include <map>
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

// 稀疏内核内存桩（未写地址 → 短读）
class MockKernelMemory : public IKernelMemory {
public:
    std::map<uint64_t, uint8_t> mem;
    int read_calls = 0;
    void PutU32(uint64_t addr, uint32_t v) {
        const uint8_t* b = (const uint8_t*)&v;
        for (size_t i = 0; i < 4; i++) mem[addr + i] = b[i];
    }
    void PutU64(uint64_t addr, uint64_t v) {
        const uint8_t* b = (const uint8_t*)&v;
        for (size_t i = 0; i < 8; i++) mem[addr + i] = b[i];
    }
    ssize_t Read(uint64_t addr, void* buf, size_t len) override {
        read_calls++;
        uint8_t* b = (uint8_t*)buf;
        for (size_t i = 0; i < len; i++) {
            auto it = mem.find(addr + i);
            if (it == mem.end()) return (ssize_t)i;
            b[i] = it->second;
        }
        return (ssize_t)len;
    }
    ssize_t Write(uint64_t, const void*, size_t len) override { return (ssize_t)len; }
    ssize_t ReadUnsafe(uint64_t a, void* b, size_t l) override { return Read(a, b, l); }
    ssize_t WriteUnsafe(uint64_t a, const void* b, size_t l) override { return Write(a, b, l); }
    bool CanRead(uint64_t) const override { return true; }
    bool CanWrite(uint64_t) const override { return true; }
};

// 最小 IOffsetProvider 桩：19 个偏移全给 0（不参与 sample 判定），sample 3 项命中
//   #12 off_proc_p_proc_ro = 0x20
//   #13 off_proc_p_pid     = 0x68
//   #20 off_task_itk_space = 0x388
class SampleStubProvider : public IOffsetProvider {
public:
    uint32_t ProcProcRO() const override { return 0; }
    uint32_t ProcROUcred() const override { return 0; }
    uint32_t ProcROTask() const override { return 0; }
    uint32_t ProcPid() const override { return 0; }
    uint32_t ProcListNext() const override { return 0; }
    uint32_t UcredUID() const override { return 0; }
    uint32_t UcredRUID() const override { return 0; }
    uint32_t UcredSVUID() const override { return 0; }
    uint32_t UcredGID() const override { return 0; }
    uint32_t UcredGroups() const override { return 0; }
    uint32_t LabelSandbox() const override { return 0; }
    uint32_t LabelAMFI() const override { return 0; }
    uint32_t TaskItkSpace() const override { return 0; }
    uint32_t TaskVMMap() const override { return 0; }
    uint32_t IpcPortKObject() const override { return 0; }
    uint32_t IpcPortRights() const override { return 0; }
    uint32_t IpcPortNSRequests() const override { return 0; }
    uint32_t VMMapHdr() const override { return 0; }
    uint32_t VMMapEntryLink() const override { return 0; }
    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }
    int MajorVersion() const override { return 18; }
    const char* VersionString() const override { return "iOS 18.x (sample stub)"; }
    bool RequiresRuntimeResolve() const override { return true; }
    int SampleOverrideCount() const override { return 3; }
    uint64_t SampleField(int idx) const override {
        switch (idx) {
            case 12: return 0x20;     // off_proc_p_proc_ro
            case 13: return 0x68;     // off_proc_p_pid
            case 20: return 0x388;    // off_task_itk_space
            default: return 0;
        }
    }
    bool SampleFieldFound(int idx) const override {
        return idx == 12 || idx == 13 || idx == 20;
    }
};

static bool nameStartsWith(const char* name, const char* prefix) {
    return name != nullptr && prefix != nullptr &&
           std::strncmp(name, prefix, std::strlen(prefix)) == 0;
}

int main() {
    UserOffsetStore::SetFilePathForTesting(".slb-scratch/sample_struct_groups_offsets.txt");

    int n_names = 0;
    const char* const* names = UserOffsetStore::SampleOffsetNames(&n_names);
    CHECK(names != nullptr);
    CHECK(n_names == 80);

    // ---- 1. 组数 / 越界 ----
    CHECK(SampleStructGroupCount() == 27);
    CHECK(SampleStructGroupAt(-1) == nullptr);
    CHECK(SampleStructGroupAt(27) == nullptr);
    CHECK(SampleStructGroupAt(0) != nullptr);
    CHECK(SampleStructName(SampleStructId::kCount) == nullptr);
    CHECK(SampleStructName(static_cast<SampleStructId>(-1)) == nullptr);

    // ---- 2. 全覆盖 80 项：范围 / 无重复 / 总数 ----
    int seen[80] = {0};
    int total = 0;
    bool all_in_range = true;
    int dup_count = 0;
    for (int gi = 0; gi < SampleStructGroupCount(); gi++) {
        const SampleStructGroup* g = SampleStructGroupAt(gi);
        CHECK(g != nullptr);
        if (g == nullptr) continue;
        CHECK(g->name != nullptr && g->name[0] != '\0');
        CHECK(g->count > 0);
        CHECK(g->indices != nullptr);
        total += g->count;
        for (int j = 0; j < g->count; j++) {
            int idx = g->indices[j];
            if (idx < 0 || idx >= 80) { all_in_range = false; continue; }
            if (seen[idx]) dup_count++;
            seen[idx]++;
        }
    }
    CHECK(all_in_range);
    CHECK(dup_count == 0);
    CHECK(total == 80);
    CHECK(SampleGroupedIndexTotal() == 80);
    int unseen = 0;
    for (int i = 0; i < 80; i++) if (seen[i] != 1) unseen++;
    CHECK(unseen == 0);

    // ---- 3. 组名 / 枚举一致性 ----
    for (int gi = 0; gi < SampleStructGroupCount(); gi++) {
        const SampleStructGroup* g = SampleStructGroupAt(gi);
        if (g == nullptr) continue;
        CHECK(SampleStructName(g->id) == g->name);
        const SampleStructGroup* f = FindSampleStructGroup(g->name);
        CHECK(f == g);
        CHECK((int)g->id == gi);      // 表序 == 枚举序
    }
    CHECK(FindSampleStructGroup(nullptr) == nullptr);
    CHECK(FindSampleStructGroup("no_such_struct") == nullptr);
    CHECK(FindSampleStructGroup("") == nullptr);

    // ---- 4. 80 项逐项：名字 → 下标 / 组 / 前缀 ----
    int bad_idx = 0, bad_grp = 0, bad_prefix = 0;
    for (int i = 0; i < 80; i++) {
        if (SampleIndexForName(names[i]) != i) bad_idx++;
        const SampleStructGroup* g = SampleStructGroupForName(names[i]);
        if (g == nullptr) { bad_grp++; continue; }
        bool in_g = false;
        for (int j = 0; j < g->count; j++) if (g->indices[j] == i) in_g = true;
        if (!in_g) bad_grp++;
        std::string pre = std::string("off_") + g->name;
        if (!nameStartsWith(names[i], pre.c_str())) bad_prefix++;
    }
    CHECK(bad_idx == 0);
    CHECK(bad_grp == 0);
    CHECK(bad_prefix == 0);

    // ---- 5. 关键下标对拍 ----
    CHECK(SampleIndexForName("off_proc_p_proc_ro") == 12);
    CHECK(SampleIndexForName("off_proc_p_pid") == 13);
    CHECK(SampleIndexForName("off_proc_ro_p_ucred") == 42);
    CHECK(SampleIndexForName("off_task_itk_space") == 20);
    CHECK(SampleIndexForName("off_task_map") == 43);
    CHECK(SampleIndexForName("off_inpcbinfo_ipi_zone") == 29);
    CHECK(SampleIndexForName("off_inpcb_inp_pcbinfo") == 25);
    CHECK(SampleIndexForName("off_kalloc_type_view_kt_zv_zv_name") == 34);
    CHECK(SampleIndexForName("off_arm_saved_state64_lr") == 62);
    CHECK(SampleIndexForName("off_arm_kernel_saved_state_sp") == 68);
    CHECK(SampleIndexForName("off_vm_map_hdr") == 69);
    CHECK(SampleIndexForName("off_vm_map_header_nentries") == 70);
    CHECK(SampleIndexForName("off_vm_map_entry_links_next") == 71);
    CHECK(SampleIndexForName("off_vm_map_header_links_next") == 74);
    CHECK(SampleIndexForName("off_vm_named_entry_backing_copy") == 76);
    CHECK(SampleIndexForName("off_label_l_perpolicy_amfi") == 78);
    CHECK(SampleIndexForName("off_label_l_perpolicy_sandbox") == 79);
    CHECK(SampleIndexForName(nullptr) == -1);
    CHECK(SampleIndexForName("") == -1);
    CHECK(SampleIndexForName("off_no_such_key") == -1);
    CHECK(SampleStructGroupForName(nullptr) == nullptr);
    CHECK(SampleStructGroupForName("off_no_such_key") == nullptr);

    // 组 → 字段数
    const SampleStructGroup* g_vnode = FindSampleStructGroup("vnode");
    CHECK(g_vnode != nullptr && g_vnode->count == 10);
    if (g_vnode) CHECK(g_vnode->indices[0] == 49 && g_vnode->indices[9] == 58);
    const SampleStructGroup* g_proc = FindSampleStructGroup("proc");
    CHECK(g_proc != nullptr && g_proc->count == 8);
    if (g_proc) {
        CHECK(g_proc->indices[0] == 12);
        CHECK(g_proc->indices[5] == 17);
        CHECK(g_proc->indices[6] == 40);
        CHECK(g_proc->indices[7] == 41);
    }
    const SampleStructGroup* g_procro = FindSampleStructGroup("proc_ro");
    CHECK(g_procro != nullptr && g_procro->count == 2);
    if (g_procro) CHECK(g_procro->indices[0] == 18 && g_procro->indices[1] == 42);
    const SampleStructGroup* g_label = FindSampleStructGroup("label");
    CHECK(g_label != nullptr && g_label->count == 2);
    if (g_label) CHECK(g_label->indices[0] == 78 && g_label->indices[1] == 79);
    const SampleStructGroup* g_as = FindSampleStructGroup("arm_saved_state");
    CHECK(g_as != nullptr && g_as->count == 3);
    if (g_as) CHECK(g_as->indices[0] == 62 && g_as->indices[2] == 64);
    CHECK(FindSampleStructGroup("thread") != nullptr &&
          FindSampleStructGroup("thread")->count == 17);
    CHECK(FindSampleStructGroup("task") != nullptr &&
          FindSampleStructGroup("task")->count == 4);
    CHECK(FindSampleStructGroup("vm_object") != nullptr &&
          FindSampleStructGroup("vm_object")->count == 2);
    CHECK(FindSampleStructGroup("vm_map") != nullptr &&
          FindSampleStructGroup("vm_map")->count == 1);
    CHECK(FindSampleStructGroup("vm_map_header") != nullptr &&
          FindSampleStructGroup("vm_map_header")->count == 2);
    CHECK(FindSampleStructGroup("vm_map_entry") != nullptr &&
          FindSampleStructGroup("vm_map_entry")->count == 3);
    CHECK(FindSampleStructGroup("inpcb") != nullptr &&
          FindSampleStructGroup("inpcb")->count == 5);
    CHECK(FindSampleStructGroup("inpcbinfo") != nullptr &&
          FindSampleStructGroup("inpcbinfo")->count == 1);

    // ---- 6. KernelStructAccessor 按名 / 按组访问 ----
    SampleStubProvider prov;
    MockKernelMemory km;
    KernelStructAccessor acc(&km, &prov);
    const uint64_t BASE = 0xffff000010000000ull;
    km.PutU64(BASE + 0x20, 0x777000);      // #12 off_proc_p_proc_ro
    km.PutU32(BASE + 0x68, 4242);          // #13 off_proc_p_pid（仅 4 字节）
    km.PutU64(BASE + 0x388, 0xabc000);     // #20 off_task_itk_space

    // SampleOffsetForName
    CHECK(acc.SampleOffsetForName("off_proc_p_proc_ro") == 0x20);
    CHECK(acc.SampleOffsetForName("off_proc_p_pid") == 0x68);
    CHECK(acc.SampleOffsetForName("off_task_itk_space") == 0x388);
    CHECK(acc.SampleOffsetForName("off_vnode_v_flag") == 0);      // 未命中
    CHECK(acc.SampleOffsetForName("off_no_such_key") == 0);
    CHECK(acc.SampleOffsetForName(nullptr) == 0);
    // 与按下标读完全一致
    CHECK(acc.SampleOffsetForName("off_proc_p_pid") == acc.SampleOffset(13));

    // ReadSampleNamedU64 / U32
    uint64_t v = 0;
    uint32_t d = 0;
    CHECK(acc.ReadSampleNamedU64(BASE, "off_proc_p_proc_ro", &v) && v == 0x777000);
    CHECK(acc.ReadSampleNamedU64(BASE, "off_task_itk_space", &v) && v == 0xabc000);
    CHECK(acc.ReadSampleNamedU32(BASE, "off_proc_p_pid", &d) && d == 4242);
    CHECK(!acc.ReadSampleNamedU64(BASE, "off_vnode_v_flag", &v));   // #57 未命中 → false
    CHECK(!acc.ReadSampleNamedU64(BASE, "off_no_such_key", &v));
    CHECK(!acc.ReadSampleNamedU64(BASE, nullptr, &v));
    CHECK(!acc.ReadSampleNamedU64(0, "off_proc_p_proc_ro", &v));    // base == 0
    CHECK(!acc.ReadSampleNamedU64(BASE, "off_proc_p_proc_ro", nullptr));
    CHECK(!acc.ReadSampleNamedU32(BASE, "off_proc_p_pid", nullptr));
    // 未知键 idx == -1 → SampleOffset(-1) == 0 → false，且不下发读请求
    int before = km.read_calls;
    CHECK(!acc.ReadSampleNamedU64(BASE, "off_no_such_key", &v));
    CHECK(km.read_calls == before);

    // SampleGroupResolved：命中 #12/#13/#20 → proc=2、task=1、ucred=0
    CHECK(acc.SampleGroupResolved("proc") == 2);
    CHECK(acc.SampleGroupResolved("task") == 1);
    CHECK(acc.SampleGroupResolved("ucred") == 0);
    CHECK(acc.SampleGroupResolved("vnode") == 0);
    CHECK(acc.SampleGroupResolved("no_such_struct") == 0);
    CHECK(acc.SampleGroupResolved(nullptr) == 0);
    CHECK(KernelStructAccessor(nullptr, &prov).SampleGroupResolved("proc") == 2);   // 只读 off_
    CHECK(KernelStructAccessor(&km, nullptr).SampleGroupResolved("proc") == 0);
    CHECK(KernelStructAccessor(&km, nullptr).ReadSampleGroupU64(BASE, "proc", nullptr, nullptr, 8) == 0);

    // ReadSampleGroupU64：proc 组 8 项，只有 #12 是 8 字节完整可读 → ok == 1
    uint64_t vals[8] = {0};
    bool found[8] = {false};
    int ok = acc.ReadSampleGroupU64(BASE, "proc", vals, found, 8);
    CHECK(ok == 1);
    CHECK(found[0] == true && vals[0] == 0x777000);     // #12 成功
    CHECK(found[1] == false && vals[1] == 0);           // #13 只有 4 字节 → u64 短读
    CHECK(found[2] == false);                           // 其余未命中
    // max_count 截断：只看前 1 项（#12）→ ok == 1
    uint64_t v1[1] = {0};
    bool f1[1] = {false};
    CHECK(acc.ReadSampleGroupU64(BASE, "proc", v1, f1, 1) == 1);
    CHECK(f1[0] && v1[0] == 0x777000);
    // 截断到前 0 项 / 负值 → 0
    CHECK(acc.ReadSampleGroupU64(BASE, "proc", v1, f1, 0) == 0);
    CHECK(acc.ReadSampleGroupU64(BASE, "proc", v1, f1, -3) == 0);
    // 未知组名 / nullptr → 0
    CHECK(acc.ReadSampleGroupU64(BASE, "no_such_struct", vals, found, 8) == 0);
    CHECK(acc.ReadSampleGroupU64(BASE, nullptr, vals, found, 8) == 0);
    // out_values / out_found 可传 nullptr（仍返回成功计数）
    CHECK(acc.ReadSampleGroupU64(BASE, "proc", nullptr, nullptr, 8) == 1);
    // task 组：indices {20,21,22,43} → #20 命中（0x388 8 字节）
    uint64_t tv[4] = {0};
    bool tf[4] = {false};
    CHECK(acc.ReadSampleGroupU64(BASE, "task", tv, tf, 4) == 1);
    CHECK(tf[0] && tv[0] == 0xabc000);
    CHECK(!tf[1] && !tf[2] && !tf[3]);
    // 无内存的 accessor：SampleGroupResolved 仍可用，ReadSampleGroupU64 全失败
    KernelStructAccessor accNoMem(nullptr, &prov);
    CHECK(accNoMem.SampleGroupResolved("proc") == 2);
    uint64_t nv[8];
    bool nf[8];
    CHECK(accNoMem.ReadSampleGroupU64(BASE, "proc", nv, nf, 8) == 0);
    CHECK(accNoMem.SampleOffsetForName("off_proc_p_proc_ro") == 0x20);

    // ---- 7. 第 29 轮：19 字段（XpfOffsetField 序）↔ 80 项样本偏移桥接 ----
    CHECK(SampleFieldCount() == 19);
    CHECK(SampleFieldKeyedCount() == 12);

    // 12 项有同名 off_* 键的字段 → 80 表下标（与 kFieldSampleNames[19] 一致）
    const int kFieldIdx[19] = {
        12,   // 0  kXpfProcProcRO      off_proc_p_proc_ro
        42,   // 1  kXpfProcROUcred     off_proc_ro_p_ucred
        18,   // 2  kXpfProcROTask      off_proc_ro_pr_task
        13,   // 3  kXpfProcPid         off_proc_p_pid
        40,   // 4  kXpfProcListNext    off_proc_p_list_le_next
        -1,   // 5  kXpfUcredUID        （语义造名）
        -1,   // 6  kXpfUcredRUID       （语义造名）
        -1,   // 7  kXpfUcredSVUID      （语义造名）
        -1,   // 8  kXpfUcredGID        （语义造名）
        -1,   // 9  kXpfUcredGroups     （语义造名）
        79,   // 10 kXpfLabelSandbox    off_label_l_perpolicy_sandbox
        78,   // 11 kXpfLabelAMFI       off_label_l_perpolicy_amfi
        20,   // 12 kXpfTaskItkSpace    off_task_itk_space
        43,   // 13 kXpfTaskVMMap       off_task_map
        67,   // 14 kXpfIpcPortKObject  off_ipc_port_ip_kobject
        -1,   // 15 kXpfIpcPortRights   （语义造名）
        -1,   // 16 kXpfIpcPortNSReqs   （语义造名）
        69,   // 17 kXpfVMMapHdr        off_vm_map_hdr
        71,   // 18 kXpfVMMapEntryLink  off_vm_map_entry_links_next
    };
    const char* kFieldGroup[19] = {
        "proc", "proc_ro", "proc_ro", "proc", "proc",
        nullptr, nullptr, nullptr, nullptr, nullptr,
        "label", "label", "task", "task", "ipc_port",
        nullptr, nullptr,
        "vm_map", "vm_map_entry",
    };
    int bad_fidx = 0, bad_fgrp = 0, bad_fname = 0;
    for (int f = 0; f < 19; f++) {
        if (SampleIndexForField(f) != kFieldIdx[f]) bad_fidx++;
        const SampleStructGroup* fg = SampleStructGroupForField(f);
        if (kFieldGroup[f] == nullptr) {
            if (fg != nullptr) bad_fgrp++;
            if (SampleStructGroupNameForField(f) != nullptr) bad_fname++;
        } else {
            if (fg == nullptr || fg->name == nullptr) { bad_fgrp++; continue; }
            if (std::strcmp(fg->name, kFieldGroup[f]) != 0) bad_fgrp++;
            const char* fgn = SampleStructGroupNameForField(f);
            if (fgn == nullptr || std::strcmp(fgn, kFieldGroup[f]) != 0) bad_fname++;
            // 下标必须真的落在这个组里
            bool in_g = false;
            for (int j = 0; j < fg->count; j++)
                if (fg->indices[j] == kFieldIdx[f]) in_g = true;
            if (!in_g) bad_fgrp++;
        }
    }
    CHECK(bad_fidx == 0);
    CHECK(bad_fgrp == 0);
    CHECK(bad_fname == 0);
    // 越界字段下标
    CHECK(SampleIndexForField(-1) == -1);
    CHECK(SampleIndexForField(19) == -1);
    CHECK(SampleIndexForField(100) == -1);
    CHECK(SampleStructGroupForField(-1) == nullptr);
    CHECK(SampleStructGroupForField(19) == nullptr);
    CHECK(SampleStructGroupNameForField(-1) == nullptr);
    CHECK(SampleStructGroupNameForField(19) == nullptr);
    // 抽查：与按名入口结果一致
    CHECK(SampleIndexForField(0) == SampleIndexForName("off_proc_p_proc_ro"));
    CHECK(SampleIndexForField(10) == SampleIndexForName("off_label_l_perpolicy_sandbox"));
    CHECK(SampleStructGroupForField(18) == FindSampleStructGroup("vm_map_entry"));
    CHECK(SampleStructGroupForField(17) == FindSampleStructGroup("vm_map"));
    CHECK(SampleStructGroupForField(14) == FindSampleStructGroup("ipc_port"));
    CHECK(SampleStructGroupForField(2) == FindSampleStructGroup("proc_ro"));

    // KernelStructAccessor：SampleOffsetForField（桩命中 #12/#13/#20）
    CHECK(acc.SampleOffsetForField(0) == 0x20);      // #12 off_proc_p_proc_ro
    CHECK(acc.SampleOffsetForField(3) == 0x68);      // #13 off_proc_p_pid
    CHECK(acc.SampleOffsetForField(12) == 0x388);    // #20 off_task_itk_space
    CHECK(acc.SampleOffsetForField(1) == 0);         // #42 未命中
    CHECK(acc.SampleOffsetForField(5) == 0);         // 无同名键
    CHECK(acc.SampleOffsetForField(-1) == 0);
    CHECK(acc.SampleOffsetForField(19) == 0);
    CHECK(KernelStructAccessor(nullptr, &prov).SampleOffsetForField(0) == 0x20);  // 只读 off_（不看 km）
    CHECK(KernelStructAccessor(&km, nullptr).SampleOffsetForField(0) == 0);       // off_ == nullptr

    // ReadSampleFieldU64
    uint64_t fv = 0;
    CHECK(acc.ReadSampleFieldU64(BASE, 0, &fv) && fv == 0x777000);
    CHECK(acc.ReadSampleFieldU64(BASE, 12, &fv) && fv == 0xabc000);
    CHECK(!acc.ReadSampleFieldU64(BASE, 3, &fv));     // #13 仅 4 字节 → u64 短读
    CHECK(!acc.ReadSampleFieldU64(BASE, 1, &fv));     // #42 未命中
    CHECK(!acc.ReadSampleFieldU64(BASE, 5, &fv));     // 无同名键
    CHECK(!acc.ReadSampleFieldU64(BASE, -1, &fv));
    CHECK(!acc.ReadSampleFieldU64(BASE, 19, &fv));
    CHECK(!acc.ReadSampleFieldU64(0, 0, &fv));        // base == 0
    CHECK(!acc.ReadSampleFieldU64(BASE, 0, nullptr)); // out == nullptr
    // 无同名键 / 越界不产生读请求（未命中 #42 会下发 1 次读请求，不在本断言范围）
    int rc_before = km.read_calls;
    CHECK(!acc.ReadSampleFieldU64(BASE, 5, &fv));
    CHECK(!acc.ReadSampleFieldU64(BASE, 15, &fv));
    CHECK(!acc.ReadSampleFieldU64(BASE, 19, &fv));
    CHECK(km.read_calls == rc_before);

    // SampleFieldResolved
    CHECK(acc.SampleFieldResolved(0) == 1);          // #12 命中
    CHECK(acc.SampleFieldResolved(3) == 1);          // #13 命中
    CHECK(acc.SampleFieldResolved(12) == 1);         // #20 命中
    CHECK(acc.SampleFieldResolved(1) == 0);          // #42 未命中
    CHECK(acc.SampleFieldResolved(5) == 0);          // 无同名键
    CHECK(acc.SampleFieldResolved(15) == 0);
    CHECK(acc.SampleFieldResolved(-1) == 0);
    CHECK(acc.SampleFieldResolved(19) == 0);
    CHECK(KernelStructAccessor(nullptr, &prov).SampleFieldResolved(0) == 1);  // 只读 off_
    CHECK(KernelStructAccessor(&km, nullptr).SampleFieldResolved(0) == 0);
    CHECK(KernelStructAccessor(nullptr, nullptr).SampleFieldResolved(0) == 0);
    CHECK(KernelStructAccessor(nullptr, nullptr).ReadSampleFieldU64(BASE, 0, &fv) == false);

    // ---- 8. 第 30 轮：ReadSampleFieldU32（字段级 4 字节读）----
    uint32_t f32 = 0;
    CHECK(acc.ReadSampleFieldU32(BASE, 3, &f32) && f32 == 4242);        // #13 off_proc_p_pid（4 字节）
    CHECK(acc.ReadSampleFieldU32(BASE, 0, &f32) && f32 == 0x777000);    // #12 低 4 字节
    CHECK(acc.ReadSampleFieldU32(BASE, 12, &f32) && f32 == 0xabc000);   // #20 低 4 字节
    CHECK(!acc.ReadSampleFieldU32(BASE, 1, &f32));                      // #42 未命中
    CHECK(!acc.ReadSampleFieldU32(BASE, 5, &f32));                      // 无同名键
    CHECK(!acc.ReadSampleFieldU32(BASE, -1, &f32));
    CHECK(!acc.ReadSampleFieldU32(BASE, 19, &f32));
    CHECK(!acc.ReadSampleFieldU32(0, 3, &f32));                         // base == 0
    CHECK(!acc.ReadSampleFieldU32(BASE, 3, nullptr));                   // out == nullptr
    CHECK(!KernelStructAccessor(nullptr, &prov).ReadSampleFieldU32(BASE, 3, &f32));  // km == nullptr
    CHECK(!KernelStructAccessor(&km, nullptr).ReadSampleFieldU32(BASE, 3, &f32));    // off_ == nullptr
    // 无同名键 / 越界不产生读请求
    int rc32_before = km.read_calls;
    CHECK(!acc.ReadSampleFieldU32(BASE, 5, &f32));
    CHECK(!acc.ReadSampleFieldU32(BASE, 19, &f32));
    CHECK(km.read_calls == rc32_before);

    // ---- 9. 第 31 轮：ReadSampleGroupU32（按结构组的 4 字节读）----
    // proc 组 8 项：{12,13,14,15,16,17,40,41} → #12(8B, 低4字节 0x777000) + #13(4B=4242) 成功 → ok == 2
    uint32_t g32[8] = {0};
    bool gf32[8] = {false};
    int gok = acc.ReadSampleGroupU32(BASE, "proc", g32, gf32, 8);
    CHECK(gok == 2);
    CHECK(gf32[0] == true && g32[0] == 0x777000);     // #12 off_proc_p_proc_ro
    CHECK(gf32[1] == true && g32[1] == 4242);         // #13 off_proc_p_pid
    CHECK(gf32[2] == false && g32[2] == 0);           // #14 未命中
    CHECK(gf32[3] == false && gf32[4] == false);
    CHECK(gf32[5] == false && gf32[6] == false && gf32[7] == false);
    // max_count 截断
    uint32_t g1[1] = {0};
    bool gf1[1] = {false};
    CHECK(acc.ReadSampleGroupU32(BASE, "proc", g1, gf1, 1) == 1);
    CHECK(gf1[0] && g1[0] == 0x777000);
    uint32_t g2[2] = {0};
    bool gf2[2] = {false};
    CHECK(acc.ReadSampleGroupU32(BASE, "proc", g2, gf2, 2) == 2);
    CHECK(gf2[0] && gf2[1] && g2[1] == 4242);
    CHECK(acc.ReadSampleGroupU32(BASE, "proc", g1, gf1, 0) == 0);
    CHECK(acc.ReadSampleGroupU32(BASE, "proc", g1, gf1, -3) == 0);
    // 未知组名 / nullptr → 0
    CHECK(acc.ReadSampleGroupU32(BASE, "no_such_struct", g32, gf32, 8) == 0);
    CHECK(acc.ReadSampleGroupU32(BASE, nullptr, g32, gf32, 8) == 0);
    // out_values / out_found 可传 nullptr
    CHECK(acc.ReadSampleGroupU32(BASE, "proc", nullptr, nullptr, 8) == 2);
    // task 组：{20,21,22,43} → #20(8B 低4字节 0xabc000) → ok == 1
    uint32_t t32[4] = {0};
    bool tf32[4] = {false};
    CHECK(acc.ReadSampleGroupU32(BASE, "task", t32, tf32, 4) == 1);
    CHECK(tf32[0] && t32[0] == 0xabc000);
    CHECK(!tf32[1] && !tf32[2] && !tf32[3]);
    // 无内存 / 无 off_ → 0
    KernelStructAccessor accNoMem32(nullptr, &prov);
    CHECK(accNoMem32.ReadSampleGroupU32(BASE, "proc", g32, gf32, 8) == 0);
    CHECK(KernelStructAccessor(&km, nullptr).ReadSampleGroupU32(BASE, "proc", g32, gf32, 8) == 0);

    printf("[sample_struct_groups_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
