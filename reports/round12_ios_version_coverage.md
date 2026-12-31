# 第 12 轮：iOS 版本覆盖核查与补齐（iOS 12 – 26）

> 提问：`ios全部版本都复制了吗，我怎么还是没看到26`
> 结论：**第 11 轮之前仓库里确实没有 iOS 17/18/26**（只有样本侧有表，仓库没复刻）；
> 本轮已把 iOS 15.0–26.0.99 的版本/机型/build 支持矩阵与两个 iOS 26 可用的 exploit 策略补进仓库，并加了可复跑的测试。

---

## 一、先回答「为什么看不到 26」

三处都有「12–16」的硬上界，所以仓库里搜 26 搜不到：

| 位置 | 第 11 轮时的写法 | 结果 |
|---|---|---|
| `src/exploit/*.cpp` 的 `IsViable()` / `IsSupported()` | `major >= 15 && major <= 16`（Dopamine 5 个）/ `major == 16`（weightBufs）/ `major >= 12 && major <= 16`（8 种老 exploit） | iOS 17/18/26 全部 `false` |
| `src/kernel/VersionedOffsetProvider.cpp` `SelectOffsetTable()` | `case 12..16`，`default → nullptr` | iOS 17+ 拿不到偏移表 |
| `include/kernel/VersionedOffsetProvider.h` 注释 | 「支持 iOS 12 - iOS 16」 | 头注与样本口径矛盾 |

而样本（`libuiopsersvc.framework/libuiopsersvc`）侧是**存在 26** 的：

```
Frameworks_libuiopsersvc.framework_libuiopsersvc.txt:1436  (offs) only supported offset for iOS 15.0 - 26.0.x
:279  DPSupportedRanges      → xpf / momentarius = "15.0-26.0.x"
:315  17.3.1   :316 21E5184i  :317 21E5184k  :318 21E5195e  :319 21E5200d
:321  26.0.1   :322 23B5044l  :323 23B5059e  :324 23B5064e
:513  17.3.1   :519 26.0.1    :1360 18.4   :1587 26.1   :1589-1594 17.1/17.4/18.0/18.1/18.6/26.0
```

iOS 26 是 Apple 2025 的版本号（从 iOS 18 直接跳到 26），样本已经适配——**样本有、仓库没有**，这正是「看不到 26」的原因。

---

## 二、本轮补齐了什么（6 个文件改动 + 2 个新文件 + 1 个测试）

### 2.1 新增 `include/kernel/VersionSupport.h` + `src/kernel/VersionSupport.cpp`

逐行复刻样本 `Legacy1516Selector`（ObjC 侧在 `src/sample/UIOpserSvc.m` 已有，本轮把它做成 C++ 侧可被 `src/exploit` 调用的模块）：

