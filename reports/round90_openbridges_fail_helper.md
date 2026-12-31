# 第 90 轮：OpenBridges.m NSError 构造块收口（OBFailWithError）

- 日期：2026-12-31
- 目标文件：`src/sample/OpenBridges.m`（255 → 248 行；`git diff --stat`：12 insertions / 19 deletions）
- 新增测试：`tests/test_openbridges_fail_helper.py`（161 断言，全绿）
- 基线 commit：`2bb4259`（第 89 轮）
- 依赖：无新增（Foundation / ObjC；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description)`（置于 `#import <dlfcn.h>` 之后、`#pragma mark - VarCleanBridge` 之前） |
| `loadRulesNamed:inBundle:error:` 空名分支（原行 17-21） | 4 行 NSError 构造块（code:1 / `@"empty rule name"`） | `if (name.length == 0) return OBFailWithError(error, 1, @"empty rule name");` |
| 资源未找到分支（原行 38-43） | 6 行块（code:2 / `stringWithFormat:@"rules not found: %@"`） | `if (!path) return OBFailWithError(error, 2, [NSString stringWithFormat:@"rules not found: %@", name]);` |
| 数据不可读分支（原行 45-49） | 5 行块（code:3 / `@"rules unreadable"`） | `if (!data) return OBFailWithError(error, 3, @"rules unreadable");` |
| 格式未知分支（原行 65-68） | 4 行块（code:4 / `@"unexpected rule format"`） | `return OBFailWithError(error, 4, @"unexpected rule format");` |

收口后剥注释全文件 `[NSError errorWithDomain:@"VarCleanBridge"` **4 → 1**（仅 helper 内）、`userInfo:@{NSLocalizedDescriptionKey:` **4 → 1**、`if (error) *error = ` **5 → 2**（helper 1 + perr 透传 1）、`return nil;` **5 → 2**、`code:1`~`code:4` 各 **1 → 0**；新增 `OBFailWithError(` **5**（1 定义 + 4 调用）。

**语义等价关键**：4 处块唯一差异是 code（1/2/3/4）与 description 文案，error domain 恒为 `@"VarCleanBridge"`、`if (error)` 判空后写回 `*error`、恒定 `return nil`。`if (!obj) { if (error) *error = perr; return nil; }` 是透传已有 `NSError* perr` 的路径（不构造 NSError），形态不同，逐字保留。

---

## 二、改动明细

### 2.1 新增 helper（行 7-15）

```objc
// 第 90 轮：loadRulesNamed:inBundle:error: 内 4 处 NSError 构造块收口。
// 差异仅在 code（1/2/3/4）与 description 文案，domain 恒为 @"VarCleanBridge"。
static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description) {
    if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:code
                                        userInfo:@{NSLocalizedDescriptionKey: description}];
    return nil;
}
```

### 2.2 调用点（`+ (NSArray<NSDictionary*>*)loadRulesNamed:inBundle:error:` 内，缩进 4）

```objc
    if (name.length == 0) return OBFailWithError(error, 1, @"empty rule name");
    ...
    if (!path) return OBFailWithError(error, 2, [NSString stringWithFormat:@"rules not found: %@", name]);
    NSData* data = [NSData dataWithContentsOfFile:path];
    if (!data) return OBFailWithError(error, 3, @"rules unreadable");
    ...
    if ([obj isKindOfClass:[NSArray class]]) return obj;
    return OBFailWithError(error, 4, @"unexpected rule format");
}
```

### 2.3 未动面（逐字保留）

- `VarCleanBridge` 其余加载逻辑：`NSBundle* b = bundle ?: [NSBundle mainBundle];`、`pathForResource:ofType:`（plist → json 双扩展循环）、`resourcePath` + `fileExistsAtPath:` 兜底、`NSPropertyListSerialization` → `NSJSONSerialization` 双解析、`d[@"rules"] ?: d[@"items"]` 取数组、`return rules;` / `return @[d];` / `return obj;`、`if (error) *error = perr; return nil;`。
- `+ (BOOL)probePathExists:isDirectory:isSymlink:`（`lstat` 不跟随符号链接，`S_ISLNK` / `S_ISDIR` 回填两个 BOOL*）。
- `OPENVariableBlurView`：`initWithCoder:` / `initWithEffect:` / `pc_setup` / `didMoveToWindow` / `traitCollectionDidChange:` / `layoutSubviews`。
- 三个 Coordinator：`OPENThemeImportCoordinator`（`_selectedURL = nil;`）、`OPENImagePickerCoordinator`（`_parent = nil;`）、`OPENCardImageCoordinator`（`_slot = 0;`）及其 delegate 回调、`NSLog(@"`、`self.dismissAction`、`NSTemporaryDirectory()`、`copyItemAtPath:`。
- `UIDocumentPickerViewController (OPEN)` category 的 `fix_initForOpeningContentTypes:asCopy:`。

---

## 三、计数对拍（剥注释，基线 `2bb4259` → 当前）

