# 第 80 轮：ATHelperReporter 主程序加载路径收口（mainExecutableDataWithLoadPaths）

- 日期：2026-12-31
- 目标文件：`src/telemetry/ATHelperReporter.m`（1327 → 1349 行；`git diff --stat`：30 insertions / 8 deletions）
- 新增测试：`tests/test_ath_reporter_load_paths.py`（89 断言，全绿）
- 基线 commit：`9ae235e`（第 79 轮）
- 依赖：无新增（Objective-C / UIKit / CommonCrypto / mach-o / Security；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + git 基线对拍）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `- (NSData*)mainExecutableDataWithLoadPaths:(NSArray<NSString*>**)outPaths dylibPath:(NSString*)dylibPath bundlePath:(NSString*)bundlePath`（类扩展 `@interface ATTools ()` 中声明，实现置于 `expectedDylibLoadPathsForDylibPath:bundlePath:` 之后、`mainExecutableReferencesDylibLoadPath:bundlePath:` 之前；体内 8 行） |
| `mainExecutableReferencesDylibLoadPath:bundlePath:` | 开头 5 行同形块（读 `executablePath` 整文件 → `!data` 早退 → 取期望加载路径集合） | `NSArray<NSString*>* paths = nil;` + 调 helper + `if (!data) return NO;` |
| `mainExecutableHasStrongDylibLoadCommand:bundlePath:` | 同 5 行同形块 | 同上（3 行 + `if (!data)`） |

收口后剥注释全文件 `NSString* exe = [NSBundle mainBundle].executablePath;` **2 → 1**、`NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;` **2 → 1**、内联 `NSArray<NSString*>* paths = [self expectedDylibLoadPathsForDylibPath:dylibPath` **2 → 0**；新增 `mainExecutableDataWithLoadPaths:` **4**（类扩展声明 1 + 定义 1 + 调用 2）。

---

## 二、改动明细

### 2.1 类扩展声明（行 270-274，`@interface ATTools ()` 内、`@end` 之前）

```objc
// 第 80 轮：mainExecutableReferencesDylibLoadPath: / mainExecutableHasStrongDylibLoadCommand:
// 开头 4 行逐字同形 → 私有 helper（读主程序整文件 + 期望加载路径集合）
- (NSData*)mainExecutableDataWithLoadPaths:(NSArray<NSString*>**)outPaths
                                 dylibPath:(NSString*)dylibPath
                                bundlePath:(NSString*)bundlePath;
```

### 2.2 新增 helper（行 938-953，`expectedDylibLoadPathsForDylibPath:bundlePath:` 之后）

```objc
// 第 80 轮：mainExecutableReferencesDylibLoadPath: / mainExecutableHasStrongDylibLoadCommand:
// 开头 4 行逐字同形（executablePath → 读整文件 → 空判 → expectedDylibLoadPaths）→ 收口。
// 语义逐项不变：exe 为 nil / 文件读不到 → 返回 nil（不计算 paths，调用点随即 return NO）；
// 读到 data → 经 outPaths 回传 expectedDylibLoadPathsForDylibPath:bundlePath: 结果。
- (NSData*)mainExecutableDataWithLoadPaths:(NSArray<NSString*>**)outPaths
                                 dylibPath:(NSString*)dylibPath
                                bundlePath:(NSString*)bundlePath {
    NSString* exe = [NSBundle mainBundle].executablePath;
    NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;
    if (!data) return nil;
    if (outPaths) {
        *outPaths = [self expectedDylibLoadPathsForDylibPath:dylibPath
                                                  bundlePath:bundlePath];
    }
    return data;
}
```

- 语义逐项不变：`executablePath` 取法、`dataWithContentsOfFile:` 读法、data 为空返回 nil、`expectedDylibLoadPathsForDylibPath:bundlePath:` 入参（`dylibPath` / `bundlePath` 原样透传）与 `outPaths` 回传。

### 2.3 两处调用点（行 956-961 与 999-1004）

