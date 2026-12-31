# 第 73 轮：NetSession 两处 helper 收口（NRHexString / NRJSONPostRequest）

- 日期：2026-12-31
- 目标文件：`src/sample/NetSession.m`（685 → 693 行；新增 18 行（2 个 helper + 注释），hex 两处各 3 行 → 1 行（-4），JSON POST 两处各 4 行 → 1 行（-6），净 +8）
- 新增测试：`tests/test_netsession_helpers.py`（55 断言，全绿）
- 依赖：无新增（.m 为 Objective-C，依赖 Foundation/WebKit/Security/DeviceCheck/CommonCrypto，Linux 不可编译 → 源码静态对拍 + 文本重建等价 + git HEAD 对拍）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `+ (NSString*)sha256Hex:(NSData*)data` | `digest` + `NSMutableString` + `for (int i = 0; i < 32; i++) [s appendFormat:@"%02x", digest[i]];` + `return s;`（3 行） | `return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);`（1 行） |
| `- (NSString*)buildSignatureForPayload:buildID:` | 同上 3 行（`CCHmac` 生成 digest 后） | `return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);`（1 行） |
| `registerDeviceWithBaseURL:…` | `req = [NSMutableURLRequest requestWithURL:url]` + 3 行（4 行） | `NSMutableURLRequest* req = NRJSONPostRequest(url, body);`（1 行） |
| `uploadFiles:…` 清单 | `mreq = [NSMutableURLRequest requestWithURL:manifestURL]` + 3 行（4 行） | `NSMutableURLRequest* mreq = NRJSONPostRequest(manifestURL, manifestBody);`（1 行） |
| 新增 | — | `static NSString* NRHexString(const unsigned char* bytes, size_t len)` + `static NSMutableURLRequest* NRJSONPostRequest(NSURL* url, NSDictionary* body)` |

收口后全文件 `%02x` / `NSMutableString* s = [NSMutableString stringWithCapacity:` / `[req setValue:@"application/json" …]` **各只剩 helper 内 1 处**，`for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++)` 计数清零；multipart 分支（第三个 POST 构造）**未动**。

---

## 二、改动明细

### 2.1 新增两个 helper（`kNRKeyIDAccount` 之后、`@interface NRNetSession ()` 之前，行 24-40）

```objc
// ============================================================================
// 摘要 → 小写 hex 串（sha256Hex: 与 buildSignatureForPayload: 共用）
// ============================================================================
static NSString* NRHexString(const unsigned char* bytes, size_t len) {
    NSMutableString* s = [NSMutableString stringWithCapacity:len * 2];
    for (size_t i = 0; i < len; i++) [s appendFormat:@"%02x", bytes[i]];
    return s;
}

// JSON POST 请求构造（registerDevice 与 uploadFiles 清单共用）
static NSMutableURLRequest* NRJSONPostRequest(NSURL* url, NSDictionary* body) {
    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];
    req.HTTPMethod = @"POST";
    [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    req.HTTPBody = [NSJSONSerialization dataWithJSONObject:body options:0 error:nil];
    return req;
}
```

- `NRHexString`：容量 `len * 2`（原 `CC_SHA256_DIGEST_LENGTH * 2` = 64）；循环变量 `size_t i`（原 `int i`）对 0..31 结果一致；`[s appendFormat:@"%02x", bytes[i]]` 逐字符同形（小写 hex、两位补零）。
- `NRJSONPostRequest`：四行逐字与原来两处相同（`requestWithURL:` / `POST` / `Content-Type: application/json` / `HTTPBody = [NSJSONSerialization dataWithJSONObject:options:0 error:nil]`），`return req;` 收尾。
- 两个 helper 均为文件内 `static`（C 函数），不改头文件、不改对外接口。

### 2.2 `sha256Hex:` 改写（行 212-216）

```objc
+ (NSString*)sha256Hex:(NSData*)data {
    unsigned char digest[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(data.bytes, (CC_LONG)data.length, digest);
    return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);
}
```