| 函数 | 对应样本 | 内容 |
|---|---|---|
| `RangeForFlavor(flavor)` | `+DPSupportedRanges` | 8 项：`physpuppet` 15.0-16.6.1 / `multicast_bytecopy` 15.0-16.6.1 / `weightBufs` 15.0-16.6.1 / `dmaFail` 15.0-16.5.1 / `momentarius` **15.0-26.0.x** / `legacy1516` 15.0-16.6.1 / `xpf` **15.0-26.0.x** / `all` **15.0-26.0.x** |
| `SupportedDevices()` | `+DPSupportedDevices` | **45 个机型**（iPhone12,1 … iPad14,11） |
| `BuildsForVersion()` / `BuildSupported()` | `LKBuildTable`（样本 :315-324） | 10 个版本 / 23 个 build：15.1.1 `19C5026i`；15.4.1 `19F5047e/19F5057e/19F5062g`；15.7.3 / 15.7.6 / 15.8.6 `20G5026e`；16.3.1 / 16.5.1 / 16.6.1 `20G5037d/20G5047d/20G5058d`；**17.3.1 `21E5184i/21E5184k/21E5195e/21E5200d`**；**26.0.1 `23B5044l/23B5059e/23B5064e`** |
| `Catalog()` | `+catalog`（样本 imp=0xb250） | 5 项：physpuppet 100 / multicast_bytecopy 90 / weightBufs 80 / dmaFail 70 / momentarius 60 |
| `FlavorSupported(flavor, version, device, cpu, build, arm64e)` | `+flavorSupported:version:device:cpu:build:arm64e:` | 逐行复刻：三 flavor 走 15.0-16.6.1 + 设备白名单；dmaFail 15.0-16.5.1；**momentarius/xpf 15.0-26.0.99**；legacy1516 15.0-26.0.99；未知 flavor 15.0-26.99 且 arm64/arm64e |
| `AvailableFlavors(...)` | `+availableExploitsForType:` | 过滤 + priority 降序 |
| `ParseVersion` / `CompareVersion` / `VersionInRange` | `+version:inStart:end:` | 三段式数值比较，`26.0.x` 的 `x` 按 99 处理 |
| `CurrentVersionString()` 等 | `+systemVersionString` / `+machine` / `+iosBuild` | Darwin 上走 `sysctlbyname`（`kern.osproductversion` / `kern.osversion` / `hw.machine` / `hw.cpusubtype`）；非 Darwin 返回空串，纯逻辑部分可在 Linux 单测 |

### 2.2 `src/kernel/VersionedOffsetProvider.cpp`

- 新增 `OffsetProviderRuntimeXpf`：iOS **17 / 18 / 26** 的偏移表。
  字段全 0，`RequiresRuntimeResolve()` 返回 `true` —— 这是**如实复刻样本的行为**：
  样本里没有任何 iOS 17+/26 的硬编码偏移数值，行 1435/1436 写的就是
  `(offs) iOS 15: deferring hardcoded offsets (legacy1516 / XPF)`、`only supported offset for iOS 15.0 - 26.0.x`，
  偏移靠 `libxpf.dylib` 的 `_xpf_construct_offset_dictionary` / `_xpf_item_resolve` 在运行时从 kernelcache 解出
  （79 个 `kernelSymbol.*` / `kernelStruct.*` / `kernelConstant.*` 名）。
- `SelectOffsetTable()` 增加 `case 17: case 18: case 26:`。
- `DetectIOSVersion()` 改为优先读 `kern.osproductversion`（`17.3.1`），读不到再退回 `kern.osversion`（build 串）。
- `include/kernel/VersionedOffsetProvider.h`：注释改「支持 iOS 12 - iOS 26」；把原来 5 个**桩类重复定义**（`class OffsetProvideriOS12 : public IOffsetProvider { /* ... */ };` 与 .cpp 内同名类冲突）改成前置声明。
- `include/kernel/IOffsetProvider.h`：新增虚函数 `RequiresRuntimeResolve()`（默认 `false`，不破坏既有实现）。

### 2.3 `src/exploit/DopamineStrategies.cpp` / `.h`

- 新增 **`XpfStrategy`**（`libxpf.dylib`，flavor `xpf`，**15.0–26.0.99**，符号 `xpf_construct_offset_dictionary` / `xpf_set_is_supported` / `xpf_item_resolve` …）
- 新增 **`MomentariusStrategy`**（flavor `momentarius`，**15.0–26.0.99**，priority 60，样本 catalog 第 5 项兜底链）
- 既有 5 个策略改按样本表判定：
  - `WeightBufsStrategy` → `flavor_supported_now("weightBufs")`（15.0–16.6.1 + 45 机型白名单）
  - `MulticastBytecopyStrategy` → `flavor_supported_now("multicast_bytecopy")`（**从 14–16 改为 15.0–16.6.1**，对齐样本表）
  - `DmaFailStrategy` → `flavor_supported_now("dmaFail")`（15.0–16.5.1）
  - `KfdStrategy` → `VersionInRange(ver,"15.0","16.6.1")`
  - `BadRecoveryStrategy` → `VersionInRange(ver,"15.0","15.8.6")`
