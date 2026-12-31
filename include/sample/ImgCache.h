// ImgCache.h - 照片库（PHAsset）缩略图枚举与导出
// 复刻自样本 Frameworks/libImgCache.dylib
// 样本字符串证据:
//   fetchAssetsWithMediaType:options: / requestImageDataAndOrientationForAsset:options:resultHandler: /
//   authorizationStatusForAccessLevel: / CGImageSourceCreateThumbnailAtIndex /
//   kCGImageSourceCreateThumbnailFromImageAlways / kCGImageSourceCreateThumbnailWithTransform /
//   kCGImageSourceThumbnailMaxPixelSize / sandbox_extension_issue_file / sandbox_extension_consume /
//   sandbox_extension_release / beginBackgroundTaskWithName:expirationHandler: / endBackgroundTask: /
//   remoteObjectProxyWithErrorHandler: / setClasses:forSelector:argumentIndex:ofReply: /
//   %@/Media%@ / CGImage / localIdentifier / bookmarkDataWithOptions:... / %@/Media%@
#pragma once
#import <Foundation/Foundation.h>
#import <Photos/Photos.h>

@interface ImgCache : NSObject

+ (instancetype)shared;

// 相册授权状态（PHAuthorizationStatus）
- (PHAuthorizationStatus)authorizationStatus;
// 申请相册读权限
- (void)requestAuthorization:(void (^)(PHAuthorizationStatus status))completion;

// 枚举照片/视频资源（limit <= 0 表示不限）
- (NSArray<PHAsset*>*)fetchAssetsWithLimit:(NSUInteger)limit;

// 为 asset 取原图数据（同步，阻塞）
- (NSData*)imageDataForAsset:(PHAsset*)asset;

// 生成缩略图（最大边 maxPixel），返回 JPEG/PNG 数据
- (NSData*)thumbnailDataForAsset:(PHAsset*)asset maxPixel:(NSUInteger)maxPixel;

// 批量导出到 outDir/Media<index>.jpg（后台任务保护），返回清单
//   @[ @{@"localIdentifier":.., @"path":.., @"size":.., @"sha256":..} ]
- (void)exportThumbnailsToDir:(NSString*)outDir
                        limit:(NSUInteger)limit
                     maxPixel:(NSUInteger)maxPixel
                   completion:(void (^)(NSArray<NSDictionary*>* items, NSError* error))completion;

// 对照片库路径申请 sandbox extension（供沙箱外进程访问）
- (uint64_t)consumeSandboxExtensionForPath:(NSString*)path;
- (void)releaseSandboxExtension:(uint64_t)handle;

@end
