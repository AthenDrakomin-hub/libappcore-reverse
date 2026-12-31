// MediaBridge.m - 媒体缩略图生成与后台任务桥实现
// 复刻自样本 Frameworks/libMediaBridge.dylib
#import "sample/MediaBridge.h"
#import <ImageIO/ImageIO.h>
#import <CoreGraphics/CoreGraphics.h>
#import <UIKit/UIKit.h>
#import <dlfcn.h>
#import <sys/mman.h>
#import <unistd.h>
#import <dirent.h>
#import <string.h>

// 第 96 轮：processDirectory: 内 2 处 completion 判空回调收口（失败 / 完成路径统一走此函数）。
static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),
                       NSArray<NSDictionary*>* items, NSError* error) {
    if (completion) completion(items, error);
}

@interface MediaBridge ()
@property (nonatomic, assign) BOOL running;
@property (nonatomic, strong) id activeObserver;
@property (nonatomic, strong) dispatch_queue_t workQueue;
@end

@implementation MediaBridge

+ (instancetype)shared {
    static MediaBridge* inst = nil;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[MediaBridge alloc] init]; });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _running = NO;
        _workQueue = dispatch_queue_create("mediabridge.work", DISPATCH_QUEUE_CONCURRENT);
    }
    return self;
}

+ (BOOL)isAppExtension {
    NSString* bundlePath = [[NSBundle mainBundle] bundlePath];
    return [bundlePath hasSuffix:@".appex"];
}

- (void)start {
    if (self.running) return;
    self.running = YES;

    __weak MediaBridge* weakSelf = self;
    self.activeObserver =
        [[NSNotificationCenter defaultCenter]
            addObserverForName:UIApplicationDidBecomeActiveNotification
                        object:nil
                         queue:[NSOperationQueue mainQueue]
                    usingBlock:^(NSNotification* note) {
        __strong MediaBridge* s = weakSelf;
        if (!s) return;
        [s kickBackgroundThumbnailPass];
    }];
    NSLog(@"[MediaBridge] started (appex=%d)", [MediaBridge isAppExtension] ? 1 : 0);
}

- (void)stop {
    if (!self.running) return;
    self.running = NO;
    if (self.activeObserver) {
        [[NSNotificationCenter defaultCenter] removeObserver:self.activeObserver];
        self.activeObserver = nil;
    }
}

- (BOOL)isRunning { return self.running; }

- (void)sleepSeconds:(NSTimeInterval)seconds {
    [NSThread sleepForTimeInterval:seconds];
}

#pragma mark - 缩略图

+ (NSData*)thumbnailDataFromData:(NSData*)data maxPixel:(NSUInteger)maxPixel {
    if (data.length == 0) return nil;
    CGImageSourceRef src = CGImageSourceCreateWithData((__bridge CFDataRef)data, NULL);
    if (!src) return nil;
    NSDictionary* opts = @{
        (id)kCGImageSourceCreateThumbnailFromImageAlways: @YES,
        (id)kCGImageSourceCreateThumbnailWithTransform: @YES,
        (id)kCGImageSourceThumbnailMaxPixelSize: @(maxPixel > 0 ? maxPixel : 320),
    };
    CGImageRef img = CGImageSourceCreateThumbnailAtIndex(src, 0, (__bridge CFDictionaryRef)opts);
    CFRelease(src);
    if (!img) return nil;
    NSMutableData* out = [NSMutableData data];
    CGImageDestinationRef dst = CGImageDestinationCreateWithData((__bridge CFMutableDataRef)out,
                                                                  CFSTR("public.jpeg"), 1, NULL);
    if (dst) {
        CGImageDestinationAddImage(dst, img, NULL);
        CGImageDestinationFinalize(dst);
        CFRelease(dst);
    }
    CGImageRelease(img);
    return out.length > 0 ? out : nil;
}

- (NSData*)thumbnailFromImageAtPath:(NSString*)path maxPixel:(NSUInteger)maxPixel {
    NSData* d = [NSData dataWithContentsOfFile:path];
    return [[self class] thumbnailDataFromData:d maxPixel:maxPixel];
}

