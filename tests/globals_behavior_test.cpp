// globals_behavior_test.cpp - 第 14 轮单测：
//   ① lara.* 全局键（裸键读写 + LaraGlobals 6 项）
//   ② libxpf 字典 14 个全局符号 / 结构尺寸项（XpfGlobalField）
//   ③ iOS 17/18 行为分支接入 KernelUcredStealer / WalletKeychainExtractor 的判定函数
// 可在 Linux 上编译运行（不需要 Darwin）：
//   g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/globals_behavior_test.cpp \
//       src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
//       src/kernel/VersionSupport.cpp src/permissions/KernelUcredStealer.cpp
//       -ldl -o .slb-scratch/globals_behavior_test
#include "kernel/XpfPatchfinder.h"
#include "kernel/UserOffsetStore.h"
#include "kernel/VersionSupport.h"
#include "permissions/KernelUcredStealer.h"
#include <cstdio>
#include <cstring>

using namespace kernel;
using kernel::versionsupport::IOSBehavior;
using kernel::versionsupport::BehaviorForVersion;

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
    // 1. UserOffsetStore —— 裸键读写（不带 lara.offset. 前缀）
    // ========================================================================
    const char* TMP = ".slb-scratch/lara_globals_test.txt";
    remove(TMP);
    UserOffsetStore::SetFilePathForTesting(TMP);

    uint64_t v = 0;
    // 空键保护
    CHECK(!UserOffsetStore::LoadRaw(nullptr, &v, 0x99));
    CHECK(v == 0x99);                                   // 未命中 → fallback
    CHECK(!UserOffsetStore::LoadRaw("", &v, 0x77));
    CHECK(v == 0x77);
    CHECK(!UserOffsetStore::SaveRaw(nullptr, 1));
    CHECK(!UserOffsetStore::SaveRaw("", 1));
    CHECK(!UserOffsetStore::RemoveRaw(nullptr));
    CHECK(!UserOffsetStore::RemoveRaw(""));

    // 裸键写入：键名原样落盘（不加 lara.offset. 前缀）
    CHECK(UserOffsetStore::SaveRaw("lara.allprocoff", 0xFFFFF00012345678ULL));
    CHECK(UserOffsetStore::LoadRaw("lara.allprocoff", &v, 0));
    CHECK(v == 0xFFFFF00012345678ULL);

    // 带前缀的同名键互不干扰
    CHECK(UserOffsetStore::Save("lara.allprocoff", 0xABCD));
    CHECK(UserOffsetStore::LoadRaw("lara.allprocoff", &v, 0));
    CHECK(v == 0xFFFFF00012345678ULL);                  // 裸键不变
    CHECK(UserOffsetStore::Load("lara.allprocoff", &v, 0));
    CHECK(v == 0xABCD);
    CHECK(UserOffsetStore::Remove("lara.allprocoff"));  // 只删带前缀那条
    CHECK(!UserOffsetStore::Has("lara.allprocoff"));
    CHECK(UserOffsetStore::LoadRaw("lara.allprocoff", &v, 0));
    CHECK(v == 0xFFFFF00012345678ULL);
    CHECK(UserOffsetStore::RemoveRaw("lara.allprocoff"));
    CHECK(!UserOffsetStore::LoadRaw("lara.allprocoff", &v, 0));

    // ========================================================================
    // 2. lara.* 全局键 6 项（样本 libuiopsersvc :1301-1308）
    // ========================================================================
    int lara_n = 0;
    const char* const* lara_names = UserOffsetStore::LaraGlobalNames(&lara_n);
    CHECK(lara_n == 6);
    CHECK(lara_names != nullptr);
    CHECK(lara_names && strcmp(lara_names[0], "lara.kernprocoff") == 0);
    CHECK(lara_names && strcmp(lara_names[1], "lara.allprocoff") == 0);
    CHECK(lara_names && strcmp(lara_names[2], "lara.rootvnodeoff") == 0);
    CHECK(lara_names && strcmp(lara_names[3], "lara.kernproc_size") == 0);
    CHECK(lara_names && strcmp(lara_names[4], "lara.mac_proc_enforce_off") == 0);
    CHECK(lara_names && strcmp(lara_names[5], "lara.t1sz_boot") == 0);
    // 6 个名字互不重复
    for (int i = 0; i < 6; i++)
        for (int j = i + 1; j < 6; j++)
            CHECK(strcmp(lara_names[i], lara_names[j]) != 0);

    // 空 out 保护
    CHECK(UserOffsetStore::LoadLaraGlobals(nullptr) == 0);

    // 无写入 → 命中 0，has_* 全 false，值全 0
    remove(TMP);
    UserOffsetStore::LaraGlobals g0;
    CHECK(UserOffsetStore::LoadLaraGlobals(&g0) == 0);
    CHECK(!g0.has_kernprocoff && !g0.has_allprocoff && !g0.has_rootvnodeoff);
    CHECK(!g0.has_kernproc_size && !g0.has_mac_proc_enforce_off && !g0.has_t1sz_boot);
    CHECK(g0.kernprocoff == 0 && g0.allprocoff == 0 && g0.rootvnodeoff == 0);
    CHECK(g0.kernproc_size == 0 && g0.mac_proc_enforce_off == 0 && g0.t1sz_boot == 0);

    // 只写 2 项 → 只落 2 个键，返回 2
    UserOffsetStore::LaraGlobals g1;
    g1.allprocoff = 0xFFFFFFF007004000ULL;
    g1.has_allprocoff = true;
    g1.t1sz_boot = 0x0000000000000010ULL;
    g1.has_t1sz_boot = true;
    g1.kernprocoff = 0xDEAD;           // has_ 为 false → 不写
    CHECK(UserOffsetStore::SaveLaraGlobals(g1) == 2);

    UserOffsetStore::LaraGlobals g2;
    CHECK(UserOffsetStore::LoadLaraGlobals(&g2) == 2);
    CHECK(g2.has_allprocoff && g2.allprocoff == 0xFFFFFFF007004000ULL);
    CHECK(g2.has_t1sz_boot && g2.t1sz_boot == 0x10ULL);
    CHECK(!g2.has_kernprocoff && g2.kernprocoff == 0);
    CHECK(!g2.has_rootvnodeoff && !g2.has_kernproc_size);
    CHECK(!g2.has_mac_proc_enforce_off);

    // 全 6 项写入 → 命中 6
    UserOffsetStore::LaraGlobals g3;
    g3.kernprocoff = 0xA000000000000004ULL;
    g3.allprocoff = 0xA000000000000008ULL;
    g3.rootvnodeoff = 0xA00000000000000CULL;
    g3.kernproc_size = 0x1000;
    g3.mac_proc_enforce_off = 0x28;
    g3.t1sz_boot = 0x19;
    g3.has_kernprocoff = g3.has_allprocoff = g3.has_rootvnodeoff = true;
    g3.has_kernproc_size = g3.has_mac_proc_enforce_off = g3.has_t1sz_boot = true;
    CHECK(UserOffsetStore::SaveLaraGlobals(g3) == 6);

    UserOffsetStore::LaraGlobals g4;
    CHECK(UserOffsetStore::LoadLaraGlobals(&g4) == 6);
    CHECK(g4.kernprocoff == 0xA000000000000004ULL);
    CHECK(g4.allprocoff == 0xA000000000000008ULL);
    CHECK(g4.rootvnodeoff == 0xA00000000000000CULL);
    CHECK(g4.kernproc_size == 0x1000);
    CHECK(g4.mac_proc_enforce_off == 0x28);
    CHECK(g4.t1sz_boot == 0x19);

    // 覆盖写
    UserOffsetStore::LaraGlobals g5;
    g5.rootvnodeoff = 0xB00000000000000CULL;
    g5.has_rootvnodeoff = true;
    CHECK(UserOffsetStore::SaveLaraGlobals(g5) == 1);
    UserOffsetStore::LaraGlobals g6;
    CHECK(UserOffsetStore::LoadLaraGlobals(&g6) == 6);   // 其余 5 项仍在
    CHECK(g6.rootvnodeoff == 0xB00000000000000CULL);
    CHECK(g6.allprocoff == 0xA000000000000008ULL);

    UserOffsetStore::SetFilePathForTesting(nullptr);

    // ========================================================================
    // 3. XpfPatchfinder —— 14 个全局符号 / 结构尺寸项
    // ========================================================================
    int gcount = 0;
    const char* const* gn = XpfPatchfinder::GlobalItemNames(&gcount);
    CHECK(gcount == (int)kXpfGlobalCount);              // 14
    CHECK(gcount == 14);
    CHECK(gn != nullptr);
    CHECK(gn && strcmp(gn[kXpfGlobalAllproc], "kernelSymbol.allproc") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalKernproc], "kernelSymbol.kernproc") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalRootvnode], "kernelSymbol.rootvnode") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalPointerMask], "kernelConstant.pointer_mask") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalT1szBoot], "kernelConstant.T1SZ_BOOT") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalProcStructSize], "kernelStruct.proc.struct_size") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalVMMapPmap], "kernelStruct.vm_map.pmap") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalThreadMachineContextData],
                        "kernelStruct.thread.machine_contextData") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalThreadMachineCpuDatap],
                        "kernelStruct.thread.machine_CpuDatap") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalThreadMachineKstackptr],
                        "kernelStruct.thread.machine_kstackptr") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalThreadRecover], "kernelStruct.thread.recover") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalMacLabelSet], "kernelSymbol.mac_label_set") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalProcApplySandbox], "kernelSymbol.proc_apply_sandbox") == 0);
    CHECK(gn && strcmp(gn[kXpfGlobalExceptionReturn], "kernelSymbol.exception_return") == 0);

    // 14 项全部带 4 类前缀之一，且互不重复
    const char* prefixes[4] = {"kernelSymbol.", "kernelStruct.", "kernelConstant.", "kernelGadget."};
    for (int i = 0; i < gcount; i++) {
        CHECK(gn[i] != nullptr);
        bool ok = false;
        for (int p = 0; p < 4; p++)
            if (gn[i] && strncmp(gn[i], prefixes[p], strlen(prefixes[p])) == 0) ok = true;
        CHECK(ok);
        for (int j = i + 1; j < gcount; j++)
            CHECK(strcmp(gn[i], gn[j]) != 0);
    }

    // 空保护：out 为空 / dict 为空
    {
        uint64_t vals[kXpfGlobalCount];
        bool oks[kXpfGlobalCount];
        CHECK(XpfPatchfinder::Shared().ResolveGlobals(nullptr, nullptr, nullptr) == 0);
        CHECK(XpfPatchfinder::Shared().ResolveGlobals(nullptr, vals, oks) == 0);
        CHECK(oks[0] == false);                          // 全部 false
        CHECK(vals[0] == 0);
        CHECK(vals[kXpfGlobalCount - 1] == 0);
        // 单例一致
        CHECK(&XpfPatchfinder::Shared() == &XpfPatchfinder::Shared());
        // 未加载 libxpf（Linux 上必然失败），dlopen 失败后 IsLoaded=false
        CHECK(!XpfPatchfinder::Shared().Load("@executable_path/Frameworks/libxpf.dylib"));
        CHECK(!XpfPatchfinder::Shared().IsLoaded());
    }

    // ========================================================================
    // 4. KernelUcredStealer —— iOS 17/18 行为分支
    // ========================================================================
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("15.0"), "legacy") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("15.7.1"), "legacy") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("16.0"), "legacy") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("16.7.2"), "legacy") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("17.0"), "securityd-first") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("17.3.1"), "securityd-first") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("17.5"), "securityd-first") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("18.0"), "ios18-minimal-helper-only") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("18.2"), "ios18-minimal-helper-only") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("26.0.1"), "ios18-minimal-helper-only") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion(nullptr), "legacy") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion(""), "legacy") == 0);
    CHECK(strcmp(permissions::KernelUcredStealer::PreferredPathForVersion("iOS 17.3.1"), "securityd-first") == 0);
    // 非 Darwin 上 CurrentVersionString() 返回空串 → 回落 legacy
    CHECK(permissions::KernelUcredStealer::PreferredPathForCurrentDevice() != nullptr);

    // 行为位与判定函数一一对应
    {
        IOSBehavior b17 = BehaviorForVersion("17.0");
        CHECK(b17.securityd_first == true);
        CHECK(b17.allows_setuid == false);
        CHECK(b17.minimal_helper_only == false);
        CHECK(b17.securityd_required == true);
        CHECK(b17.xpf_defer_hardcoded == true);

        IOSBehavior b18 = BehaviorForVersion("18.0");
        CHECK(b18.securityd_first == true);
        CHECK(b18.minimal_helper_only == true);
        CHECK(b18.ucred_zone_may_be_ro == true);
        CHECK(b18.aks_skip_heavy_decrypt == true);
        CHECK(b18.aks_skip_lara_open == true);
        CHECK(b18.springboard_rc_blocked == true);
        CHECK(b18.securityd_mig_first == true);
        CHECK(b18.securityd_skip_plain_retry == true);

        IOSBehavior b26 = BehaviorForVersion("26.0.1");
        CHECK(b26.securityd_first == true);
        CHECK(b26.minimal_helper_only == true);

        IOSBehavior b16 = BehaviorForVersion("16.7");
        CHECK(b16.securityd_first == false);
        CHECK(b16.allows_setuid == true);                // 15/16 仍可 setuid
        CHECK(b16.minimal_helper_only == false);
        CHECK(b16.xpf_defer_hardcoded == true);          // :1435 iOS 15+ deferring hardcoded offsets

        IOSBehavior b15 = BehaviorForVersion("15.0");
        CHECK(b15.xpf_defer_hardcoded == true);
        CHECK(b15.allows_setuid == true);
        CHECK(b15.securityd_first == false);
        CHECK(b15.securityd_required == false);
    }

    printf("[globals_behavior_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
