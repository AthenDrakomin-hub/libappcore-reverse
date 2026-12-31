# 第 100 轮：iOS 26 内核偏移可用性审计（libxpf 运行时解析链路）

日期：2026-12-31
范围：`src/kernel/VersionedOffsetProvider.cpp`（`OffsetProviderRuntimeXpf`）、`src/kernel/XpfPatchfinder.cpp` / `include/kernel/XpfPatchfinder.h`、`src/kernel/UserOffsetStore.cpp`、`src/kernel/VersionSupport.cpp`、`src/server/AcqViewCntrlr.mm` 调用面

## 一、结论（TL;DR）

1. **第 100 轮之前，iOS 17 / 18 / 26 的偏移是占位，不是可用值。**
   - `OffsetProviderRuntimeXpf` 的 19 个字段初值 0，只从 `lara.offset.*`（用户手工覆盖，`UserOffsetStore::LoadAll`）和 80 项 `off_*` 样本键读回；无覆盖时全部返回 0。
   - `RequiresRuntimeResolve()` 恒返回 `true`，`KernelTextBase()/Allproc()/KernelSlide()` 恒 0。
   - 更关键：全仓 `XpfPatchfinder`（`ResolveOffsetSet` / `ConstructOffsetDictionary` / `StartWithStoredKernelPath` / `XpfPatchfinder::Shared`）**除 `VersionedOffsetProvider.cpp:6` 的 `#include` 外零调用点** —— 运行时解析链路从未被真实调用，`libxpf` 只是被链接/封装，没接进 provider。

2. **第 100 轮已把链路真正接上**（`VersionedOffsetProvider.cpp` 316 → 407 行，+91 行）：
   新增匿名命名空间 `XpfResolveCache` / `XpfCache()` / `EnsureXpfResolved()`（164–210 行），`OffsetProviderRuntimeXpf` 构造时（250 行 `xpf_started_ = EnsureXpfResolved();`）真跑：
   `StoredKernelPath`（`lara.kernelcache_path`，未设则跳过，不 dlopen、不锁死缓存）
   → `StartWithStoredKernelPath()`（dlopen `libxpf.dylib` + `_xpf_start_with_kernel_path`）
   → `ConstructOffsetDictionary()`（`_xpf_construct_offset_dictionary`）
   → `ResolveOffsetSet(dict, values, ok)`（`_xpf_item_resolve`）。
   结果进程级缓存（kernelcache 解析很重，`RefreshOffsetSummary` / `Sploit` 会重复构造 provider）；优先级：用户覆盖 `lara.offset.*` > libxpf 解析值，解析值只填 `fields_[i] == 0` 的空位；新增诊断 getter `XpfStarted()` / `XpfResolvedCount()` / `XpfAppliedCount()`。

3. **iOS 26 的「可用性」边界（必须明确说清，不夸大）**：
   - 链路层面：已真实调用，Linux 上用 fake `libxpf.so` 真跑验证通过（`26` 走 `SelectOffsetTable` → `OffsetProviderRuntimeXpf` → `EnsureXpfResolved` → 得到 `kernelStruct.task.itk_space = 0x388`）。
   - 数值层面：**19 个偏移字段里只有 1 个能由 libxpf 字典直接解析**（`kXpfTaskItkSpace` ↔ `"kernelStruct.task.itk_space"`，`XpfPatchfinder.cpp:34`）；其余 18 项在 `kOffsetItemNames[19]` 中为 `nullptr`（`XpfPatchfinder.cpp:21-41`，18 个 `nullptr`），xpf 字典 79 个唯一名里没有同名字典项 → `ResolveOffsetSet` 最多命中 **1/19**（实测 1/19）。
   - 其余 18 项在样本（`libuiopsersvc`）里的路径是「patchfinder 解析 `kernelSymbol.*` / `kernelStruct.*` 后再换算」或 `lara.offset.*` 用户覆盖；换算公式尚未逆向到可落地代码，**这 18 项在 iOS 26 上仍靠用户覆盖，不是自动解析**。
   - 硬编码偏移表只有 iOS 12–16（`kIosOffsetTables[5]`，`static_assert == 5`）；iOS 17/18/26 无硬编码值（`libuiopsersvc:1436 "only supported offset for iOS 15.0 - 26.0.x"`）。

## 二、核查过程与证据

