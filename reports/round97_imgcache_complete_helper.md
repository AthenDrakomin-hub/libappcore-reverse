# 第 97 轮：ImgCache.m completion 判空回调收口（ICComplete）

- 日期：2026-12-31
- 目标文件：`src/sample/ImgCache.m`（173 → 179 行；`git diff --stat`：8 insertions / 2 deletions）
- 新增测试：`tests/test_imgcache_complete_helper.py`（176 断言，全绿）
- 基线 commit：`8b70e90`（第 96 轮）
- 依赖：无新增（Photos / ImageIO / CoreGraphics / CommonCrypto / UIKit；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static void ICComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*), NSArray<NSDictionary*>* items, NSError* error)`（置于 `#import <UIKit/UIKit.h>` 之后、`@interface ImgCache ()` 之前，签名跨两行） |
| `exportThumbnailsToDir:` 失败路径（outDir 为空） | `if (completion) completion(@[], [NSError errorWithDomain:@"ImgCache" code:1 userInfo:@{@"reason": @"invalid outDir"}]);` | `ICComplete(completion, @[], [NSError errorWithDomain:@"ImgCache" code:1 userInfo:@{@"reason": @"invalid outDir"}]);` |
| `exportThumbnailsToDir:` 完成路径（main queue 回调） | `if (completion) completion(items, nil);` | `ICComplete(completion, items, nil);` |

收口后剥注释计数：`if (completion) completion(` **3 → 2**（helper 内 1 + `requestAuthorization:` 的 `PHAuthorizationStatus` 回调 1，后者签名不同、原样保留）、`if (completion)` **3 → 2**、`if (completion) completion(items, nil);` **1 → 0**、`if (completion) completion(@[], ...` **1 → 0**、`if (completion) completion(items, error);` **0 → 1**、`ICComplete(` **0 → 3**（1 定义 + 2 调用）、`ICComplete(completion, ` **0 → 2**、`static void ICComplete(` **0 → 1**。

**语义等价关键**：
1. `if (completion)` 判空从 `exportThumbnailsToDir:` 内 2 处收敛到 helper 内 1 处，completion 为 nil 时不回调、不崩；
2. 参数顺序 `(items, error)` 原样透传：失败路径 `(@[], NSError)`、完成路径 `(items, nil)`；
3. 失败路径 NSError 构造两行（`code:1` + 对齐的 `userInfo:@{@"reason": @"invalid outDir"}`）逐字保留；
4. `if (outDir.length == 0) { ... return; }` 早退结构不变；
5. `dispatch_async(dispatch_get_main_queue(), ^{ ... });` 与后台队列 `dispatch_async(dispatch_get_global_queue(QOS_CLASS_BACKGROUND, 0), ^{ ... });` 外层结构不变；
6. `requestAuthorization:` 的 `if (completion) completion(status);` 属 `(PHAuthorizationStatus)` 签名，与本次收口无关，逐字保留。

---

## 二、改动明细

### 2.1 新增 helper（`#import <UIKit/UIKit.h>` 之后、`@interface ImgCache ()` 之前）

```objc
// 第 97 轮：exportThumbnailsToDir: 内 2 处 completion 判空回调收口（失败 / 完成路径统一走此函数）。
static void ICComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),
                       NSArray<NSDictionary*>* items, NSError* error) {
    if (completion) completion(items, error);
}
```

### 2.2 调用点 1（失败路径，outDir 为空早退）

```objc
    if (outDir.length == 0) {
        ICComplete(completion, @[], [NSError errorWithDomain:@"ImgCache" code:1
                                                        userInfo:@{@"reason": @"invalid outDir"}]);
        return;
    }
```

### 2.3 调用点 2（完成路径，main queue dispatch_async）

```objc
        dispatch_async(dispatch_get_main_queue(), ^{
            ICComplete(completion, items, nil);
        });
```

