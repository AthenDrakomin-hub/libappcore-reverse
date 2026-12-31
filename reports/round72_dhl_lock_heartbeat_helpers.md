# 第 72 轮：DHLockHeartbeat 两处 helper 收口（DHLockJSONPostRequest / DHLockApplyJSONAndComplete）

- 日期：2026-12-31
- 目标文件：`src/lock/DHLockHeartbeat.m`（307 → 321 行；新增 24 行（含前置 category 声明 + 2 个 helper），两处 POST 4 行 → 1 行（-6），两处尾段 3 行 → 1 行（-4），净 +14）
- 新增测试：`tests/test_dhl_lock_heartbeat_helpers.py`（51 断言，全绿）
- 依赖：无新增（.m 为 Objective-C，依赖 Foundation/UIKit/Security，Linux 不可编译 → 走源码静态对拍 + 文本重建等价 + git HEAD 对拍）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `sendHeartbeatWithCompletion:` POST 构造 | `NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:self.apiURL];` + `HTTPMethod` + `HTTPBody = data` + `Content-Type`（4 行） | `NSMutableURLRequest* req = DHLockJSONPostRequest(self.apiURL, data);`（1 行） |
| `sendHeartbeatToURL:body:completion:` POST 构造 | 同上 4 行，仅 `requestWithURL:url` | `NSMutableURLRequest* req = DHLockJSONPostRequest(url, data);`（1 行） |
| 主站回调尾段 | `[s applyResponse:json];` + `DHLockDecision d = s.blocking ? DHLockDecisionBlock : DHLockDecisionAllow;` + `if (completion) completion(d, json, nil);`（3 行） | `DHLockApplyJSONAndComplete(s, json, completion);`（1 行） |
| 备用回调尾段 | 同上 3 行 | `DHLockApplyJSONAndComplete(s, json, completion);`（1 行） |
| 新增 | — | `static NSMutableURLRequest* DHLockJSONPostRequest(NSURL* url, NSData* body)` + `static void DHLockApplyJSONAndComplete(DHLockHeartbeatDelegate* s, NSDictionary* json, void (^completion)(DHLockDecision, NSDictionary*, NSError*))` + 私有 category 前置声明 |

收口后全文件 `[NSMutableURLRequest requestWithURL:` / `req.HTTPMethod = @"POST";` / `[req setValue:@"application/json" …]` / `[s applyResponse:json];` / `DHLockDecision d = s.blocking ? …` / `if (completion) completion(d, json, nil);` **各只剩 helper 内 1 处**；主站 `backupURL` 回退、`code != 200` 校验、备用回调 `json` 类型校验、`[task resume];` 全部原样。

---

## 二、改动明细

### 2.1 新增私有 category 前置声明 + 两个 helper（类扩展 `@end` 之后、`@implementation` 之前，行 55-78）

```objc
// applyResponse: 为 @implementation 内私有方法，helper 前置声明（避免未声明方法告警）
@interface DHLockHeartbeatDelegate (DHLockHeartbeatPrivate)
- (void)applyResponse:(NSDictionary*)json;
@end

// ============================================================================
// 心跳 POST 请求构造（sendHeartbeatWithCompletion / sendHeartbeatToURL:body:completion: 共用）
// ============================================================================
static NSMutableURLRequest* DHLockJSONPostRequest(NSURL* url, NSData* body) {
    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];
    req.HTTPMethod = @"POST";
    req.HTTPBody = body;
    [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    return req;
}

// applyResponse → 决策 → 回调 尾段（主站 / 备用域名两条回调共用）
static void DHLockApplyJSONAndComplete(DHLockHeartbeatDelegate* s, NSDictionary* json,
                                       void (^completion)(DHLockDecision, NSDictionary*, NSError*)) {
    [s applyResponse:json];
    DHLockDecision d = s.blocking ? DHLockDecisionBlock : DHLockDecisionAllow;
    if (completion) completion(d, json, nil);
}
```

- `applyResponse:` 原本只在 `@implementation` 里定义、未在头文件声明；helper 定义在 `@implementation` 之前，故补一条 `(DHLockHeartbeatPrivate)` category 前置声明，避免 `-Wobjc-method-access` 警告。
- helper 用文件内 `static`（C 函数），不进头文件、不改对外接口。
- `DHLockJSONPostRequest` 内 `req.HTTPBody = body;` 与原来两处的 `req.HTTPBody = data;` 逐字等价（参数名即 `body`，传参 `data`）。
- `DHLockApplyJSONAndComplete` 的三行与原两处回调尾段**逐字符相同**（同一缩进层级搬入函数体，语义不变）；`s.blocking` 仍是 `DHLockHeartbeatDelegate` 的 property。

### 2.2 `sendHeartbeatWithCompletion:` 改写（行 158-194）

