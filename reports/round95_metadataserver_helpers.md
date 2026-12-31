# 第 95 轮：MetadataServer.m identifierForVendor 同体与扩展名判定链收口（MetaDeviceVendorUUID / MetaIsImageExt）

- 日期：2026-12-31
- 目标文件：`src/acquisition/MetadataServer.m`（170 → 179 行；`git diff --stat`：13 insertions / 4 deletions）
- 新增测试：`tests/test_metadataserver_helpers.py`（170 断言，全绿）
- 基线 commit：`014c764`（第 94 轮）
- 依赖：无新增（UIKit / Foundation / sysctl / ifaddrs；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper A | — | `static NSString* MetaDeviceVendorUUID(void)`（置于 `#import <arpa/inet.h>` 之后、`@implementation IOSDeviceInfo` 之前） |
| `+ (NSString*)GetSerialNumber` | `return [[[UIDevice currentDevice] identifierForVendor] UUIDString];` | `return MetaDeviceVendorUUID();` |
| `+ (NSString*)GetUDID` | 同上（逐字相同的返回体） | `return MetaDeviceVendorUUID();` |
| 新增 helper B | — | `static BOOL MetaIsImageExt(NSString* ext)`（紧跟 `MetaDeviceVendorUUID` 之后） |
| `- (NSArray*)collectThumbnails:` | `if ([ext isEqualToString:@"jpg"] \|\| [ext isEqualToString:@"jpeg"] \|\| [ext isEqualToString:@"png"] \|\| [ext isEqualToString:@"heic"]) {` | `if (MetaIsImageExt(ext)) {` |

收口后剥注释计数：`return [[[UIDevice currentDevice] identifierForVendor] UUIDString];` **2 → 1**（仅 helper 内）、`return MetaDeviceVendorUUID();` **0 → 2**、`[ext isEqualToString:` **4 → 0**、`isEqualToString` **4 → 0**、`containsObject:` **0 → 1**、`MetaDeviceVendorUUID` **0 → 3**（1 定义 + 2 调用）、`MetaIsImageExt` **0 → 2**（1 定义 + 1 调用）。

**语义等价关键**：
1. `GetSerialNumber` / `GetUDID` 原本就返回同一表达式（`identifierForVendor.UUIDString`），收到 helper 内后两方法返回值逐字一致；
2. `collectThumbnails:` 调用点已先 `[[file pathExtension] lowercaseString]` 小写化，4 个 `isEqualToString:` 与 `NSArray containsObject:` 对 NSString 元素判定等价；
3. 4 项扩展名集合逐字保留：`@"jpg"`, `@"jpeg"`, `@"png"`, `@"heic"`，顺序一致；
4. 其余逻辑（GetDeviceName / GetDeviceType / GetIOSVersion / IsLockscreenOn / AAFrameworkGetKey: / IsSupported / OnNewSession: / CollectMetadata / ThumbCollector）逐字未动。

---

## 二、改动明细

### 2.1 新增 helper（`#import <arpa/inet.h>` 之后、`@implementation IOSDeviceInfo` 之前）

```objc
// 第 95 轮：GetSerialNumber / GetUDID 相同的 identifierForVendor 返回体收口。
static NSString* MetaDeviceVendorUUID(void) {
    return [[[UIDevice currentDevice] identifierForVendor] UUIDString];
}

// 第 95 轮：collectThumbnails: 的图片扩展名判定收口（jpg / jpeg / png / heic）。
static BOOL MetaIsImageExt(NSString* ext) {
    return [@[@"jpg", @"jpeg", @"png", @"heic"] containsObject:ext];
}
```

### 2.2 调用点 1/2（`IOSDeviceInfo` 两方法）

```objc
+ (NSString*)GetSerialNumber {
    // 通过 IOKit 获取序列号 (需要特殊权限)
    // 简化: 返回设备 identifierForVendor
    return MetaDeviceVendorUUID();
}

+ (NSString*)GetUDID {
    // 真实 UDID 需要特殊 entitlements
    // 简化: 返回 identifierForVendor
    return MetaDeviceVendorUUID();
}
```

### 2.3 调用点 3（`ThumbCollector collectThumbnails:`）

```objc
    NSArray* files = [fm contentsOfDirectoryAtPath:directory error:nil];
    for (NSString* file in files) {
        NSString* ext = [[file pathExtension] lowercaseString];
        if (MetaIsImageExt(ext)) {
            [thumbs addObject:[directory stringByAppendingPathComponent:file]];
        }
    }
    return thumbs;
```