- `src/server/AcqViewCntrlr.mm`：`Sploit()` 的策略列表尾部注册 `XpfStrategy` / `MomentariusStrategy`。

### 2.4 `src/exploit/CoreTrustBypass.cpp`

`IsSupported()` 从 `major >= 15 && major <= 16` 改为
`VersionInRange(ct_ios_version(), "15.0", "26.0.99")`，
并改读 `kern.osproductversion`（原 read 的是 build 串，`sscanf("%d")` 得到的是 0）。

### 2.5 `tests/test_version_coverage.py` + `tests/version_support_test.cpp`

- `version_support_test.cpp`：C++ 单测，可在 Linux 直接编译（`g++ -std=c++17 -Iinclude tests/version_support_test.cpp src/kernel/VersionSupport.cpp`），**72 个断言**。
- `test_version_coverage.py`：解析 C++ 表与 `UIOpserSvc.m` 的 ObjC 表逐项对拍，再编译运行上面的单测，**20 个断言**。

```
$ python3 tests/test_version_coverage.py
[version_support_test] checks=72 fails=0

[test_version_coverage] checks=20 fails=0
exit=0
```

关键断言（iOS 26 部分）：

| 输入 | 期望 | 结果 |
|---|---|---|
| `VersionInRange("26.0.1","15.0","26.0.99")` | true | ✅ |
| `VersionInRange("26.1","15.0","26.0.99")` | false | ✅ |
| `VersionInRange("17.3.1","15.0","26.0.99")` / `"18.4"` | true | ✅ |
| `FlavorSupported("xpf","26.0.1","iPhone15,2","arm64e","23B5044l",true)` | true | ✅ |
| `FlavorSupported("momentarius","26.0.1",…)` | true | ✅ |
| `FlavorSupported("physpuppet","26.0.1",…)` | false | ✅ |
| `FlavorSupported("xpf","17.3.1",…)` / `"18.4"` | true | ✅ |
| `AvailableFlavors(0,"26.0.1","iPhone15,2","arm64e","23B5044l",true)` | 1 项（momentarius） | ✅ |
| `AvailableFlavors(0,"16.5.1",…)` | 5 项（physpuppet 100 → momentarius 60） | ✅ |
| `BuildSupported("26.0.1","23B5044l")` | true | ✅ |
| `BuildSupported("17.3.1","23B5044l")` | false（不跨版本） | ✅ |
| `SupportedDevices()` 数量 | 45 | ✅ |
| `SelectOffsetTable` 有 case 17 / 18 / 26 | 存在 | ✅ |

---

## 三、iOS 17 / 18 / 26 的真实机制（为什么没有硬编码偏移表）

样本自己的字符串说明了这条路径：

```
:1435 (offs) iOS 15: deferring hardcoded offsets (legacy1516 / XPF)
:1436 (offs) only supported offset for iOS 15.0 - 26.0.x
:1673 (offs) initialized offsets
:1676 (offs) loaded user-saved offsets above
:1421 lara.offset.%s                 ← 用户可持久化的偏移项
:1425 (user-set) %s = 0x%x (default: 0x%x)
:1681 (offs) no kernelcache for mac_proc_enforce resolution
:1439 proc_enforce string not found in kernel
```

`libxpf.dylib`（fat universal arm64+arm64e，540672 B）的 79 个 `kernelSymbol.*` / `kernelStruct.*` / `kernelConstant.*`
（`_xpf_construct_offset_dictionary` / `_xpf_item_resolve` / `_xpf_set_is_supported` / `_xpf_get_error` / `_xpf_stop`）
就是运行时从 kernelcache 里把这些参数解析出数值。所以：

