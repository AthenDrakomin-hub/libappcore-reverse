// NetGuard.m - NSURLSession swizzle 拦截器实现
// 复刻自样本 Frameworks/libNetGuard.dylib（类 NRNetGuard）
#import "sample/NetGuard.h"
#import <objc/runtime.h>
#import <UIKit/UIKit.h>
#import <sys/utsname.h>
#import <netinet/in.h>
#import <CFNetwork/CFNetwork.h>
#import <CoreFoundation/CoreFoundation.h>

static NSString* const kNGInstalledKey = @"NRNetGuard.installed";
static NSString* const kNGRequestLogKey = @"NRNetGuard.requestLog";
static const NSUInteger kNGMaxLogEntries = 200;

@interface NRNetGuard ()
@property (nonatomic, assign) BOOL installed;
@end

@implementation NRNetGuard

+ (instancetype)shared {
    static NRNetGuard* inst = nil;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        inst = [[NRNetGuard alloc] init];
    });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _proxyHost = nil;
        _proxyPort = 0;
        _installed = NO;
    }
    return self;
}

- (BOOL)isInstalled { return self.installed; }

// 硬件机型（hw.machine 的替代：uname.machine）
+ (NSString*)hardwareMachine {
    struct utsname u;
    if (uname(&u) == 0) return [NSString stringWithUTF8String:u.machine];
    return @"iPhone";
}

- (NSString*)userAgent {
    NSString* sysVer = [[UIDevice currentDevice] systemVersion];
    NSString* machine = [[self class] hardwareMachine];
    return [NSString stringWithFormat:@"%@(%@)", sysVer, machine];
}

- (BOOL)shouldBypassHost:(NSString*)host {
    if (host.length == 0) return YES;
    NSString* h = [host lowercaseString];
    return [h isEqualToString:@"127.0.0.1"] ||
           [h isEqualToString:@"localhost"] ||
           [h isEqualToString:@"::1"] ||
           [h isEqualToString:@"app.local"];
}

- (BOOL)shouldBypassURL:(NSURL*)url {
    if (!url) return YES;
    if (![url.scheme.lowercaseString isEqualToString:@"http"] &&
        ![url.scheme.lowercaseString isEqualToString:@"https"]) {
        return YES;
    }
    return [self shouldBypassHost:url.host];
}

- (void)setProxyHost:(NSString*)host port:(uint16_t)port {
    self.proxyHost = host;
    self.proxyPort = port;
}

- (NSURLRequest*)rewriteRequest:(NSURLRequest*)request {
    if (!request || !request.URL) return request;
    if ([self shouldBypassURL:request.URL]) return request;

    NSMutableURLRequest* m = [request mutableCopy];
    // UA 改写
    [m setValue:[self userAgent] forHTTPHeaderField:@"User-Agent"];
    // 强制 HOST 头与 URL 的 host 一致（有的 SDK 会写死 Host）
    if (request.URL.host.length > 0) {
        [m setValue:request.URL.host forHTTPHeaderField:@"Host"];
    }
    // 通过代理转发时改写 scheme/port
    if (self.proxyHost.length > 0 && self.proxyPort > 0) {
        NSURLComponents* comp = [NSURLComponents componentsWithURL:request.URL
                                            resolvingAgainstBaseURL:NO];
        comp.scheme = @"http";
        comp.host = self.proxyHost;
        comp.port = @(self.proxyPort);
        if (comp.URL) m.URL = comp.URL;
    }
    return m;
}

#pragma mark - 请求记录（ring buffer）

- (void)recordInterceptedRequest:(NSURLRequest*)request {
    if (!request || !request.URL) return;
    NSDictionary* entry = @{
        @"url":  request.URL.absoluteString ?: @"",
        @"method": request.HTTPMethod ?: @"GET",
        @"ts": @([[NSDate date] timeIntervalSince1970]),
    };
    NSUserDefaults* ud = [NSUserDefaults standardUserDefaults];
    NSMutableArray* log = [NSMutableArray arrayWithArray:([ud arrayForKey:kNGRequestLogKey] ?: @[])];
    [log addObject:entry];
    while (log.count > kNGMaxLogEntries) [log removeObjectAtIndex:0];
    [ud setObject:log forKey:kNGRequestLogKey];
    [ud synchronize];
}

- (NSArray<NSDictionary*>*)interceptedRequests {
    return [[NSUserDefaults standardUserDefaults] arrayForKey:kNGRequestLogKey] ?: @[];
}

- (void)clearInterceptedRequests {
    [[NSUserDefaults standardUserDefaults] removeObjectForKey:kNGRequestLogKey];
}

#pragma mark - swizzle

