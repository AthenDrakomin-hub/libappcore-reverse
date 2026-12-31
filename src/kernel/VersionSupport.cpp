// VersionSupport.cpp - iOS 版本 / 设备 / build 支持矩阵实现
// 逐行复刻样本 libuiopsersvc 的 Legacy1516Selector（见 include/kernel/VersionSupport.h 头注）
// 纯逻辑部分不依赖 Darwin，可在 Linux 上直接编译做单测（tests/test_version_coverage.py）
#include "kernel/VersionSupport.h"
#include <cstring>
#include <cstdlib>
#include <cstdio>
#include <string>

#if defined(__APPLE__)
#include <sys/sysctl.h>
#endif

namespace kernel {
namespace versionsupport {

// ============================================================================
// 版本解析 / 比较
// ============================================================================

Version ParseVersion(const char* s) {
    Version v{0, 0, 0};
    if (!s) return v;
    int idx = 0;
    const char* p = s;
    // 跳过前导非数字（例如 "iOS 17.3.1"）
    while (*p && (*p < '0' || *p > '9')) p++;
    while (*p && idx < 3) {
        if (*p == '.') { p++; continue; }
        if (*p == 'x' || *p == 'X') {           // 通配段 → 99
            if (idx == 0) v.major = 99;
            else if (idx == 1) v.minor = 99;
            else v.patch = 99;
            idx++;
            p++;
            while (*p && *p != '.') p++;
            continue;
        }
        if (*p < '0' || *p > '9') break;
        int n = 0;
        while (*p >= '0' && *p <= '9') { n = n * 10 + (*p - '0'); p++; }
        if (idx == 0) v.major = n;
        else if (idx == 1) v.minor = n;
        else v.patch = n;
        idx++;
        if (*p == '.') p++;
        else break;
    }
    return v;
}

int CompareVersion(const Version& a, const Version& b) {
    if (a.major != b.major) return a.major < b.major ? -1 : 1;
    if (a.minor != b.minor) return a.minor < b.minor ? -1 : 1;
    if (a.patch != b.patch) return a.patch < b.patch ? -1 : 1;
    return 0;
}

bool VersionInRange(const char* version, const char* start, const char* end) {
    if (!version || !start || !end) return false;
    Version v = ParseVersion(version);
    Version s = ParseVersion(start);
    Version e = ParseVersion(end);
    if (v.major == 0) return false;            // 无法解析 → 不支持
    return CompareVersion(v, s) >= 0 && CompareVersion(v, e) <= 0;
}

// ============================================================================
// DPSupportedRanges（样本字符串 :279）
//   "only supported offset for iOS 15.0 - 26.0.x"
// ============================================================================

namespace {

struct FlavorRange {
    const char* flavor;
    const char* range;
};

const FlavorRange kFlavorRanges[] = {
    {"physpuppet",         "15.0-16.6.1"},
    {"multicast_bytecopy", "15.0-16.6.1"},
    {"weightBufs",         "15.0-16.6.1"},
    {"dmaFail",            "15.0-16.5.1"},
    {"momentarius",        "15.0-26.0.x"},
    {"legacy1516",         "15.0-16.6.1"},
    {"xpf",                "15.0-26.0.x"},
    {"all",                "15.0-26.0.x"},
    {nullptr, nullptr},
};

// DPSupportedDevices（样本字符串 :280）—— 45 个机型
const char* const kSupportedDevices[] = {
    "iPhone12,1", "iPhone12,3", "iPhone12,5", "iPhone12,8",
    "iPhone13,1", "iPhone13,2", "iPhone13,3", "iPhone13,4",
    "iPhone14,2", "iPhone14,3", "iPhone14,4", "iPhone14,5",
    "iPhone14,6", "iPhone14,7", "iPhone14,8",
    "iPhone15,2", "iPhone15,3", "iPhone15,4", "iPhone15,5",
    "iPhone16,1", "iPhone16,2",
    "iPad13,1", "iPad13,2", "iPad13,4", "iPad13,5", "iPad13,6", "iPad13,7",
    "iPad13,8", "iPad13,9", "iPad13,10", "iPad13,11",
    "iPad13,16", "iPad13,17", "iPad13,18", "iPad13,19",
    "iPad14,1", "iPad14,2", "iPad14,3", "iPad14,4", "iPad14,5", "iPad14,6",
    "iPad14,8", "iPad14,9", "iPad14,10", "iPad14,11",
    nullptr,
};

// LKBuildTable（样本字符串 :315-324）—— version → build 白名单
struct BuildEntry {
    const char* version;
    const char* builds[8];   // nullptr 结尾
};

const BuildEntry kBuildTable[] = {
    {"15.1.1", {"19C5026i", nullptr}},
    {"15.4.1", {"19F5047e", "19F5057e", "19F5062g", nullptr}},
    {"15.7.3", {"20G5026e", nullptr}},
    {"15.7.6", {"20G5026e", nullptr}},
    {"15.8.6", {"20G5026e", nullptr}},
    {"16.3.1", {"20G5037d", "20G5047d", "20G5058d", nullptr}},
    {"16.5.1", {"20G5037d", "20G5047d", "20G5058d", nullptr}},
    {"16.6.1", {"20G5037d", "20G5047d", "20G5058d", nullptr}},
    {"17.3.1", {"21E5184i", "21E5184k", "21E5195e", "21E5200d", nullptr}},
    {"26.0.1", {"23B5044l", "23B5059e", "23B5064e", nullptr}},
    {nullptr, {nullptr}},
};

// +catalog（样本 imp=0xb250）
const FlavorChoice kCatalog[] = {
    {"physpuppet",         100, 0},
    {"multicast_bytecopy",  90, 0},
    {"weightBufs",          80, 0},
    {"dmaFail",             70, 0},
    {"momentarius",         60, 0},
    {nullptr, 0, 0},
};

static const char* kEmptyStr = "";

// 读 sysctl 字符串到 buf（仅 Darwin 可用；非 Darwin 一律 false）
//   CurrentVersionString / CurrentBuildString / CurrentDeviceString 三处共用
static bool SysctlString(const char* name, char* buf, size_t cap) {
#if defined(__APPLE__)
    if (name && buf && cap > 1) {
        size_t size = cap - 1;
        if (sysctlbyname(name, buf, &size, nullptr, 0) == 0) return true;
    }
#else
    (void)name;
    (void)buf;
    (void)cap;
#endif
    return false;
}

// nullptr 结尾字符串数组计数（SupportedDevices / BuildsForVersion 共用）
static int CountStrings(const char* const* arr) {
    int n = 0;
    while (arr[n]) n++;
    return n;
}

} // namespace

const char* RangeForFlavor(const char* flavor) {
    if (!flavor) return nullptr;
    for (int i = 0; kFlavorRanges[i].flavor; i++) {
        if (strcmp(kFlavorRanges[i].flavor, flavor) == 0) return kFlavorRanges[i].range;
    }
    return nullptr;
}

const char* const* SupportedDevices(int* count) {
    if (count) *count = CountStrings(kSupportedDevices);
    return kSupportedDevices;
}

bool DeviceSupported(const char* device) {
    if (!device || !*device) return false;
    for (int i = 0; kSupportedDevices[i]; i++) {
        if (strcmp(kSupportedDevices[i], device) == 0) return true;
    }
    return false;
}

const char* const* BuildsForVersion(const char* version, int* count) {
    if (count) *count = 0;
    if (!version) return nullptr;
    for (int i = 0; kBuildTable[i].version; i++) {
        if (strcmp(kBuildTable[i].version, version) == 0) {
            if (count) *count = CountStrings(kBuildTable[i].builds);
            return kBuildTable[i].builds;
        }
    }
    return nullptr;
}

bool BuildSupported(const char* version, const char* build) {
    if (!version || !build || !*build) return false;
    int n = 0;
    const char* const* builds = BuildsForVersion(version, &n);
    if (!builds) return false;
    for (int i = 0; i < n; i++) {
        if (strcmp(builds[i], build) == 0) return true;
    }
    return false;
}

const FlavorChoice* Catalog(int* count) {
    if (count) {
        int n = 0;
        while (kCatalog[n].flavor) n++;
        *count = n;
    }
    return kCatalog;
}

// 复刻 +flavorSupported:version:device:cpu:build:arm64e:
//   注意：build 参数在样本里不参与判定（只用于日志），此处保持同样行为。
bool FlavorSupported(const char* flavor, const char* version, const char* device,
                     const char* cpu, const char* build, bool arm64e) {
    (void)build;
    if (!flavor || !*flavor) return false;
    if (!version || !*version) return false;

    if (strcmp(flavor, "physpuppet") == 0 ||
        strcmp(flavor, "multicast_bytecopy") == 0 ||
        strcmp(flavor, "weightBufs") == 0) {
        if (!VersionInRange(version, "15.0", "16.6.1")) return false;
        if (device && *device && !DeviceSupported(device)) return false;
        return true;
    }
    if (strcmp(flavor, "dmaFail") == 0) {
        return VersionInRange(version, "15.0", "16.5.1");
    }
    if (strcmp(flavor, "momentarius") == 0 || strcmp(flavor, "xpf") == 0) {
        return VersionInRange(version, "15.0", "26.0.99");
    }
    if (strcmp(flavor, "legacy1516") == 0) {
        return VersionInRange(version, "15.0", "26.0.99");
    }
    // 未知 flavor：允许 iOS 15.0 - 26.99，arm64 / arm64e 均可
    return VersionInRange(version, "15.0", "26.99") &&
           (arm64e || (cpu && strcmp(cpu, "arm64") == 0));
}

int AvailableFlavors(int type, const char* version, const char* device, const char* cpu,
                     const char* build, bool arm64e, const FlavorChoice** out) {
    if (!out) return 0;
    int n = 0;
    int cat_n = 0;
    const FlavorChoice* cat = Catalog(&cat_n);
    for (int i = 0; i < cat_n; i++) {
        if (cat[i].type != type) continue;
        if (FlavorSupported(cat[i].flavor, version, device, cpu, build, arm64e)) {
            out[n++] = &cat[i];
        }
    }
    // 按 priority 降序（选项已按降序存放，插入排序兜底）
    for (int i = 1; i < n; i++) {
        const FlavorChoice* key = out[i];
        int j = i - 1;
        while (j >= 0 && out[j]->priority < key->priority) {
            out[j + 1] = out[j];
            j--;
        }
        out[j + 1] = key;
    }
    return n;
}

// ============================================================================
// 运行时设备信息（仅 Darwin 可用）
// ============================================================================

const char* CurrentVersionString() {
    static char buf[64] = {0};
    (void)buf;
    if (SysctlString("kern.osproductversion", buf, sizeof(buf)) && buf[0]) {
        return buf;
    }
#if defined(__APPLE__)
    int major = 0;
    size_t sz = sizeof(major);
    if (sysctlbyname("kern.osrelease", &major, &sz, nullptr, 0) == 0 && major > 0) {
        // Darwin 内核版本 → iOS 主版本（粗略映射，仅兜底）
        snprintf(buf, sizeof(buf), "%d.0", major);
        return buf;
    }
#endif
    return kEmptyStr;
}

const char* CurrentBuildString() {
    static char buf[64] = {0};
    (void)buf;
    if (SysctlString("kern.osversion", buf, sizeof(buf))) {
        return buf;
    }
    return kEmptyStr;
}

const char* CurrentDeviceString() {
    static char buf[64] = {0};
    (void)buf;
    if (SysctlString("hw.machine", buf, sizeof(buf))) {
        return buf;
    }
    return kEmptyStr;
}

bool CurrentIsArm64e() {
#if defined(__APPLE__)
    int subtype = 0;
    size_t sz = sizeof(subtype);
    if (sysctlbyname("hw.cpusubtype", &subtype, &sz, nullptr, 0) == 0) {
        return (subtype & 0xff) == 2;
    }
#endif
    return false;
}

// ============================================================================
// iOS 17 / 18 / 26 的行为差异位（证据行号见 VersionSupport.h 的函数注释）
//   15/16 → 全 false（老路径：硬编码偏移 + in-process CopyKeychain + setuid）
//   17    → securityd_first / securityd_required / xpf_defer_hardcoded
//           （:2204 securityd-first, skip RO2/setuid；:2186 no setuid on iOS 17+；
//             :1435 iOS 15 起 deferring hardcoded offsets）
//   18+   → 继承 17，并置 iOS 18 专属位（26 归 18 族，样本无 26 专属字符串）
// ============================================================================
IOSBehavior BehaviorForVersion(const char* version) {
    IOSBehavior b{};
    if (!version || !*version) return b;               // 未知版本 → 全部 false
    Version v = ParseVersion(version);
    if (v.major <= 0) return b;
    if (v.major < 15) return b;                        // 12-14 走老路径（无 xpf 延迟）
    if (v.major >= 15) b.xpf_defer_hardcoded = true;   // :1435 iOS 15: deferring hardcoded offsets
    if (v.major < 17) {                                // 15 / 16：老路径仍允许 setuid
        b.allows_setuid = true;                        // :2186 只在 iOS 17+ 才禁 setuid
        return b;
    }

    b.securityd_required = true;                       // 17+ 要 securityd 辅助
    b.securityd_first = true;                          // :2204 iOS 17+ securityd-first
    b.allows_setuid = false;                           // :2186 no setuid on iOS 17+（语义=不允许走 setuid）
    if (v.major >= 18) {                               // 18 / 26 同一族
        b.minimal_helper_only = true;                  // :2206 iOS18 minimal helper-only
        b.ucred_zone_may_be_ro = true;                 // :2184 iOS 18 ucred zone may be RO
        b.aks_skip_heavy_decrypt = true;               // :2616 AKS iOS18 skipped heavy decrypt
        b.aks_skip_lara_open = true;                   // :2640 AKS iOS18 skip LARA AppleKeyStore open
        b.springboard_rc_blocked = true;               // :2750 SpringBoard RC blocked on iOS 18
        b.securityd_mig_first = true;                  // :2774 iOS 18 MIG-first v1.14
        b.securityd_skip_plain_retry = true;           // :2800 iOS18 skip plain retry after MIG failure
    }
    return b;
}

bool FlavorSupportedOnCurrentDevice(const char* flavor) {
    const char* v = CurrentVersionString();
    if (!v || !*v) return false;
    const char* cpu = CurrentIsArm64e() ? "arm64e" : "arm64";
    return FlavorSupported(flavor, v, CurrentDeviceString(), cpu, CurrentBuildString(),
                           CurrentIsArm64e());
}

} // namespace versionsupport
} // namespace kernel
