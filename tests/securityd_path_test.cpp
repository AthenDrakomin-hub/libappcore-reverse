// securityd_path_test.cpp - 第 15 轮单测：
//   ① iOS 17/18 securityd-first 拷贝路径阶段判定（SecuritydFirstPath）
//   ② UserOffsetStore 字符串键（lara.kernelcache_path）+ 其余 lara.* 键（t1sz_boot/smr_base/sizeof_ipc_entry/pac_mask）
// 可在 Linux 上编译运行（不需要 Darwin）：
//   g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/securityd_path_test.cpp \
//       src/permissions/SecuritydFirstPath.cpp src/kernel/VersionSupport.cpp \
//       src/kernel/UserOffsetStore.cpp -ldl -o .slb-scratch/securityd_path_test
#include "permissions/SecuritydFirstPath.h"
#include "permissions/KernelUcredStealer.h"
#include "kernel/UserOffsetStore.h"
#include "kernel/VersionSupport.h"
#include <cstdio>
#include <cstring>

using namespace permissions;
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

static SecuritydCopyState ready_state() {
    SecuritydCopyState st;
    st.exploit_ready = true;
    st.sb_rc_ready = true;
    return st;
}

int main() {
    // ========================================================================
    // 1. 前置阻塞（顺序按样本：exploit → v_Data → skip → poison → done → prepare → max）
    // ========================================================================
    {
        // exploit 未就绪
        SecuritydCopyState st;
        auto p = PlanForVersion(st, "17.3.1");
        CHECK(p.next == SecuritydPhase::kBlocked);
        CHECK(p.block == SecuritydBlock::kExploitNotReady);
        CHECK(p.evidence_line == 2393);
        CHECK(strcmp(p.reason, "securityd copy skipped: exploit not ready") == 0);

        // v_Data final local-only
        st = ready_state();
        st.vdata_final_local_only = true;
        p = PlanForVersion(st, "17.3.1");
        CHECK(p.next == SecuritydPhase::kBlocked);
        CHECK(p.block == SecuritydBlock::kVDataFinalLocalOnly);
        CHECK(p.evidence_line == 2755);

        // keychainRemoteSkipSecurityd
        st = ready_state();
        st.keychain_remote_skip_securityd = true;
        p = PlanForVersion(st, "18.0");
        CHECK(p.block == SecuritydBlock::kKeychainRemoteSkip);
        CHECK(p.evidence_line == 2400);
        CHECK(strstr(p.reason, "keychainRemoteSkipSecurityd=true") != nullptr);

        // poisoned this boot
        st = ready_state();
        st.poisoned_this_boot = true;
        p = PlanForVersion(st, "17.0");
        CHECK(p.block == SecuritydBlock::kPoisonedThisBoot);
        CHECK(p.evidence_line == 2401);

        // 已成功 → done（复用 export）
        st = ready_state();
        st.succeeded_this_boot = true;
        p = PlanForVersion(st, "18.4");
        CHECK(p.next == SecuritydPhase::kDone);
        CHECK(p.block == SecuritydBlock::kNone);
        CHECK(p.evidence_line == 2391);
        CHECK(strstr(p.reason, "reuse export this boot") != nullptr);

        // prepare 已做
        st = ready_state();
        st.prepare_done_this_boot = true;
        p = PlanForVersion(st, "18.4");
        CHECK(p.block == SecuritydBlock::kPrepareDoneThisBoot);
        CHECK(p.evidence_line == 2392);

        // max attach 限额
        st = ready_state();
        st.attach_attempts = 3;
        st.max_attach_per_upload = 3;
        p = PlanForVersion(st, "17.3.1");
        CHECK(p.block == SecuritydBlock::kMaxAttachReached);
        CHECK(p.evidence_line == 2398);
        CHECK(strstr(p.reason, "max %d attach per upload") != nullptr);
        // 2 < 3 不触发
        st.attach_attempts = 2;
        p = PlanForVersion(st, "17.3.1");
        CHECK(p.block == SecuritydBlock::kNone);
        CHECK(p.next == SecuritydPhase::kSecuritydAttach);
        // 自定义上限
        st.attach_attempts = 1;
        st.max_attach_per_upload = 1;
        p = PlanForVersion(st, "17.3.1");
        CHECK(p.block == SecuritydBlock::kMaxAttachReached);

        // 多个阻塞同时成立：顺序取最前面的（exploit 优先于 v_Data）
        st = ready_state();
        st.exploit_ready = false;
        st.vdata_final_local_only = true;
        st.poisoned_this_boot = true;
        p = PlanForVersion(st, "18.0");
        CHECK(p.block == SecuritydBlock::kExploitNotReady);
        // v_Data 优先于 poisoned
        st = ready_state();
        st.vdata_final_local_only = true;
        st.poisoned_this_boot = true;
        p = PlanForVersion(st, "18.0");
        CHECK(p.block == SecuritydBlock::kVDataFinalLocalOnly);
        // poisoned 优先于 succeeded
        st = ready_state();
        st.poisoned_this_boot = true;
        st.succeeded_this_boot = true;
        p = PlanForVersion(st, "18.0");
        CHECK(p.block == SecuritydBlock::kPoisonedThisBoot);
    }

    // ========================================================================
    // 2. 版本分支
    // ========================================================================
    {
        // iOS 15 / 16 → legacy in-process
        SecuritydCopyState st = ready_state();
        auto p = PlanForVersion(st, "15.0");
        CHECK(p.next == SecuritydPhase::kLegacyInProcess);
        CHECK(p.block == SecuritydBlock::kNone);
        CHECK(p.evidence_line == 2138);
        p = PlanForVersion(st, "16.7.2");
        CHECK(p.next == SecuritydPhase::kLegacyInProcess);
        // 空版本按老路径
        p = PlanForVersion(st, nullptr);
        CHECK(p.next == SecuritydPhase::kLegacyInProcess);
        p = PlanForVersion(st, "");
        CHECK(p.next == SecuritydPhase::kLegacyInProcess);

        // iOS 17：securityd-first（SB RC 就绪 → attach）
        p = PlanForVersion(st, "17.3.1");
        CHECK(p.next == SecuritydPhase::kSecuritydAttach);
        CHECK(p.block == SecuritydBlock::kNone);
        CHECK(p.evidence_line == 2773);
        CHECK(strstr(p.reason, "securityd attach v1.4") != nullptr);

        // iOS 17：SB RC 未就绪 → 先起 SpringBoard RC
        st = ready_state();
        st.sb_rc_ready = false;
        p = PlanForVersion(st, "17.0");
        CHECK(p.next == SecuritydPhase::kSpringBoardRc);
        CHECK(p.block == SecuritydBlock::kSbRcNotReady);
        CHECK(p.evidence_line == 2399);

        // iOS 18：helper 未失败 → 先 IdnWeb helper（minimal helper-only）
        st = ready_state();
        p = PlanForVersion(st, "18.0");
        CHECK(p.next == SecuritydPhase::kIos18HelperFirst);
        CHECK(p.block == SecuritydBlock::kNone);
        CHECK(p.evidence_line == 2206);
        CHECK(strstr(p.reason, "minimal helper-only") != nullptr);

        // iOS 18：helper 已失败 + SB RC 就绪 → MIG-first v1.14
        st = ready_state();
        st.helper_failed = true;
        p = PlanForVersion(st, "18.4");
        CHECK(p.next == SecuritydPhase::kSecuritydAttach);
        CHECK(p.evidence_line == 2774);
        CHECK(strstr(p.reason, "MIG-first v1.14") != nullptr);

        // iOS 18：helper 已失败 + SB RC 未就绪 → 先起 SpringBoard RC
        st = ready_state();
        st.helper_failed = true;
        st.sb_rc_ready = false;
        p = PlanForVersion(st, "18.4");
        CHECK(p.next == SecuritydPhase::kSpringBoardRc);
        CHECK(p.block == SecuritydBlock::kSbRcNotReady);
        CHECK(p.evidence_line == 2399);

        // iOS 26 归 18 族
        st = ready_state();
        p = PlanForVersion(st, "26.0.1");
        CHECK(p.next == SecuritydPhase::kIos18HelperFirst);
        st.helper_failed = true;
        p = PlanForVersion(st, "26.0.1");
        CHECK(p.next == SecuritydPhase::kSecuritydAttach);
        CHECK(p.evidence_line == 2774);

        // 带前缀版本串
        st = ready_state();
        st.helper_failed = true;
        p = PlanForVersion(st, "iOS 18.1");
        CHECK(p.next == SecuritydPhase::kSecuritydAttach);
    }

    // ========================================================================
    // 3. PhaseName / BlockName 全覆盖
    // ========================================================================
    {
        CHECK(strcmp(PhaseName(SecuritydPhase::kCheckPreconditions), "check-preconditions") == 0);
        CHECK(strcmp(PhaseName(SecuritydPhase::kBlocked), "blocked") == 0);
        CHECK(strcmp(PhaseName(SecuritydPhase::kLegacyInProcess), "legacy-in-process") == 0);
        CHECK(strcmp(PhaseName(SecuritydPhase::kSecuritydFirst), "securityd-first") == 0);
        CHECK(strcmp(PhaseName(SecuritydPhase::kIos18HelperFirst), "ios18-helper-first") == 0);
        CHECK(strcmp(PhaseName(SecuritydPhase::kSpringBoardRc), "springboard-rc") == 0);
        CHECK(strcmp(PhaseName(SecuritydPhase::kSecuritydAttach), "securityd-attach") == 0);
        CHECK(strcmp(PhaseName(SecuritydPhase::kFopenCopy), "fopen-copy") == 0);
        CHECK(strcmp(PhaseName(SecuritydPhase::kSecItemV4), "secitem-v4") == 0);
        CHECK(strcmp(PhaseName(SecuritydPhase::kDone), "done") == 0);

        CHECK(strcmp(BlockName(SecuritydBlock::kNone), "none") == 0);
        CHECK(strcmp(BlockName(SecuritydBlock::kExploitNotReady), "exploit-not-ready") == 0);
        CHECK(strcmp(BlockName(SecuritydBlock::kVDataFinalLocalOnly), "vdata-final-local-only") == 0);
        CHECK(strcmp(BlockName(SecuritydBlock::kKeychainRemoteSkip), "keychain-remote-skip") == 0);
        CHECK(strcmp(BlockName(SecuritydBlock::kPoisonedThisBoot), "poisoned-this-boot") == 0);
        CHECK(strcmp(BlockName(SecuritydBlock::kPrepareDoneThisBoot), "prepare-done-this-boot") == 0);
        CHECK(strcmp(BlockName(SecuritydBlock::kMaxAttachReached), "max-attach-reached") == 0);
        CHECK(strcmp(BlockName(SecuritydBlock::kSbRcNotReady), "sb-rc-not-ready") == 0);
    }

    // ========================================================================
    // 4. UserOffsetStore —— 字符串键（lara.kernelcache_path）
    // ========================================================================
    {
        const char* TMP = ".slb-scratch/lara_strings_test.txt";
        remove(TMP);
        UserOffsetStore::SetFilePathForTesting(TMP);

        char buf[256] = {0};
        CHECK(!UserOffsetStore::LoadStringRaw("lara.kernelcache_path", buf, sizeof(buf)));
        CHECK(!UserOffsetStore::SaveStringRaw(nullptr, "/x"));
        CHECK(!UserOffsetStore::SaveStringRaw("", "/x"));
        CHECK(!UserOffsetStore::SaveStringRaw("lara.kernelcache_path", nullptr) == false);

        const char* PATH = "/var/mobile/Documents/kernelcache.bin";
        CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", PATH));
        memset(buf, 0, sizeof(buf));
        CHECK(UserOffsetStore::LoadStringRaw("lara.kernelcache_path", buf, sizeof(buf)));
        CHECK(strcmp(buf, PATH) == 0);

        // 覆盖写
        const char* PATH2 = "/tmp/kc2";
        CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", PATH2));
        memset(buf, 0, sizeof(buf));
        CHECK(UserOffsetStore::LoadStringRaw("lara.kernelcache_path", buf, sizeof(buf)));
        CHECK(strcmp(buf, PATH2) == 0);

        // 同名键的数值查询不应命中（文件里是字符串行）
        uint64_t v = 0;
        CHECK(!UserOffsetStore::LoadRaw("lara.kernelcache_path", &v, 0));

        // 数值键与字符串键共存
        CHECK(UserOffsetStore::SaveRaw("lara.allprocoff", 0x1234));
        memset(buf, 0, sizeof(buf));
        CHECK(UserOffsetStore::LoadStringRaw("lara.kernelcache_path", buf, sizeof(buf)));
        CHECK(strcmp(buf, PATH2) == 0);
        CHECK(UserOffsetStore::LoadRaw("lara.allprocoff", &v, 0) && v == 0x1234);

        // 删除
        CHECK(UserOffsetStore::RemoveStringRaw("lara.kernelcache_path"));
        CHECK(!UserOffsetStore::LoadStringRaw("lara.kernelcache_path", buf, sizeof(buf)));
        // 保存 nullptr = 删除
        CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", PATH));
        CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", nullptr));
        CHECK(!UserOffsetStore::LoadStringRaw("lara.kernelcache_path", buf, sizeof(buf)));
        CHECK(!UserOffsetStore::RemoveStringRaw(nullptr));
        CHECK(!UserOffsetStore::RemoveStringRaw(""));

        // out 为 nullptr 时只判存在
        CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", PATH));
        CHECK(UserOffsetStore::LoadStringRaw("lara.kernelcache_path", nullptr, 0));

        UserOffsetStore::SetFilePathForTesting(nullptr);
    }

    // ========================================================================
    // 5. UserOffsetStore —— 其余 lara.* 键（t1sz_boot/smr_base/sizeof_ipc_entry/pac_mask）
    // ========================================================================
    {
        const char* TMP = ".slb-scratch/lara_extra_test.txt";
        remove(TMP);
        UserOffsetStore::SetFilePathForTesting(TMP);

        int n = 0;
        const char* const* names = UserOffsetStore::ExtraGlobalNames(&n);
        CHECK(n == 4);
        CHECK(names != nullptr);
        CHECK(names && strcmp(names[0], "t1sz_boot") == 0);
        CHECK(names && strcmp(names[1], "smr_base") == 0);
        CHECK(names && strcmp(names[2], "sizeof_ipc_entry") == 0);
        CHECK(names && strcmp(names[3], "pac_mask") == 0);

        CHECK(UserOffsetStore::LoadExtraGlobals(nullptr) == 0);

        UserOffsetStore::ExtraGlobals e0;
        CHECK(UserOffsetStore::LoadExtraGlobals(&e0) == 0);
        CHECK(!e0.has_t1sz_boot && !e0.has_smr_base);
        CHECK(!e0.has_sizeof_ipc_entry && !e0.has_pac_mask);

        UserOffsetStore::ExtraGlobals e1;
        e1.t1sz_boot = 0x19;
        e1.has_t1sz_boot = true;
        e1.pac_mask = 0x00007FFFFFFFFFFFULL;
        e1.has_pac_mask = true;
        e1.smr_base = 0xDEAD;                 // has_=false → 不写
        CHECK(UserOffsetStore::SaveExtraGlobals(e1) == 2);

        UserOffsetStore::ExtraGlobals e2;
        CHECK(UserOffsetStore::LoadExtraGlobals(&e2) == 2);
        CHECK(e2.has_t1sz_boot && e2.t1sz_boot == 0x19);
        CHECK(e2.has_pac_mask && e2.pac_mask == 0x00007FFFFFFFFFFFULL);
        CHECK(!e2.has_smr_base && e2.smr_base == 0);
        CHECK(!e2.has_sizeof_ipc_entry);

        UserOffsetStore::ExtraGlobals e3;
        e3.smr_base = 0xFFFFFFF007004000ULL;
        e3.has_smr_base = true;
        e3.sizeof_ipc_entry = 0x48;
        e3.has_sizeof_ipc_entry = true;
        CHECK(UserOffsetStore::SaveExtraGlobals(e3) == 2);

        UserOffsetStore::ExtraGlobals e4;
        CHECK(UserOffsetStore::LoadExtraGlobals(&e4) == 4);
        CHECK(e4.smr_base == 0xFFFFFFF007004000ULL);
        CHECK(e4.sizeof_ipc_entry == 0x48);

        // 裸键 t1sz_boot 与带前缀 lara.t1sz_boot 互不干扰
        CHECK(UserOffsetStore::Save("t1sz_boot", 0x99));
        CHECK(UserOffsetStore::LoadRaw("t1sz_boot", &(e4.t1sz_boot), 0));
        CHECK(e4.t1sz_boot == 0x19);
        uint64_t v = 0;
        CHECK(UserOffsetStore::Load("t1sz_boot", &v, 0) && v == 0x99);

        UserOffsetStore::SetFilePathForTesting(nullptr);
    }

    // ========================================================================
    // 6. 接入执行路径：KernelUcredStealer::CopyPlanForVersion（第 15 轮）
    //    能走到 ucred patch → exploit_ready=true → 不落在 kExploitNotReady
    // ========================================================================
    {
        auto p15 = KernelUcredStealer::CopyPlanForVersion("15.0");
        CHECK(p15.next == SecuritydPhase::kLegacyInProcess);
        CHECK(p15.block == SecuritydBlock::kNone);
        CHECK(p15.evidence_line == 2138);

        auto p16 = KernelUcredStealer::CopyPlanForVersion("16.7.2");
        CHECK(p16.next == SecuritydPhase::kLegacyInProcess);

        auto p17 = KernelUcredStealer::CopyPlanForVersion("17.3.1");
        CHECK(p17.next == SecuritydPhase::kSpringBoardRc);  // sb_rc_ready 默认 false
        CHECK(p17.block == SecuritydBlock::kSbRcNotReady);
        CHECK(p17.evidence_line == 2399);
        CHECK(p17.block != SecuritydBlock::kExploitNotReady);

        auto p18 = KernelUcredStealer::CopyPlanForVersion("18.4");
        CHECK(p18.next == SecuritydPhase::kIos18HelperFirst);
        CHECK(p18.evidence_line == 2206);

        auto p26 = KernelUcredStealer::CopyPlanForVersion("26.0.1");
        CHECK(p26.next == SecuritydPhase::kIos18HelperFirst);

        auto pNull = KernelUcredStealer::CopyPlanForVersion(nullptr);
        CHECK(pNull.next == SecuritydPhase::kLegacyInProcess);

        // 路径名与 Issue #15 的 PreferredPath 一致：15/16 legacy，17 securityd-first，
        // 18/26 ios18-minimal-helper-only
        CHECK(strcmp(KernelUcredStealer::PreferredPathForVersion("15.0"), "legacy") == 0);
        CHECK(strcmp(KernelUcredStealer::PreferredPathForVersion("17.3.1"),
                     "securityd-first") == 0);
        CHECK(strcmp(KernelUcredStealer::PreferredPathForVersion("18.4"),
                     "ios18-minimal-helper-only") == 0);
    }

    printf("[securityd_path_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
