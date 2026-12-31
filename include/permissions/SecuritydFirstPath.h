// SecuritydFirstPath.h - iOS 17 / 18 securityd-first 拷贝路径的阶段判定
// 样本来源: samples/gtgj_signed.ipa →
//   Payload/OPEN.app/Frameworks/libuiopsersvc.framework/libuiopsersvc
//   字符串行号见 .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt
//
// 证据（样本原串）:
//   :2204 "Phase-2: securityd fopen copy FIRST (iOS 17+ securityd-first, skip RO2/setuid)"
//   :2206 "Phase-2: iOS18 minimal helper-only (no in-process CopyKeychain)"
//   :2184 "Note: iOS 18 ucred zone may be RO; fopen needs RORestrictedUcredPatcher-style write or securityd copy."
//   :2186 "Cred snapshot (no setuid on iOS 17+): %s"
//   :2750 "SpringBoard RC: blocked on iOS 18 until IdnWeb helper fails (prevents black screen)"
//   :2774 "securityd attach: iOS 18 MIG-first v1.14 fast cap %ds"
//   :2800 "securityd attach: iOS18 configured to skip plain retry after MIG failure"
//   :2526 "iOS 18 V4: fresh securityd attach for SecItem only (copy attach kept for GCM)..."
//   :2390 "securityd copy BLOCKED: v_Data final mode (local/server upload only)"
//   :2391 "securityd copy: reuse export this boot (no re-attach)"
//   :2392 "securityd copy BLOCKED: prepare already done this boot"
//   :2393 "securityd copy skipped: exploit not ready"
//   :2398 "securityd copy skipped: max %d attach per upload (retry after reboot or wait ~30s)"
//   :2399 "securityd copy skipped: SpringBoard RemoteCall not ready"
//   :2400 "securityd copy skipped: keychainRemoteSkipSecurityd=true"
//   :2401 "securityd copy skipped: attach poisoned THIS BOOT (prior timeout/black screen)"
//   :2755 "securityd attach BLOCKED: v_Data final local-only mode (zero attach)"
//   :2756 "securityd attach BLOCKED: prepare already succeeded this boot"
//   :2758 "securityd attach skipped: poisoned from prior timeout THIS BOOT"
//   :2138 "(kc) iOS16: ignore securityd fallback (local fopen after sbx)"
//
// 说明: 只是把样本的「先做什么、什么条件下不做」翻成一张可判定表，
//       PlanForVersion() 按当前状态 + iOS 版本给下一步（阶段 + 阻塞原因 + 判读串）。
//       阈值的默认值是保守值（样本里是格式化参数 %d，未给字面量），调用方可自行覆盖。
#pragma once
#include <cstdint>

namespace permissions {

// 阶段机（顺序即样本执行顺序）
enum class SecuritydPhase {
    kCheckPreconditions = 0,  // 前置检查（exploit / v_Data / poison / 已完成标记）
    kBlocked,                 // 被前置条件挡下（见 SecuritydBlock）
    kLegacyInProcess,         // iOS 15/16：不走 securityd，进程内 CopyKeychain / local fopen
    kSecuritydFirst,          // iOS 17：securityd fopen copy FIRST（:2204）
    kIos18HelperFirst,        // iOS 18/26：minimal helper-only，先 IdnWeb helper（:2206）
    kSpringBoardRc,           // SpringBoard RemoteCall（iOS 18 要等 helper 失败才放行 :2750）
    kSecuritydAttach,         // securityd attach（iOS 18 走 MIG-first v1.14 :2774）
    kFopenCopy,               // attach OK → securityd fopen 拷 keychain-2.db（:2408/:2417）
    kSecItemV4,               // iOS 18 V4：fresh securityd attach 只做 SecItem（:2526）
    kDone,                    // 本 boot 已完成，复用不重 attach（:2391）
};

// 阻塞原因（一一对应样本串）
enum class SecuritydBlock {
    kNone = 0,
    kExploitNotReady,        // :2393
    kVDataFinalLocalOnly,    // :2755（:2390 同义）
    kKeychainRemoteSkip,     // :2400
    kPoisonedThisBoot,       // :2401 / :2758
    kPrepareDoneThisBoot,    // :2392 / :2756
    kMaxAttachReached,       // :2398
    kSbRcNotReady,           // :2399
};

// 当前运行状态（调用方填）
struct SecuritydCopyState {
    bool exploit_ready = false;               // ds ready（:2393 反之）
    bool sb_rc_ready = false;                 // SpringBoard RemoteCall 可用（:2399）
    bool poisoned_this_boot = false;          // 本 boot attach 已中毒（:2401）
    bool succeeded_this_boot = false;         // 本 boot 已成功过，复用 export（:2391）
    bool prepare_done_this_boot = false;      // 本 boot prepare 已做（:2392）
    bool vdata_final_local_only = false;      // v_Data final 本地模式，零 attach（:2755）
    bool keychain_remote_skip_securityd = false; // keychainRemoteSkipSecurityd=true（:2400）
    bool helper_failed = false;               // iOS 18：IdnWeb helper 已失败（放行 SB RC :2750）
    int attach_attempts = 0;                  // 本轮已 attach 次数
    int max_attach_per_upload = 3;            // :2398 "max %d attach per upload"（默认保守 3）
};

// 判定结果
struct SecuritydCopyPlan {
    SecuritydPhase next;
    SecuritydBlock block;
    const char* reason;     // 样本原串（判读依据）
    int evidence_line;      // 该原串在 .slb-scratch/strings/...libuiopsersvc.txt 的行号
};

// 按状态 + iOS 版本给出下一步
//   ios_version: "17.3.1" / "18.4" / "26.0.1" / nullptr（未知按老路径）
SecuritydCopyPlan PlanForVersion(const SecuritydCopyState& st, const char* ios_version);

// 名字（测试 / 日志用）
const char* PhaseName(SecuritydPhase p);
const char* BlockName(SecuritydBlock b);

} // namespace permissions
