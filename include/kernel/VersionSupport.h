// VersionSupport.h - iOS 版本 / 设备 / build 支持矩阵（复刻样本 Legacy1516Selector）
// 来源: samples/gtgj_signed.ipa → Payload/OPEN.app/Frameworks/libuiopsersvc.framework/libuiopsersvc
//   样本字符串: .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt
//     :279  DPSupportedRanges
//     :280  DPSupportedDevices
//     :1436 "(offs) only supported offset for iOS 15.0 - 26.0.x"
//   ObjC 对应实现: src/sample/UIOpserSvc.m  Legacy1516Selector
//     +DPSupportedRanges / +DPSupportedDevices / +flavorSupported:version:device:cpu:build:arm64e:
//     +catalog / +availableExploitsForType: / +preferredExploitForType:
//
// 覆盖范围: iOS 15.0 - iOS 26.0.99（含 iOS 17 / 18 / 26 —— Apple 2025 将版本号从 18 跳到 26）
// 说明: 17/18/26 没有硬编码偏移表，偏移由 libxpf.dylib 的 patchfinder 在运行时从 kernelcache 解出
//       （见 reports/round12_ios_version_coverage.md §3）
#pragma once
#include <cstddef>

namespace kernel {
namespace versionsupport {

// ---- 版本解析 / 比较 -------------------------------------------------------

struct Version {
    int major;
    int minor;
    int patch;
};

// 解析 "15.0" / "17.3.1" / "26.0.99" / "26.0.x"（x 视为通配，按 99 处理）
Version ParseVersion(const char* s);

// a < b 返回 -1，相等 0，a > b 返回 1
int CompareVersion(const Version& a, const Version& b);

// version 是否落在 [start, end] 闭区间（按 三段式 数值比较）
bool VersionInRange(const char* version, const char* start, const char* end);

// ---- 样本静态表 ------------------------------------------------------------

// flavor 的版本区间字符串（"15.0-16.6.1" 形式）；未知 flavor 返回 nullptr
// 表项: physpuppet / multicast_bytecopy / weightBufs / dmaFail / momentarius / legacy1516 / xpf / all
const char* RangeForFlavor(const char* flavor);

// DPSupportedDevices: 45 个机型（iPhone12,1 … iPad14,11）
const char* const* SupportedDevices(int* count);
bool DeviceSupported(const char* device);

// LKBuildTable: version → build 白名单（15.1.1 / 15.4.1 / 15.7.3 / 15.7.6 / 15.8.6 /
//   16.3.1 / 16.5.1 / 16.6.1 / 17.3.1 / 26.0.1）
const char* const* BuildsForVersion(const char* version, int* count);
bool BuildSupported(const char* version, const char* build);

// +catalog: 5 个 kernel exploit 选择项（按 priority 降序）
struct FlavorChoice {
    const char* flavor;
    int priority;
    int type;   // 0 = kernel exploit
};
const FlavorChoice* Catalog(int* count);

// +flavorSupported:version:device:cpu:build:arm64e: 的逐行复刻
bool FlavorSupported(const char* flavor, const char* version, const char* device,
                     const char* cpu, const char* build, bool arm64e);

// 可用 flavor 列表（等价 +availableExploitsForType: 的过滤 + 优先级排序）
// 返回写入 out 的条目数（out 至少能放 8 条）
int AvailableFlavors(int type, const char* version, const char* device, const char* cpu,
                     const char* build, bool arm64e, const FlavorChoice** out);

// ---- 运行时设备信息（Darwin 上走 sysctl，其它平台返回空串） -----------------

const char* CurrentVersionString();   // kern.osproductversion → "17.3.1"
const char* CurrentBuildString();     // kern.osversion        → "21E5184i"
const char* CurrentDeviceString();    // hw.machine            → "iPhone15,2"
bool CurrentIsArm64e();               // hw.optional.arm64 + CPU family 判定

// 便捷入口：用当前设备信息跑一次 FlavorSupported
bool FlavorSupportedOnCurrentDevice(const char* flavor);

// 版本区间常量（导出给 exploit 层复用）
constexpr const char* kMinSupportedVersion = "15.0";
constexpr const char* kMaxSupportedVersion = "26.0.99";

// ----------------------------------------------------------------------------
// iOS 17 / 18 / 26 的行为差异位（样本 libuiopsersvc 字符串里写明，见 §1.2 的 17/18 分支表）
//   证据行号（.slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt）:
//     :2204 "Phase-2: securityd fopen copy FIRST (iOS 17+ securityd-first, skip RO2/setuid)"
//     :2186 "Cred snapshot (no setuid on iOS 17+)"
//     :2206 "Phase-2: iOS18 minimal helper-only (no in-process CopyKeychain)"
//     :2184 "Note: iOS 18 ucred zone may be RO; ..."
//     :2616 "AKS iOS18: blob %lu bytes > %zu, skipped heavy decrypt at offset %d"
//     :2640 "AKS iOS18: skip LARA AppleKeyStore open ..."
//     :2750 "SpringBoard RC: blocked on iOS 18 until IdnWeb helper fails"
//     :2774 "securityd attach: iOS 18 MIG-first v1.14 fast cap %ds"
//     :2800 "securityd attach: iOS18 configured to skip plain retry after MIG failure"
//     :1435 "(offs) iOS 15: deferring hardcoded offsets (legacy1516 / XPF)"
// ----------------------------------------------------------------------------
struct IOSBehavior {
    bool securityd_first;          // iOS 17+：安全域拷贝优先（跳 RO2 / setuid）
    bool allows_setuid;            // 15/16 = true（可走 setuid）；17+ = false（:2186 no setuid on iOS 17+）
    bool minimal_helper_only;      // iOS 18：最小 helper-only（不做进程内 CopyKeychain）
    bool ucred_zone_may_be_ro;     // iOS 18：ucred zone 可能只读（要 RORestrictedUcredPatcher）
    bool aks_skip_heavy_decrypt;   // iOS 18：超阈值 blob 跳过重型解密
    bool aks_skip_lara_open;       // iOS 18：跳过 LARA AppleKeyStore open
    bool springboard_rc_blocked;   // iOS 18：SpringBoard RemoteCall 被挡到 IdnWeb helper 失败
    bool securityd_mig_first;      // iOS 18：MIG-first v1.14 快通道
    bool securityd_skip_plain_retry; // iOS 18：MIG 失败后跳过 plain 重试
    bool xpf_defer_hardcoded;      // iOS 15+：硬编码偏移交给 legacy1516 / XPF
    bool securityd_required;       // 任意版本：是否有 securityd 依赖（16 以下为 false）
};

// 按版本号字符串（"17.3.1" / "18.4" / "26.0.1"）给出行为位
//   15/16：全部 false（老路径）
//   17   ：securityd_first / securityd_required / xpf_defer_hardcoded
//   18+  ：继承 17 并置 iOS 18 专属位（26 视为 18 族：样本无 26 专属分支字符串）
IOSBehavior BehaviorForVersion(const char* version);

} // namespace versionsupport
} // namespace kernel