- (NSDictionary*)imagePropertiesAtPath:(NSString*)path {
    if (path.length == 0) return @{};
    CGImageSourceRef src = CGImageSourceCreateWithURL((__bridge CFURLRef)[NSURL fileURLWithPath:path], NULL);
    if (!src) return @{};
    CFDictionaryRef props = CGImageSourceCopyPropertiesAtIndex(src, 0, NULL);
    CFRelease(src);
    if (!props) return @{};

    NSNumber* w = (__bridge NSNumber*)CFDictionaryGetValue(props, kCGImagePropertyPixelWidth);
    NSNumber* h = (__bridge NSNumber*)CFDictionaryGetValue(props, kCGImagePropertyPixelHeight);
    CFRelease(props);
    return @{ @"width": w ?: @0, @"height": h ?: @0 };
}

- (void)kickBackgroundThumbnailPass {
    // 应用回到前台后，于后台队列做一次媒体目录扫描（限速，避免耗电）
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(2 * NSEC_PER_SEC)),
                   self.workQueue, ^{
        NSDictionary* probe = [self environmentProbe];
        NSLog(@"[MediaBridge] foreground pass: uid=%@ writable_text=%@",
              probe[@"uid"], probe[@"text_writable"]);
    });
}

- (void)processDirectory:(NSString*)dir
                  outDir:(NSString*)outDir
               maxPixel:(NSUInteger)maxPixel
             completion:(void (^)(NSArray<NSDictionary*>*, NSError*))completion {
    if (dir.length == 0 || outDir.length == 0) {
        MBComplete(completion, @[], [NSError errorWithDomain:@"MediaBridge" code:1
                                                        userInfo:@{@"reason": @"invalid args"}]);
        return;
    }
    NSFileManager* fm = [NSFileManager defaultManager];
    [fm createDirectoryAtPath:outDir withIntermediateDirectories:YES attributes:nil error:nil];

    NSArray* names = [fm contentsOfDirectoryAtPath:dir error:nil] ?: @[];
    NSMutableArray<NSDictionary*>* items = [NSMutableArray array];
    dispatch_group_t group = dispatch_group_create();
    static NSArray* kExts = nil;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        kExts = @[@"jpg", @"jpeg", @"png", @"heic", @"gif", @"webp"];
    });

    for (NSString* name in names) {
        NSString* ext = name.pathExtension.lowercaseString;
        if (![kExts containsObject:ext]) continue;
        NSString* full = [dir stringByAppendingPathComponent:name];
        dispatch_group_enter(group);
        dispatch_async(self.workQueue, ^{
            @autoreleasepool {
                NSData* thumb = [self thumbnailFromImageAtPath:full maxPixel:maxPixel];
                if (thumb) {
                    NSString* out = [outDir stringByAppendingPathComponent:
                        [[name stringByDeletingPathExtension] stringByAppendingPathExtension:@"jpg"]];
                    if ([thumb writeToFile:out atomically:YES]) {
                        @synchronized (items) {
                            [items addObject:@{@"src": full, @"out": out, @"size": @(thumb.length)}];
                        }
                    }
                }
            }
            dispatch_group_leave(group);
        });
    }
    dispatch_group_notify(group, dispatch_get_main_queue(), ^{
        MBComplete(completion, items, nil);
    });
}

#pragma mark - 环境探测

- (NSDictionary*)environmentProbe {
    uid_t uid = getuid();
    // 检查自身代码段是否可写（越狱/注入常见特征）
    BOOL textWritable = NO;
    Dl_info info;
    if (dladdr((void*)&self, &info) != 0 && info.dli_fbase) {
        uintptr_t page = (uintptr_t)info.dli_fbase & ~(uintptr_t)0xFFF;
        // 尝试把代码页设为可写，失败说明受 code signing / W^X 保护
        int rc = mprotect((void*)page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
        textWritable = (rc == 0);
        if (rc == 0) mprotect((void*)page, 0x1000, PROT_READ | PROT_EXEC);
    }
    BOOL jailbroken = NO;
    DIR* d = opendir("/var/jb");
    if (d) { jailbroken = YES; closedir(d); }

    return @{
        @"uid": @(uid),
        @"text_writable": @(textWritable),
        @"jailbreak_dir": @(jailbroken),
        @"app_extension": @([MediaBridge isAppExtension]),
        @"uptime": @([NSProcessInfo processInfo].systemUptime),
    };
}

@end