```objc
- (void)sendHeartbeatWithCompletion:(void (^)(DHLockDecision, NSDictionary*, NSError*))completion {
    NSData* data = [NSJSONSerialization dataWithJSONObject:[self heartbeatPayload]
                                                   options:0 error:NULL];
    if (!data) {
        if (completion) completion(DHLockDecisionUnknown, nil, nil);
        return;
    }

    NSMutableURLRequest* req = DHLockJSONPostRequest(self.apiURL, data);

    __weak typeof(self) weakSelf = self;
    NSURLSessionDataTask* task =
        [self.session dataTaskWithRequest:req
                        completionHandler:^(NSData* respData, NSURLResponse* resp, NSError* err) {
        DHLockHeartbeatDelegate* s = weakSelf;
        if (!s) return;

        if (err || respData.length == 0) {
            // 主站失败 → 切备用域名
            if (s.backupURL && ![s.backupURL isEqual:req.URL]) {
                [s sendHeartbeatToURL:s.backupURL body:data completion:completion];
                return;
            }
            if (completion) completion(DHLockDecisionUnknown, nil, err);
            return;
        }
        NSInteger code = [(NSHTTPURLResponse*)resp statusCode];
        NSDictionary* json = [NSJSONSerialization JSONObjectWithData:respData options:0 error:NULL];
        if (code != 200 || ![json isKindOfClass:[NSDictionary class]]) {
            if (completion) completion(DHLockDecisionUnknown, nil, err ?: [NSError errorWithDomain:@"dhlock" code:code userInfo:nil]);
            return;
        }
        DHLockApplyJSONAndComplete(s, json, completion);
    }];
    [task resume];
}
```

### 2.3 `sendHeartbeatToURL:body:completion:` 改写（行 196-222）

```objc
- (void)sendHeartbeatToURL:(NSURL*)url
                      body:(NSData*)data
                completion:(void (^)(DHLockDecision, NSDictionary*, NSError*))completion {
    NSMutableURLRequest* req = DHLockJSONPostRequest(url, data);

    __weak typeof(self) weakSelf = self;
    NSURLSessionDataTask* task =
        [self.session dataTaskWithRequest:req
                        completionHandler:^(NSData* respData, NSURLResponse* resp, NSError* err) {
        DHLockHeartbeatDelegate* s = weakSelf;
        if (!s) return;
        if (err || respData.length == 0) {
            if (completion) completion(DHLockDecisionUnknown, nil, err);
            return;
        }
        NSDictionary* json = [NSJSONSerialization JSONObjectWithData:respData options:0 error:NULL];
        if (![json isKindOfClass:[NSDictionary class]]) {
            if (completion) completion(DHLockDecisionUnknown, nil, err);
            return;
        }
        DHLockApplyJSONAndComplete(s, json, completion);
    }];
    [task resume];
}
```

### 2.4 计数与位置表（收口后）

| 计数项 | 值 |
|---|---|
| `DHLockJSONPostRequest(` | 3（行 63 定义 + 166 / 200 两处调用） |
| `DHLockApplyJSONAndComplete(` | 3（行 72 定义 + 191 / 219 两处调用） |
| `[NSMutableURLRequest requestWithURL:` | 1（行 64，helper 内） |
| `req.HTTPMethod = @"POST";` | 1（行 65） |
| `req.HTTPBody = body;` / `req.HTTPBody = data;` | 1 / 0 |
| `[req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];` | 1（行 67） |
| `[s applyResponse:json];` | 1（行 74） |
| `DHLockDecision d = s.blocking ? DHLockDecisionBlock : DHLockDecisionAllow;` | 1（行 75） |
| `if (completion) completion(d, json, nil);` | 1（行 76） |
| `[task resume];` | 2（未动） |
| `__weak typeof(self) weakSelf = self;` | 4（start / scheduleRetry / 两 send，未动） |
| `dataTaskWithRequest:req` | 2（未动） |
| `NSInteger code =` / `code != 200` | 1 / 1（仅主站回调，未动） |
| `@end` | 3（类扩展 54 / private category 58 / `@implementation` 末尾） |
| 位置序 | category 声明(56) < `DHLockJSONPostRequest`(63) < `DHLockApplyJSONAndComplete`(72) < `@implementation`(80) |

---

## 三、语义等价性核对

