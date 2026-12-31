// SecuritydFirstPath.cpp - iOS 17 / 18 securityd-first 拷贝路径阶段判定实现
// 证据行号全部来自 .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt
#include "permissions/SecuritydFirstPath.h"
#include "kernel/VersionSupport.h"
#include <cstring>

namespace permissions {

using kernel::versionsupport::BehaviorForVersion;
using kernel::versionsupport::IOSBehavior;

static SecuritydCopyPlan make_plan(SecuritydPhase p, SecuritydBlock b,
                                   const char* reason, int line) {
    SecuritydCopyPlan r;
    r.next = p;
    r.block = b;
    r.reason = reason;
    r.evidence_line = line;
    return r;
}

// SpringBoard RemoteCall 未就绪（iOS 18 helper-first 与 iOS 17 securityd-first 两条分支共用，:2399）
static SecuritydCopyPlan SbRcNotReadyPlan() {
    return make_plan(SecuritydPhase::kSpringBoardRc, SecuritydBlock::kSbRcNotReady,
                     "securityd copy skipped: SpringBoard RemoteCall not ready", 2399);
}

SecuritydCopyPlan PlanForVersion(const SecuritydCopyState& st, const char* ios_version) {
    // ---- 1. 前置阻塞（顺序照样本：exploit → v_Data → skip flag → poison → 已成功 → prepare → max）----
    if (!st.exploit_ready) {
        return make_plan(SecuritydPhase::kBlocked, SecuritydBlock::kExploitNotReady,
                         "securityd copy skipped: exploit not ready", 2393);
    }
    if (st.vdata_final_local_only) {
        // :2755 与 :2390 同义（v_Data final 本地/仅上传模式，零 attach）
        return make_plan(SecuritydPhase::kBlocked, SecuritydBlock::kVDataFinalLocalOnly,
                         "securityd attach BLOCKED: v_Data final local-only mode (zero attach)", 2755);
    }
    if (st.keychain_remote_skip_securityd) {
        return make_plan(SecuritydPhase::kBlocked, SecuritydBlock::kKeychainRemoteSkip,
                         "securityd copy skipped: keychainRemoteSkipSecurityd=true", 2400);
    }
    if (st.poisoned_this_boot) {
        return make_plan(SecuritydPhase::kBlocked, SecuritydBlock::kPoisonedThisBoot,
                         "securityd copy skipped: attach poisoned THIS BOOT (prior timeout/black screen)",
                         2401);
    }
    if (st.succeeded_this_boot) {
        return make_plan(SecuritydPhase::kDone, SecuritydBlock::kNone,
                         "securityd copy: reuse export this boot (no re-attach)", 2391);
    }
    if (st.prepare_done_this_boot) {
        return make_plan(SecuritydPhase::kBlocked, SecuritydBlock::kPrepareDoneThisBoot,
                         "securityd copy BLOCKED: prepare already done this boot", 2392);
    }
    if (st.attach_attempts >= st.max_attach_per_upload) {
        return make_plan(SecuritydPhase::kBlocked, SecuritydBlock::kMaxAttachReached,
                         "securityd copy skipped: max %d attach per upload "
                         "(retry after reboot or wait ~30s)", 2398);
    }

    // ---- 2. 版本分支 ----
    IOSBehavior beh = BehaviorForVersion(ios_version);

    // iOS 18 / 26（minimal_helper_only）—— 先 IdnWeb helper，失败后才放行 SB RC / MIG
    if (beh.minimal_helper_only) {
        if (!st.helper_failed) {
            return make_plan(SecuritydPhase::kIos18HelperFirst, SecuritydBlock::kNone,
                             "Phase-2: iOS18 minimal helper-only "
                             "(no in-process CopyKeychain)", 2206);
        }
        if (!st.sb_rc_ready) {
            // :2750 SpringBoard RC 在 iOS 18 上要等 IdnWeb helper 失败后才放行
            return SbRcNotReadyPlan();
        }
        // helper 失败 + SB RC 就绪 → MIG-first v1.14（:2774；MIG 失败后跳过 plain 重试 :2800）
        return make_plan(SecuritydPhase::kSecuritydAttach, SecuritydBlock::kNone,
                         "securityd attach: iOS 18 MIG-first v1.14 fast cap %ds", 2774);
    }

    // iOS 17（securityd_first）
    if (beh.securityd_first) {
        if (!st.sb_rc_ready) {
            return SbRcNotReadyPlan();
        }
        return make_plan(SecuritydPhase::kSecuritydAttach, SecuritydBlock::kNone,
                         "securityd attach v1.4: inject+guard AST propagate+poll (%ds)", 2773);
    }

    // iOS 15 / 16 及以下：不走 securityd，进程内 CopyKeychain / local fopen
    return make_plan(SecuritydPhase::kLegacyInProcess, SecuritydBlock::kNone,
                     "(kc) iOS16: ignore securityd fallback (local fopen after sbx)", 2138);
}

const char* PhaseName(SecuritydPhase p) {
    switch (p) {
        case SecuritydPhase::kCheckPreconditions: return "check-preconditions";
        case SecuritydPhase::kBlocked:            return "blocked";
        case SecuritydPhase::kLegacyInProcess:    return "legacy-in-process";
        case SecuritydPhase::kSecuritydFirst:     return "securityd-first";
        case SecuritydPhase::kIos18HelperFirst:   return "ios18-helper-first";
        case SecuritydPhase::kSpringBoardRc:      return "springboard-rc";
        case SecuritydPhase::kSecuritydAttach:    return "securityd-attach";
        case SecuritydPhase::kFopenCopy:          return "fopen-copy";
        case SecuritydPhase::kSecItemV4:          return "secitem-v4";
        case SecuritydPhase::kDone:               return "done";
    }
    return "unknown";
}

const char* BlockName(SecuritydBlock b) {
    switch (b) {
        case SecuritydBlock::kNone:                return "none";
        case SecuritydBlock::kExploitNotReady:     return "exploit-not-ready";
        case SecuritydBlock::kVDataFinalLocalOnly: return "vdata-final-local-only";
        case SecuritydBlock::kKeychainRemoteSkip:  return "keychain-remote-skip";
        case SecuritydBlock::kPoisonedThisBoot:    return "poisoned-this-boot";
        case SecuritydBlock::kPrepareDoneThisBoot: return "prepare-done-this-boot";
        case SecuritydBlock::kMaxAttachReached:    return "max-attach-reached";
        case SecuritydBlock::kSbRcNotReady:        return "sb-rc-not-ready";
    }
    return "unknown";
}

} // namespace permissions