### 2.4 未动面（逐字保留）
- `+shared`（dispatch_once 单例）/ `-init`（`PHCachingImageManager`）/ `-authorizationStatus`（`PHAccessLevelReadWrite`）/ `-requestAuthorization:`（`PHAuthorizationStatus` 回调判空保留）；
- `-fetchAssetsWithLimit:`（`creationDate` 倒序 + `fetchLimit` + `fetchAssetsWithMediaType:PHAssetMediaTypeImage` + `enumerateObjectsUsingBlock:`）；
- `-imageDataForAsset:`（`dispatch_semaphore` 30 秒超时等待 + `PHImageRequestOptions` 三项设置 + `requestImageDataAndOrientationForAsset:`）；
- `+thumbnailDataFromImageData:maxPixel:`（`CGImageSourceCreateWithData` / 三键选项 / `public.jpeg` / `CGImageDestination*` 生命周期 / `maxPixel > 0 ? maxPixel : 320`）；
- `-thumbnailDataForAsset:maxPixel:`；`+sha256Hex:`（`CC_SHA256` + `CC_SHA256_DIGEST_LENGTH` 循环 `%02x`）；
- `-exportThumbnailsToDir:` 其余逻辑：`NSFileManager defaultManager` / `beginBackgroundTaskWithName:@"ImgCacheExport"` + `expirationHandler` / `@autoreleasepool` / `Media%lu.jpg` 命名 / `[thumb writeToFile:path atomically:YES]` / 四字段字典（`localIdentifier` / `path` / `size` / `sha256`）/ `if (bg != UIBackgroundTaskInvalid) [app endBackgroundTask:bg];`；
- `#pragma mark - sandbox extension` 段的 `consumeSandboxExtensionForPath:` / `releaseSandboxExtension:`。

---

## 三、测试对拍（`tests/test_imgcache_complete_helper.py`，176 断言）

1. **helper 形态**：第一行 `static void ICComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),` 逐字、第二行 23 空格缩进 `                       NSArray<NSDictionary*>* items, NSError* error) {` 逐字、体内归一化恰 1 行 `if (completion) completion(items, error);`、定义恰 1 处。
2. **位置序**：`#import <UIKit/UIKit.h> < ICComplete < @interface ImgCache () < @implementation ImgCache < + (instancetype)shared < - (PHAuthorizationStatus)authorizationStatus < - (void)requestAuthorization: < - (NSData*)imageDataForAsset: < - (void)exportThumbnailsToDir:`（`@implementation ImgCache` 锚点带换行，避免误命中接口行）。
3. **调用点**：`        ICComplete(completion, @[], [NSError errorWithDomain:@"ImgCache" code:1` 整行（缩进 8）恰 1 处、`            ICComplete(completion, items, nil);` 整行（缩进 12）恰 1 处；旧 `if (completion) completion(...` 两行整行清零；NSError 构造第二行 `userInfo` 对齐行恰 1 处；`requestAuthorization:` 的 `        if (completion) completion(status);` 整行恰 1 处；`exportThumbnailsToDir:` 体内 `if (completion) completion(` 清零、`ICComplete(completion, ` 恰 2 处；保留 `dispatch_async(dispatch_get_main_queue(), ^{` / `if (outDir.length == 0) {` / `dispatch_async(dispatch_get_global_queue(QOS_CLASS_BACKGROUND, 0), ^{` / `if (bg != UIBackgroundTaskInvalid) [app endBackgroundTask:bg];`；`requestAuthorization:` 体内保留 1 处 `if (completion) completion(status);` 与 `PHAccessLevelReadWrite`。
4. **66 项计数双对拍**（剥注释，基线 `8b70e90` vs 当前）：
   - 变化项：`if (completion) completion(` 3→2、`if (completion)` 3→2、`if (completion) completion(items, nil);` 1→0、`if (completion) completion(@[], ...` 1→0、`if (completion) completion(items, error);` 0→1、`ICComplete(` 0→3、`ICComplete(completion, ` 0→2、`static void ICComplete(` 0→1、`static void ` 0→1、`ICComplete(completion, items, nil);` 0→1、`ICComplete(completion, @[], [NSError errorWithDomain:@"ImgCache" code:1` 0→1、`void (^completion)(NSArray<NSDictionary*>*, NSError*)` 0→1、`(NSArray<NSDictionary*>*, NSError*)` 1→2；
   - 不变项：`if (completion) completion(status);` 1→1、`[NSError errorWithDomain:@"ImgCache" code:1` 1→1、`userInfo:@{@"reason": @"invalid outDir"}]);` 1→1、`exportThumbnailsToDir:` 1→1、`dispatch_async(` 2→2、`@interface ImgCache ()` 1→1、`@implementation ImgCache` 1→1、`@interface` 1→1、`@implementation` 1→1、`@end` 2→2、`dispatch_once` 2→2、`+ (instancetype)shared` / `- (instancetype)init` / `- (PHAuthorizationStatus)authorizationStatus` / `- (void)requestAuthorization:` / `- (NSArray<PHAsset*>*)fetchAssetsWithLimit:` / `- (NSData*)imageDataForAsset:` / `+ (NSData*)thumbnailDataFromImageData:` / `+ (NSString*)sha256Hex:` / `- (void)exportThumbnailsToDir:` / `- (uint64_t)consumeSandboxExtensionForPath:` / `- (void)releaseSandboxExtension:` 各 1→1、`thumbnailDataForAsset:` 2→2、`dispatch_semaphore_create` 1→1、`dispatch_semaphore_wait` 1→1、`CC_SHA256(` 1→1、`CC_SHA256_DIGEST_LENGTH` 3→3、`CGImageSourceCreateWithData` 1→1、`CGImageDestinationCreateWithData` 1→1、`CGImageDestinationFinalize` 1→1、`PHImageManager defaultManager` 1→1、`PHAsset fetchAssetsWithMediaType` 1→1、`kCGImageSourceCreateThumbnailFromImageAlways` / `kCGImageSourceCreateThumbnailWithTransform` / `kCGImageSourceThumbnailMaxPixelSize` 各 1→1、`if (outDir.length == 0)` 1→1、`if (!asset) return nil;` 1→1、`if (data.length == 0) return nil;` 1→1、`if (!src) return nil;` 1→1、`if (!thumb) return nil;` 1→1、`return out.length > 0 ? out : nil;` 1→1、`UIApplication sharedApplication` 1→1、`beginBackgroundTaskWithName` 1→1、`endBackgroundTask` 2→2、`UIBackgroundTaskInvalid` 2→2、`@autoreleasepool` 1→1、`localIdentifier` 2→2、`sha256Hex:thumb` 1→1、`@"Media%lu.jpg"` 1→1、`#pragma mark - sandbox extension` 1→1、`@property (nonatomic, strong) PHCachingImageManager` 1→1。
