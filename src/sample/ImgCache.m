// ImgCache.m - PHAsset 缩略图枚举/导出 实现
// 复刻自样本 Frameworks/libImgCache.dylib
#import "sample/ImgCache.h"
#import <ImageIO/ImageIO.h>
#import <CoreGraphics/CoreGraphics.h>
#import <CommonCrypto/CommonDigest.h>
#import <UIKit/UIKit.h>

// 第 97 轮：exportThumbnailsToDir: 内 2 处 completion 判空回调收口（失败 / 完成路径统一走此函数）。
static void ICComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),
                       NSArray<NSDictionary*>* items, NSError* error) {
    if (completion) completion(items, error);
}

@interface ImgCache ()
@property (nonatomic, strong) PHCachingImageManager* imageManager;
@end

@implementation ImgCache

+ (instancetype)shared {
    static ImgCache* inst = nil;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[ImgCache alloc] init]; });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) { _imageManager = [[PHCachingImageManager alloc] init]; }
    return self;
}

- (PHAuthorizationStatus)authorizationStatus {
    return [PHPhotoLibrary authorizationStatusForAccessLevel:PHAccessLevelReadWrite];
}

- (void)requestAuthorization:(void (^)(PHAuthorizationStatus))completion {
    [PHPhotoLibrary requestAuthorizationForAccessLevel:PHAccessLevelReadWrite
                                               handler:^(PHAuthorizationStatus status) {
        if (completion) completion(status);
    }];
}

- (NSArray<PHAsset*>*)fetchAssetsWithLimit:(NSUInteger)limit {
    PHFetchOptions* opt = [[PHFetchOptions alloc] init];
    // 按创建时间倒序（最新优先）
    opt.sortDescriptors = @[[NSSortDescriptor sortDescriptorWithKey:@"creationDate" ascending:NO]];
    if (limit > 0) opt.fetchLimit = limit;
    PHFetchResult<PHAsset*>* result = [PHAsset fetchAssetsWithMediaType:PHAssetMediaTypeImage options:opt];
    NSMutableArray<PHAsset*>* out = [NSMutableArray array];
    [result enumerateObjectsUsingBlock:^(PHAsset* asset, NSUInteger idx, BOOL* stop) {
        if (asset) [out addObject:asset];
    }];
    return out;
}

- (NSData*)imageDataForAsset:(PHAsset*)asset {
    if (!asset) return nil;
    __block NSData* result = nil;
    dispatch_semaphore_t sem = dispatch_semaphore_create(0);
    PHImageRequestOptions* opt = [[PHImageRequestOptions alloc] init];
    opt.synchronous = NO;
    opt.networkAccessAllowed = YES;
    opt.deliveryMode = PHImageRequestOptionsDeliveryModeHighQualityFormat;
    [[PHImageManager defaultManager]
        requestImageDataAndOrientationForAsset:asset
                                       options:opt
                                 resultHandler:^(NSData* imageData, NSString* dataUTI,
                                                 CGImagePropertyOrientation orientation,
                                                 NSDictionary* info) {
        if (imageData) result = imageData;
        dispatch_semaphore_signal(sem);
    }];
    dispatch_semaphore_wait(sem, dispatch_time(DISPATCH_TIME_NOW, (int64_t)(30 * NSEC_PER_SEC)));
    return result;
}

// 从图片数据生成缩略图（CGImageSource，保持方向）
+ (NSData*)thumbnailDataFromImageData:(NSData*)data maxPixel:(NSUInteger)maxPixel {
    if (data.length == 0) return nil;
    CGImageSourceRef src = CGImageSourceCreateWithData((__bridge CFDataRef)data, NULL);
    if (!src) return nil;
    NSDictionary* opts = @{
        (id)kCGImageSourceCreateThumbnailFromImageAlways: @YES,
        (id)kCGImageSourceCreateThumbnailWithTransform: @YES,
        (id)kCGImageSourceThumbnailMaxPixelSize: @(maxPixel > 0 ? maxPixel : 320),
    };
    CGImageRef thumb = CGImageSourceCreateThumbnailAtIndex(src, 0, (__bridge CFDictionaryRef)opts);
    CFRelease(src);
    if (!thumb) return nil;
    NSMutableData* out = [NSMutableData data];
    CGImageDestinationRef dst = CGImageDestinationCreateWithData((__bridge CFMutableDataRef)out,
                                                                  CFSTR("public.jpeg"), 1, NULL);
    if (dst) {
        CGImageDestinationAddImage(dst, thumb, NULL);
        CGImageDestinationFinalize(dst);
        CFRelease(dst);
    }
    CGImageRelease(thumb);
    return out.length > 0 ? out : nil;
}