| 键 | 基线 | 当前 |
|---|---|---|
| `[NSError errorWithDomain:@"VarCleanBridge"` | 4 | 1 |
| `if (error) *error = [NSError errorWithDomain:@"VarCleanBridge"` | 4 | 1 |
| `if (error) *error = ` | 5 | 2 |
| `if (error) *error = perr;` | 1 | 1 |
| `userInfo:@{NSLocalizedDescriptionKey:` | 4 | 1 |
| `NSLocalizedDescriptionKey: description` | 0 | 1 |
| `return nil;` | 5 | 2 |
| `OBFailWithError(` | 0 | 5 |
| `return OBFailWithError(` | 0 | 4 |
| `static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description) {` | 0 | 1 |
| `code:code` | 0 | 1 |
| `code:1` / `code:2` / `code:3` / `code:4` | 1 / 1 / 1 / 1 | 0 / 0 / 0 / 0 |
| `@"VarCleanBridge"` | 4 | 1 |
| `@"empty rule name"` / `@"rules unreadable"` / `@"unexpected rule format"` | 1 / 1 / 1 | 1 / 1 / 1 |
| `[NSString stringWithFormat:@"rules not found: %@", name]` | 1 | 1 |
| `loadRulesNamed:` / `probePathExists:` | 1 / 1 | 1 / 1 |
| `lstat(` / `S_ISLNK(` / `S_ISDIR(` | 1 / 1 / 1 | 1 / 1 / 1 |
| `pc_setup` | 5 | 5 |
| `fix_initForOpeningContentTypes:` | 1 | 1 |
| `- (instancetype)init {` | 3 | 3 |
| `NSPropertyListSerialization` / `NSJSONSerialization` | 1 / 1 | 1 / 1 |
| `pathForResource:` / `fileExistsAtPath:` | 1 / 1 | 1 / 1 |
| `bookmarkDataWithOptions` / `NSNotificationCenter` | 1 / 1 | 1 / 1 |
| `self.dismissAction` | 4 | 4 |
| `NSLog(@"` / `@implementation` / `@end` / `#pragma mark - ` | 2 / 6 / 7 / 6 | 2 / 6 / 7 / 6 |
| `isKindOfClass:[NSArray class]` / `:[]` `NSDictionary` | 2 / 1 | 2 / 1 |
| `propertyListWithData:data options:0 format:NULL error:&perr` | 1 | 1 |
| `JSONObjectWithData:data options:0 error:&perr` | 1 | 1 |
| `_selectedURL = nil;` / `_parent = nil;` / `_slot = 0;` | 1 / 1 / 1 | 1 / 1 / 1 |
| `copyItemAtPath:` / `removeItemAtPath:` / `NSTemporaryDirectory()` | 1 / 1 / 1 | 1 / 1 / 1 |
| 行数 | 255 | 248 |

测试文件共 **50 项计数键**双对拍（基线与当前各断言一次）。

---

## 四、测试与验证

### 4.1 `tests/test_openbridges_fail_helper.py`（161 断言）

1. **helper 形态**：签名 `static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description)`；体内 3 行归一化逐行一致；恰 1 个 `return `、恰 1 个 `if (`；`return nil;`；`if (error)` 判空 + `*error = [NSError`；含 `@"VarCleanBridge"` / `code:code` / `NSLocalizedDescriptionKey: description`；file-local `static`；不硬编码四处文案。
2. **位置序**：`#import <dlfcn.h>` < helper < `#pragma mark - VarCleanBridge` < `@implementation VarCleanBridge` < `loadRulesNamed:` < `probePathExists:` < `@implementation OPENVariableBlurView` < `fix_initForOpeningContentTypes:`。
3. **四处调用点**：整行逐字（缩进 4）各 1 处；方法内顺序 name 空 < path 空 < data 空 < format 未知；旧块清零；保留段（NSBundle 回落 / `d[@"rules"] ?: d[@"items"]` / rules 数组直返 / 双扩展循环）；perr 透传路径保留且方法内只剩 1 处 `if (error) *error = ` 直写。
4. **计数对拍**：50 项（见第三节）。
5. **文本重建等价**：删 helper 注释+定义、四处调用换回基线旧块后，与基线全文逐字相等。
6. **git 基线**：`2bb4259:src/sample/OpenBridges.m` 不含 `OBFailWithError`，行数 255；当前 248。
7. **g++ 探针**（`.slb-scratch/openbridges_fail_probe.cpp`，`g++ -std=c++11 -O0` 真编译真跑）：helper 原文映射成 C++（`NSArray*`→`void*` / `NSInteger`→`long` / `NSString*`→`const char*` / NSError 构造两行 → `MakeNSError(...)` stub 带 `g_make_calls` 计数）；覆盖 ① error 非空三字段写回 + 返回 nil ② error == nullptr 不崩不构造仍返回 nil ③ 覆盖旧 `*error` 指针且旧对象不被改写 ④ 四组 code/description 全量回传 ⑤ 同槽二次调用指针替换；探针以 `openbridges_fail_probe OK` 收尾。

### 4.2 运行命令

```bash
python3 tests/test_openbridges_fail_helper.py
# [test_openbridges_fail_helper] checks=161 fails=0

# 全量回归（52 个 tests/test_*.py）
for f in tests/test_*.py; do python3 "$f" >/dev/null || echo "FAILED $f"; done
# pass=52 fail=0
```

---

## 五、下一轮候选

- `src/sample/OpenBridges.m` 内 3 处 `- (instancetype)init {`（三个 Coordinator，`self = [super init]; if (self) { _xxx = nil/0; } return self;` 形同但体极短，价值低）。
- `src/common/ThreatIndicators.m` 4 处 `static dispatch_once_t once; dispatch_once(&once, ^{ ... }); return ...;` 单例三连/四连。
- `src/sample/ShadowFilter.m`（445 行，未覆盖）`: `isAddrExternal:` / `isAddrRestricted:` 的低地址判定头（`if (!addr) return NO; uintptr_t a = (uintptr_t)addr; if (a < 0x100000000ULL) return NO;`）；`ShadowRuleset -isSchemeRestricted:` 与 `ShadowBackend -isSchemeRestricted:` 的同形开头。
- `src/acquisition/MetadataServer.m`（170 行，未覆盖）：`identifierForVendor` UUID 串两处同形。
