// sample_offsets_test.cpp - 第 16 轮单测：
//   UserOffsetStore 的「样本 80 个 off_* 偏移键」全表（SampleOffsetNames /
//   LoadSampleOffsets / SaveSampleOffsets）
// 样本来源: samples/gtgj_signed.ipa →
//   Payload/OPEN.app/Frameworks/libuiopsersvc.framework/libuiopsersvc
//   字符串行号: .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt
//     :1312-1335（24 项）+ :1365-1420（56 项）= 80 项
//
// 编译（Linux，无需 Darwin）：
//   g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/sample_offsets_test.cpp \
//       src/kernel/UserOffsetStore.cpp -ldl -o .slb-scratch/sample_offsets_test
#include "kernel/UserOffsetStore.h"
#include <cstdio>
#include <cstring>
#include <set>
#include <string>

using kernel::UserOffsetStore;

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
    // ========================================================================
    // 1. 表本身：80 项、全 off_ 前缀、无重复、锚点顺序
    // ========================================================================
    int n = 0;
    const char* const* names = UserOffsetStore::SampleOffsetNames(&n);
    CHECK(names != nullptr);
    CHECK(n == 80);
    CHECK(UserOffsetStore::SampleOffsetNames(nullptr) == names);

    std::set<std::string> uniq;
    int off_prefix = 0;
    for (int i = 0; i < n; i++) {
        CHECK(names[i] != nullptr);
        if (!names[i]) continue;
        if (strncmp(names[i], "off_", 4) == 0) off_prefix++;
        uniq.insert(names[i]);
    }
    CHECK(off_prefix == 80);
    CHECK((int)uniq.size() == 80);

    // 顺序锚点（样本出现顺序）
    CHECK(strcmp(names[0], "off_thread_t_tro") == 0);
    CHECK(strcmp(names[11], "off_thread_task_threads_next") == 0);
    CHECK(strcmp(names[12], "off_proc_p_proc_ro") == 0);
    CHECK(strcmp(names[19], "off_ucred_cr_label") == 0);
    CHECK(strcmp(names[20], "off_task_itk_space") == 0);
    CHECK(strcmp(names[23], "off_vm_object_ref_count") == 0);
    CHECK(strcmp(names[24], "off_inpcb_inp_list_le_next") == 0);
    CHECK(strcmp(names[40], "off_proc_p_list_le_next") == 0);
    CHECK(strcmp(names[42], "off_proc_ro_p_ucred") == 0);
    CHECK(strcmp(names[43], "off_task_map") == 0);
    CHECK(strcmp(names[67], "off_ipc_port_ip_kobject") == 0);
    CHECK(strcmp(names[69], "off_vm_map_hdr") == 0);
    CHECK(strcmp(names[71], "off_vm_map_entry_links_next") == 0);
    CHECK(strcmp(names[78], "off_label_l_perpolicy_amfi") == 0);
    CHECK(strcmp(names[79], "off_label_l_perpolicy_sandbox") == 0);

    // 19 项 IOffsetProvider 表仍是独立一套（不受 80 项影响）
    int n19 = 0;
    const char* const* names19 = UserOffsetStore::OffsetNames(&n19);
    CHECK(n19 == 19);
    CHECK(strcmp(names19[0], "off_proc_p_proc_ro") == 0);
    // 19 项里有 12 项能在 80 项表里找到同名（19 - 7 个语义造名）
    int overlap = 0;
    for (int i = 0; i < n19; i++) {
        if (uniq.count(names19[i])) overlap++;
    }
    CHECK(overlap == 12);
    // 7 项是第 13 轮按语义造的名，样本里没有（不在 80 项表里）
    CHECK(!uniq.count("off_ucred_cr_uid"));
    CHECK(!uniq.count("off_ucred_cr_ruid"));
    CHECK(!uniq.count("off_ucred_cr_svuid"));
    CHECK(!uniq.count("off_ucred_cr_gid"));
    CHECK(!uniq.count("off_ucred_cr_groups"));
    CHECK(!uniq.count("off_ipc_port_ip_rights"));
    CHECK(!uniq.count("off_ipc_port_ip_nsrequest"));

    // ========================================================================
    // 2. 空表 / 空参数保护
    // ========================================================================
    {
        CHECK(UserOffsetStore::LoadSampleOffsets(nullptr, nullptr) == 0);
        CHECK(UserOffsetStore::LoadAll(nullptr, 0, nullptr, nullptr) == 0);
        CHECK(UserOffsetStore::SaveSampleOffsets(nullptr, nullptr) == 0);
    }

    // ========================================================================
    // 3. 读写往返
    // ========================================================================
    {
        const char* TMP = ".slb-scratch/sample_offsets_test.txt";
        remove(TMP);
        UserOffsetStore::SetFilePathForTesting(TMP);

        // 空文件：0 命中，out 全 0 / false
        uint64_t vals[80];
        bool found[80];
        for (int i = 0; i < 80; i++) { vals[i] = 0xDEAD; found[i] = true; }
        CHECK(UserOffsetStore::LoadSampleOffsets(vals, found) == 0);
        for (int i = 0; i < 80; i++) {
            CHECK(vals[i] == 0);
            CHECK(found[i] == false);
        }

        // 只写 3 项（has 掩码）
        uint64_t w[80] = {0};
        bool has[80] = {false};
        w[0]  = 0x111; has[0]  = true;   // off_thread_t_tro
        w[20] = 0x388; has[20] = true;   // off_task_itk_space
        w[79] = 0x80;  has[79] = true;   // off_label_l_perpolicy_sandbox
        w[5]  = 0xBAD; has[5]  = false;  // 不写
        CHECK(UserOffsetStore::SaveSampleOffsets(w, has) == 3);

        // 回读
        for (int i = 0; i < 80; i++) { vals[i] = 0; found[i] = false; }
        CHECK(UserOffsetStore::LoadSampleOffsets(vals, found) == 3);
        CHECK(found[0] && vals[0] == 0x111);
        CHECK(found[20] && vals[20] == 0x388);
        CHECK(found[79] && vals[79] == 0x80);
        CHECK(!found[5] && vals[5] == 0);

        // 落盘键名带 lara.offset. 前缀
        CHECK(UserOffsetStore::Load("off_task_itk_space", &vals[0], 0) && vals[0] == 0x388);
        CHECK(UserOffsetStore::Has("off_label_l_perpolicy_sandbox"));

        // values 非空、has=nullptr → 写全部 80 项
        uint64_t all[80];
        for (int i = 0; i < 80; i++) all[i] = 0x1000u + (uint64_t)i;
        CHECK(UserOffsetStore::SaveSampleOffsets(all, nullptr) == 80);
        int hit = UserOffsetStore::LoadSampleOffsets(vals, found);
        CHECK(hit == 80);
        bool all_ok = true;
        for (int i = 0; i < 80; i++) {
            if (!found[i] || vals[i] != (0x1000u + (uint64_t)i)) all_ok = false;
        }
        CHECK(all_ok);

        // 覆盖写单个
        CHECK(UserOffsetStore::Save("off_task_itk_space", 0x400));
        CHECK(UserOffsetStore::LoadSampleOffsets(vals, nullptr) == 80);  // out_found 可空
        CHECK(vals[20] == 0x400);

        // 只读值（out_found=nullptr）不崩
        CHECK(UserOffsetStore::LoadSampleOffsets(nullptr, found) == 80);
        CHECK(found[20] == true);

        // 删除一个 → 79
        CHECK(UserOffsetStore::Remove("off_task_itk_space"));
        CHECK(UserOffsetStore::LoadSampleOffsets(vals, found) == 79);
        CHECK(!found[20]);

        remove(TMP);
        UserOffsetStore::SetFilePathForTesting(nullptr);
    }

    printf("[sample_offsets_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
