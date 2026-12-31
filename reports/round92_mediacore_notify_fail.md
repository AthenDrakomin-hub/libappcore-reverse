# 第 92 轮：MediaCore.m PCWebNav 失败通知体收口（PCWebNavNotifyFail）

- 日期：2026-12-31
- 目标文件：`src/sample/MediaCore.m`（302 → 306 行；`git diff --stat`：8 insertions / 4 deletions）
- 新增测试：`tests/test_mediacore_notify_fail.py`（146 断言，全绿）
- 基线 commit：`c169c99`（第 91 轮）
- 依赖：无新增（UIKit / WebKit / QuartzCore / Foundation；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag)`（置于 `kPCSplashTapThreshold` 之后、`#pragma mark - PCLoadingRing` 之前） |
| `-webView:didFailNavigation:withError:` | `if (self.onFail) self.onFail(error);` / `NSLog(@"[PCWebNav] didFailNavigation: %@", error);` | `PCWebNavNotifyFail(self, error, @"didFailNavigation");` |
| `-webView:didFailProvisionalNavigation:withError:` | `if (self.onFail) self.onFail(error);` / `NSLog(@"[PCWebNav] didFailProvisionalNavigation: %@", error);` | `PCWebNavNotifyFail(self, error, @"didFailProvisionalNavigation");` |

收口后剥注释计数：`if (self.onFail) self.onFail(error);` **2 → 0**、`if (nav.onFail) nav.onFail(error);` **0 → 1**、`NSLog(@"[PCWebNav] didFailNavigation: %@", error);` **1 → 0**、`NSLog(@"[PCWebNav] didFailProvisionalNavigation: %@", error);` **1 → 0**、`NSLog(@"[PCWebNav] %@: %@", tag, error);` **0 → 1**、`PCWebNavNotifyFail(` **0 → 3**（1 定义 + 2 调用）、`NSLog(@"` **4 → 3**。

**语义等价关键**：
1. 回调顺序保持「先 `onFail(error)`、后 `NSLog`」；
2. `onFail` 为 nil 时只打日志、不回调（原 `if (self.onFail)` 判空语义一致）；
3. 日志文本逐字等价：原 `NSLog(@"[PCWebNav] <标签>: %@", error)` → 新 `NSLog(@"[PCWebNav] %@: %@", tag, error)` 传入 `@"<标签>"`，输出完全一致；
4. `didFinishNavigation:`（`onFinish` 成功回调，无 error）形态不同，未动。

---

## 二、改动明细

### 2.1 新增 helper（行 11-15，`kPCSplashTapThreshold` 之后、`#pragma mark - PCLoadingRing` 之前）

```objc
// 第 92 轮：didFailNavigation: 与 didFailProvisionalNavigation: 的失败通知体收口（差异仅在日志标签）。
static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag) {
    if (nav.onFail) nav.onFail(error);
    NSLog(@"[PCWebNav] %@: %@", tag, error);
}
```

### 2.2 调用点 1（`didFailNavigation:`，行 220-222）

```objc
// - (void)webView:didFailNavigation:withError:  （样本 imp=0x6ed0）
- (void)webView:(WKWebView*)webView didFailNavigation:(WKNavigation*)navigation withError:(NSError*)error {
    PCWebNavNotifyFail(self, error, @"didFailNavigation");
}
```

### 2.3 调用点 2（`didFailProvisionalNavigation:`，行 225-227）

```objc
// - (void)webView:didFailProvisionalNavigation:withError:  （样本 imp=0x6fb0）
- (void)webView:(WKWebView*)webView didFailProvisionalNavigation:(WKNavigation*)navigation withError:(NSError*)error {
    PCWebNavNotifyFail(self, error, @"didFailProvisionalNavigation");
}
```

### 2.4 未动面（逐字保留）

