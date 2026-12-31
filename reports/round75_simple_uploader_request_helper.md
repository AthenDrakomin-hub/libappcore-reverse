# 第 75 轮：SimpleUploader 上传请求构造收口（requestForUploadType:）

- 日期：2026-12-31
- 目标文件：`src/upload/SimpleUploader.m`（125 → 134 行；新增私有类扩展 5 行（注释 2 + 声明 3），新增 helper 实现 6 行（注释 1 + 方法 5），两处 3 行块 → 各 1 行（-4），净 +9）
- 新增测试：`tests/test_simple_uploader_request_helper.py`（45 断言，全绿）
- 基线 commit：`faa7e6f`（第 74 轮）
- 依赖：无新增（.m 为 Objective-C，依赖 Foundation/UIKit，Linux 不可编译 → 源码静态对拍 + 文本重建等价 + git 基线对拍）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `- (void)uploadFile:(NSString*)filePath withType:(NSString*)type` | `NSURL* url = [NSURL URLWithString:[NSString stringWithFormat:@"upload/%@", type] relativeToURL:_baseURL]; NSMutableURLRequest* req = [self requestWithURL:url];`（3 行） | `NSMutableURLRequest* req = [self requestForUploadType:type];`（1 行） |
| `- (void)uploadData:(NSData*)data withName:(NSString*)name type:(NSString*)type` | 同上 3 行 | `NSMutableURLRequest* req = [self requestForUploadType:type];`（1 行） |
| 新增 | — | 私有类扩展 `@interface SimpleUploader ()` + `- (NSMutableURLRequest*)requestForUploadType:(NSString*)type` |

收口后全文件 `upload/%@` 与 `[self requestWithURL:url]` **各只剩 helper 内 1 处**。

---

## 二、改动明细

### 2.1 私有类扩展（`#import "upload/SimpleUploader.h"` 之后、`@implementation` 之前，行 5-9）

```objc
// 私有方法：按上传类型拼 URL 并构造 POST 请求（uploadFile:withType: 与
// uploadData:withName:type: 共用，两处原为逐字同形的 3 行）
@interface SimpleUploader ()
- (NSMutableURLRequest*)requestForUploadType:(NSString*)type;
@end
```

### 2.2 helper 实现（`uploadData:withName:type:` 之后、`requestWithURL:` 之前，行 116-121）

```objc
// 上传请求构造：按 type 拼 `upload/<type>`（相对 _baseURL）再走 requestWithURL:
- (NSMutableURLRequest*)requestForUploadType:(NSString*)type {
    NSURL* url = [NSURL URLWithString:[NSString stringWithFormat:@"upload/%@", type]
                        relativeToURL:_baseURL];
    return [self requestWithURL:url];
}
```

- 形参 `type`（与两处调用点同名）；`_baseURL` 为实例属性（经 self 隐式访存，与原名一致）。
- 体内前两行与原始块前两行逐字同形（仅缩进少 4 格），第三行由 `NSMutableURLRequest* req = [self requestWithURL:url];` 变成 `return [self requestWithURL:url];`（返回值交给调用点赋给 `req`）。
- 声明在类扩展中（不写头文件），对外接口不变。

### 2.3 两处调用点改写

```objc
- (void)uploadFile:(NSString*)filePath withType:(NSString*)type {
    NSMutableURLRequest* req = [self requestForUploadType:type];

    NSData* fileData = [NSData dataWithContentsOfFile:filePath];
    req.HTTPBody = fileData;
    …
}

- (void)uploadData:(NSData*)data withName:(NSString*)name type:(NSString*)type {
    NSMutableURLRequest* req = [self requestForUploadType:type];
    req.HTTPBody = data;
    …
}
```

---

## 三、行为等价性

| 项 | 收口前 | 收口后 |
|---|---|---|
| URL 拼接 | `[NSURL URLWithString:@"upload/<type>" relativeToURL:_baseURL]` | helper 内同一表达式 |
| 请求构造 | `[self requestWithURL:url]`（POST / 30s / X-OS-Version / X-Bundle-ID / acquisition-id / application/octet-stream） | 同（requestWithURL: 未动） |
| uploadFile 其余 | fileData 读取 / HTTPBody / NSLog / dataTask + error 分支 | 原样保留 |
| uploadData 其余 | HTTPBody = data / dataTask + error 分支 | 原样保留 |
| DGA / init / uploadThumbBatch | generateDomainForYear / currentMonthDomainWithSeed / initWithBaseURL: / initWithDGASeed: / uploadThumbBatch: | 原样保留 |

---

## 四、测试覆盖（`tests/test_simple_uploader_request_helper.py`，45 断言）

1. **私有声明**：`@interface SimpleUploader ()` 存在，`requestForUploadType:` 声明在 `@interface…@end` 之间。
2. **helper 形态**：`upload/%@` 拼接、`relativeToURL:_baseURL`、`return [self requestWithURL:url];`、恰 1 个 return、无局部 `req`。
3. **两处调用点**：`uploadFile:withType:` 与 `uploadData:withName:type:` 体内均有 `NSMutableURLRequest* req = [self requestForUploadType:type];`，各自其余语句保留，且体内 `upload/%@` / `requestWithURL:` 清零。
4. **计数与未动面**：`requestForUploadType` 4（1 声明 + 1 定义 + 2 调用）、`[self requestForUploadType:type]` 2、`upload/%@` 1、`[self requestWithURL:url]` 1；requestWithURL: 的 POST / 超时 / 三个自定义头 / octet-stream、`generateDomainForYear` 2、`currentMonthDomainWithSeed` 2、`initWithBaseURL:` 2、`initWithDGASeed:` 1、`uploadThumbBatch:` 1 全部保留。
5. **位置序**：`@interface SimpleUploader ()` < `@implementation SimpleUploader` < `uploadFile:withType:` < `uploadData:withName:type:` < `requestForUploadType:` 实现 < `requestWithURL:` 实现。
6. **文本重建等价 + 基线对拍**：helper 体内 `return [self requestWithURL:url];` 换回赋值形态后与原始 3 行逐行相等；基线 `faa7e6f` 里原 3 行块 2 处、`upload/%@` 2 处、`[self requestWithURL:url]` 2 处、无私有方法名、无类扩展；当前版本原块 0 处。

---

## 五、复现命令

```bash
python3 tests/test_simple_uploader_request_helper.py   # [test_simple_uploader_request_helper] checks=45 fails=0
for f in tests/test_*.py; do python3 "$f" >/dev/null || echo "FAIL $f"; done
```

---

## 六、未动面 / 回滚

- 未动：`initWithBaseURL:` / `initWithDGASeed:`、DGA 两组方法、`uploadThumbBatch:`、`requestWithURL:` 全部请求头、两处 dataTask 回调。
- 回滚：`git revert <本轮 commit>` 即可恢复两处内联 3 行块。
