// VersionedOffsetProvider.h - 多版本内核偏移表
// 逆向自 libappcore.dylib (kernel::VersionedOffsetProvider)
#pragma once
#include "IOffsetProvider.h"
#include <memory>

namespace kernel {

// 按 iOS 版本选择对应的偏移表
// 支持 iOS 12 - iOS 26（12/13/14/15/16 为硬编码表；17/18/26 为运行时 patchfinder 解析，
//   见 VersionSupport.h 与 reports/round12_ios_version_coverage.md §3）
//
// 偏移来源差异（样本 libuiopsersvc 字符串 :1436 "only supported offset for iOS 15.0 - 26.0.x"）：
//   iOS 12-16 : 硬编码符号偏移（下表）+ 少量运行时修正
//   iOS 17/18/26 : 无硬编码表，全部由 libxpf.dylib 的 _xpf_construct_offset_dictionary
//                  从 kernelcache 里解析 kernelSymbol/kernelStruct/kernelConstant 得到
//                  （strings 里的 79 个 kernelSymbol.* / kernelStruct.* 名即为解析项）
class VersionedOffsetProvider {
public:
    // 检测当前 iOS 版本并创建对应偏移提供器
    static std::unique_ptr<IOffsetProvider> MakeOffsetProvider();

    // 检测当前 iOS 版本 (读取 kern.osproductversion，退回 kern.osversion)
    static int DetectIOSVersion();

    // 选择偏移表
    //   12/13/14/15/16 → 对应硬编码表
    //   17/18/26       → OffsetProviderRuntimeXpf（RequiresRuntimeResolve() == true）
    //   其它           → nullptr
    static std::unique_ptr<IOffsetProvider> SelectOffsetTable(int major_version);
};

// 第 53 轮：原 OffsetProvideriOS12..16 五个类已合并为单表 kIosOffsetTables[]（5 项，
//   iOS 12/13/14/15/16）+ 单一类 OffsetProviderStatic，二者都在
//   VersionedOffsetProvider.cpp 的匿名命名空间内，不对外导出符号，故此处不再有前向声明。

// iOS 17 / 18 / 26 —— 运行时解析占位表（数值为 0，须由 libxpf patchfinder 填充）
class OffsetProviderRuntimeXpf;

} // namespace kernel
