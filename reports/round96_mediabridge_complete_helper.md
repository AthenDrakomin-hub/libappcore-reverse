# 第 96 轮：MediaBridge.m completion 判空回调收口（MBComplete）

- 日期：2026-12-31
- 目标文件：`src/sample/MediaBridge.m`（204 → 210 行；`git diff --stat`：8 insertions / 2 deletions）
- 新增测试：`tests/test_mediabridge_complete_helper.py`（153 断言，全绿）
- 基线 commit：`2ac4155`（第 95 轮）
- 依赖：无新增（Foundation / ImageIO / CoreGraphics / UIKit；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*), NSArray<NSDictionary*>* items, NSError* error)`（置于 `#import <string.h>` 之后、`@interface MediaBridge ()` 之前，签名跨两行） |
| `processDirectory:` 失败路径（参数非法） | `if (completion) completion(@[], [NSError errorWithDomain:@"MediaBridge" code:1 userInfo:@{@"reason": @"invalid args"}]);` | `MBComplete(completion, @[], [NSError errorWithDomain:@"MediaBridge" code:1 userInfo:@{@"reason": @"invalid args"}]);` |
| `processDirectory:` 完成路径（dispatch_group_notify） | `if (completion) completion(items, nil);` | `MBComplete(completion, items, nil);` |

收口后剥注释计数：`if (completion) completion(` **2 → 1**（仅 helper 内）、`if (completion)` **2 → 1**、`completion(@[], ...` 1 → 0、`completion(items, nil);` **1 → 0**、`MBComplete(` **0 → 3**（1 定义 + 2 调用）、`static void MBComplete(` 0 → 1、`MBComplete(completion, ` 0 → 2。

**语义等价关键**：
1. `if (completion)` 判空从 2 处收敛到 helper 内 1 处，completion 为 nil 时不回调、不崩；
2. 参数顺序 `(items, error)` 原样透传：失败路径 `(@[], NSError)`、完成路径 `(items, nil)`；
3. 失败路径 NSError 构造两行（`code:1` + 对齐的 `userInfo:@{@"reason": @"invalid args"}`）逐字保留；
4. `if (dir.length == 0 || outDir.length == 0) { ... return; }` 早退结构不变；
5. `dispatch_group_notify(group, dispatch_get_main_queue(), ^{ ... });` 外层结构不变。

---

## 二、改动明细

### 2.1 新增 helper（`#import <string.h>` 之后、`@interface MediaBridge ()` 之前）

```objc
// 第 96 轮：processDirectory: 内 2 处 completion 判空回调收口（失败 / 完成路径统一走此函数）。
static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),
                       NSArray<NSDictionary*>* items, NSError* error) {
    if (completion) completion(items, error);
}
```

### 2.2 调用点 1（失败路径，参数非法早退）

```objc
    if (dir.length == 0 || outDir.length == 0) {
        MBComplete(completion, @[], [NSError errorWithDomain:@"MediaBridge" code:1
                                                        userInfo:@{@"reason": @"invalid args"}]);
        return;
    }
```

### 2.3 调用点 2（完成路径，dispatch_group_notify）

```objc
    dispatch_group_notify(group, dispatch_get_main_queue(), ^{
        MBComplete(completion, items, nil);
    });
```

### 2.4 未动面（逐字保留）
- `+shared`（dispatch_once 单例）/ `-init`（`mediabridge.work` 并发队列）/ `+isAppExtension`（`.appex` 后缀判断）/ `start`（`UIApplicationDidBecomeActiveNotification` 观察者 + weakSelf 判空 `if (!s) return;`）/ `stop`（removeObserver）/ `isRunning` / `sleepSeconds:`；
- `+thumbnailDataFromData:maxPixel:`（ImageIO 三键选项 / `public.jpeg` 目标 / `CGImageDestination*` 生命周期）/ `thumbnailFromImageAtPath:` / `imagePropertiesAtPath:`（width/height）/ `kickBackgroundThumbnailPass`（2 秒延迟 + environmentProbe 日志）；
- `processDirectory:` 其余逻辑：`createDirectoryAtPath` / `contentsOfDirectoryAtPath` / `kExts` 静态数组（`jpg`,`jpeg`,`png`,`heic`,`gif`,`webp`）dispatch_once 初始化 / `NSString* ext = name.pathExtension.lowercaseString;` / `if (![kExts containsObject:ext]) continue;` / `dispatch_group_enter` + `dispatch_async(self.workQueue, ...)` + `@autoreleasepool` + `@synchronized (items)` / `dispatch_group_leave`；
- `environmentProbe`（getuid / dladdr + mprotect `PROT_READ | PROT_WRITE | PROT_EXEC` 检测 / `opendir("/var/jb")` / systemUptime / app_extension 键）。

---

## 三、测试对拍（`tests/test_mediabridge_complete_helper.py`，153 断言）