| 项 | 证据 |
|---|---|
| 接线前零调用点 | 基线 `5097dd2:src/kernel/VersionedOffsetProvider.cpp` 中 `XpfPatchfinder::` 计数 = 0，仅第 6 行 `#include "kernel/XpfPatchfinder.h"` |
| 接线前 19 字段来源 | 基线 316 行文件中 `fields_` 仅由 `UserOffsetStore::LoadAll(names, n, vals, found)` 写入；`RequiresRuntimeResolve() { return true; }`（基线第 235 行） |
| 17/18/26 路由 | `SelectOffsetTable`（第 390–392 行 `case 17: case 18: case 26:`）→ `OffsetProviderRuntimeXpf(major_version)`；12–16 走 `IosTableForMajor` |
| libxpf 导出符号 | `.slb-scratch/strings/Frameworks_libxpf.dylib.txt`：`_xpf_*` 在 :1194-1219（`_xpf_start_with_kernel_path` / `_xpf_construct_offset_dictionary` / `_xpf_item_resolve` / `_xpf_set_is_supported` / `_xpf_get_error` / `_xpf_stop`）；`_xpf_find_*` 在 :1302-1367 |
| libxpf 字典名 | 同 strings 文件 :82 `kernelStruct.task.itk_space`、:83 `kernelStruct.vm_map.pmap`、:84 `kernelStruct.proc.struct_size`、:64 `kernelSymbol.allproc`、:102 `kernelSymbol.kernproc`、:104 `kernelSymbol.rootvnode` 等（79 个唯一名） |
| 19 项字典名映射 | `src/kernel/XpfPatchfinder.cpp:21-41`：仅下标 12（`kXpfTaskItkSpace`）= `"kernelStruct.task.itk_space"`，其余 18 项 `nullptr`；`ResolveNamesInto` 第 205 行 `if (!name) continue;` 跳过 |
| 版本支持 | `src/kernel/VersionSupport.cpp`：flavor `"xpf" → "15.0-26.0.x"`，26.0.1 build 表 `{"23B5044l","23B5059e","23B5064e"}`，`BehaviorForVersion` `if (v.major >= 18)` → 26 归 18 族 |
| 调用方 | `src/server/AcqViewCntrlr.mm` `MakeOffsetProvider()`（约 210 行）与 `RefreshOffsetSummary`（约 398 行）只读 `UsableFieldCount / SampleOffsetCount / RequiresRuntimeResolve / SampleGroupResolvedCount`，未直接调用 XpfPatchfinder |

## 三、本轮改动（`src/kernel/VersionedOffsetProvider.cpp`，316 → 407 行）

1. 匿名命名空间（`kIosOffsetTables` / `OffsetProviderStatic` 之后、`class OffsetProviderRuntimeXpf` 之前）新增：
   - `struct XpfResolveCache { bool attempted; bool started; void* dict; int resolved; uint64_t values[19]; bool ok[19]; }`（164–171 行）
   - `XpfResolveCache& XpfCache()`（173–176 行，函数内 static → 进程级缓存）
   - `bool EnsureXpfResolved()`（178–210 行）：先 `XpfPatchfinder::StoredKernelPath`，未设路径打印 `lara.kernelcache_path not set; skip libxpf runtime resolve` 直接返回 false 且**不置 `attempted`**（不锁死，之后设上仍可重试）；设了才 `c.attempted = true`，再依次 `Shared()` / `StartWithStoredKernelPath()` / `ConstructOffsetDictionary()` / `ResolveOffsetSet`，三条失败分支 printf 保留（start failed / dictionary null）。
2. `OffsetProviderRuntimeXpf` 构造体在 `LoadAll` 用户覆盖之后、80 项样本表之前插入（250 行起）：
   `xpf_started_ = EnsureXpfResolved();` → 成功则 `xpf_resolved_count_ = xc.resolved;`，遍历 19 项 `if (xc.ok[i] && fields_[i] == 0) { fields_[i] = xc.values[i]; xpf_applied_count_++; }`。
3. 诊断 getter（328–330 行）：`XpfStarted()` / `XpfResolvedCount()` / `XpfAppliedCount()`；私有成员（349–351 行）：`xpf_started_` / `xpf_resolved_count_` / `xpf_applied_count_`。

未改：`RequiresRuntimeResolve()` 仍 `return true;`（318 行）；`kIosOffsetTables[]` 数值、`OffsetProviderStatic`、`SelectOffsetTable` 路由、`KernelTextBase/Allproc/KernelSlide` 返回 0 均逐字保留；`XpfPatchfinder.cpp` 未动（18 项 `nullptr` 映射属下一轮范畴）。

## 四、验证

新增 `tests/test_round100_xpf_runtime_wiring.py`：**checks=78 fails=0**（driver 内 40 断言）。

- 静态对拍（与基线 `5097dd2` 计数双对拍）：
  - `XpfPatchfinder::` 计数 0 → 2（`StoredKernelPath` + `Shared()`）；`StartWithStoredKernelPath()` / `ConstructOffsetDictionary()` / `ResolveOffsetSet(` / `StoredKernelPath(` 均 0 → ≥1。
  - 位置序：`kIosOffsetTables` < `EnsureXpfResolved` < `class OffsetProviderRuntimeXpf`；构造体内 `LoadAll` 用户覆盖 < `xpf_started_ = EnsureXpfResolved()` < `LoadSampleOffsets`。
  - `attempted` 守卫在 `StoredKernelPath` 检查之后（不锁死）；行数 316 → 407。
  - `kOffsetItemNames`：仅 `kernelStruct.task.itk_space` 非空，`nullptr` 计 18，合计 19。
