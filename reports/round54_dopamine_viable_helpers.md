# 第 54 轮：`DopamineStrategies.cpp` 7 个 `IsViable()` 公共骨架收口（`FlavorViable` / `RangeViable`）

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/exploit/DopamineStrategies.cpp`（匿名命名空间 + 7 个策略子类的 `IsViable()`） |
| 收口对象 | Kfd / WeightBufs / BadRecovery / MulticastBytecopy / DmaFail / Xpf / Momentarius 七个 `IsViable()` 内重复的「版本/flavor 判定 → `file_exists(<硬编码路径字面量>)`」两段骨架 |
| 收口方式 | 匿名命名空间新增 `FlavorViable(flavor, path)` / `RangeViable(start, end, path)` 两条 helper；7 个子类各改一行转发，`file_exists` 实参改为 `FrameworkPath()` |
| 语义变化 | 无（判定参数逐个照原；Kfd 的 `DynLibStrategy::IsViable() ||` 经等价推导后并入 `RangeViable`，见 §三） |
| 协议输出变化 | 无 |
| 新增测试 | `tests/test_dopamine_strategies.py`（**checks=80 fails=0**，源码级静态对拍；该 `.cpp` 依赖 `<mach/mach.h>`，Linux 不可编译） |
| commit | 见 `git log --oneline -1` |

## 二、改动明细

### 2.1 新增 helper（`file_exists` 之后）

```cpp
// 第 54 轮：IsViable 公共骨架收口
//   7 个子类的 IsViable 原先是「版本/flavor 判定 → file_exists(<字面量路径>)」这种两段重复，
//   这里抽成 FlavorViable / RangeViable 两条（判定参数与原先逐项相同，语义不变）。
static bool FlavorViable(const char* flavor, const char* path) {
    if (!flavor_supported_now(flavor)) return false;
    return file_exists(path);
}

static bool RangeViable(const char* start, const char* end, const char* path) {
    if (!kernel::versionsupport::VersionInRange(ios_version_string(), start, end)) return false;
    return file_exists(path);
}
```

### 2.2 七个 `IsViable()` 改前 / 改后

```cpp
// ---- KfdStrategy ----
// 改前
bool KfdStrategy::IsViable() const {
    // Dopamine 1.x 的 kfd 支持 iOS 15.0 - 16.6.1（样本 flavor 表无 kfd 项，独立判定）
    if (!kernel::versionsupport::VersionInRange(ios_version_string(), "15.0", "16.6.1")) return false;
    return DynLibStrategy::IsViable() ||
           file_exists("@executable_path/Frameworks/kfd.framework/kfd");
}
// 改后
bool KfdStrategy::IsViable() const {
    // Dopamine 1.x 的 kfd 支持 iOS 15.0 - 16.6.1（样本 flavor 表无 kfd 项，独立判定）
    // 第 54 轮：走 RangeViable（原 DynLibStrategy::IsViable() 的 dladdr 兜底分支恒 false，
    //   且 VersionInRange("15.0","16.6.1") 通过时 major 必在 Min 15 / Max 16 区间内，
    //   故与旧的 `DynLibStrategy::IsViable() || file_exists(path)` 逐项等价）
    return RangeViable("15.0", "16.6.1", FrameworkPath());
}

// ---- BadRecoveryStrategy ----
// 改前
bool BadRecoveryStrategy::IsViable() const {
    if (!kernel::versionsupport::VersionInRange(ios_version_string(), "15.0", "15.8.6")) return false;
    return file_exists("@executable_path/Frameworks/badRecovery.framework/badRecovery");
}
// 改后
bool BadRecoveryStrategy::IsViable() const {
    // Fugu15 / badRecovery: iOS 15.x（样本 flavor 表无 badRecovery 项，独立判定）
    return RangeViable("15.0", "15.8.6", FrameworkPath());
}