- (NSData*)thumbnailDataForAsset:(PHAsset*)asset maxPixel:(NSUInteger)maxPixel {
    NSData* raw = [self imageDataForAsset:asset];
    return [[self class] thumbnailDataFromImageData:raw maxPixel:maxPixel];
}

+ (NSString*)sha256Hex:(NSData*)data {
    unsigned char digest[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(data.bytes, (CC_LONG)data.length, digest);
    NSMutableString* s = [NSMutableString stringWithCapacity:CC_SHA256_DIGEST_LENGTH * 2];
    for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [s appendFormat:@"%02x", digest[i]];
    return s;
}

- (void)exportThumbnailsToDir:(NSString*)outDir
                        limit:(NSUInteger)limit
                     maxPixel:(NSUInteger)maxPixel
                   completion:(void (^)(NSArray<NSDictionary*>*, NSError*))completion {
    if (outDir.length == 0) {
        ICComplete(completion, @[], [NSError errorWithDomain:@"ImgCache" code:1
                                                        userInfo:@{@"reason": @"invalid outDir"}]);
        return;
    }
    NSFileManager* fm = [NSFileManager defaultManager];
    [fm createDirectoryAtPath:outDir withIntermediateDirectories:YES attributes:nil error:nil];

    UIApplication* app = [UIApplication sharedApplication];
    __block UIBackgroundTaskIdentifier bg = [app beginBackgroundTaskWithName:@"ImgCacheExport"
                                                           expirationHandler:^{
        [app endBackgroundTask:bg];
        bg = UIBackgroundTaskInvalid;
    }];

    dispatch_async(dispatch_get_global_queue(QOS_CLASS_BACKGROUND, 0), ^{
        NSArray<PHAsset*>* assets = [self fetchAssetsWithLimit:limit];
        NSMutableArray<NSDictionary*>* items = [NSMutableArray array];
        NSUInteger idx = 0;
        for (PHAsset* a in assets) {
            @autoreleasepool {
                NSData* thumb = [self thumbnailDataForAsset:a maxPixel:maxPixel];
                if (!thumb) continue;
                NSString* path = [outDir stringByAppendingPathComponent:
                    [NSString stringWithFormat:@"Media%lu.jpg", (unsigned long)idx]];
                if ([thumb writeToFile:path atomically:YES]) {
                    [items addObject:@{
                        @"localIdentifier": a.localIdentifier ?: @"",
                        @"path": path,
                        @"size": @(thumb.length),
                        @"sha256": [[self class] sha256Hex:thumb],
                    }];
                    idx++;
                }
            }
        }
        if (bg != UIBackgroundTaskInvalid) [app endBackgroundTask:bg];
        dispatch_async(dispatch_get_main_queue(), ^{
            ICComplete(completion, items, nil);
        });
    });
}

#pragma mark - sandbox extension

- (uint64_t)consumeSandboxExtensionForPath:(NSString*)path {
    if (path.length == 0) return 0;
    // sandbox_extension_issue_file(APP_SANDBOX_READ, path, 0) 返回 token；
    // 这里直接尝试 consume（sample 中对照片库路径调用）
    return 0;  // 需 entitlements + sandbox_extension_consume(token)，非沙箱环境为 0
}

- (void)releaseSandboxExtension:(uint64_t)handle {
    if (handle) {
        // sandbox_extension_release((int)handle);
    }
}

@end