```objc
    NSArray<NSString*>* paths = nil;
    NSData* data = [self mainExecutableDataWithLoadPaths:&paths
                                              dylibPath:dylibPath
                                             bundlePath:bundlePath];
    if (!data) return NO;
```

调用点 1（`mainExecutableReferencesDylibLoadPath:bundlePath:`）后续保留 `BOOL valid = NO;` / `BOOL strong = [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];` / `if (!valid) return NO;` / 引用检查段（`const uint8_t* p = data.bytes;`、`mach_header_64` magic、`ncmds` 遍历、`LC_LOAD_DYLIB` / `LC_LOAD_WEAK_DYLIB` / `LC_REEXPORT_DYLIB` / `LC_LOAD_UPWARD_DYLIB`、`return strong;`）；调用点 2（`mainExecutableHasStrongDylibLoadCommand:bundlePath:`）后续保留 `BOOL valid = NO;` / `return [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];`。

### 2.4 计数对照（剥注释后）

| 计数键 | 基线 `9ae235e` | 当前 |
|---|---|---|
| `NSString* exe = [NSBundle mainBundle].executablePath;` | 2 | 1（helper 内） |
| `NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;` | 2 | 1（helper 内） |
| `if (!data) return NO;` | 2 | 2（两调用点） |
| `if (!data) return nil;` | 1 | 2（helper 新增 1 + 其他方法既有 1） |
| `NSArray<NSString*>* paths = nil;` | 0 | 2 |
| `mainExecutableDataWithLoadPaths:` | 0 | 4（类扩展声明 1 + 定义 1 + 调用 2） |
| `expectedDylibLoadPathsForDylibPath:` | 3 | 2（定义 1 + helper 调用 1） |
| `NSArray<NSString*>* paths = [self expectedDylibLoadPathsForDylibPath:dylibPath` | 2 | 0 |
| `if (outPaths)` | 0 | 1 |
| `*outPaths = [self expectedDylibLoadPathsForDylibPath:dylibPath` | 0 | 1 |
| `[self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];` | 3 | 3 |
| `mainExecutableReferencesDylibLoadPath:` | 1 | 1 |
| `mainExecutableHasStrongDylibLoadCommand:` | 3 | 3 |
| 文件行数 | 1327 | 1349 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉类扩展 decl 块（3 行注释 + 3 行声明）、删掉 helper 实现块（4 行注释 + 函数 + 尾部空行），再把 2 处新调用点整段换回基线旧 5 行块后，**与基线 `9ae235e` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与两处调用点外零改动。
2. **早退顺序一致**：基线先 `if (!data) return NO;` 再计算 paths（data 为空时根本不调 `expectedDylibLoadPathsForDylibPath:bundlePath:`）；当前 helper 在 `if (!data) return nil;` 处即返回（同样不调 expectedDylibLoadPaths，`outPaths` 不被写），调用点 `paths` 先初始化为 `nil`，随后 `if (!data) return NO;` → 两处行为完全一致（含 data 为 nil 时 paths 仍为 nil 的边界）。
3. **实参透传一致**：`dylibPath` / `bundlePath` 原样传给 `expectedDylibLoadPathsForDylibPath:bundlePath:`；`outPaths` 只在非空时写入（调用点固定传 `&paths`）。
4. **返回值语义一致**：helper 返回 read 到的 `NSData*`（或 nil），调用点后续对 `data` 的使用（`machoData:...`、`data.bytes` / `data.length`）不变。

---

## 四、测试覆盖（`tests/test_ath_reporter_load_paths.py`，89 断言）

