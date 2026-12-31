// version_support_test.cpp - VersionSupport 纯逻辑单测（可在 Linux 上编译运行）
// 编译: g++ -std=c++17 -Iinclude tests/version_support_test.cpp src/kernel/VersionSupport.cpp -o .slb-scratch/version_support_test
#include "kernel/VersionSupport.h"
#include <cstdio>
#include <cstring>

using namespace kernel::versionsupport;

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
    // ---- 版本区间：核心是「26」必须被 15.0-26.0.99 覆盖 ----
    CHECK(VersionInRange("15.0",      "15.0", "26.0.99"));
    CHECK(VersionInRange("16.6.1",    "15.0", "16.6.1"));
    CHECK(!VersionInRange("16.6.2",   "15.0", "16.6.1"));
    CHECK(VersionInRange("17.3.1",    "15.0", "26.0.99"));
    CHECK(VersionInRange("18.4",      "15.0", "26.0.99"));
    CHECK(VersionInRange("18.6.2",    "15.0", "26.0.99"));
    CHECK(VersionInRange("26.0",      "15.0", "26.0.99"));
    CHECK(VersionInRange("26.0.1",    "15.0", "26.0.99"));
    CHECK(VersionInRange("26.0.99",   "15.0", "26.0.99"));
    CHECK(!VersionInRange("26.1",     "15.0", "26.0.99"));
    CHECK(!VersionInRange("27.0",     "15.0", "26.0.99"));
    CHECK(!VersionInRange("14.9.9",   "15.0", "26.0.99"));
    CHECK(!VersionInRange("",         "15.0", "26.0.99"));   // 空串不支持
    CHECK(!VersionInRange(nullptr,    "15.0", "26.0.99"));

    // "26.0.x" 通配段按 99 解析
    CHECK(VersionInRange("26.0.5", "15.0", "26.0.x"));
    CHECK(!VersionInRange("26.1.0", "15.0", "26.0.x"));

    // ---- flavor 表（8 项） ----
    CHECK(RangeForFlavor("xpf") != nullptr);
    CHECK(strcmp(RangeForFlavor("xpf"), "15.0-26.0.x") == 0);
    CHECK(strcmp(RangeForFlavor("momentarius"), "15.0-26.0.x") == 0);
    CHECK(strcmp(RangeForFlavor("physpuppet"), "15.0-16.6.1") == 0);
    CHECK(strcmp(RangeForFlavor("dmaFail"), "15.0-16.5.1") == 0);
    CHECK(strcmp(RangeForFlavor("legacy1516"), "15.0-16.6.1") == 0);
    CHECK(strcmp(RangeForFlavor("all"), "15.0-26.0.x") == 0);
    CHECK(RangeForFlavor("no_such_flavor") == nullptr);

    // ---- 设备白名单（45 个） ----
    int dev_n = 0;
    SupportedDevices(&dev_n);
    CHECK(dev_n == 45);
    CHECK(DeviceSupported("iPhone15,2"));
    CHECK(DeviceSupported("iPad14,11"));
    CHECK(DeviceSupported("iPhone12,1"));
    CHECK(!DeviceSupported("iPhone20,1"));
    CHECK(!DeviceSupported(""));

    // ---- build 白名单 ----
    int b_n = 0;
    const char* const* builds = BuildsForVersion("26.0.1", &b_n);
    CHECK(builds != nullptr && b_n == 3);
    CHECK(BuildSupported("26.0.1", "23B5044l"));
    CHECK(BuildSupported("26.0.1", "23B5059e"));
    CHECK(BuildSupported("26.0.1", "23B5064e"));
    CHECK(!BuildSupported("26.0.1", "23B5044m"));
    CHECK(BuildSupported("17.3.1", "21E5184i"));
    CHECK(BuildSupported("17.3.1", "21E5200d"));
    CHECK(!BuildSupported("17.3.1", "23B5044l"));
    BuildsForVersion("15.7.3", &b_n);
    CHECK(b_n == 1);
    CHECK(BuildSupported("15.7.3", "20G5026e"));
    CHECK(!BuildSupported("99.0", "21E5184i"));

    // ---- flavorSupported：iOS 26 的关键判定 ----
    // xpf / momentarius / legacy1516 在 26.0.1 上必须为 true
    CHECK(FlavorSupported("xpf", "26.0.1", "iPhone15,2", "arm64e", "23B5044l", true));
    CHECK(FlavorSupported("momentarius", "26.0.1", "iPhone15,2", "arm64e", "23B5044l", true));
    CHECK(FlavorSupported("legacy1516", "26.0.1", "iPhone15,2", "arm64e", "23B5044l", true));
    // 老 exploit 在 26 上必须为 false
    CHECK(!FlavorSupported("physpuppet", "26.0.1", "iPhone15,2", "arm64e", "23B5044l", true));
    CHECK(!FlavorSupported("multicast_bytecopy", "26.0.1", "iPhone15,2", "arm64e", "23B5044l", true));
    CHECK(!FlavorSupported("weightBufs", "26.0.1", "iPhone15,2", "arm64e", "23B5044l", true));
    CHECK(!FlavorSupported("dmaFail", "26.0.1", "iPhone15,2", "arm64e", "23B5044l", true));

    // iOS 17 / 18 走 xpf
    CHECK(FlavorSupported("xpf", "17.3.1", "iPhone15,2", "arm64e", "21E5184i", true));
    CHECK(FlavorSupported("xpf", "18.4", "iPhone15,2", "arm64e", "", true));
    CHECK(!FlavorSupported("physpuppet", "17.3.1", "iPhone15,2", "arm64e", "21E5184i", true));

    // physpuppet 设备白名单 + 版本区间
    CHECK(FlavorSupported("physpuppet", "16.6.1", "iPhone15,2", "arm64e", "", true));
    CHECK(!FlavorSupported("physpuppet", "16.6.1", "iPhone20,1", "arm64e", "", true));
    CHECK(FlavorSupported("physpuppet", "16.6.1", "", "arm64e", "", true));   // 空 device 不拦
    CHECK(!FlavorSupported("physpuppet", "16.6.2", "iPhone15,2", "arm64e", "", true));
    // dmaFail 15.0-16.5.1，无设备白名单
    CHECK(FlavorSupported("dmaFail", "16.5.1", "iPhone20,1", "arm64e", "", true));
    CHECK(!FlavorSupported("dmaFail", "16.5.2", "iPhone15,2", "arm64e", "", true));

    // 未知 flavor: 15.0-26.99 且 arm64/arm64e
    CHECK(FlavorSupported("whatever", "26.0.1", "", "arm64", "", false));
    CHECK(FlavorSupported("whatever", "26.0.1", "", "arm64e", "", true));
    CHECK(!FlavorSupported("whatever", "26.0.1", "", "x86_64", "", false));

    // ---- catalog（5 项，priority 降序） ----
    int cat_n = 0;
    const FlavorChoice* cat = Catalog(&cat_n);
    CHECK(cat_n == 5);
    CHECK(strcmp(cat[0].flavor, "physpuppet") == 0 && cat[0].priority == 100);
    CHECK(strcmp(cat[4].flavor, "momentarius") == 0 && cat[4].priority == 60);

    // ---- availableFlavors ----
    const FlavorChoice* out[8];
    // 16.6.1: physpuppet/multicast_bytecopy/weightBufs/momentarius 四项（dmaFail 只到 16.5.1）
    int n = AvailableFlavors(0, "16.6.1", "iPhone15,2", "arm64e", "20G5037d", true, out);
    CHECK(n == 4);
    CHECK(strcmp(out[0]->flavor, "physpuppet") == 0);
    CHECK(strcmp(out[3]->flavor, "momentarius") == 0);
    // 16.5.1: 五项全中
    n = AvailableFlavors(0, "16.5.1", "iPhone15,2", "arm64e", "20G5037d", true, out);
    CHECK(n == 5);
    n = AvailableFlavors(0, "17.3.1", "iPhone15,2", "arm64e", "21E5184i", true, out);
    CHECK(n == 1);
    CHECK(strcmp(out[0]->flavor, "momentarius") == 0);
    n = AvailableFlavors(0, "26.0.1", "iPhone15,2", "arm64e", "23B5044l", true, out);
    CHECK(n == 1);
    CHECK(strcmp(out[0]->flavor, "momentarius") == 0);

    // 非 Darwin 平台上运行时信息为空 → FlavorSupportedOnCurrentDevice 返回 false（不崩）
    CHECK(!FlavorSupportedOnCurrentDevice("xpf"));

    printf("[version_support_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
