// xpf_useroffset_test.cpp - 第 13 轮单测：libxpf 封装 / lara.offset 用户偏移 / iOS17-18 行为位
// 可在 Linux 上编译运行（不需要 Darwin）：
//   g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/xpf_useroffset_test.cpp \
//       src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
//       src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
//       -ldl -o .slb-scratch/xpf_useroffset_test
#include "kernel/XpfPatchfinder.h"
#include "kernel/UserOffsetStore.h"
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
    // ========================================================================
    // 1. UserOffsetStore —— lara.offset.%s 用户持久化偏移
    // ========================================================================
    CHECK(strcmp(UserOffsetStore::KeyPrefix(), "lara.offset.") == 0);

    int name_n = 0;
    const char* const* names = UserOffsetStore::OffsetNames(&name_n);
    CHECK(names != nullptr);
    CHECK(name_n == (int)kXpfFieldCount);          // 19
    CHECK(name_n == 19);
    CHECK(names[0] != nullptr && strcmp(names[0], "off_proc_p_proc_ro") == 0);
    CHECK(names[12] != nullptr && strcmp(names[12], "off_task_itk_space") == 0);
    CHECK(names[18] != nullptr &&
          strcmp(names[18], "off_vm_map_entry_links_next") == 0);

    // 文件落地测试（非 Darwin 走文本文件；Darwin 上保存的是 CFPreferences，不影响下面断言）
    const char* TMP = ".slb-scratch/uos_test.txt";
    remove(TMP);
    UserOffsetStore::SetFilePathForTesting(TMP);
    CHECK(strcmp(UserOffsetStore::FilePathForTesting(), TMP) == 0);

    uint64_t v = 0;
    // 未命中 → fallback
    CHECK(!UserOffsetStore::Load("off_task_itk_space", &v, 0x1234));
    CHECK(v == 0x1234);
    CHECK(!UserOffsetStore::Has("off_task_itk_space"));

    // Save → Load
    CHECK(UserOffsetStore::Save("off_task_itk_space", 0x388));
    CHECK(UserOffsetStore::Load("off_task_itk_space", &v, 0));
    CHECK(v == 0x388);
    CHECK(UserOffsetStore::Has("off_task_itk_space"));

    // 再存一条，跨两次写（验证 file_set 读-改-写不丢行）
    CHECK(UserOffsetStore::Save("off_proc_p_pid", 0x68));
    CHECK(UserOffsetStore::Load("off_task_itk_space", &v, 0) && v == 0x388);
    CHECK(UserOffsetStore::Load("off_proc_p_pid", &v, 0) && v == 0x68);

    // 覆盖写
    CHECK(UserOffsetStore::Save("off_proc_p_pid", 0x70));
    CHECK(UserOffsetStore::Load("off_proc_p_pid", &v, 0) && v == 0x70);

    // LoadAll：按 names 顺序回填
    uint64_t vals[kXpfFieldCount] = {0};
    bool found[kXpfFieldCount] = {false};
    int hit = UserOffsetStore::LoadAll(names, name_n, vals, found);
    CHECK(hit == 2);
    CHECK(found[12] && vals[12] == 0x388);   // task_itk_space
    CHECK(found[3] && vals[3] == 0x70);      // proc_p_pid
    CHECK(!found[0]);

    // Remove
    CHECK(UserOffsetStore::Remove("off_proc_p_pid"));
    CHECK(!UserOffsetStore::Has("off_proc_p_pid"));
    CHECK(UserOffsetStore::Has("off_task_itk_space"));   // 别的键还在
    hit = UserOffsetStore::LoadAll(names, name_n, vals, found);
    CHECK(hit == 1);
    CHECK(UserOffsetStore::Remove("off_task_itk_space"));
    CHECK(UserOffsetStore::LoadAll(names, name_n, vals, found) == 0);

    // 空 key / 空指针保护
    CHECK(!UserOffsetStore::Save(nullptr, 1));
    CHECK(!UserOffsetStore::Save("", 1));
    CHECK(!UserOffsetStore::Load(nullptr, &v, 7) && v == 7);
    CHECK(!UserOffsetStore::Has(nullptr));
    CHECK(UserOffsetStore::LoadAll(nullptr, 0, nullptr, nullptr) == 0);

    UserOffsetStore::SetFilePathForTesting(nullptr);
    CHECK(strcmp(UserOffsetStore::FilePathForTesting(), "") == 0);
    remove(TMP);

    // ========================================================================
    // 2. XpfPatchfinder —— libxpf 符号表 / 空载保护
    // ========================================================================
    int item_n = 0;
    const char* const* items = XpfPatchfinder::OffsetItemNames(&item_n);
    CHECK(items != nullptr);
    CHECK(item_n == (int)kXpfFieldCount);
    CHECK(item_n == 19);
    CHECK(items[kXpfTaskItkSpace] != nullptr &&
          strcmp(items[kXpfTaskItkSpace], "kernelStruct.task.itk_space") == 0);
    CHECK(items[kXpfProcProcRO] == nullptr);   // 其余 18 项靠 patchfinder 换算 / lara.offset 覆盖

    int prefix_n = 0;
    const char* const* prefixes = XpfPatchfinder::ItemPrefixes(&prefix_n);
    CHECK(prefixes != nullptr);
    CHECK(prefix_n == 4);
    CHECK(strcmp(prefixes[0], "kernelSymbol.") == 0);
    CHECK(strcmp(prefixes[1], "kernelStruct.") == 0);
    CHECK(strcmp(prefixes[2], "kernelConstant.") == 0);
    CHECK(strcmp(prefixes[3], "kernelGadget.") == 0);

    // Linux 上没有 libxpf.dylib：Load 必须失败但不崩
    XpfPatchfinder& xpf = XpfPatchfinder::Shared();
    CHECK(&xpf == &XpfPatchfinder::Shared());   // 单例
    CHECK(!xpf.IsLoaded());
    CHECK(!xpf.Load());                        // dlopen 失败 → false
    CHECK(!xpf.IsLoaded());
    CHECK(!xpf.Load());                        // 第二次仍 false（load_attempted_）且不重复 dlopen
    CHECK(strcmp(xpf.LoadedPath(), "") == 0);

    uint64_t xv = 0;
    CHECK(!xpf.ResolveItem(nullptr, "kernelStruct.task.itk_space", &xv));
    CHECK(!xpf.ResolveItem(nullptr, nullptr, &xv));
    CHECK(!xpf.ResolveItem(nullptr, "kernelStruct.task.itk_space", nullptr));
    CHECK(!xpf.SetIsSupported());
    CHECK(!xpf.StartWithKernelPath("/no/such/kernelcache"));
    CHECK(xpf.ConstructOffsetDictionary() == nullptr);
    CHECK(xpf.LastError() == nullptr);

    uint64_t xvals[kXpfFieldCount] = {0};
    bool xok[kXpfFieldCount] = {true};
    CHECK(xpf.ResolveOffsetSet(nullptr, xvals, xok) == 0);
    for (int i = 0; i < kXpfFieldCount; i++) CHECK(!xok[i]);
    CHECK(xpf.ResolveOffsetSet(nullptr, nullptr, nullptr) == 0);
    xpf.Stop();                                // 未加载时 Stop 不崩
    CHECK(!xpf.IsLoaded());

    // ========================================================================
    // 3. iOS 17 / 18 行为差异位（BehaviorForVersion）
    // ========================================================================
    using namespace kernel::versionsupport;

    // 15 / 16：老路径（除 xpf_defer_hardcoded）
    IOSBehavior b15 = BehaviorForVersion("15.0");
    CHECK(b15.xpf_defer_hardcoded);
    CHECK(!b15.securityd_first && !b15.securityd_required);
    CHECK(!b15.minimal_helper_only && !b15.ucred_zone_may_be_ro);
    CHECK(!b15.aks_skip_heavy_decrypt && !b15.aks_skip_lara_open);
    CHECK(!b15.springboard_rc_blocked && !b15.securityd_mig_first);
    CHECK(!b15.securityd_skip_plain_retry);

    IOSBehavior b16 = BehaviorForVersion("16.6.1");
    CHECK(b16.xpf_defer_hardcoded && !b16.securityd_first && !b16.securityd_required);
    CHECK(!b16.minimal_helper_only);

    // 12 / 14：连 xpf_defer_hardcoded 也是 false
    IOSBehavior b12 = BehaviorForVersion("12.5.7");
    IOSBehavior b14 = BehaviorForVersion("14.8");
    CHECK(!b12.xpf_defer_hardcoded && !b12.securityd_first);
    CHECK(!b14.xpf_defer_hardcoded && !b14.securityd_first);

    // 17：securityd-first + no setuid + securityd_required，但还没有 iOS18 专属位
    IOSBehavior b17 = BehaviorForVersion("17.3.1");
    CHECK(b17.securityd_first);
    CHECK(b17.securityd_required);
    CHECK(!b17.allows_setuid);                 // :2186 no setuid on iOS 17+
    CHECK(b17.xpf_defer_hardcoded);
    CHECK(!b17.minimal_helper_only);
    CHECK(!b17.ucred_zone_may_be_ro);
    CHECK(!b17.aks_skip_heavy_decrypt);
    CHECK(!b17.aks_skip_lara_open);
    CHECK(!b17.springboard_rc_blocked);
    CHECK(!b17.securityd_mig_first);
    CHECK(!b17.securityd_skip_plain_retry);

    // 18：继承 17 + 全部 iOS18 专属位
    IOSBehavior b18 = BehaviorForVersion("18.4");
    CHECK(b18.securityd_first && b18.securityd_required && !b18.allows_setuid);
    CHECK(b18.xpf_defer_hardcoded);
    CHECK(b18.minimal_helper_only);            // :2206
    CHECK(b18.ucred_zone_may_be_ro);           // :2184
    CHECK(b18.aks_skip_heavy_decrypt);         // :2616
    CHECK(b18.aks_skip_lara_open);             // :2640
    CHECK(b18.springboard_rc_blocked);         // :2750
    CHECK(b18.securityd_mig_first);            // :2774
    CHECK(b18.securityd_skip_plain_retry);     // :2800

    // 26：归 18 族（样本无 26 专属分支字符串）
    IOSBehavior b26 = BehaviorForVersion("26.0.1");
    CHECK(b26.securityd_first && b26.securityd_required && !b26.allows_setuid);
    CHECK(b26.minimal_helper_only && b26.aks_skip_heavy_decrypt);
    CHECK(b26.aks_skip_lara_open && b26.springboard_rc_blocked);
    CHECK(b26.securityd_mig_first && b26.securityd_skip_plain_retry);
    CHECK(b26.xpf_defer_hardcoded);

    // 边界：空串 / nullptr / 垃圾串 → 全部 false，不崩
    IOSBehavior bEmpty = BehaviorForVersion("");
    IOSBehavior bNull = BehaviorForVersion(nullptr);
    IOSBehavior bJunk = BehaviorForVersion("iOS");
    CHECK(!bEmpty.securityd_first && !bEmpty.xpf_defer_hardcoded);
    CHECK(!bNull.securityd_first && !bNull.minimal_helper_only);
    CHECK(!bJunk.securityd_first && !bJunk.xpf_defer_hardcoded);

    // 带前缀的版本串也能解析（"iOS 17.3.1"）
    IOSBehavior bPrefixed = BehaviorForVersion("iOS 17.3.1");
    CHECK(bPrefixed.securityd_first && !bPrefixed.minimal_helper_only);

    // ========================================================================
    // 4. OffsetProviderRuntimeXpf 读回用户覆盖（lara.offset.*）
    // ========================================================================
    const char* TMP2 = ".slb-scratch/uos_provider_test.txt";
    remove(TMP2);
    UserOffsetStore::SetFilePathForTesting(TMP2);
    CHECK(UserOffsetStore::Save("off_task_itk_space", 0x388));
    CHECK(UserOffsetStore::Save("off_proc_p_pid", 0x68));
    {
        auto p = VersionedOffsetProvider::SelectOffsetTable(17);
        CHECK(p != nullptr);
        CHECK(p->MajorVersion() == 17);
        CHECK(p->RequiresRuntimeResolve());
        CHECK(p->TaskItkSpace() == 0x388);     // 用户覆盖生效
        CHECK(p->ProcPid() == 0x68);
        CHECK(p->ProcProcRO() == 0);           // 未覆盖字段仍是 0（待 libxpf 解析）
        CHECK(p->UcredUID() == 0);
        // 18 / 26 同样走同一套覆盖
        auto p18 = VersionedOffsetProvider::SelectOffsetTable(18);
        CHECK(p18 != nullptr && p18->TaskItkSpace() == 0x388);
        auto p26 = VersionedOffsetProvider::SelectOffsetTable(26);
        CHECK(p26 != nullptr && p26->MajorVersion() == 26 && p26->ProcPid() == 0x68);
        // 15 / 16 仍是硬编码表（不被 lara.offset 覆盖）
        auto p15 = VersionedOffsetProvider::SelectOffsetTable(15);
        CHECK(p15 != nullptr && p15->TaskItkSpace() == 0x388);  // 第 12 轮表里本来就是 0x388
        auto p16 = VersionedOffsetProvider::SelectOffsetTable(16);
        CHECK(p16 != nullptr && !p16->RequiresRuntimeResolve());
    }
    remove(TMP2);
    UserOffsetStore::SetFilePathForTesting(nullptr);
    {
        // 无覆盖时 RuntimeXpf 全 0
        auto p = VersionedOffsetProvider::SelectOffsetTable(17);
        CHECK(p != nullptr);
        CHECK(p->TaskItkSpace() == 0);
        CHECK(p->ProcPid() == 0);
    }

    // ========================================================================
    // 5. lara.kernelcache_path（第 15 轮）—— XpfPatchfinder::StoredKernelPath
    // ========================================================================
    {
        const char* TMP3 = ".slb-scratch/xpf_kcpath_test.txt";
        remove(TMP3);
        UserOffsetStore::SetFilePathForTesting(TMP3);

        char kc[512] = {0};
        CHECK(!XpfPatchfinder::StoredKernelPath(kc, sizeof(kc)));
        CHECK(!XpfPatchfinder::StoredKernelPath(nullptr, 0));

        const char* KC = "/private/var/mobile/kcache/kernelcache";
        CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", KC));
        memset(kc, 0, sizeof(kc));
        CHECK(XpfPatchfinder::StoredKernelPath(kc, sizeof(kc)));
        CHECK(strcmp(kc, KC) == 0);

        // 未 dlopen libxpf（Linux 无该 dylib）→ StartWithStoredKernelPath 必须在
        // 「已设路径」时仍安全返回 false，不崩
        CHECK(!XpfPatchfinder::Shared().StartWithStoredKernelPath());

        // 未设路径时也是 false
        CHECK(UserOffsetStore::RemoveStringRaw("lara.kernelcache_path"));
        CHECK(!XpfPatchfinder::Shared().StartWithStoredKernelPath());

        // 参数保护：out=nullptr / out_size=0 → 只判存在（键在 = true，键不在 = false）
        CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", KC));
        CHECK(XpfPatchfinder::StoredKernelPath(nullptr, 0) == true);
        CHECK(UserOffsetStore::RemoveStringRaw("lara.kernelcache_path"));
        CHECK(XpfPatchfinder::StoredKernelPath(nullptr, 0) == false);
        CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", KC));
        char tiny[4] = {0};
        CHECK(XpfPatchfinder::StoredKernelPath(tiny, sizeof(tiny)));  // 截断但命中

        remove(TMP3);
        UserOffsetStore::SetFilePathForTesting(nullptr);
    }

    printf("[xpf_useroffset_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
