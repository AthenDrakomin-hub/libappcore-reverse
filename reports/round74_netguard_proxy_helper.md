# 第 74 轮：NetGuard 代理字典注入收口（NGApplyProxyDictionary）

- 日期：2026-12-31
- 目标文件：`src/sample/NetGuard.m`（590 → 589 行；新增 12 行（helper + 注释），两处 6 行 if 块 → 各 1 行（-12），净 -1）
- 新增测试：`tests/test_netguard_proxy_helper.py`（49 断言，全绿）
- 基线 commit：`7d0c003`（第 73 轮）
- 依赖：无新增（.m 为 Objective-C，依赖 Foundation/UIKit/CFNetwork/objc runtime，Linux 不可编译 → 源码静态对拍 + 文本重建等价 + git 基线对拍）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `+ (NSURLSessionConfiguration*)ng_configurationWithProxy` | `if (g.proxyHost.length > 0 && g.proxyPort > 0) { cfg.connectionProxyDictionary = @{…4 键…}; }`（6 行） | `NGApplyProxyDictionary(g, cfg);`（1 行） |
| `+ (NSURLSessionConfiguration*)ng_applyProxyToConfiguration:(NSURLSessionConfiguration*)cfg` | 同上 6 行 | `NGApplyProxyDictionary(g, cfg);`（1 行） |
| 新增 | — | `static void NGApplyProxyDictionary(NRNetGuard* g, NSURLSessionConfiguration* cfg)` |

收口后 `kCFStreamPropertyHTTPProxyHost` / `HTTPProxyPort` / `HTTPSProxyHost` / `HTTPSProxyPort` 与 `connectionProxyDictionary` **各只剩 helper 内 1 处**，`if (g.proxyHost.length > 0 && g.proxyPort > 0) {` 计数 1。

---

## 二、改动明细

### 2.1 新增 helper（`NGRewriteURL` 之后、`@interface NRNetGuard ()` 之前，行 84-96）

```objc
// 把共享单例上的代理配置写进 configuration（ng_configurationWithProxy 与
// ng_applyProxyToConfiguration 共用，两处原为逐字同形的 6 行 if 块）
static void NGApplyProxyDictionary(NRNetGuard* g, NSURLSessionConfiguration* cfg) {
    if (g.proxyHost.length > 0 && g.proxyPort > 0) {
        cfg.connectionProxyDictionary = @{
            (__bridge NSString*)kCFStreamPropertyHTTPProxyHost: g.proxyHost,
            (__bridge NSString*)kCFStreamPropertyHTTPProxyPort: @(g.proxyPort),
            (__bridge NSString*)kCFStreamPropertyHTTPSProxyHost: g.proxyHost,
            (__bridge NSString*)kCFStreamPropertyHTTPSProxyPort: @(g.proxyPort),
        };
    }
}
```

- 原块在 `print` 前是 `NSURLSessionConfiguration* cfg` 局部变量 + `NRNetGuard* g = [NRNetGuard shared];` 两个已有局部量，helper 把这两个量作为形参，体内 6 行与原始逐行同形（仅缩进不同，norm 后相等）。
- 不引入返回值（原块本身无返回）；`cfg` 为 `nil` 时在 `ng_applyProxyToConfiguration` 里已有 `if (!cfg) return cfg;` 早退，行为不变。
- 文件内 `static`（C 函数），不改头文件、不改对外接口。

### 2.2 两处调用点改写

```objc
// ng_configurationWithProxy（行 211 起）
+ (NSURLSessionConfiguration*)ng_configurationWithProxy {
    NSURLSessionConfiguration* cfg = [NSURLSessionConfiguration defaultSessionConfiguration];
    NRNetGuard* g = [NRNetGuard shared];
    NGApplyProxyDictionary(g, cfg);
    cfg.HTTPAdditionalHeaders = @{ @"User-Agent": [g userAgent] };
    return cfg;
}

// ng_applyProxyToConfiguration:（行 220 起）
+ (NSURLSessionConfiguration*)ng_applyProxyToConfiguration:(NSURLSessionConfiguration*)cfg {
    NRNetGuard* g = [NRNetGuard shared];
    if (!cfg) return cfg;
    NGApplyProxyDictionary(g, cfg);
    NSMutableDictionary* h = [NSMutableDictionary dictionaryWithDictionary:(cfg.HTTPAdditionalHeaders ?: @{})];
    h[@"User-Agent"] = [g userAgent];
    cfg.HTTPAdditionalHeaders = h;
    return cfg;
}
```

---

## 三、行为等价性

| 项 | 收口前 | 收口后 |
|---|---|---|
| 判空条件 | `g.proxyHost.length > 0 && g.proxyPort > 0` | helper 内同一表达式，计数 1 |
| 字典键（HTTP/HTTPS × Host/Port） | 4 键 | 同 4 键，各 1 处 |
| 端口取值 | `@(g.proxyPort)`（boxed int） | 同 |
| 写入时机 | 条件命中才写 `cfg.connectionProxyDictionary` | helper 内同一 `if`，行为同 |
| 其余语句 | defaultSessionConfiguration / shared / UA 设置 / header 合并 / 两处 return cfg | 原样保留 |

---

## 四、测试覆盖（`tests/test_netguard_proxy_helper.py`，49 断言）

1. **helper 形态**：签名存在；if 条件 / connectionProxyDictionary 赋值 / 四键逐字断言；无 `return`；1 个 `if`、1 个字面量字典。
2. **两处调用点**：`ng_configurationWithProxy` 方法体内含 `NGApplyProxyDictionary(g, cfg);`，其余语句（defaultSessionConfiguration / shared / UA 头 / return cfg）保留，体内无 `connectionProxyDictionary` / `kCFStreamProperty` 残留；`ng_applyProxyToConfiguration:` 同理（`if (!cfg) return cfg;`、header 合并、UA、return cfg 保留）。
3. **计数**：`NGApplyProxyDictionary(` 3（1 定义 + 2 调用）；四键各 1；`connectionProxyDictionary` 1；`if (g.proxyHost.length > 0 && g.proxyPort > 0) {` 1；未动面：`@implementation NRNetGuard` 1、`@interface NRNetGuard ()` 1、`[[NRNetGuard class] ng_applyProxyToConfiguration:configuration]` 2、`NGReplaceInstance` / `NGReplaceClass` / `NGRewrite` / `NGRewriteURL` 各 1。
4. **位置序**：`NGApplyProxyDictionary` < `@interface NRNetGuard ()` < `@implementation NRNetGuard` < `ng_configurationWithProxy` < `ng_applyProxyToConfiguration:`。
5. **文本重建等价 + 基线对拍**：helper 体内 8 行（去缩进）与原始 6 行块逐行相等；基线 `7d0c003` 里原块 2 处、`kCFStreamPropertyHTTPProxyHost` 2 处、`connectionProxyDictionary` 2 处、无 helper 名；当前版本原块 1 处。

---

## 五、复现命令

```bash
python3 tests/test_netguard_proxy_helper.py     # [test_netguard_proxy_helper] checks=49 fails=0
for f in tests/test_*.py; do python3 "$f" >/dev/null || echo "FAIL $f"; done   # 全量回归
```

---

## 六、未动面 / 回滚

- 未动：`install` / `uninstall` 的 22 个 swizzle 注册、`NGRewrite` / `NGRewriteURL`、`recordInterceptedRequest`、header 合并逻辑、两处 `ng_applyProxyToConfiguration:configuration` 调用点。
- 回滚：`git revert <本轮 commit>` 即可恢复两处内联 6 行块。
