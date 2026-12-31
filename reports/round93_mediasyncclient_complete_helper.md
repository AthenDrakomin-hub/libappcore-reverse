# 第 93 轮：MediaSyncClient.m completion 判空回调收口（MSCComplete）

- 日期：2026-12-31
- 目标文件：`src/telemetry/MediaSyncClient.m`（238 → 244 行；`git diff --stat`：12 insertions / 6 deletions）
- 新增测试：`tests/test_mediasyncclient_complete_helper.py`（175 断言，全绿）
- 基线 commit：`015a850`（第 92 轮）
- 依赖：无新增（UIKit / Foundation / NSURLSession；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static void MSCComplete(void (^completion)(BOOL, NSDictionary*, NSError*), BOOL ok, NSDictionary* json, NSError* error)`（置于 `kKeyMediaIds` 之后、`@interface MediaSyncClient ()` 之前） |
| `syncMediaManifest:completion:`（data 为 nil） | `if (completion) completion(NO, nil, nil);` | `MSCComplete(completion, NO, nil, nil);` |
| `syncMediaManifest:completion:`（主站成功 / 无镜像） | `if (completion) completion(ok, r, e);` | `MSCComplete(completion, ok, r, e);` |
| `postBody:toURL:completion:`（url 为 nil） | `if (!url) { if (completion) completion(NO, nil, nil); return; }` | `if (!url) { MSCComplete(completion, NO, nil, nil); return; }` |
| `postBody:toURL:completion:`（dataTask 出错） | `if (err) { if (completion) completion(NO, nil, err); return; }` | `if (err) { MSCComplete(completion, NO, nil, err); return; }` |
| `postBody:toURL:completion:`（dataTask 完成） | `if (completion) completion(ok, json, nil);` | `MSCComplete(completion, ok, json, nil);` |

收口后剥注释计数：`if (completion) completion(` **5 → 1**（仅 helper 内）、`completion(NO, nil, nil);` **2 → 0**、`completion(ok, r, e);` **1 → 0**、`completion(NO, nil, err);` **1 → 0**、`completion(ok, json, nil);` **1 → 0**、`MSCComplete(` **0 → 6**（1 定义 + 5 调用）。

**语义等价关键**：
1. `if (completion)` 判空从 5 处收敛到 helper 内 1 处，`completion == nil` 时不回调、不崩；
2. 参数顺序与值原样透传：`(ok, json, error)` 顺序固定，5 处调用按原参数填（`NO,nil,nil` / `ok,r,e` / `NO,nil,err` / `ok,json,nil`）；
3. 早退路径不变：`!data` → 回调后 `return`；`!url` → 同行回调后 `return`；`err` → 同行回调后 `return`；
4. `[self postBody:data toURL:mirror completion:completion];` 是 completion 原样透传，形态不同，未动。

---

## 二、改动明细

### 2.1 新增 helper（行 19-23，`kKeyMediaIds` 之后、`@interface MediaSyncClient ()` 之前）

```objc
// 第 93 轮：5 处 completion 判空回调收口（同步主站 / 镜像 / 错误 / 成功路径统一走此函数）。
static void MSCComplete(void (^completion)(BOOL, NSDictionary*, NSError*), BOOL ok,
                        NSDictionary* json, NSError* error) {
    if (completion) completion(ok, json, error);
}
```

### 2.2 调用点 1/2（`syncMediaManifest:completion:`）

```objc
    NSData* data = [NSJSONSerialization dataWithJSONObject:body options:0 error:NULL];
    if (!data) {
        MSCComplete(completion, NO, nil, nil);
        return;
    }
    [self postBody:data toURL:self.syncURL completion:^(BOOL ok, NSDictionary* r, NSError* e) {
        if (ok || !self.mirrorURL) {
            MSCComplete(completion, ok, r, e);
            return;
        }
        // 主站失败 → m.hwvpn.top 镜像
        NSURL* mirror = [self.mirrorURL URLByAppendingPathComponent:@"v1/media/sync"];
        [self postBody:data toURL:mirror completion:completion];
    }];
```

### 2.3 调用点 3/4/5（`postBody:toURL:completion:`）

```objc
    if (!url) { MSCComplete(completion, NO, nil, nil); return; }
    ...
        MediaSyncClient* s = weakSelf;
        if (!s) return;
        if (err) { MSCComplete(completion, NO, nil, err); return; }
        NSDictionary* json = d.length
            ? [NSJSONSerialization JSONObjectWithData:d options:0 error:NULL] : nil;
        BOOL ok = [(NSHTTPURLResponse*)resp statusCode] / 100 == 2;
        if (ok) {
            [s setState:json ?: @{} forKey:kKeyUploadLedger];
        }
        MSCComplete(completion, ok, json, nil);
```

### 2.4 未动面（逐字保留）

- `+shared`（dispatch_once 单例）、`-init`（`kDefaultSyncURL` / `kDefaultMirror` / `kProcKey` / `ephemeralSessionConfiguration` / `timeoutIntervalForRequest = 30` / `NSURLSession`）。
- `syncMediaManifest:completion:`：`manifest mutableCopy ?: [NSMutableDictionary dictionary]`、`body[@"proc"] = self.procKey`、`body[@"media_ids"]` 回落 `NSUserDefaults` 的 `kKeyMediaIds` 再回落 `@[]`、JSON 序列化 `options:0 error:NULL`、镜像回落路径 `v1/media/sync`。
- `postBody:toURL:completion:`：`NSMutableURLRequest` / `HTTPMethod = @"POST"` / `HTTPBody` / `Content-Type: application/json`、`__weak typeof(self) weakSelf`、`dataTaskWithRequest`、`MediaSyncClient* s = weakSelf; if (!s) return;`、`d.length` 才解析 JSON、`statusCode / 100 == 2` 判 ok、成功写 `kKeyUploadLedger`、`[t resume]`。
- `webViewProbeJavaScript`（safe-area / `.v5-footer` / `.van-tabbar` 探针 JS）、`scanWalletPathsWithRoot:`（20 项 targets / 默认根 `/var/mobile/Containers/Data/Application` / 容器 plist `MCMMetadataIdentifier` 与 15 个钱包 bundle id 前缀匹配）、`setState:forKey:` / `stateForKey:` / `registerTap`（5 连点）/ `isUploadEnabled` / `markLastDecryptUploadDay`（Asia/Shanghai）/ `lastDecryptUploadDay`。

---

## 三、计数对拍（剥注释，基线 `015a850` → 当前）

| 键 | 基线 | 当前 |
|---|---|---|
| `if (completion) completion(` / `if (completion)` | 5 / 5 | 1 / 1 |
| `completion(NO, nil, nil);` | 2 | 0 |
| `completion(ok, r, e);` | 1 | 0 |
| `completion(NO, nil, err);` | 1 | 0 |
| `completion(ok, json, nil);` | 1 | 0 |
| `MSCComplete(` / `static void MSCComplete(` | 0 / 0 | 6 / 1 |
| `if (completion) completion(ok, json, error);` | 0 | 1 |
| `void (^completion)(BOOL, NSDictionary*, NSError*)` | 0 | 1 |
| `MSCComplete(completion, NO, nil, nil);` | 0 | 2 |
| `MSCComplete(completion, ok, r, e);` | 0 | 1 |
| `MSCComplete(completion, NO, nil, err);` | 0 | 1 |
| `MSCComplete(completion, ok, json, nil);` | 0 | 1 |
| `postBody:` / `syncMediaManifest:` / `completionHandler:` / `completion:completion` | 3 / 1 / 1 / 1 | 3 / 1 / 1 / 1 |
| `@interface MediaSyncClient ()` / `@implementation MediaSyncClient` / `@implementation` / `@end` | 1 / 1 / 1 / 2 | 1 / 1 / 1 / 2 |
| `shared` / `dispatch_once` | 1 / 2 | 1 / 2 |
| `kKeySplashOff` / `kKeySpin` / `kKeyUploadLedger` / `kKeyUploadedSha` / `kKeyMediaIds` | 2 / 2 / 4 / 1 / 2 | 2 / 2 / 4 / 1 / 2 |
| `kLaraDayKey` / `kDefaultSyncURL` / `kDefaultMirror` / `kProcKey` | 3 / 2 / 2 / 2 | 3 / 2 / 2 / 2 |
| `NSURLSession` / `NSUserDefaults` | 5 / 4 | 5 / 4 |
| `setState:` / `stateForKey:` | 6 / 3 | 6 / 3 |
| `registerTap` / `isUploadEnabled` / `markLastDecryptUploadDay` / `lastDecryptUploadDay` | 1 / 1 / 1 / 1 | 1 / 1 / 1 / 1 |
| `webViewProbeJavaScript` / `scanWalletPathsWithRoot:` | 1 / 1 | 1 / 1 |
| `if (!data)` / `if (!url)` / `if (err)` / `if (ok)` / `if (ok \|\| !self.mirrorURL)` | 1 / 1 / 1 / 1 / 1 | 1 / 1 / 1 / 1 / 1 |
| `if (!s) return;` / `weakSelf` / `mutableCopy` | 1 / 2 / 1 | 1 / 2 / 1 |
| `@"proc"` / `@"media_ids"` / `mirrorURL` / `syncURL` | 1 / 3 / 3 / 2 | 1 / 3 / 3 / 2 |
| `static NSString* const` / `static void ` | 10 / 0 | 10 / 1 |
| 行数 | 238 | 244 |

---

## 四、测试与验证

### 4.1 `tests/test_mediasyncclient_complete_helper.py`（175 断言）

1. **helper 形态**：签名两行逐字（第一行 `static void MSCComplete(void (^completion)(BOOL, NSDictionary*, NSError*), BOOL ok,`、第二行 24 空格缩进 `NSDictionary* json, NSError* error) {`）；体内 1 行归一化一致；恰 1 个 `if (`；`if (completion) completion(ok, json, error);`；file-local `static`；以 `}` 收尾。
2. **位置序**：`kKeyMediaIds < helper < @interface MediaSyncClient () < @implementation MediaSyncClient < +shared < -init < syncMediaManifest: < postBody: < webViewProbeJavaScript < scanWalletPathsWithRoot: < setState: < registerTap < markLastDecryptUploadDay`。
3. **五处调用点**：整行逐字（含缩进 8 / 12 / 4 / 8 / 8）各 1 处；`MSCComplete(completion, NO, nil, nil);` 恰 2 处；`syncMediaManifest:` 与 `postBody:toURL:completion:` 体内旧 `if (completion) completion(` 清零；保留段（`if (!data) {` / `if (ok || !self.mirrorURL) {` / 镜像回落透传 / `@"v1/media/sync"` / `if (!url)` 同行早退 / `if (err)` 同行早退 / 2xx 判定 / 成功写 ledger / `[t resume]`）。
4. **计数对拍**：55 项（见第三节），基线与当前双对拍。
5. **文本重建等价**：删 helper 注释+定义、五处调用换回基线旧行后，与基线全文逐字相等（证明除 helper 与五处调用点外零改动）。
6. **git 基线**：`015a850:src/telemetry/MediaSyncClient.m` 不含 `MSCComplete`、恰 5 处旧回调行、行数 238；当前 244。
7. **g++ 探针**（`.slb-scratch/mediasyncclient_complete_probe.cpp`，`g++ -std=c++11 -O0` 真编译真跑）：
   - helper 原文映射成 C++：block 形参 → `typedef void (*CompletionFn)(bool, const void*, const void*);`，`BOOL`→`bool`，`NSDictionary*`→`const void*`，`NSError*`→`const void*`；
   - completion 非空 5 组参数（对应源码 5 处调用）：`(false,null,null)` / `(true,J1,E1)` / `(false,null,null)` / `(false,null,E1)` / `(true,J1,null)`，逐组断言回调恰 1 次且 ok / json / error 全量一致；
   - completion 为空：两次调用（`(false,null,null)` 与 `(true,J1,E1)`）不崩、0 回调；
   - 与基线逐字语义参考实现 `CompleteRef` 双向对拍：5 组参数段 stdout 逐字一致（含 5 行 `CB ok=... json=... err=...`）、回调次数一致且为 5；空 completion 段两侧 stdout 均为空；
   - 探针以 `mediasyncclient_complete_probe OK` 收尾。

### 4.2 运行命令

```bash
python3 tests/test_mediasyncclient_complete_helper.py
# [test_mediasyncclient_complete_helper] checks=175 fails=0

# 全量回归（55 个 tests/test_*.py）
for f in tests/test_*.py; do python3 "$f" >/dev/null || echo "FAILED $f"; done
```

---

## 五、下一轮候选

- `src/common/ThreatIndicators.m`（125 行，未覆盖）：4 处 `static dispatch_once_t once; dispatch_once(&once, ^{ ... });` 单例外框；`TI_Base64URLDecode` 内 2 行 `replaceOccurrencesOfString:` 同形。
- `src/acquisition/MetadataServer.m`（170 行，未覆盖）：`identifierForVendor` UUID 串两处同形（行 32 / 38）。
- `src/sample/MediaBridge.m`（204 行，未覆盖）/ `src/sample/ImgCache.m`（173 行，未覆盖）：两文件 `thumbnailDataFromData:maxPixel:` 与 `thumbnailDataFromImageData:maxPixel:` 同形（ImageIO 缩略图，跨文件）。
- `src/exploit/CoreTrustBypass.cpp`（101 行，未覆盖）/ `src/common/IDataWriter.cpp`（111 行，未覆盖）/ `src/autorun.mm`（95 行，未覆盖）。