### 2.3 `buildSignatureForPayload:buildID:` 改写（行 228-232 尾段）

```objc
    unsigned char digest[CC_SHA256_DIGEST_LENGTH];
    CCHmac(kCCHmacAlgSHA256, key.bytes, key.length, msg.bytes, msg.length, digest);
    return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);
}
```

### 2.4 `registerDeviceWithBaseURL:…` 改写（行 271-272）

```objc
        NSURL* url = [NSURL URLWithString:@"register" relativeToURL:baseURL];
        NSMutableURLRequest* req = NRJSONPostRequest(url, body);
```

### 2.5 `uploadFiles:…` 清单改写（行 307-309）

```objc
    NSURL* manifestURL = [NSURL URLWithString:@"manifest" relativeToURL:baseURL];
    NSMutableURLRequest* mreq = NRJSONPostRequest(manifestURL, manifestBody);
```

### 2.6 计数与位置表（收口后）

| 计数项 | 值 |
|---|---|
| `NRHexString(` | 3（行 28 定义 + 215 / 232 调用） |
| `NRJSONPostRequest(` | 3（行 35 定义 + 272 / 309 调用） |
| `%02x` | 1（行 30，helper 内） |
| `NSMutableString* s = [NSMutableString stringWithCapacity:` | 1（行 29） |
| `for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++)` | 0 |
| `for (size_t i = 0; i < len; i++)` | 1（行 30） |
| `CC_SHA256(` | 2（`sha256Hex:` 214 + `sha256Raw:` 285） |
| `CCHmac(` | 1（231） |
| `[NSMutableURLRequest requestWithURL:` | 2（36 helper + 333 multipart） |
| `req.HTTPMethod = @"POST";` | 2（37 helper + 334 multipart） |
| `[req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];` | 1（38） |
| `mreq.` | 0（原 4 行全部进 helper） |
| `dataTaskWithRequest:mreq` | 1 |
| `dataTaskWithRequest:req` | 2 |
| `return [NSData dataWithBytes:digest length:sizeof(digest)];` | 1（`sha256Raw:` 未动） |
| `@interface NRNetSession ()` / `@implementation NRNetSession` | 1 / 1 |
| 位置序 | `NRHexString`(28) < `NRJSONPostRequest`(35) < `@interface NRNetSession ()`(42) < `@implementation NRNetSession`(46) |

---

## 三、语义等价性核对

| 项 | 收口前 | 收口后 | 等价性 |
|---|---|---|---|
| sha256Hex 摘要 | `CC_SHA256(data.bytes, (CC_LONG)data.length, digest)` → hex | 摘要计算未动，hex 进 helper | ✓ 同一 digest 数组 |
| buildSignature 摘要 | `CCHmac(kCCHmacAlgSHA256, key…, msg…, digest)` → hex | 摘要计算未动，hex 进 helper | ✓ |
| hex 输出格式 | `%02x` 小写 2 位，32 字节 → 64 字符 | helper 内 `len*2` 容量 + `%02x` | ✓ 逐字符一致 |
| 循环变量类型 | `int i`（0..31） | `size_t i`（0..31） | ✓ 结果相同（32 次迭代） |
| registerDevice 请求 | POST `application/json`，body 为 `body` 字典 JSON | `NRJSONPostRequest(url, body)` | ✓ 同一 URL / 字典 / options:0 / error:nil |
| uploadFiles 清单请求 | POST `application/json`，body 为 `manifestBody` | `NRJSONPostRequest(manifestURL, manifestBody)` | ✓ |
| multipart 逐文件上传 | `req` + `multipart/form-data; boundary=%@` 头 | 未动（第三个 POST 构造） | ✓ |
| `sha256Raw:` | `return [NSData dataWithBytes:digest length:sizeof(digest)];` | 未动 | ✓ |
| 错误码 / URL scheme / error domain | 全文件原样 | 未动 | ✓ |

---

## 四、测试对拍（`tests/test_netsession_helpers.py`，55 断言）