1. **helper 形态**：第一行 `static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),` 逐字、第二行 23 空格缩进 `                       NSArray<NSDictionary*>* items, NSError* error) {` 逐字、体内归一化恰 1 行 `if (completion) completion(items, error);`、定义恰 1 处。
2. **位置序**：`#import <string.h> < MBComplete < @interface MediaBridge () < @implementation MediaBridge < + (instancetype)shared < + (NSData*)thumbnailDataFromData: < - (void)processDirectory:`（`@implementation MediaBridge` 锚点带换行，避免误命中接口行）。
3. **调用点**：`        MBComplete(completion, @[], [NSError errorWithDomain:@"MediaBridge" code:1` 整行（缩进 8）恰 1 处、`        MBComplete(completion, items, nil);` 整行恰 1 处；旧 `if (completion) completion(...` 两行整行清零；NSError 构造第二行 `userInfo` 对齐行恰 1 处；`processDirectory:` 体内 `if (completion) completion(` 清零、`MBComplete(completion, ` 恰 2 处；保留 `dispatch_group_notify(group, dispatch_get_main_queue(), ^{` / `if (dir.length == 0 || outDir.length == 0) {` / ext 白名单过滤 / `NSString* ext = name.pathExtension.lowercaseString;`；保留 `PROT_READ | PROT_WRITE | PROT_EXEC` / `opendir("/var/jb")` / `UIApplicationDidBecomeActiveNotification` / `kCGImageSourceCreateThumbnailFromImageAlways` / `if (!s) return;`。
4. **56 项计数双对拍**（剥注释，基线 `2ac4155` vs 当前）：
   - 变化项：`if (completion) completion(` 2→1、`if (completion)` 2→1、`if (completion) completion(items, nil);` 1→0、`if (completion) completion(@[], ...` 1→0、`if (completion) completion(items, error);` 0→1、`MBComplete(` 0→3、`MBComplete(completion, ` 0→2、`static void MBComplete(` 0→1、`static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),` 0→1、`void (^completion)(NSArray<NSDictionary*>*, NSError*)` 0→1、`MBComplete(completion, items, nil);` 0→1、`MBComplete(completion, @[], [NSError errorWithDomain:@"MediaBridge" code:1` 0→1、`static void ` 0→1；
   - 不变项：`[NSError errorWithDomain:@"MediaBridge" code:1` 1→1、`userInfo:@{@"reason": @"invalid args"}]);` 1→1、`processDirectory:` 1→1、`dispatch_group_notify` 1→1、`@interface MediaBridge ()` 1→1、`@implementation` 1→1、`@interface` 1→1、`@end` 2→2、`dispatch_once` 4→4、`+ (instancetype)shared` / `- (instancetype)init` / `- (void)start` / `- (void)stop` / `- (BOOL)isRunning` / `+ (BOOL)isAppExtension` / `+ (NSData*)thumbnailDataFromData:` / `- (NSData*)thumbnailFromImageAtPath:` / `- (NSDictionary*)imagePropertiesAtPath:` / `- (void)kickBackgroundThumbnailPass` / `- (NSDictionary*)environmentProbe` / `- (void)sleepSeconds:` 各 1→1、`self.activeObserver` 4→4、`kCGImageSourceCreateThumbnailFromImageAlways` 1→1、`self.workQueue` 2→2、`dispatch_group_enter` / `dispatch_group_leave` / `dispatch_group_create` 各 1→1、`if (dir.length == 0 || outDir.length == 0)` 1→1、`if (!s) return;` 1→1、`weakSelf` 2→2、`NSString* ext = name.pathExtension.lowercaseString;` 1→1、`if (![kExts containsObject:ext]) continue;` 1→1、`UIApplicationDidBecomeActiveNotification` 1→1、`mprotect(` 2→2、`dladdr(` 1→1、`opendir("/var/jb")` 1→1、`systemUptime` 1→1、`removeObserver` 1→1、`addObserverForName` 1→1、`return @{` 5→5、`return out.length > 0 ? out : nil;` 1→1。
5. **文本重建等价**：删 helper 注释+定义（从 `// 第 96 轮：processDirectory:` 起至 `MBComplete` 定义结束）、把 2 处 `MBComplete(...)` 换回基线旧行 → 重建文本与 `2ac4155` 全文逐字相等。
6. **git 基线 / 行数**：`2ac4155:src/sample/MediaBridge.m` 204 行、无 `MBComplete`、旧 `if (completion) completion(` 2 处；当前 210 行。
7. **Linux g++ 探针（`.slb-scratch/mediabridge_complete_probe.cpp`）**：抽 helper 原文映射成 C++（block 形参 → `typedef void (*CompletionFn)(const void*, const void*)`；`NSArray<NSDictionary*>*` / `NSError*` → `const void*`），`g++ -std=c++11 -O0` 真编译真跑：
   - completion 非空 2 组参数（对应源码 2 处调用：失败路径 `(kEmpty, kErr)`、完成路径 `(kItem, nullptr)`），逐组断言回调恰 1 次且 items / error 指针全量一致，stdout 打印 `case1 cb=1 items=1 error=1` / `case2 cb=1 items=1 error=1`；
   - completion 为空（两次调用不崩、0 回调）；
   - 与基线内联语义参考实现 `MBCompleteRef` 在 2 组调用后的终态（cb / items / error）逐项一致；
   - 探针以 `mediabridge_complete_probe OK` 收尾，`checks=153 fails=0`。

跑法：`python3 tests/test_mediabridge_complete_helper.py`。

---

## 四、失败分支与判定

| 现象 | 判定 | 处置 |
|---|---|---|
| 签名第二行缩进对不上 | helper 跨两行、续行 23 空格对齐 | 断言逐行比对 `lines[0]` / `lines[1]`，与写入文本一致 |
| 文本重建不相等 | helper 删除边界或调用行不整行 | 删除边界取 `// 第 96 轮：processDirectory:` 起至 `MBComplete` 定义结束，两处调用整行回代 |

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_mediabridge_complete_helper.py
git --no-pager diff --stat
git --no-pager diff src/sample/MediaBridge.m
```