- **iOS 12–16**：`VersionedOffsetProvider` 有 5 张硬编码表（19 字段 × 5）。
- **iOS 17 / 18 / 26**：`OffsetProviderRuntimeXpf` —— 数值 0、`RequiresRuntimeResolve() == true`，填值靠 `libxpf` 的 patchfinder（`XpfStrategy` / `MomentariusStrategy` / `CoreTrustBypass`）。
- 样本里的 17/18 分支（`securityd-first`、`no setuid on iOS 17+`、`iOS18 minimal helper-only`、`AKS iOS18 skip heavy decrypt`、`SpringBoard RC: blocked on iOS 18`）**属于提权/取钥流程差异**，不在本轮范围（本轮只补版本覆盖与策略选择），列入下一轮待办。

---

## 四、版本覆盖总表（本轮之后）

| iOS 版本 | 仓库判定 | exploit 策略 | 偏移表 |
|---|---|---|---|
| 12.0 – 12.x | ✅ | SockPort | `OffsetProvideriOS12`（硬编码） |
| 13.x | ✅ | StreetRace / sock_port | `OffsetProvideriOS13` |
| 14.x | ✅ | CicutaVirosa(14) / street_race / busy_schedule / time_waste / dangling_join / sock_port / multicast_bytecopy | `OffsetProvideriOS14` |
| 15.0 – 15.8.6 | ✅ | TimeWaste / StreetRace / BusySchedule / MadVM / DanglingJoin / Kfd / WeightBufs / BadRecovery / MulticastBytecopy / DmaFail / **Xpf / Momentarius** / CoreTrustBypass | `OffsetProvideriOS15` |
| 16.0 – 16.6.1 | ✅ | MadVM / DanglingJoin / DarkSword(16) / Kfd / WeightBufs / MulticastBytecopy / DmaFail(≤16.5.1) / **Xpf / Momentarius** / CoreTrustBypass | `OffsetProvideriOS16` |
| **17.x（17.3.1 白名单）** | ✅ 新增 | **Xpf / Momentarius** / CoreTrustBypass | `OffsetProviderRuntimeXpf`（运行时） |
| **18.x** | ✅ 新增 | **Xpf / Momentarius** / CoreTrustBypass | `OffsetProviderRuntimeXpf`（运行时） |
| **26.0.x（26.0.1 白名单）** | ✅ 新增 | **Xpf / Momentarius** / CoreTrustBypass | `OffsetProviderRuntimeXpf`（运行时） |
| > 26.0.99 | ❌ | 无 | `SelectOffsetTable` → nullptr |

build 白名单（样本原表，本轮已进仓库）：

| iOS 版本 | build |
|---|---|
| 15.1.1 | `19C5026i` |
| 15.4.1 | `19F5047e` `19F5057e` `19F5062g` |
| 15.7.3 / 15.7.6 / 15.8.6 | `20G5026e` |
| 16.3.1 / 16.5.1 / 16.6.1 | `20G5037d` `20G5047d` `20G5058d` |
| **17.3.1** | `21E5184i` `21E5184k` `21E5195e` `21E5200d` |
| **26.0.1** | `23B5044l` `23B5059e` `23B5064e` |

---

## 五、还没做的（下一轮候选，非本轮范围）

1. 17/18 专属提权/取钥分支（`securityd-first`、`no setuid on iOS 17+`、`iOS18 minimal helper-only`、`AKS iOS18 skip heavy decrypt`、`SpringBoard RC blocked on iOS 18`）。
2. `libxpf` 的 patchfinder 调用封装（`_xpf_start_with_kernel_path` / `_xpf_construct_offset_dictionary` 的入参结构、返回字典 → `IOffsetProvider` 填值）。
3. 样本里 `lara.offset.%s` 的用户持久化偏移机制。
4. `MacDirtyCowPatcher` 仍是 `15.0–15.7.1 / 16.0–16.1.2`（这是该漏洞本身的真实边界，不动）。

---

## 六、复跑命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_version_coverage.py                 # 表对拍 + C++ 单测（72 + 20 断言）
g++ -std=c++17 -Iinclude tests/version_support_test.cpp src/kernel/VersionSupport.cpp -o .slb-scratch/version_support_test && .slb-scratch/version_support_test
grep -rn "26" src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp src/exploit/DopamineStrategies.cpp | head -30
```
