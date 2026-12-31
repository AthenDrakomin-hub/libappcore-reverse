// sample_wiring_test.cpp - 第 17 轮单测：80 项样本偏移表接入 OffsetProviderRuntimeXpf
//                              + 19 字段→样本同名键映射 + 3 个 lara 辅助串
// 可在 Linux 上编译运行（不需要 Darwin）：
//   g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/sample_wiring_test.cpp \
//       src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
//       src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
//       -ldl -o .slb-scratch/sample_wiring_test
#include "kernel/IOffsetProvider.h"
#include "kernel/UserOffsetStore.h"
#include "kernel/XpfPatchfinder.h"
#include "kernel/VersionSupport.h"
#include "kernel/VersionedOffsetProvider.h"
#include <cstdio>
#include <cstring>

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

int main() {
    int sn = 0;
    const char* const* sample_names = UserOffsetStore::SampleOffsetNames(&sn);
    CHECK(sample_names != nullptr);
    CHECK(sn == 80);

    int on = 0;
    const char* const* off_names = UserOffsetStore::OffsetNames(&on);
    CHECK(off_names != nullptr && on == 19);

    // ========================================================================
    // 1. FieldSampleName —— 19 字段 → 80 项样本同名键（12 项有 / 7 项 nullptr）
    // ========================================================================
    {
        static const char* const kExpect19[19] = {
            "off_proc_p_proc_ro",
            "off_proc_ro_p_ucred",
            "off_proc_ro_pr_task",
            "off_proc_p_pid",
            "off_proc_p_list_le_next",
            nullptr,  // kXpfUcredUID
            nullptr,  // kXpfUcredRUID
            nullptr,  // kXpfUcredSVUID
            nullptr,  // kXpfUcredGID
            nullptr,  // kXpfUcredGroups
            "off_label_l_perpolicy_sandbox",
            "off_label_l_perpolicy_amfi",
            "off_task_itk_space",
            "off_task_map",
            "off_ipc_port_ip_kobject",
            nullptr,  // kXpfIpcPortRights
            nullptr,  // kXpfIpcPortNSRequests
            "off_vm_map_hdr",
            "off_vm_map_entry_links_next",
        };
        int nonnull = 0;
        for (int i = 0; i < 19; i++) {
            const char* got = UserOffsetStore::FieldSampleName(i);
            if (kExpect19[i] == nullptr) {
                CHECK(got == nullptr);
            } else {
                CHECK(got != nullptr);
                if (got) CHECK(strcmp(got, kExpect19[i]) == 0);
                nonnull++;
                // 非空的 12 项必须能在 80 项表里找到同名
                bool in80 = false;
                for (int j = 0; j < 80; j++) {
                    if (strcmp(sample_names[j], got) == 0) { in80 = true; break; }
                }
                CHECK(in80);
                // 且与 19 项表本身同名（同一存储键 lara.offset.<name>）
                CHECK(off_names[i] != nullptr && strcmp(off_names[i], got) == 0);
            }
        }
        CHECK(nonnull == 12);
        // 越界安全
        CHECK(UserOffsetStore::FieldSampleName(-1) == nullptr);
        CHECK(UserOffsetStore::FieldSampleName(19) == nullptr);
        CHECK(UserOffsetStore::FieldSampleName(100) == nullptr);
    }

    // ========================================================================
    // 2. LaraAuxKeys —— 样本其余 3 个 lara 串（:1154 / :2228 / :2646）
    // ========================================================================
    {
        int an = 0;
        const char* const* aux = UserOffsetStore::LaraAuxKeys(&an);
        CHECK(aux != nullptr);
        CHECK(an == 3);
        CHECK(aux[0] && strcmp(aux[0], "lara.log") == 0);
        CHECK(aux[1] && strcmp(aux[1], "com.lara.keychain") == 0);
        CHECK(aux[2] && strcmp(aux[2], "lara.keychainaks") == 0);
        CHECK(UserOffsetStore::LaraAuxKeys(nullptr) != nullptr);
    }

    // ========================================================================
    // 3. OffsetProviderRuntimeXpf 读回 80 项（第 17 轮接入）
    // ========================================================================
    const char* TMP = ".slb-scratch/sample_wiring_test.txt";
    remove(TMP);
    UserOffsetStore::SetFilePathForTesting(TMP);
    {
        uint64_t w[80] = {0};
        bool has[80] = {false};
        w[0]  = 0x10; has[0]  = true;   // off_thread_t_tro
        w[23] = 0x80; has[23] = true;   // off_vm_object_ref_count
        w[35] = 0x28; has[35] = true;   // off_thread_machine_upcb
        w[68] = 0x1F0; has[68] = true;  // off_arm_kernel_saved_state_sp
        w[79] = 0x30; has[79] = true;   // off_label_l_perpolicy_sandbox
        CHECK(UserOffsetStore::SaveSampleOffsets(w, has) == 5);

        auto p17 = VersionedOffsetProvider::SelectOffsetTable(17);
        CHECK(p17 != nullptr);
        CHECK(p17->RequiresRuntimeResolve());
        CHECK(p17->SampleOverrideCount() == 5);
        CHECK(p17->SampleFieldFound(0) && p17->SampleField(0) == 0x10);
        CHECK(p17->SampleFieldFound(23) && p17->SampleField(23) == 0x80);
        CHECK(p17->SampleFieldFound(35) && p17->SampleField(35) == 0x28);
        CHECK(p17->SampleFieldFound(68) && p17->SampleField(68) == 0x1F0);
        CHECK(p17->SampleFieldFound(79) && p17->SampleField(79) == 0x30);
        CHECK(!p17->SampleFieldFound(1) && p17->SampleField(1) == 0);
        // 越界安全
        CHECK(p17->SampleField(-1) == 0);
        CHECK(p17->SampleField(80) == 0);
        CHECK(!p17->SampleFieldFound(-1));
        CHECK(!p17->SampleFieldFound(80));
        // 19 字段表不受影响：上面 5 项都不是 19 字段名 → 19 字段仍全 0
        CHECK(p17->ProcPid() == 0 && p17->TaskItkSpace() == 0);

        // 18 / 26 走同一构造 → 同样读回 80 项
        auto p18 = VersionedOffsetProvider::SelectOffsetTable(18);
        CHECK(p18 != nullptr && p18->SampleOverrideCount() == 5);
        CHECK(p18->SampleField(68) == 0x1F0);
        auto p26 = VersionedOffsetProvider::SelectOffsetTable(26);
        CHECK(p26 != nullptr && p26->SampleOverrideCount() == 5);
        CHECK(p26->SampleField(79) == 0x30);

        // 硬编码表（15/16/12/13/14）不读 lara.offset → 默认实现 0/false
        const int hard_versions[5] = {12, 13, 14, 15, 16};
        for (int k = 0; k < 5; k++) {
            auto ph = VersionedOffsetProvider::SelectOffsetTable(hard_versions[k]);
            CHECK(ph != nullptr);
            CHECK(ph->SampleOverrideCount() == 0);
            CHECK(ph->SampleField(0) == 0);
            CHECK(!ph->SampleFieldFound(68));
        }
    }

    // ========================================================================
    // 4. 同名 12 项：19 字段通道 与 80 项通道读的是同一个键 lara.offset.<name>
    // ========================================================================
    {
        CHECK(UserOffsetStore::Save("off_task_itk_space", 0x388));
        CHECK(UserOffsetStore::Save("off_proc_p_pid", 0x68));
        auto p = VersionedOffsetProvider::SelectOffsetTable(17);
        CHECK(p != nullptr);
        CHECK(p->TaskItkSpace() == 0x388);     // 19 字段通道
        CHECK(p->ProcPid() == 0x68);
        // 80 项表里的下标：off_task_itk_space = #20，off_proc_p_pid = #13
        CHECK(p->SampleFieldFound(20) && p->SampleField(20) == 0x388);
        CHECK(p->SampleFieldFound(13) && p->SampleField(13) == 0x68);
        CHECK(p->SampleOverrideCount() == 7);  // 5 项 + 2 项
        // FieldSampleName(kXpfTaskItkSpace)==off_task_itk_space（映射一致）
        CHECK(strcmp(UserOffsetStore::FieldSampleName(kXpfTaskItkSpace), "off_task_itk_space") == 0);
    }

    // ========================================================================
    // 5. 无覆盖时 80 项全空
    // ========================================================================
    {
        remove(TMP);
        auto p = VersionedOffsetProvider::SelectOffsetTable(17);
        CHECK(p != nullptr);
        CHECK(p->SampleOverrideCount() == 0);
        CHECK(p->SampleField(0) == 0);
        CHECK(!p->SampleFieldFound(0));
    }

    remove(TMP);
    UserOffsetStore::SetFilePathForTesting(nullptr);

    printf("[sample_wiring_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