- `PCLoadingRing`：`initWithDiameter:color:` / `startAnimating` / `stopAnimating` / `layoutSubviews`。
- `PCSplashVC`：`viewDidLoad`（含连点 5 次计数 `kPCSplashTapThreshold` / `kPCSplashTapKey`）/ `pc_iconTapped:` / `viewDidAppear:` / 状态栏。
- `PCWebRootVC`：`viewDidLoad` / `loadView` / `webView:didFinishNavigation:` / `decidePolicyForNavigationAction:decisionHandler:`（仅放行 http/https，其它 scheme cancel）/ 代理装配。
- `PCWebNav`：`init` / `webView:didFinishNavigation:`（`onFinish` + `networkActivityIndicatorVisible = NO`）/ `webView:decidePolicyForNavigationAction:decisionHandler:`。
- `PCHostWindowHider`：`shared` / `pc_iconTapped:` / 窗口隐藏 tag `0x5043`（`kPCWinHiddenTag`）/ 点击手势。
- 文件头注释（`复刻自样本 Frameworks/libMediaCore.dylib（5 个类）`）不变。

---

## 三、计数对拍（剥注释，基线 `c169c99` → 当前）

| 键 | 基线 | 当前 |
|---|---|---|
| `if (self.onFail) self.onFail(error);` | 2 | 0 |
| `if (nav.onFail) nav.onFail(error);` | 0 | 1 |
| `NSLog(@"[PCWebNav] didFailNavigation: %@", error);` | 1 | 0 |
| `NSLog(@"[PCWebNav] didFailProvisionalNavigation: %@", error);` | 1 | 0 |
| `NSLog(@"[PCWebNav] %@: %@", tag, error);` | 0 | 1 |
| `PCWebNavNotifyFail(` | 0 | 3 |
| `PCWebNavNotifyFail(self, error, @"didFailNavigation");` | 0 | 1 |
| `PCWebNavNotifyFail(self, error, @"didFailProvisionalNavigation");` | 0 | 1 |
| `static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag) {` | 0 | 1 |
| `NSString* tag` | 0 | 1 |
| `nav.onFail` | 0 | 2 |
| `@"didFailNavigation"` / `@"didFailProvisionalNavigation"` | 0 / 0 | 1 / 1 |
| `if (self.onFail) self.onFail` | 2 | 0 |
| `didFailNavigation:` / `didFailProvisionalNavigation:` | 2 / 2 | 1 / 1 |
| `didFinishNavigation:` / `decidePolicyForNavigationAction:` | 1 / 1 | 1 / 1 |
| `if (self.onFinish) self.onFinish();` | 1 | 1 |
| `NSLog(@"` | 4 | 3 |
| `@implementation` / `@end` / `#pragma mark - ` | 5 / 7 / 5 | 5 / 7 / 5 |
| `viewDidLoad` / `dispatch_once` / `dispatch_async(dispatch_get_main_queue(), ^{` | 4 / 2 / 2 | 4 / 2 / 2 |
| `pc_iconTapped:` | 2 | 2 |
| `kPCSplashTapThreshold` / `kPCSplashTapKey` / `kPCWinHiddenTag` | 3 / 2 / 2 | 3 / 2 / 2 |
| `if (!window) return NO;` / `if (!self.webView) {` | 2 / 1 | 2 / 1 |
| `onFail` / `onFinish` | 4 / 2 | 2 / 2 |
| `NSNotificationCenter` / `self.view addSubview:` | 1 / 3 | 1 / 3 |
| `CABasicAnimation` / `CAShapeLayer` / `UIBezierPath` | 2 / 1 / 3 | 2 / 1 / 3 |
| `PCWebNav` / `PCSplashVC` / `PCWebRootVC` / `PCHostWindowHider` / `PCLoadingRing` | 4 / 3 / 3 / 5 / 3 | 7 / 3 / 3 / 5 / 3 |
| `initWithStyle` / `initWithFrame` / `shared` | 1 / 3 / 3 | 1 / 3 / 3 |
| `setNeedsStatusBarAppearanceUpdate` / `webView:` | 1 / 4 | 1 / 4 |
| 行数 | 302 | 306 |