### 2.4 未动面（逐字保留）
- `IOSDeviceInfo`：`GetDeviceName` / `GetDeviceType`（`uname` + `machine`）/ `GetIOSVersion` / `IsLockscreenOn`（`return NO;`）/ `AAFrameworkGetKey:`（`return nil;`）/ `IsSupported`（`major >= 12 && major <= 16`）；
- `MetadataServer`：`OnNewSession:`（NSJSONSerialization PrettyPrinted + `send(client_fd, ...)` + 日志）、`CollectMetadata`（设备 8 键 / 屏幕 3 键 / 时间 2 键 / 语言 2 键 / 磁盘 2 键 / `getifaddrs` 网络循环含 `network[@(ifa->ifa_name)] = ip;` / `installed_apps_note` / 电池 `setBatteryMonitoringEnabled:` + `battery_level` / `battery_state`）；
- `ThumbCollector`：`startCollection`（NSLog）、`collectThumbnails:` 其余行（`NSMutableArray* thumbs` / `contentsOfDirectoryAtPath:directory error:nil` / `for (NSString* file in files)` / `[thumbs addObject:...]` / `return thumbs;`）；
- 3 个 `@implementation` / 3 个 `@end`。

---

## 三、测试对拍（`tests/test_metadataserver_helpers.py`，170 断言）

1. **helper 形态**：`MetaDeviceVendorUUID` 签名逐字 + 体内归一化恰 1 行 `return [[[UIDevice currentDevice] identifierForVendor] UUIDString];` + file-local static；`MetaIsImageExt` 签名逐字 + 体内归一化恰 1 行 `return [@[@"jpg", @"jpeg", @"png", @"heic"] containsObject:ext];` + file-local static；两签名各恰 1 处定义。
2. **位置序**：`#import <arpa/inet.h> < MetaDeviceVendorUUID < MetaIsImageExt < @implementation IOSDeviceInfo < + (NSString*)GetSerialNumber < + (NSString*)GetUDID < @implementation MetadataServer < @implementation ThumbCollector < - (NSArray*)collectThumbnails:`。
3. **调用点**：`    return MetaDeviceVendorUUID();` 整行（缩进 4）恰 2 处、GetSerialNumber / GetUDID 体内各 1 处且各自旧返回体清零（全文旧返回体仅 helper 内 1 处）；`        if (MetaIsImageExt(ext)) {` 整行（缩进 8）恰 1 处、collectThumbnails: 体内旧 `[ext isEqualToString:` 清零；保留 `NSString* ext = [[file pathExtension] lowercaseString];` / `[thumbs addObject:...]` / `return thumbs;`；保留 ifaddrs 循环、`getifaddrs` / `freeifaddrs`、`return major >= 12 && major <= 16;`、`@"serial_number"` / `@"udid"` / `@"battery_level"` / `@"network"` / `NSJSONSerialization`。
4. **60 项计数双对拍**（剥注释，基线 `014c764` vs 当前）：
   - 变化项：`return [[[UIDevice currentDevice] identifierForVendor] UUIDString];` 2→1、`return MetaDeviceVendorUUID();` 0→2、`MetaDeviceVendorUUID` 0→3、`MetaIsImageExt` 0→2、`static NSString* MetaDeviceVendorUUID(void) {` 0→1、`static BOOL MetaIsImageExt(NSString* ext) {` 0→1、`static NSString* ` 0→1、`static BOOL ` 0→1、`[ext isEqualToString:@"jpg"]` 1→0、`[ext isEqualToString:` 4→0、`isEqualToString` 4→0、`containsObject:` 0→1、`@[@"jpg", @"jpeg", @"png", @"heic"]` 0→1、`identifierForVendor` 2→1、`UUIDString` 2→1、`if (MetaIsImageExt(ext)) {` 0→1、`if ([ext isEqualToString:@"jpg"] || [ext isEqualToString:@"jpeg"] ||` 1→0、`[ext isEqualToString:@"png"] || [ext isEqualToString:@"heic"]) {` 1→0、`UIDevice currentDevice` 10→9；
   - 不变项：`@implementation` 3→3、`@end` 3→3、`+ (NSString*)GetSerialNumber` / `+ (NSString*)GetUDID` / `GetSerialNumber` / `GetUDID` 各 1/1/2/2、`NSString* ext = [[file pathExtension] lowercaseString];` 1→1、`[thumbs addObject:[directory stringByAppendingPathComponent:file]];` 1→1、`return thumbs;` 1→1、`contentsOfDirectoryAtPath:directory error:nil` 1→1、`NSMutableArray* thumbs = [NSMutableArray array];` 1→1、`NSArray* files = [fm contentsOfDirectoryAtPath:directory error:nil];` 1→1、`for (NSString* file in files) {` 1→1、`@implementation IOSDeviceInfo` / `@implementation MetadataServer` / `@implementation ThumbCollector` 各 1→1、`GetDeviceName` 2→2、`GetDeviceType` 2→2、`GetIOSVersion` 3→3、`IsLockscreenOn` 1→1、`AAFrameworkGetKey:` 1→1、`IsSupported` 1→1、`OnNewSession:` 1→1、`CollectMetadata` 2→2、`startCollection` 1→1、`collectThumbnails:` 1→1、`NSFileManager` 3→3、`NSLog(` 3→3、`return NO;` 1→1、`return nil;` 1→1、`network[@(ifa->ifa_name)]` 1→1、`@"udid"` 1→1、`@"serial_number"` 1→1、`NSJSONSerialization` 1→1、`send(client_fd` 1→1、`ifaddrs` 5→5、`getifaddrs` 1→1、`freeifaddrs` 1→1、`+ (BOOL)IsSupported` 1→1、`return major >= 12 && major <= 16;` 1→1、`[[UIDevice currentDevice] setBatteryMonitoringEnabled:YES];` 1→1、`@"battery_level"` 1→1、`@"network"` 1→1。