// ng_ 前缀实现（样本里的实际方法名）
- (NSURLSessionDataTask*)ng_dataTaskWithRequest:(NSURLRequest*)request {
    NSURLRequest* r = [[NRNetGuard shared] rewriteRequest:request];
    [[NRNetGuard shared] recordInterceptedRequest:r];
    return [self ng_dataTaskWithRequest:r];
}

- (NSURLSessionDataTask*)ng_dataTaskWithRequest:(NSURLRequest*)request
                              completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))handler {
    NSURLRequest* r = [[NRNetGuard shared] rewriteRequest:request];
    [[NRNetGuard shared] recordInterceptedRequest:r];
    return [self ng_dataTaskWithRequest:r completionHandler:handler];
}

- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request fromData:(NSData*)body {
    NSURLRequest* r = [[NRNetGuard shared] rewriteRequest:request];
    [[NRNetGuard shared] recordInterceptedRequest:r];
    return [self ng_uploadTaskWithRequest:r fromData:body];
}

- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request
                                          fromData:(NSData*)body
                                 completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))handler {
    NSURLRequest* r = [[NRNetGuard shared] rewriteRequest:request];
    [[NRNetGuard shared] recordInterceptedRequest:r];
    return [self ng_uploadTaskWithRequest:r fromData:body completionHandler:handler];
}

- (NSURLSessionDownloadTask*)ng_downloadTaskWithRequest:(NSURLRequest*)request {
    NSURLRequest* r = [[NRNetGuard shared] rewriteRequest:request];
    [[NRNetGuard shared] recordInterceptedRequest:r];
    return [self ng_downloadTaskWithRequest:r];
}

// 代理配置注入
+ (NSURLSessionConfiguration*)ng_configurationWithProxy {
    NSURLSessionConfiguration* cfg = [NSURLSessionConfiguration defaultSessionConfiguration];
    NRNetGuard* g = [NRNetGuard shared];
    if (g.proxyHost.length > 0 && g.proxyPort > 0) {
        cfg.connectionProxyDictionary = @{
            (__bridge NSString*)kCFStreamPropertyHTTPProxyHost: g.proxyHost,
            (__bridge NSString*)kCFStreamPropertyHTTPProxyPort: @(g.proxyPort),
            (__bridge NSString*)kCFStreamPropertyHTTPSProxyHost: g.proxyHost,
            (__bridge NSString*)kCFStreamPropertyHTTPSProxyPort: @(g.proxyPort),
        };
    }
    cfg.HTTPAdditionalHeaders = @{ @"User-Agent": [g userAgent] };
    return cfg;
}

+ (void)swizzleInstance:(Class)cls selector:(SEL)orig with:(SEL)replace {
    Method m1 = class_getInstanceMethod(cls, orig);
    Method m2 = class_getInstanceMethod(cls, replace);
    if (m1 && m2) method_exchangeImplementations(m1, m2);
}

+ (void)swizzleClass:(Class)cls selector:(SEL)orig with:(SEL)replace {
    Method m1 = class_getClassMethod(cls, orig);
    Method m2 = class_getClassMethod(cls, replace);
    if (m1 && m2) method_exchangeImplementations(m1, m2);
}

- (void)install {
    if (self.installed) return;
    Class cls = [NSURLSession class];

    [[self class] swizzleInstance:cls
                         selector:@selector(dataTaskWithRequest:)
                             with:@selector(ng_dataTaskWithRequest:)];
    [[self class] swizzleInstance:cls
                         selector:@selector(dataTaskWithRequest:completionHandler:)
                             with:@selector(ng_dataTaskWithRequest:completionHandler:)];
    [[self class] swizzleInstance:cls
                         selector:@selector(uploadTaskWithRequest:fromData:)
                             with:@selector(ng_uploadTaskWithRequest:fromData:)];
    [[self class] swizzleInstance:cls
                         selector:@selector(uploadTaskWithRequest:fromData:completionHandler:)
                             with:@selector(ng_uploadTaskWithRequest:fromData:completionHandler:)];
    [[self class] swizzleInstance:cls
                         selector:@selector(downloadTaskWithRequest:)
                             with:@selector(ng_downloadTaskWithRequest:)];

    // 后台会话（样本字符串 __NSURLBackgroundSession）
    Class bgCls = NSClassFromString(@"__NSURLBackgroundSession");
    if (bgCls) {
        [[self class] swizzleInstance:bgCls
                             selector:@selector(dataTaskWithRequest:)
                                 with:@selector(ng_dataTaskWithRequest:)];
    }

    self.installed = YES;
    [[NSUserDefaults standardUserDefaults] setBool:YES forKey:kNGInstalledKey];
    NSLog(@"[NRNetGuard] installed (UA=%@)", [self userAgent]);
}

- (void)uninstall {
    if (!self.installed) return;
    [self install];  // 再次交换即恢复
    self.installed = NO;
    [[NSUserDefaults standardUserDefaults] setBool:NO forKey:kNGInstalledKey];
}

@end