1. **helper 形态**：`func_full(src, "static NSString* NRHexString(const unsigned char* bytes, size_t len)")` 存在，体内含 `stringWithCapacity:len * 2` / `for (size_t i = 0; i < len; i++) [s appendFormat:@"%02x", bytes[i]];` / `return s;`，`return` 恰 1 处、含 `%02x`；`NRJSONPostRequest(NSURL* url, NSDictionary* body)` 存在，体内含 4 行 + `return req;`、`return` 恰 1 处。
2. **调用点**：`body_of(src, "+ (NSString*)sha256Hex:(NSData*)data")` 含 `return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);`、含 `CC_SHA256(...)`、不含 `%02x`；`buildSignatureForPayload:` 同理（含 `CCHmac(...)`）；`registerDevice` 体内含 `NRJSONPostRequest(url, body)`；`uploadFiles` 体内含 `NRJSONPostRequest(manifestURL, manifestBody)`；multipart 的 `[NSMutableURLRequest requestWithURL:url]` / `multipart/form-data; boundary=%@` / `forHTTPHeaderField:@"Content-Type"];` 仍在。
3. **计数**：见 §2.6 表全部断言。
4. **位置序**：`NRHexString` < `NRJSONPostRequest` < `@interface NRNetSession ()` < `@implementation NRNetSession`。
5. **文本重建等价**：NRHexString 体内把 `len`→`CC_SHA256_DIGEST_LENGTH`、`size_t i`→`int i`、`bytes[i]`→`digest[i]` 后与原始三行逐行（strip）相等；NRJSONPostRequest 体内（去 `return req;`）分别重建为 registerDevice 版本（`url`/`body` 同名）与 manifest 版本（`\breq\b`→`mreq`、`requestWithURL:url`→`manifestURL`、`dataWithJSONObject:body`→`manifestBody`）后与原四行逐行相等。
6. **git HEAD 对拍**：`git show HEAD:src/sample/NetSession.m` 里旧 hex 循环 2 处、registerDevice 四行 1 处、manifest 四行 1 处（按行 strip 后比较，规避缩进差异），HEAD 不含 `NRHexString` / `NRJSONPostRequest`；当前版本这三块 0 处。

实测：

```
[test_netsession_helpers] checks=55 fails=0
```

---

## 五、踩坑

1. 文本重建时 `body.replace("req", "mreq")` 会把 `requestWithURL` 误替换为 `mrequestWithURL` —— 必须用 `re.sub(r"\breq\b", "mreq", body)` 只换整词。
2. git HEAD 里的原四行是**带缩进**的（registerDevice 是 8 空格、manifest 是 4 空格），原始常量写的是无缩进版 → 比较前要按 `strip()` 行拼接（`squash()`），否则 `count == 0`。
3. 本文件 ObjC 字符串里含 `//`（URL 常量 `https://…`），不能用 `strip_comments`，计数用原文 + 精确字面量。
4. `[req setValue:...]` 这种含 `[` 的串在 `grep -cF` 里不可靠，测试里用 Python `str.count` 逐字面量核对。

---

## 六、未改项与遗留

- `include/sample/NetSession.h` 未动。
- `sha256Raw:` 未动（返回 NSData，非 hex）。
- keychain 三处字典（query / delete query / attrs）键集合不同（3/3/5 键），不收口。
- `attestKeyWithError:`、`deviceID`、`buildSignatureForPayload:` 前段（key 拼接与 msg 构造）、multipart 上传分支、WebView 桥（`NRBridgeMessageProxy` / `NRWindowAppearanceProxy`）、method swizzle 宏（`NR_SWIZZLE`）未动。
- `dataTaskWithRequest:req` 2 处各自回调逻辑不同，不收口。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_netsession_helpers.py
git diff --stat
# 全量回归
for f in tests/test_*.py; do out=$(timeout 180 python3 "$f" 2>&1 | tail -1); rc=$?; echo "$(basename $f) rc=$rc :: $out"; done
```