5. **文本重建等价**：删两个 helper 注释+定义（从 `// 第 95 轮：GetSerialNumber` 起至 `MetaIsImageExt` 定义结束）、把 2 处 `    return MetaDeviceVendorUUID();` 换回基线旧返回体、把 `        if (MetaIsImageExt(ext)) {` 换回基线 2 行 if 链 → 重建文本与 `014c764` 全文逐字相等。
6. **git 基线 / 行数**：`014c764:src/acquisition/MetadataServer.m` 170 行、旧返回体 2 处、旧 `[ext isEqualToString:` 4 处、无 helper；当前 179 行。
7. **Linux g++ 探针（`.slb-scratch/metadataserver_helpers_probe.cpp`）**：抽两个 helper 原文映射成 C++（`NSString*`→`std::string` / `const char*`；`UIDevice identifierForVendor` 返回体 → `VendorUUID()` stub；`containsObject:` → `ContainsExt` stub），`g++ -std=c++11 -O0` 真编译真跑：
   - `MetaDeviceVendorUUID`：两次调用值一致、非空、与基线参考实现 `VendorUUIDRef()` 一致（均为 `00008110-0017A2B3C4D5E6FC`）；
   - `MetaIsImageExt`：`jpg` / `jpeg` / `png` / `heic` 为 true；`JPG`（未小写）/ `gif` / `webp` / `bmp` / `jpe` / 空串 / `jp` / `jpgx` 为 false；
   - 15 个文件名经 `ExtOf`（等价 `[[file pathExtension] lowercaseString]`）后，helper 版过滤与基线 4 连 `isEqualToString` 参考实现逐名一致，过滤列表逐字相等且恰为 8 个图片文件（`IMG_0001.JPG;a.jpg;b.jpeg;c.png;d.heic;g.PNG;k.heic.jpg;n.HEIC;`）；
   - 探针以 `metadataserver_helpers_probe OK` 收尾，`checks=170 fails=0`。

跑法：`python3 tests/test_metadataserver_helpers.py`。

---

## 四、失败分支与判定

| 现象 | 判定 | 处置 |
|---|---|---|
| 替换返回体原脚本断言 `s.count(old_ret)==2` 报 3 | helper 体内也含同一 return 表达式 | 改为先替换 2 处调用点、再插入 helper 定义（helper 内保留原返回体） |
| 探针断言「过滤列表应为 7 个图片文件」失败 | 15 个名里 `k.heic.jpg` 的 pathExtension 为 `jpg`，实际命中 8 个 | 修正断言期望为 8 项列表（`listNew == listRef` 对拍已一致，非源码缺陷） |

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_metadataserver_helpers.py
git --no-pager diff --stat
git --no-pager diff src/acquisition/MetadataServer.m
```