1. helper 形态：只匹配 `@implementation ATTools` 之后的实现（跳过类扩展声明的 `;` 匹配）；签名唯一；体内 8 行逐行 == 期望；无 `return NO`；`dataWithContentsOfFile:exe` 恰 1；`expectedDylibLoadPathsForDylibPath:` 恰 1；`if (!data) return nil;` 在 `if (outPaths)` 之前；`if (outPaths)` 在 `return data;` 之前；以 `return data;` 收尾；`return ` 恰 2。
2. 类扩展声明：位于 `@interface ATTools ()` 与紧随其后的 `@end` 之间，声明含 `mainExecutableDataWithLoadPaths:` / `dylibPath:` / `bundlePath:` 分号，声明恰 1 处。
3. 两调用点：各有 `NSArray<NSString*>* paths = nil;` / `[self mainExecutableDataWithLoadPaths:&paths` / `dylibPath:dylibPath` / `bundlePath:bundlePath];` / `if (!data) return NO;`；旧 5 行关键字（`NSString* exe`、`dataWithContentsOfFile:exe`、内联 expectedDylibLoadPaths 调用）在体内清零；调 helper 在 `if (!data) return NO;` 之前；两处新调用点文本同形（全文件恰 2 处）。
4. 后续段保留：方法 1 的 `BOOL valid` / `BOOL strong = [self machoData:...]` / `if (!valid) return NO;` / `const uint8_t* p = data.bytes;` / `LC_REEXPORT_DYLIB` / `LC_LOAD_UPWARD_DYLIB` / `return strong;`；方法 2 的 `BOOL valid` 与 `return [self machoData:...];` 单行返回。
5. 13 项计数：基线与当前双对拍（见 2.4 表）。
6. 未动面：`expectedDylibLoadPathsForDylibPath:` 定义恰 1 处，体内 `return [paths copy];`、`@executable_path/`、`@loader_path/`、`Frameworks/AppRuntime/` 保留；`machoData:...:validMachO:` 定义恰 1 处。
7. 位置序：`@interface ATTools ()` < 类扩展 decl < `@end` < `@implementation ATTools` < `expectedDylibLoadPathsForDylibPath` 实现 < helper 实现 < References 实现 < HasStrong 实现 < `machoData:...:validMachO:` 实现。
8. 文本重建等价：删 decl 块 + 删 helper 块 + 2 处新调用点换回基线旧 5 行（从基线抓取保证空白逐字一致）→ `rebuilt == base`。
9. git 基线对拍：固定 `BASE_COMMIT = "9ae235e"`（不用 HEAD）；基线无 `mainExecutableDataWithLoadPaths:`；行数基线 1327 / 当前 1349。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_ath_reporter_load_paths.py
# → [test_ath_reporter_load_paths] checks=89 fails=0

git diff 9ae235e -- src/telemetry/ATHelperReporter.m
# → 30 insertions(+), 8 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（42 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout 9ae235e -- src/telemetry/ATHelperReporter.m PROTOCOL.md
rm -f tests/test_ath_reporter_load_paths.py reports/round80_ath_reporter_load_paths.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `expectedDylibLoadPathsForDylibPath:bundlePath:` 实现（`@executable_path/` / `@loader_path/` / `Frameworks/AppRuntime/` / `Frameworks/` 拼装、`bundlePath ?: leaf`、`return [paths copy];`）。
- `mainExecutableReferencesDylibLoadPath:bundlePath:` 的引用检查段（`mach_header_64` magic 判定、`ncmds` 遍历、四个 LC_* 分支、`strnlen` + `NSString` 构造、`paths` 前缀匹配、`return strong;`）。
- `mainExecutableHasStrongDylibLoadCommand:bundlePath:` 的 `BOOL valid = NO;` 与 `return [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];`。
- `machoData:hasStrongLoadForPaths:`、`machoData:hasStrongLoadForPaths:validMachO:`、`machoSliceAtOffset:data:hasStrongLoadForPaths:validMachO:` 实现。
- `mainExecutableHasStrongDylibLoadCommandNamed:bundlePath:`（末尾转发方法）与调用点（行 850 附近）。
- `ATCommandBean` 全部方法与 `ATTools` 其他 50+ 方法。

**风险**：无协议层改动；`exe` 读取路径、`!data` 早退语义、`paths` 回传内容逐项不变，对外行为（dylib 加载路径检查结果）不变。
