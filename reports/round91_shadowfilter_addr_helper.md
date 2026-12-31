# 第 91 轮：ShadowFilter.m 低地址判定收口（ShadowAddrIsLowOrNull）

- 日期：2026-12-31
- 目标文件：`src/sample/ShadowFilter.m`（445 → 451 行；`git diff --stat`：10 insertions / 4 deletions）
- 新增测试：`tests/test_shadowfilter_addr_helper.py`（143 断言，全绿）
- 基线 commit：`e6fe683`（第 90 轮）
- 依赖：无新增（Foundation / ObjC；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static BOOL ShadowAddrIsLowOrNull(const void* addr)`（置于 `#pragma mark - Shadow` 之前） |
| `- (BOOL)isAddrExternal:(const void*)addr` 原 4 行前缀 | `if (!addr) return NO;` / `uintptr_t a = (uintptr_t)addr;` / `if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return NO;` / `if (a < 0x100000000ULL) return NO;` | `if (ShadowAddrIsLowOrNull(addr)) return NO;` / `uintptr_t a = (uintptr_t)addr;` / `if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return NO;  // 共享缓存区间` / `return YES;` |
| `- (BOOL)isAddrRestricted:(const void*)addr` 原 4 行前缀 | `if (!addr) return NO;` / `uintptr_t a = (uintptr_t)addr;` / `if (a < 0x100000000ULL) return NO;` | `if (ShadowAddrIsLowOrNull(addr)) return NO;` / `uintptr_t a = (uintptr_t)addr;` |

收口后剥注释全文件 `if (!addr) return NO;` **2 → 0**、`if (a < 0x100000000ULL) return NO;` **2 → 0**、`0x100000000ULL` **2 → 1**（仅 helper 内）；新增 `ShadowAddrIsLowOrNull(` **3**（1 定义 + 2 调用）、`return YES;` **6 → 7**、`return NO;` **22 → 20**。

**语义等价关键**：低地址段（< 4GB，即 `0x100000000ULL` 以下）与共享缓存区间（`0x700000000000` ~ `0x800000000000`）不重叠，原 isAddrExternal 里低地址判定写在共享缓存判定之后，收口后提到前面，结果集合不变；isAddrRestricted 原样等价（空地址或 < 4GB 直接 NO，否则继续 `_dyld` 镜像遍历）。

---

## 二、改动明细

### 2.1 新增 helper（行 181-187，`#pragma mark - Shadow` 之前）

```objc
// 第 91 轮：isAddrExternal: / isAddrRestricted: 共用的低地址判定收口。
// 返回 YES 表示 addr 为空或落在 < 4GB 低地址段（非有效目标地址），调用方直接 return NO。
static BOOL ShadowAddrIsLowOrNull(const void* addr) {
    if (!addr) return YES;
    uintptr_t a = (uintptr_t)addr;
    return a < 0x100000000ULL;
}
```

### 2.2 调用点 1（`isAddrExternal:`）

```objc
- (BOOL)isAddrExternal:(const void*)addr {
    if (ShadowAddrIsLowOrNull(addr)) return NO;
    uintptr_t a = (uintptr_t)addr;
    if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return NO;  // 共享缓存区间
    return YES;
}
```

### 2.3 调用点 2（`isAddrRestricted:`）

```objc
- (BOOL)isAddrRestricted:(const void*)addr {
    if (ShadowAddrIsLowOrNull(addr)) return NO;
    uintptr_t a = (uintptr_t)addr;
    // 指向受限路径的镜像名（如 /Library/Shadow 下的注入库）视为受限
    uint32_t count = _dyld_image_count();
    ...
}
```

### 2.4 未动面（逐字保留）

- `ShadowRuleset`：`+rulesetWithURL:` / `+rulesetWithPath:` / `-init` / `-_compile`（NSPredicate 编译）/ `isPathWhitelisted:` / `isPathBlacklisted:` / `isPathCompliant:` / `isSchemeRestricted:` / `internalDictionary` / `.cxx_destruct`。
- `ShadowBackend`：`+_loadRulesets`（Rulesets 目录枚举 → dpkgInstalled 回落）/ `-init`（NSCache countLimit 256）/ `isPathRestricted:` / `isSchemeRestricted:` / `.cxx_destruct`。
- `Shadow`：`+sharedInstance`（dispatch_once）、`-init`（backend / bundlePath / hasAppSandbox / homePath / realHomePath / rootless / selfDylibPath）、`isPathRestricted:`（两版）、`_isPathRestrictedImpl:`（符号链接解析选项）、`isURLRestricted:`（两版）、`isSchemeRestricted:`、`isCPathRestricted:`、6 个属性 getter、`.cxx_destruct`。
- `Shadow(Utilities)`：`getStandardizedPath:`（`/private` 剥离 + `../` 归一）、`getExecutablePath`（`_NSGetExecutablePath` 兜底）、`getBundleIdentifier`、`generateDatabase`（dpkg status → plist）、`filterPathArray:restricted:options:`。
- `ShadowSettings`：`+sharedInstance` / `-init` / `getPreferencesForIdentifier:` / 两 getter / `.cxx_destruct`。

---

## 三、计数对拍（剥注释，基线 `e6fe683` → 当前）