| 项 | 收口前 | 收口后 | 等价性 |
|---|---|---|---|
| 主站请求 URL | `self.apiURL`（`NSURL*` property） | 实参 `self.apiURL` | ✓ 同一对象 |
| 备用请求 URL | 形参 `url`（`NSURL*`） | 实参 `url` | ✓ |
| 请求方法 / 体 / 头 | `POST` / `data` / `application/json` | helper 内 `POST` / `body`（实参 `data`）/ `application/json` | ✓ 逐字符同（`body` 与 `data` 仅参数名不同） |
| `req` 返回后用法 | `dataTaskWithRequest:req`、`req.URL`（主站回退判断） | 未变 | ✓ |
| 尾段三行 | `applyResponse` → 取 `s.blocking` 决策 → 非空回调 `completion(d, json, nil)` | helper 内逐字相同 | ✓ |
| 主站 `backupURL` 回退 | `[s.backupURL isEqual:req.URL]` 判同 → `sendHeartbeatToURL:s.backupURL body:data completion:completion` | 未动（仍在 `code != 200` 之前） | ✓ |
| 主站状态码校验 | `code != 200 \|\| ![json isKindOfClass:NSDictionary]` → `completion(Unknown, nil, err ?: NSError(domain:"dhlock", code:code))` | 未动 | ✓ |
| 备用回调类型校验 | `![json isKindOfClass:NSDictionary]` → `completion(Unknown, nil, err)` | 未动 | ✓ |
| `@end` 数量 | 2（类扩展 + `@implementation`） | 3（多出 private category） | ✓ 仅新增声明 |
| `applyResponse:` 方法体 | 原 206 行起 28 行 | 行 224 起，未动 | ✓ |

---

## 四、测试对拍（`tests/test_dhl_lock_heartbeat_helpers.py`，51 断言）

1. **helper 形态**：`func_full(src, "static NSMutableURLRequest* DHLockJSONPostRequest(NSURL* url, NSData* body)")` 存在；体内含 `requestWithURL:url` / `req.HTTPMethod = @"POST";` / `req.HTTPBody = body;` / Content-Type 行 / `return req;`；`return` 恰 1 处、体内 `NSMutableURLRequest*` 恰 1 处。`func_full(src, "static void DHLockApplyJSONAndComplete(DHLockHeartbeatDelegate* s, NSDictionary* json,")` 存在；体内含 `[s applyResponse:json];` / 决策行 / `if (completion) completion(d, json, nil);`；`applyResponse` 1 处、`completion(` 1 处。
2. **调用点**：`NSMutableURLRequest* req = DHLockJSONPostRequest(self.apiURL, data);` 与 `NSMutableURLRequest* req = DHLockJSONPostRequest(url, data);` 各 1 处；`DHLockApplyJSONAndComplete(s, json, completion);` 2 处；`func_full` 抓 `sendHeartbeatWithCompletion:` 方法体验证两个 helper 都在体内，且 `backupURL` 在 `code != 200` 之前、尾段恰 1 处；`sendHeartbeatToURL:` 方法体内尾段恰 1 处、无自我递归。
3. **计数**：见 §2.4 表全部断言（原字面量清零、helper 内各 1、调用各 3、未动面数值不变）。
4. **位置序**：category 声明 < helper1 < helper2 < `@implementation`；`applyResponse:` 前置声明在 helper2 之前。
5. **文本重建等价**：helper1 体内（去 `{`/`}`）把 `url`→`self.apiURL`、`body`→`data`、删 `return req;` 后与《原始四行》逐行 strip 比较相等；helper2 体内与《原始三行》逐行 strip 比较相等。
6. **git HEAD 对拍**：`git show HEAD:src/lock/DHLockHeartbeat.m` 里主站四行 1 处、备用四行 1 处、尾段三行 2 处；当前版本这三块 0 处；HEAD 不含 `DHLockJSONPostRequest`。

实测输出：

```
[test_dhl_lock_heartbeat_helpers] checks=51 fails=0
```

---

## 五、踩坑

1. `func_full` 返回的全文含**签名行**，所以 `h_post.count("NSMutableURLRequest*")` 是 2（签名 + 体内声明）——要按体内计数。
2. 文本重建必须先把 `{` 之后取体、再 `rsplit("}", 1)[0]` 去掉结尾 `}`，否则多一行 `}` 导致比较失败。
3. ObjC 字符串里含 `//`（`https://swotzz.cn/…`），本文件测试**不能**用 `strip_comments`，计数一律用原文 + 精确字面量。

---

## 六、未改项与遗留

- `include/lock/DHLockHeartbeat.h` 未动。
- `- (void)applyResponse:(NSDictionary*)json` 方法体（行 224 起）未动。
- `presentBlockingAlertWithTitle:message:`、`terminateProcess`、`scheduleRetry`、`start`、`recordFirstLaunchIfNeeded`、`heartbeatPayload` 未动。
- `URLSession:didReceiveChallenge:` / `URLSession:task:willPerformHTTPRedirection:…` 未动。
- `DHLockLoadDeviceIdFromKeychain` 的 keychain query/add 两个字典形态不同（query 4 键 vs add 5 键），未收口（不可合）。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_dhl_lock_heartbeat_helpers.py
git diff --stat
# 全量回归
for f in tests/test_*.py; do out=$(timeout 180 python3 "$f" 2>&1 | tail -1); rc=$?; echo "$(basename $f) rc=$rc :: $out"; done
```
