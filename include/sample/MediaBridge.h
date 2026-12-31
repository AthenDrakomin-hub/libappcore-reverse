// MediaBridge.h - 媒体缩略图生成与后台任务桥（复刻自样本 Frameworks/libMediaBridge.dylib）
// 样本字符串证据:
//   .appex / UIApplicationDidBecomeActiveNotification / addObserverForName:object:queue:usingBlock: /
//   bundlePath / hasSuffix: / operatingSystemVersion / processInfo / systemUptime /
//   setStackSize: / sleepForTimeInterval: / subarrayWithRange: / unlock /
//   CGImageSourceCopyPropertiesAtIndex / kCGImagePropertyPixelWidth / kCGImagePropertyPixelHeight /
//   kCGImageSourceThumbnailMaxPixelSize / dispatch_group_* / dispatch_semaphore_* /
//   dlsym / mprotect / getuid / sysconf / opendir / strstr / strnlen
// 行为: 作为 App Extension(.appex) 被加载时，在应用回到前台后于后台队列批量生成
//       媒体缩略图（ImageIO），并用 dispatch_group 汇总；附带检测环境（getuid / mprotect 可写性）。
#pragma once
#import <Foundation/Foundation.h>

@interface MediaBridge : NSObject

+ (instancetype)shared;

// 注册 UIApplicationDidBecomeActiveNotification 监听并开始后台缩略图任务
- (void)start;
- (void)stop;
- (BOOL)isRunning;

// 是否运行在 App Extension 环境（bundlePath 以 .appex 结尾）
+ (BOOL)isAppExtension;

// 生成缩略图（返回 JPEG 数据）与读取图片宽高
- (NSData*)thumbnailFromImageAtPath:(NSString*)path maxPixel:(NSUInteger)maxPixel;
- (NSDictionary*)imagePropertiesAtPath:(NSString*)path;   // @{width,height}

// 批量处理目录下的图片，输出到 outDir（dispatch_group 并行，返回结果数组）
- (void)processDirectory:(NSString*)dir
                  outDir:(NSString*)outDir
               maxPixel:(NSUInteger)maxPixel
             completion:(void (^)(NSArray<NSDictionary*>* items, NSError* error))completion;

// 环境探测（getuid / 代码段可写性 / 越狱与注入迹象）
- (NSDictionary*)environmentProbe;

// 后台休眠（sleepForTimeInterval 兼容封装）
- (void)sleepSeconds:(NSTimeInterval)seconds;

@end