| 键 | 基线 | 当前 |
|---|---|---|
| `if (!addr) return NO;` | 2 | 0 |
| `uintptr_t a = (uintptr_t)addr;` | 2 | 3 |
| `if (a < 0x100000000ULL) return NO;` | 2 | 0 |
| `if (a < 0x100000000ULL)` | 2 | 0 |
| `0x100000000ULL` | 2 | 1 |
| `ShadowAddrIsLowOrNull(` | 0 | 3 |
| `if (ShadowAddrIsLowOrNull(addr)) return NO;` | 0 | 2 |
| `if (!addr) return YES;` | 0 | 1 |
| `return a < 0x100000000ULL;` | 0 | 1 |
| `static BOOL ShadowAddrIsLowOrNull(const void* addr) {` | 0 | 1 |
| `0x700000000000ULL` / `0x800000000000ULL` / `0x40000000ULL` | 1 / 1 / 1 | 1 / 1 / 1 |
| `isAddrExternal:` / `isAddrRestricted:` | 1 / 1 | 1 / 1 |
| `_dyld_image_count()` / `_dyld_get_image_header(` / `_dyld_get_image_name(` | 2 / 1 / 2 | 2 / 1 / 2 |
| `if (!hdr) continue;` / `if (!nm) return NO;` / `uintptr_t base = (uintptr_t)hdr;` | 1 / 1 / 1 | 1 / 1 / 1 |
| `isCPathRestricted:` | 1 | 1 |
| `isPathRestricted:` / `isURLRestricted:` / `isSchemeRestricted:` | 10 / 3 / 6 | 10 / 3 / 6 |
| `return YES;` / `return NO;` | 6 / 22 | 7 / 20 |
| `@implementation` / `@end` / `#pragma mark - ` | 4 / 8 / 5 | 4 / 8 / 5 |
| `dispatch_once` | 6 | 6 |
| `self.backend isPathRestricted` / `self.backend isSchemeRestricted` | 2 / 1 | 2 / 1 |
| `getStandardizedPath` / `getExecutablePath` | 2 / 2 | 2 / 2 |
| `generateDatabase` / `filterPathArray` | 1 / 1 | 1 / 1 |
| `ShadowSettings` / `ShadowBackend` / `ShadowRuleset` | 5 / 6 / 18 | 5 / 6 / 18 |
| `kShadowRestrictionEnableResolve` | 4 | 4 |
| `ATHelper.dylib` / `/var/jb` / `@"/Library/Shadow/Rulesets"` | 2 / 1 / 1 | 2 / 1 / 1 |
| `NSPredicate` / `NSCompoundPredicate` | 6 / 2 | 6 / 2 |
| `sharedInstance` | 3 | 3 |
| 行数 | 445 | 451 |

---

## 四、测试与验证

### 4.1 `tests/test_shadowfilter_addr_helper.py`（143 断言）

1. **helper 形态**：签名 `static BOOL ShadowAddrIsLowOrNull(const void* addr)`；体内 3 行归一化逐行一致；恰 2 个 `return `、恰 1 个 `if (`；空地址返 YES；`return a < 0x100000000ULL;`；`uintptr_t` 转换；file-local `static`。
2. **位置序**：`helper < #pragma mark - Shadow < @interface Shadow () < @implementation Shadow < isAddrExternal: < isAddrRestricted: < bundlePath`（`@implementation Shadow` 锚点带换行，避免命中 `@implementation ShadowRuleset`）。
3. **两处调用点**：整行逐字（缩进 4）各 1 处；两方法体内旧空地址/低地址判定清零；isAddrExternal 保留 `uintptr_t a`、共享缓存区间判定、注释、恰 3 个 return 且末尾 `return YES;`；isAddrRestricted 保留 `uintptr_t a`、镜像名注释、`_dyld_image_count()`、`if (!hdr) continue;`、`uintptr_t base = (uintptr_t)hdr;`、`a >= base && a < base + 0x40000000ULL`、`if (!nm) return NO;`、`return [self isPathRestricted:p];`。
4. **计数对拍**：49 项（见第三节）。
5. **文本重建等价**：删 helper 注释+定义、两处调用段换回基线旧 3 行后，与基线全文逐字相等。
6. **git 基线**：`e6fe683:src/sample/ShadowFilter.m` 不含 `ShadowAddrIsLowOrNull`，行数 445；当前 451。
7. **g++ 探针**（`.slb-scratch/shadowfilter_addr_probe.cpp`，`g++ -std=c++11 -O0` 真编译真跑）：helper 原文映射成 C++（`BOOL`→`bool` / `return YES;`→`return true;`）；对 11 个样点（`nullptr` / `0x0` / `0x1` / `0xFFFF` / `0xFFFFFFFF` / `0x100000000` / `0x100000001` / `0x7FFF00000000` / `0x700000000000` / `0x800000000000` / `0xFFFFFFFFFFFF`）断言 helper 返回值；用 helper 重建的 isAddrExternal / isAddrRestricted 低地址段与基线逐字语义参考实现 `ref` 双向对拍；显式断言 4G-1 属低地址、4G 不属低地址、共享缓存区间内 isAddrExternal 为 false、null 视为低地址；探针以 `shadowfilter_addr_probe OK` 收尾。

### 4.2 运行命令

```bash
python3 tests/test_shadowfilter_addr_helper.py
# [test_shadowfilter_addr_helper] checks=143 fails=0

# 全量回归（53 个 tests/test_*.py）
for f in tests/test_*.py; do python3 "$f" >/dev/null || echo "FAILED $f"; done
```

---

## 五、下一轮候选

- `src/common/ThreatIndicators.m`（125 行，未覆盖）：4 处 `static dispatch_once_t once; dispatch_once(&once, ^{ ... });`。
- `src/acquisition/MetadataServer.m`（170 行，未覆盖）：`identifierForVendor` UUID 串两处同形。
- `src/sample/ShadowFilter.m`：`ShadowRuleset -isSchemeRestricted:` 与 `ShadowBackend -isSchemeRestricted:` 同形开头（`if (scheme.length == 0) return NO;`）。
- `src/sample/MediaCore.m`（302 行，未覆盖）：2 处 `- (void)viewDidLoad {`、2 处 `- (instancetype)init {`。
