# 第 88 轮：CacheSync.m NSError 构造块收口（CacheSyncFail）

- 日期：2026-12-31
- 目标文件：`src/sample/CacheSync.m`（363 → 362 行；`git diff --stat`：11 insertions / 12 deletions）
- 新增测试：`tests/test_cachesync_fail_helper.py`（126 断言，全绿）
- 基线 commit：`e84fc08`（第 87 轮）
- 依赖：无新增（Foundation / ObjC；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static BOOL CacheSyncFail(NSError** error, NSString* reason)`（置于 `AppendBE16` 之后、「// 格式: "----WExt"」注释之前；体内 4 行） |
| `packContainer:` 容器不可读分支（原行 143-146） | 4 行 `if (error) *error = [NSError ...]` + `return NO;` | `return CacheSyncFail(error, @"container not readable");`（缩进 8） |
| `packContainer:` zip 空分支（原行 183-187） | 同形块（reason `@"zip empty"`） | `return CacheSyncFail(error, @"zip empty");`（缩进 8） |
| `packContainer:` 写文件失败分支（原行 202-206） | 同形块（reason `@"write failed"`） | `return CacheSyncFail(error, @"write failed");`（缩进 8） |

收口后剥注释全文件 `[NSError errorWithDomain:kCacheSyncErrorDomain` **4 → 2**（helper 内 1 + `uploadPackedFile:` 的 completion 版本 1）、`code:CacheSyncErrorFail` **4 → 2**、`userInfo:@{@"reason": ` **4 → 2**、`if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain` **3 → 1**（仅 helper 内）、`return NO;` **12 → 10**；新增 `CacheSyncFail(` **4**（1 定义 + 3 调用）、`return CacheSyncFail(` **3**。

---

## 二、改动明细

### 2.1 新增 helper（行 136-143，`AppendBE16` 之后、「// 格式: "----WExt"」注释之前）

```objc
// 第 88 轮：packContainer 内 3 处 NSError 构造块收口（差异仅在 reason）
static BOOL CacheSyncFail(NSError** error, NSString* reason) {
    if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain
                                            code:CacheSyncErrorFail
                                        userInfo:@{@"reason": reason}];
    return NO;
}
```

### 2.2 调用点 1（`packContainer:` 容器不可读，行 149-151）

```objc
    if (![fm fileExistsAtPath:containerPath]) {
        return CacheSyncFail(error, @"container not readable");
    }
```

### 2.3 调用点 2（`packContainer:` zip 空，行 186-188）

```objc
    if (keys.count == 0) {
        return CacheSyncFail(error, @"zip empty");
    }
```

### 2.4 调用点 3（`packContainer:` 写文件失败，行 202-204）

```objc
    if (![out writeToFile:outPath atomically:YES]) {
        return CacheSyncFail(error, @"write failed");
    }
```

### 2.5 计数对照（剥注释后）

| 计数键 | 基线 `e84fc08` | 当前 |
|---|---|---|
| `[NSError errorWithDomain:kCacheSyncErrorDomain` | 4 | 2 |
| `code:CacheSyncErrorFail` | 4 | 2 |
| `userInfo:@{@"reason": ` | 4 | 2 |
| `if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain` | 3 | 1（仅 helper 内） |
| `if (error) *error = ` | 3 | 1 |
| `return NO;` | 12 | 10 |
| `return CacheSyncFail(` | 0 | 3 |
| `CacheSyncFail(` | 0 | 4（1 定义 + 3 调用） |
| `static BOOL CacheSyncFail(NSError** error, NSString* reason) {` | 0 | 1 |
| `@"reason": reason` | 0 | 1 |
| `if (completion) completion(nil, [NSError errorWithDomain:kCacheSyncErrorDomain` | 1 | 1 |
| `@"container not readable"` | 1 | 1 |
| `@"zip empty"` | 1 | 1 |
| `@"write failed"` | 1 | 1 |
| `@"zip empty or missing"` | 1 | 1 |
| `kMaxZip` | 2 | 2 |
| `"----WExt"` | 1 | 1 |
| `AppendBE32(` | 6 | 6 |
| `AppendBE16(` | 3 | 3 |
| `sqlite3_prepare_v2(` | 3 | 3 |
| `sqlite3_close(` | 2 | 2 |
| `sqlite3_finalize(` | 3 | 3 |
| `shouldIncludeCachePath` | 2 | 2 |
| `kSkipBundleTokens` | 5 | 5 |
| `kCacheSubpaths` | 4 | 4 |
| `NSLog(@"` | 3 | 3 |
| `packContainer:` | 1 | 1 |
| `uploadPackedFile:` | 1 | 1 |
| `sha256Hex` | 2 | 2 |
| `openStoreAtPath:` | 1 | 1 |
| `closeStore` | 2 | 2 |
| `return YES;` | 6 | 6 |
| `error:(NSError**)error` | 1 | 1 |
| 文件行数 | 363 | 362 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉 helper 段（1 行注释 + 函数 + 尾空行），再把三处 `return CacheSyncFail(error, @"...");` 换回基线旧 4 行块后，**与基线 `e84fc08` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与三处调用点外零改动。
2. **错误域 / 错误码一致**：旧代码每处都写 `errorWithDomain:kCacheSyncErrorDomain code:CacheSyncErrorFail`；新 helper 内同一常量对、同一枚举值，逐条相同。
3. **reason 字面量一致**：三处 reason 由调用方以字面量透传 —— `@"container not readable"` / `@"zip empty"` / `@"write failed"` 逐字保留（探针逐字校验）。
4. **判空写回语义一致**：旧代码 `if (error) *error = [NSError ...]`；新 helper 内 `if (error) *error = [NSError ...]`，对 `error == NULL` 不写、不崩，逐条相同。
5. **返回 NO 一致**：旧代码每处分支行 `return NO;`（BOOL 方法失败返回）；新 helper 末尾 `return NO;` 作为整个调用的返回值，`return CacheSyncFail(...)` 直接作为分支 return，逐条相同。
6. **NSError 构造时机一致**：先判空再构造（仅 `error != NULL` 时构造并写回）；未传 error 时与旧代码一样不构造对象、直接返回 NO。
7. **completion 路径未动**：`uploadPackedFile:baseURL:bundleID:chunkSize:completion:` 内 `if (completion) completion(nil, [NSError ...])` 形态不同（completion 回传、非 `return NO;`），逐字保留，不在本轮收口范围。

---

## 四、测试覆盖（`tests/test_cachesync_fail_helper.py`，126 断言）

1. helper 形态：定义唯一；签名 `static BOOL CacheSyncFail(NSError** error, NSString* reason)`；体内 4 行逐行一致；恰 1 个 `return `；恰 1 个 `if (`；含 `if (error)` 判空 + `*error = [NSError`；含 `kCacheSyncErrorDomain` / `CacheSyncErrorFail` / `@"reason": reason`；不硬编码三处 reason 字面量；file-local static。
2. 位置序：`AppendBE32 < AppendBE16 < helper < 「// 格式: "----WExt"」< packContainer: < uploadPackedFile: < sha256Hex: < openStoreAtPath:`。
3. 三调用点：逐字行级锚定（缩进 8：`        return CacheSyncFail(error, @"...");`）、各恰 1 处；`packContainer:` 体内三处顺序为 container < zip empty < write failed；旧 4 行块清零；保留段（`[NSFileManager defaultManager]` / `kMaxZip` 常量与 break 判 / `[out writeToFile:outPath atomically:YES]` / `NSLog(@"[CacheSync] packed` / `return YES;`）逐项在、`return YES;` 恰 1 处；`uploadPackedFile:` 体内不含 `CacheSyncFail(`、completion 版本 NSError 构造与 `@"zip empty or missing"` 逐字保留。
4. 33 项计数：基线与当前双对拍（见 2.5 表）。
5. 文本重建等价：删 helper 段 + 三处调用换回旧 4 行块 → `rebuilt == base`。
6. git 基线对拍 + 行数：固定 `BASE_COMMIT = "e84fc08"`（不用 HEAD）；基线无 `CacheSyncFail`、行数 363 / 当前 362。
7. Linux g++ 探针：抽 helper 原文映射成 C++（`BOOL`→`bool` / `NSString*`→`const char*` / `[NSError errorWithDomain:...]` 三行 → `MakeNSError(...)` stub 调用 + 构造计数），`g++ -std=c++11 -O0` 真编译真跑，覆盖：
   - error 非空：返回 false、NSError 恰构造 1 次、`*error` 非空、domain == `CacheSyncErrorDomain`、code == 1、reason == `container not readable`
   - error == NULL：不崩、不构造 NSError、仍返回 false
   - 覆盖已有 `*error` 指针：`*error` 换为新指针、三字段被覆盖、旧对象不被改写
   - 三种 reason 全量回传（逐字相等），domain / code 恒定
   - 同一 error 槽连续两次调用：第二次替换指针、首次对象不被改写
   探针以 `cachesync_fail_probe OK` 收尾。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_cachesync_fail_helper.py
# → [test_cachesync_fail_helper] checks=126 fails=0

git diff e84fc08 -- src/sample/CacheSync.m
# → 11 insertions(+), 12 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（50 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout e84fc08 -- src/sample/CacheSync.m PROTOCOL.md
rm -f tests/test_cachesync_fail_helper.py reports/round88_cachesync_fail_helper.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `uploadPackedFile:baseURL:bundleID:chunkSize:completion:`：completion 回调路径的 `[NSError errorWithDomain:kCacheSyncErrorDomain ...]` 构造（`@"zip empty or missing"`）、分块循环 `sendNext`、`/chunks/%lu` 与 `/finish` URL 拼接、上传状态字典与 `NSURLSession dataTaskWithRequest:`。
- `@interface CacheSync ()` 属性（`sqlite3* db` / `storePath`）、`+shared`、`-init`、`-dealloc`、`-closeStore`。
- `scanInstalledAppsWithContainersRoot:`、`shouldSkipBundle:displayName:`、`shouldSkipBundle:`、`shouldIncludeCachePath:` 与 `kSkipBundleTokens[]` / `kCacheSubpaths[]` 表。
- WExt 容器格式：`"----WExt"` 头、count:be32、tocOffset:be32、记录流、TOC（count × `[key:be16][offset:be32][size:be32]`）、`kCacheSyncMaxTocEntries` 4096 上限、`kMaxZip` 64MB 上限、`AppendBE32` / `AppendBE16` 实现。
- `+ (NSString*)sha256Hex:`、SQLite KV 方法（`openStoreAtPath:` / `closeStore` / `dataForKey:` / `setData:forKey:` / `allEntries`）。
- `include/sample/CacheSync.h`（`kCacheSyncErrorDomain` 声明、`CacheSyncError` 枚举、`kCacheSyncMaxTocEntries`、`CacheSync` 类接口）未改。

**风险**：无协议层改动；packContainer 失败时错误域、错误码、reason 文本、判空写回与返回 NO 的行为逐项不变，WExt 容器打包与上传流程不变。`CacheSync.m` 此前无任何测试引用（第 88 轮巡检「未被 test 引用的 src 文件」清单首项），本轮首次纳入回归。