// ---- 其余 5 个（FlavorViable）----
bool WeightBufsStrategy::IsViable() const {
    // 样本 DPSupportedRanges["weightBufs"] = "15.0-16.6.1" + 设备白名单（45 个机型）
    return FlavorViable("weightBufs", FrameworkPath());
}
bool MulticastBytecopyStrategy::IsViable() const {
    // 样本 DPSupportedRanges["multicast_bytecopy"] = "15.0-16.6.1" + 设备白名单
    return FlavorViable("multicast_bytecopy", FrameworkPath());
}
bool DmaFailStrategy::IsViable() const {
    // 样本 DPSupportedRanges["dmaFail"] = "15.0-16.5.1"（无设备白名单判定）
    return FlavorViable("dmaFail", FrameworkPath());
}
bool XpfStrategy::IsViable() const {
    // 样本 flavor 表: xpf → 15.0-26.0.99（含 iOS 17 / 18 / 26）
    return FlavorViable("xpf", FrameworkPath());
}
bool MomentariusStrategy::IsViable() const {
    // 样本 DPSupportedRanges["momentarius"] = "15.0-26.0.x"
    return FlavorViable("momentarius", FrameworkPath());
}
```

基类 `DynLibStrategy::IsViable()` 未改（仍保留 `major ∈ [Min,Max]` + `file_exists(path)` + `dladdr(...) && false` 兜底结构）。

## 三、语义等价性核对

| 子类 | 改前判定 | 改后判定 | 等价性依据 |
|---|---|---|---|
| Kfd | `VersionInRange(v,"15.0","16.6.1") && (DynLibIsViable() \|\| file_exists(kfd 路径))` | `RangeViable("15.0","16.6.1", FrameworkPath())` | `VersionInRange` 通过 ⇒ 主版本 ∈ {15,16}（即 `KfdStrategy::MinIOSVersion()=15 / MaxIOSVersion()=16` 区间）；此时 `DynLibStrategy::IsViable()` = `major 在区间 && (file_exists(path) \|\| (dladdr!=0 && false))` = `file_exists(path)`；`FrameworkPath()` 返回与旧字面量相同的 `@executable_path/Frameworks/kfd.framework/kfd` |
| BadRecovery | `VersionInRange(v,"15.0","15.8.6") && file_exists(旧字面量)` | `RangeViable("15.0","15.8.6", FrameworkPath())` | 区间字符串相同；`FrameworkPath()` 返回同一字面量 |
| WeightBufs | `flavor_supported_now("weightBufs") && file_exists(旧字面量)` | `FlavorViable("weightBufs", FrameworkPath())` | flavor 名相同；路径相同 |
| MulticastBytecopy | `flavor_supported_now("multicast_bytecopy") && file_exists(旧字面量)` | `FlavorViable("multicast_bytecopy", FrameworkPath())` | 同上 |
| DmaFail | `flavor_supported_now("dmaFail") && file_exists(旧字面量)` | `FlavorViable("dmaFail", FrameworkPath())` | 同上 |
| Xpf | `flavor_supported_now("xpf") && file_exists(旧字面量)` | `FlavorViable("xpf", FrameworkPath())` | 同上 |
| Momentarius | `flavor_supported_now("momentarius") && file_exists(旧字面量)` | `FlavorViable("momentarius", FrameworkPath())` | 同上 |

`FrameworkPath()` 返回值核对（改前 `file_exists` 里写的字面量 vs `FrameworkPath()` 的返回）：

| 子类 | 旧 `file_exists` 实参 | `FrameworkPath()` 返回 | 一致 |
|---|---|---|---|
| Kfd | `@executable_path/Frameworks/kfd.framework/kfd` | 同 | ✓ |
| WeightBufs | `@executable_path/Frameworks/weightBufs.framework/weightBufs` | 同 | ✓ |
| BadRecovery | `@executable_path/Frameworks/badRecovery.framework/badRecovery` | 同 | ✓ |
| MulticastBytecopy | `@executable_path/Frameworks/multicast_bytecopy.framework/multicast_bytecopy` | 同 | ✓ |
| DmaFail | `@executable_path/Frameworks/dmaFail.framework/dmaFail` | 同 | ✓ |
| Xpf | `@executable_path/Frameworks/libxpf.dylib` | 同 | ✓ |
| Momentarius | `@executable_path/Frameworks/libxpf.dylib` | 同 | ✓ |

边界情况核对（Linux / 非 Darwin）：`CurrentVersionString()` 返回 `""` → `VersionInRange("", ...)` 中 `ParseVersion` 得 major=0 → 返回 false；`flavor_supported_now(...)` → `FlavorSupported` 里 `!version || !*version` → false。两条路径都返回 false，与改前一致。

## 四、测试对拍

新增 `tests/test_dopamine_strategies.py`（本文件依赖 `<mach/mach.h>`，Linux 无法编译 → 走源码级静态对拍）：

| 段 | 断言 |
|---|---|
| 1 | `FlavorViable` / `RangeViable` 两个 helper 存在，体内先做 `flavor_supported_now(flavor)` / `VersionInRange(ios_version_string(), start, end)`，再 `return file_exists(path);` |
| 2 | 7 个子类 `IsViable()` 各含对应的一行转发（flavor 名 / 区间字符串逐个比对：15.0-16.6.1、15.0-15.8.6、weightBufs、multicast_bytecopy、dmaFail、xpf、momentarius） |
| 3 | 反向断言（剥 `//` 注释后）：子类体内不含 `file_exists(`、`VersionInRange(`、`"@executable_path/`、`DynLibStrategy::IsViable()`；基类 `DynLibStrategy::IsViable()` 仍含 `file_exists(path)` |
| 4 | 7 个 framework 路径字面量仍在，且除 `libxpf.dylib`（2 处）外每个只出现 1 次（都只在 `FrameworkPath()` 内） |
| 5 | flavor 名与 `VersionSupport.cpp` 的 `kFlavorRanges` 对拍（weightBufs/multicast_bytecopy → `15.0-16.6.1`、dmaFail → `15.0-16.5.1`、xpf/momentarius → `15.0-26.0.x`）；断言 `kfd` / `badRecovery` 不在 flavor 表（走版本区间） |
| 6 | 头文件 7 个子类声明仍在（`class X : public DynLibStrategy`） |

实测：`[test_dopamine_strategies] checks=80 fails=0`。

## 五、踩坑记录

- 首跑 3 条 FAIL：Kfd 的注释里写了旧表达式 `DynLibStrategy::IsViable() || file_exists(path)` 与 `VersionInRange("15.0","16.6.1")`，被反向断言命中。修法：反向断言前用 `re.sub(r"//[^\n]*", "", body)` 剥掉行注释再比对（第 52/53 轮同类坑的通用解法）。

## 六、未改项与遗留

- 7 个子类的 `Symbols()` 各自返回 `static const char* syms[]`（符号集合各不相同）—— 属于数据表而非重复骨架，本轮不动。
- `DynLibStrategy::DoExploit()` 的公共流程（`IsViable → tryLoad → ensureSymbols → dlsym(ExploitSymbol) → …`）已经是基类收口，无需再动。
- `OtherExploitStrategies.cpp` / `PostExploit.cpp` / `TimeWasteExploit.cpp` 本轮未动，留待后续巡检。

## 七、复现命令

```bash
python3 tests/test_dopamine_strategies.py

# 全量回归
for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -2; done
```