- 真跑（fake `libxpf.so` 导出 `_xpf_start_with_kernel_path`（仅 `/fake/kernelcache` 返回 0）、`_xpf_construct_offset_dictionary`、`_xpf_item_resolve`（`kernelStruct.task.itk_space → 0x388`、`kernelSymbol.allproc → 0x123456`）、`_xpf_get_error`、`_xpf_stop`、`_xpf_set_is_supported`；g++ 编 `driver + VersionedOffsetProvider.cpp + XpfPatchfinder.cpp + UserOffsetStore.cpp + VersionSupport.cpp -ldl`）：
  1. 未设 `lara.kernelcache_path` → `SelectOffsetTable(26)` 的 `TaskItkSpace()==0`、`ProcPid()==0`，stdout 打 skip 分支。
  2. 设 `lara.offset.off_task_itk_space=0x111`（仍无 kernelcache_path）→ `TaskItkSpace()==0x111`。
  3. 设 `lara.kernelcache_path=/fake/kernelcache`（覆盖仍在）→ `TaskItkSpace()==0x111`（用户覆盖优先于 0x388）。
  4. 删掉覆盖 → `TaskItkSpace()==0x388`（libxpf 解析值填进空位，`applied 1`），`ProcPid()==0`、`UcredUID()==0`、`VMMapEntryLink()==0`。
  5. 17 / 18 共用同一缓存 → `TaskItkSpace()==0x388`，`RequiresRuntimeResolve()==true`。
  6. iOS 14 硬编码表不受影响 → `TaskItkSpace()==0x380`、`ProcPid()==0x60`、`!RequiresRuntimeResolve()`。
  7. 直接调 `ResolveOffsetSet` → 命中 `n==1`（`ok[kXpfTaskItkSpace]` 且值 0x388），其余 18 项 false。
  8. `ResolveGlobals` → 命中 1/14（`kernelSymbol.allproc` = 0x123456，其余 false）。
- 相关回归（全部 fails=0）：
  `test_version_coverage`（70 + 72）、`test_xpf_useroffset`（68 + 151）、`test_xpf_patchfinder_refactor`（53）、`test_globals_behavior`（98 + 251）、`test_sample_offsets`（118 + 293）、`test_status_offsets`（210 + 51）。

复现命令：

```bash
python3 tests/test_round100_xpf_runtime_wiring.py
python3 tests/test_version_coverage.py
python3 tests/test_xpf_useroffset.py
```

## 五、剩余缺口（未在轮内处理，需后续轮次）

1. **18/19 字段无字典名**：`kOffsetItemNames` 里 18 项为 `nullptr`，`ResolveOffsetSet` 上限 1/19。补齐需要把样本里 `_xpf_find_*`（`_xpf_find_task_itk_space` :1344、`_xpf_find_proc_struct_size` :1346、`_xpf_find_allproc` :1330、`_xpf_find_kernproc` :1365、`_xpf_find_rootvnode` :1367 等）+ `kernelSymbol.*` 到 19 字段的换算关系逆向出来，或把 `_xpf_find_*` 也 dlsym 进 `XpfPatchfinder`。需要与 libxpf 实际 ABI 对拍（当前 `_xpf_item_resolve` 的第三参按 `void*` 传 `uint64_t` 值指针，真机签名需验证）。
2. **`KernelTextBase() / Allproc() / KernelSlide()` 仍恒 0**：libxpf 侧已有 `kernelSymbol.allproc` 等 14 项（`ResolveGlobals` 可解析），但 `OffsetProviderRuntimeXpf` 未消费，也未做 slide 计算。
3. **真机验证**：本机为 Linux，无 Darwin / 真 `libxpf.dylib` / kernelcache，验证用的是 fake 符号库（符号形态按 `XpfPatchfinder.cpp` 的 dlsym 名对拍）。真机需要 `Payload/OPEN.app/Frameworks/libxpf.dylib` + 实际 kernelcache 路径（`lara.kernelcache_path`）跑一遍并看 `[+] RuntimeXpf: libxpf resolved N/19`。
4. `ResolveGlobals`（14 项）仍未接进 provider（本轮只接 `ResolveOffsetSet`）。

## 六、文件清单

- 改：`src/kernel/VersionedOffsetProvider.cpp`（316 → 407 行）
- 新：`tests/test_round100_xpf_runtime_wiring.py`（78 断言）
- 新：`reports/round100_ios26_offset_audit.md`（本文件）
- 记：`PROTOCOL.md`（第 100 轮一行 blockquote，`### 1.4 数据传输` 之前）
- 基线：`5097dd2`（第 99 轮）