5. **文本重建等价**：删 helper 注释+定义（从 `// 第 97 轮：exportThumbnailsToDir:` 起至 `ICComplete` 定义结束）、把 2 处 `ICComplete(...)` 换回基线旧行 → 重建文本与 `8b70e90` 全文逐字相等。
6. **git 基线 / 行数**：`8b70e90:src/sample/ImgCache.m` 173 行、无 `ICComplete`、旧 `if (completion) completion(` 3 处；当前 179 行。
7. **Linux g++ 探针（`.slb-scratch/imgcache_complete_probe.cpp`）**：抽 helper 原文映射成 C++（block 形参 → `typedef void (*CompletionFn)(const void*, const void*)`；`NSArray<NSDictionary*>*` / `NSError*` → `const void*`），`g++ -std=c++11 -O0` 真编译真跑：
   - completion 非空 2 组参数（对应源码 2 处调用：失败路径 `(kEmpty, kErr)`、完成路径 `(kItem, nullptr)`），逐组断言回调恰 1 次且 items / error 指针全量一致，stdout 打印 `case1 cb=1 items=1 error=1` / `case2 cb=1 items=1 error=1`；
   - completion 为空（两次调用不崩、0 回调）；
   - 与基线内联语义参考实现 `ICCompleteRef` 在 2 组调用后的终态（cb / items / error）逐项一致；
   - 探针以 `imgcache_complete_probe OK` 收尾，`checks=176 fails=0`。

跑法：`python3 tests/test_imgcache_complete_helper.py`。

---

## 四、失败分支与判定

| 现象 | 判定 | 处置 |
|---|---|---|
| `if (completion) completion(` 计数对不上 3→2 | 文件内有 3 处该前缀（行 35 是 `PHAuthorizationStatus` 回调、行 116 / 153 才是 `(NSArray*, NSError*)` 签名） | 只收口 `exportThumbnailsToDir:` 内 2 处；`requestAuthorization:` 的 1 处原样保留并在断言中钉死 |
| 文本重建不相等 | helper 删除边界或调用行不整行 | 删除边界取 `// 第 97 轮：exportThumbnailsToDir:` 起至 `ICComplete` 定义结束，两处调用整行回代（缩进 8 / 12） |
| 探针 `case2` 打印不符 | 完成路径 `(items, nil)` 的 error 必须为 `nullptr` | 断言 `g_error == nullptr` 并输出 `error=1`；打印格式与第 96 轮一致 |

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_imgcache_complete_helper.py
git --no-pager diff --stat
git --no-pager diff src/sample/ImgCache.m
./.slb-scratch/imgcache_complete_probe
```