---

## 四、测试与验证

### 4.1 `tests/test_mediacore_notify_fail.py`（146 断言）

1. **helper 形态**：签名 `static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag)`；体内 2 行归一化逐行一致；恰 1 个 `if (`、恰 1 处 `NSLog(`；`nav.onFail(error)` 在 `NSLog(` 之前（回调先于日志）；含 `if (nav.onFail)` 判空；格式串 `@"[PCWebNav] %@: %@"` 且实参 `tag, error`；file-local `static`。
2. **位置序**：`kPCSplashTapThreshold < helper < #pragma mark - PCLoadingRing < @implementation PCLoadingRing < @implementation PCWebNav < didFinishNavigation < didFailNavigation < didFailProvisionalNavigation < decidePolicyForNavigationAction`。
3. **两处调用点**：整行逐字（缩进 4）各 1 处；两方法体归一化后只含一行调用；旧回调行与旧日志行清零；`didFinishNavigation:` 保留 `if (self.onFinish) self.onFinish();` 且体内不含 `PCWebNavNotifyFail`（成功回调语义不同，未误改）。
4. **计数对拍**：50 项（见第三节），基线与当前双对拍。
5. **文本重建等价**：删 helper 注释+定义、两处调用行换回基线旧 2 行后，与基线全文逐字相等（证明除 helper 与两处调用点外零改动）。
6. **git 基线**：`c169c99:src/sample/MediaCore.m` 不含 `PCWebNavNotifyFail`、恰 2 处旧 onFail 回调行、行数 302；当前 306。
7. **g++ 探针**（`.slb-scratch/mediacore_notify_fail_probe.cpp`，`g++ -std=c++11 -O0` 真编译真跑）：
   - helper 原文映射成 C++：`PCWebNav*`→`NavStub*` / `NSError*`→`const void*` / `NSString*`→`const char*` / `nav.onFail`→`nav->onFail` / `NSLog`→`printf`；
   - case1（onFail 非空，两次调用）：回调恰 2 次、最后一次 error 指针为 `E2`；
   - case2（onFail 为空）：0 回调、不崩、仍打日志；
   - case3 / case3b（与基线逐字语义参考实现 `ref` 对拍）：回调次数一致且为 1、error 指针一致、stdout 段逐字一致；
   - case4 / case4b（onFail 为空时 ref 与 new）：均 0 回调、stdout 段逐字一致、无 `CB:` 行；
   - 顺序断言：`CB:0x11223344` 行先于 `[PCWebNav] didFailNavigation: 0x11223344` 行；
   - 输出含 `[PCWebNav] didFailNavigation: 0x11223344` 与 `[PCWebNav] didFailProvisionalNavigation: 0x55667788`；探针以 `mediacore_notify_fail_probe OK` 收尾。

### 4.2 运行命令

```bash
python3 tests/test_mediacore_notify_fail.py
# [test_mediacore_notify_fail] checks=146 fails=0

# 全量回归（54 个 tests/test_*.py）
for f in tests/test_*.py; do python3 "$f" >/dev/null || echo "FAILED $f"; done
```

---

## 五、下一轮候选

- `src/acquisition/MetadataServer.m`（170 行，未覆盖）：`identifierForVendor` UUID 串两处同形（行 32 与 38）。
- `src/common/ThreatIndicators.m`（125 行，未覆盖）：4 处 `static dispatch_once_t once; dispatch_once(&once, ^{ ... });`。
- `src/sample/MediaCore.m`：`PCSplashVC -viewDidLoad` 与 `PCWebRootVC -viewDidLoad` 内 `super viewDidLoad` 开头段。
- `src/sample/MediaBridge.m`（204 行，未覆盖）/ `src/sample/ImgCache.m`（173 行，未覆盖）/ `src/telemetry/MediaSyncClient.m`（238 行，未覆盖）。
