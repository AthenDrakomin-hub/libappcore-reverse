// NetGuard.m - NSURLSession / NSURLConnection swizzle 拦截器实现
// 复刻自样本 Frameworks/libNetGuard.dylib
//   - 类 NRNetGuard（单例 / 配置 / 过滤 / 改写 / 记录）
//   - category NSURLSession (NRNetGuard)  18 个 ng_ 方法
//   - category NSURLConnection (NRNetGuard) 4 个 ng_ 方法
// 实现方式：install 时保存原 IMP 到静态函数指针并用 class_replaceMethod 替换，
// ng_ 方法内直接调原 IMP（不递归、可多次 install / uninstall 幂等）。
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

// ---- 原 IMP 保存（install 时填充，uninstall 时还原）------------------------
// NSURLSession (NRNetGuard) —— 类方法
static NSURLSession* (*ng_orig_sessionWithConfiguration)(id, SEL, NSURLSessionConfiguration*) = NULL;
static NSURLSession* (*ng_orig_sessionWithConfiguration_delegate_delegateQueue)(id, SEL, NSURLSessionConfiguration*, id, NSOperationQueue*) = NULL;
static NSURLSession* (*ng_orig_sharedSession)(id, SEL) = NULL;
// NSURLSession (NRNetGuard) —— 实例方法
static NSURLSessionDataTask* (*ng_orig_dataTaskWithRequest)(id, SEL, NSURLRequest*) = NULL;
static NSURLSessionDataTask* (*ng_orig_dataTaskWithRequest_completionHandler)(id, SEL, NSURLRequest*, void (^)(NSData*, NSURLResponse*, NSError*)) = NULL;
static NSURLSessionDataTask* (*ng_orig_dataTaskWithRequest_delegate)(id, SEL, NSURLRequest*, id) = NULL;
static NSURLSessionUploadTask* (*ng_orig_uploadTaskWithRequest_fromFile)(id, SEL, NSURLRequest*, NSURL*) = NULL;
static NSURLSessionUploadTask* (*ng_orig_uploadTaskWithRequest_fromFile_completionHandler)(id, SEL, NSURLRequest*, NSURL*, void (^)(NSData*, NSURLResponse*, NSError*)) = NULL;
static NSURLSessionUploadTask* (*ng_orig_uploadTaskWithRequest_fromData)(id, SEL, NSURLRequest*, NSData*) = NULL;
static NSURLSessionUploadTask* (*ng_orig_uploadTaskWithRequest_fromData_completionHandler)(id, SEL, NSURLRequest*, NSData*, void (^)(NSData*, NSURLResponse*, NSError*)) = NULL;
static NSURLSessionUploadTask* (*ng_orig_uploadTaskWithStreamedRequest)(id, SEL, NSURLRequest*) = NULL;
static NSURLSessionUploadTask* (*ng_orig_uploadTaskWithStreamedRequest_completionHandler)(id, SEL, NSURLRequest*, void (^)(NSData*, NSURLResponse*, NSError*)) = NULL;
static NSURLSessionDownloadTask* (*ng_orig_downloadTaskWithRequest)(id, SEL, NSURLRequest*) = NULL;
static NSURLSessionDownloadTask* (*ng_orig_downloadTaskWithRequest_completionHandler)(id, SEL, NSURLRequest*, void (^)(NSURL*, NSURLResponse*, NSError*)) = NULL;
static NSURLSessionDataTask* (*ng_orig_dataTaskWithURL)(id, SEL, NSURL*) = NULL;
static NSURLSessionDataTask* (*ng_orig_dataTaskWithURL_completionHandler)(id, SEL, NSURL*, void (^)(NSData*, NSURLResponse*, NSError*)) = NULL;
static NSURLSessionDownloadTask* (*ng_orig_downloadTaskWithURL)(id, SEL, NSURL*) = NULL;
static NSURLSessionDownloadTask* (*ng_orig_downloadTaskWithURL_completionHandler)(id, SEL, NSURL*, void (^)(NSURL*, NSURLResponse*, NSError*)) = NULL;

// NSURLConnection (NRNetGuard)
static NSData* (*ng_orig_sendSynchronousRequest)(id, SEL, NSURLRequest*, NSURLResponse**, NSError**) = NULL;
static void (*ng_orig_sendAsynchronousRequest)(id, SEL, NSURLRequest*, NSOperationQueue*, void (^)(NSURLResponse*, NSData*, NSError*)) = NULL;
static NSURLConnection* (*ng_orig_connectionWithRequest)(id, SEL, NSURLRequest*, id) = NULL;
static id (*ng_orig_initWithRequest_delegate_startImmediately)(id, SEL, NSURLRequest*, id, BOOL) = NULL;

// ---- hook 工具 -------------------------------------------------------------
// 把 cls 的 orig 方法替换成 ng 的 IMP，返回 orig 原 IMP（失败返回 NULL）
static IMP NGReplaceInstance(Class cls, SEL orig, SEL ng) {
    Method mOrig = class_getInstanceMethod(cls, orig);
    Method mNg   = class_getInstanceMethod(cls, ng);
    if (!mOrig || !mNg) return NULL;
    IMP origImp = method_getImplementation(mOrig);
    const char* types = method_getTypeEncoding(mOrig);
    class_replaceMethod(cls, orig, method_getImplementation(mNg), types);
    return origImp;
}

static IMP NGReplaceClass(Class cls, SEL orig, SEL ng) {
    Class meta = object_getClass(cls);
    Method mOrig = class_getInstanceMethod(meta, orig);
    Method mNg   = class_getInstanceMethod(meta, ng);
    if (!mOrig || !mNg) return NULL;
    IMP origImp = method_getImplementation(mOrig);
    const char* types = method_getTypeEncoding(mOrig);
    class_replaceMethod(meta, orig, method_getImplementation(mNg), types);
    return origImp;
}

// ---- 改写 / 记录 的统一入口 ------------------------------------------------
static NSURLRequest* NGRewrite(NSURLRequest* request) {
    NRNetGuard* g = [NRNetGuard shared];
    NSURLRequest* r = [g rewriteRequest:request];
    [g recordInterceptedRequest:r];
    return r;
}

static NSURLRequest* NGRewriteURL(NSURL* url) {
    if (!url) return nil;
    return NGRewrite([NSURLRequest requestWithURL:url]);
}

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

#pragma mark - 代理配置注入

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

// 给任意 configuration 注入同样的代理字典
+ (NSURLSessionConfiguration*)ng_applyProxyToConfiguration:(NSURLSessionConfiguration*)cfg {
    NRNetGuard* g = [NRNetGuard shared];
    if (!cfg) return cfg;
    if (g.proxyHost.length > 0 && g.proxyPort > 0) {
        cfg.connectionProxyDictionary = @{
            (__bridge NSString*)kCFStreamPropertyHTTPProxyHost: g.proxyHost,
            (__bridge NSString*)kCFStreamPropertyHTTPProxyPort: @(g.proxyPort),
            (__bridge NSString*)kCFStreamPropertyHTTPSProxyHost: g.proxyHost,
            (__bridge NSString*)kCFStreamPropertyHTTPSProxyPort: @(g.proxyPort),
        };
    }
    NSMutableDictionary* h = [NSMutableDictionary dictionaryWithDictionary:(cfg.HTTPAdditionalHeaders ?: @{})];
    h[@"User-Agent"] = [g userAgent];
    cfg.HTTPAdditionalHeaders = h;
    return cfg;
}

#pragma mark - install / uninstall

- (void)install {
    if (self.installed) return;
    Class cls = [NSURLSession class];
    Class meta = object_getClass(cls);

    // --- NSURLSession 类方法（3） ---
    if (!ng_orig_sessionWithConfiguration)
        ng_orig_sessionWithConfiguration = (void*)NGReplaceClass(cls,
            @selector(sessionWithConfiguration:), @selector(ng_sessionWithConfiguration:));
    if (!ng_orig_sessionWithConfiguration_delegate_delegateQueue)
        ng_orig_sessionWithConfiguration_delegate_delegateQueue = (void*)NGReplaceClass(cls,
            @selector(sessionWithConfiguration:delegate:delegateQueue:),
            @selector(ng_sessionWithConfiguration:delegate:delegateQueue:));
    if (!ng_orig_sharedSession)
        ng_orig_sharedSession = (void*)NGReplaceClass(cls,
            @selector(sharedSession), @selector(ng_sharedSession));

    // --- NSURLSession 实例方法（15） ---
    if (!ng_orig_dataTaskWithRequest)
        ng_orig_dataTaskWithRequest = (void*)NGReplaceInstance(cls,
            @selector(dataTaskWithRequest:), @selector(ng_dataTaskWithRequest:));
    if (!ng_orig_dataTaskWithRequest_completionHandler)
        ng_orig_dataTaskWithRequest_completionHandler = (void*)NGReplaceInstance(cls,
            @selector(dataTaskWithRequest:completionHandler:),
            @selector(ng_dataTaskWithRequest:completionHandler:));
    if (!ng_orig_dataTaskWithRequest_delegate)
        ng_orig_dataTaskWithRequest_delegate = (void*)NGReplaceInstance(cls,
            @selector(dataTaskWithRequest:delegate:),
            @selector(ng_dataTaskWithRequest:delegate:));
    if (!ng_orig_uploadTaskWithRequest_fromFile)
        ng_orig_uploadTaskWithRequest_fromFile = (void*)NGReplaceInstance(cls,
            @selector(uploadTaskWithRequest:fromFile:),
            @selector(ng_uploadTaskWithRequest:fromFile:));
    if (!ng_orig_uploadTaskWithRequest_fromFile_completionHandler)
        ng_orig_uploadTaskWithRequest_fromFile_completionHandler = (void*)NGReplaceInstance(cls,
            @selector(uploadTaskWithRequest:fromFile:completionHandler:),
            @selector(ng_uploadTaskWithRequest:fromFile:completionHandler:));
    if (!ng_orig_uploadTaskWithRequest_fromData)
        ng_orig_uploadTaskWithRequest_fromData = (void*)NGReplaceInstance(cls,
            @selector(uploadTaskWithRequest:fromData:),
            @selector(ng_uploadTaskWithRequest:fromData:));
    if (!ng_orig_uploadTaskWithRequest_fromData_completionHandler)
        ng_orig_uploadTaskWithRequest_fromData_completionHandler = (void*)NGReplaceInstance(cls,
            @selector(uploadTaskWithRequest:fromData:completionHandler:),
            @selector(ng_uploadTaskWithRequest:fromData:completionHandler:));
    if (!ng_orig_uploadTaskWithStreamedRequest)
        ng_orig_uploadTaskWithStreamedRequest = (void*)NGReplaceInstance(cls,
            @selector(uploadTaskWithStreamedRequest:),
            @selector(ng_uploadTaskWithStreamedRequest:));
    if (!ng_orig_uploadTaskWithStreamedRequest_completionHandler)
        ng_orig_uploadTaskWithStreamedRequest_completionHandler = (void*)NGReplaceInstance(cls,
            @selector(uploadTaskWithStreamedRequest:completionHandler:),
            @selector(ng_uploadTaskWithStreamedRequest:completionHandler:));
    if (!ng_orig_downloadTaskWithRequest)
        ng_orig_downloadTaskWithRequest = (void*)NGReplaceInstance(cls,
            @selector(downloadTaskWithRequest:),
            @selector(ng_downloadTaskWithRequest:));
    if (!ng_orig_downloadTaskWithRequest_completionHandler)
        ng_orig_downloadTaskWithRequest_completionHandler = (void*)NGReplaceInstance(cls,
            @selector(downloadTaskWithRequest:completionHandler:),
            @selector(ng_downloadTaskWithRequest:completionHandler:));
    if (!ng_orig_dataTaskWithURL)
        ng_orig_dataTaskWithURL = (void*)NGReplaceInstance(cls,
            @selector(dataTaskWithURL:), @selector(ng_dataTaskWithURL:));
    if (!ng_orig_dataTaskWithURL_completionHandler)
        ng_orig_dataTaskWithURL_completionHandler = (void*)NGReplaceInstance(cls,
            @selector(dataTaskWithURL:completionHandler:),
            @selector(ng_dataTaskWithURL:completionHandler:));
    if (!ng_orig_downloadTaskWithURL)
        ng_orig_downloadTaskWithURL = (void*)NGReplaceInstance(cls,
            @selector(downloadTaskWithURL:), @selector(ng_downloadTaskWithURL:));
    if (!ng_orig_downloadTaskWithURL_completionHandler)
        ng_orig_downloadTaskWithURL_completionHandler = (void*)NGReplaceInstance(cls,
            @selector(downloadTaskWithURL:completionHandler:),
            @selector(ng_downloadTaskWithURL:completionHandler:));

    // --- NSURLConnection（4） ---
    if (!ng_orig_sendSynchronousRequest)
        ng_orig_sendSynchronousRequest = (void*)NGReplaceClass([NSURLConnection class],
            @selector(sendSynchronousRequest:returningResponse:error:),
            @selector(ng_sendSynchronousRequest:returningResponse:error:));
    if (!ng_orig_sendAsynchronousRequest)
        ng_orig_sendAsynchronousRequest = (void*)NGReplaceClass([NSURLConnection class],
            @selector(sendAsynchronousRequest:queue:completionHandler:),
            @selector(ng_sendAsynchronousRequest:queue:completionHandler:));
    if (!ng_orig_connectionWithRequest)
        ng_orig_connectionWithRequest = (void*)NGReplaceClass([NSURLConnection class],
            @selector(connectionWithRequest:delegate:),
            @selector(ng_connectionWithRequest:delegate:));
    if (!ng_orig_initWithRequest_delegate_startImmediately)
        ng_orig_initWithRequest_delegate_startImmediately = (void*)NGReplaceInstance([NSURLConnection class],
            @selector(initWithRequest:delegate:startImmediately:),
            @selector(ng_initWithRequest:delegate:startImmediately:));

    // 后台会话（样本字符串 __NSURLBackgroundSession）：复用同一套 NSURLSession hook
    Class bgCls = NSClassFromString(@"__NSURLBackgroundSession");
    if (bgCls) {
        if (ng_orig_dataTaskWithRequest)
            NGReplaceInstance(bgCls, @selector(dataTaskWithRequest:), @selector(ng_dataTaskWithRequest:));
        if (ng_orig_dataTaskWithRequest_completionHandler)
            NGReplaceInstance(bgCls, @selector(dataTaskWithRequest:completionHandler:),
                              @selector(ng_dataTaskWithRequest:completionHandler:));
        if (ng_orig_downloadTaskWithRequest)
            NGReplaceInstance(bgCls, @selector(downloadTaskWithRequest:), @selector(ng_downloadTaskWithRequest:));
        if (ng_orig_uploadTaskWithRequest_fromData)
            NGReplaceInstance(bgCls, @selector(uploadTaskWithRequest:fromData:),
                              @selector(ng_uploadTaskWithRequest:fromData:));
    }
    (void)meta;

    self.installed = YES;
    [[NSUserDefaults standardUserDefaults] setBool:YES forKey:kNGInstalledKey];
    NSLog(@"[NRNetGuard] installed (UA=%@)", [self userAgent]);
}

- (void)uninstall {
    if (!self.installed) return;
    Class cls = [NSURLSession class];
    Class nsc = [NSURLConnection class];

    // 还原原 IMP（把静态保存的原 IMP 写回）
#define NG_RESTORE_I(cls_, sel_, var_) do { \
        if (var_) { class_replaceMethod(cls_, sel_, (IMP)(var_), NULL); var_ = NULL; } \
    } while (0)
#define NG_RESTORE_C(cls_, sel_, var_) do { \
        if (var_) { class_replaceMethod(object_getClass(cls_), sel_, (IMP)(var_), NULL); var_ = NULL; } \
    } while (0)

    NG_RESTORE_C(cls, @selector(sessionWithConfiguration:), ng_orig_sessionWithConfiguration);
    NG_RESTORE_C(cls, @selector(sessionWithConfiguration:delegate:delegateQueue:),
                 ng_orig_sessionWithConfiguration_delegate_delegateQueue);
    NG_RESTORE_C(cls, @selector(sharedSession), ng_orig_sharedSession);

    NG_RESTORE_I(cls, @selector(dataTaskWithRequest:), ng_orig_dataTaskWithRequest);
    NG_RESTORE_I(cls, @selector(dataTaskWithRequest:completionHandler:),
                 ng_orig_dataTaskWithRequest_completionHandler);
    NG_RESTORE_I(cls, @selector(dataTaskWithRequest:delegate:), ng_orig_dataTaskWithRequest_delegate);
    NG_RESTORE_I(cls, @selector(uploadTaskWithRequest:fromFile:), ng_orig_uploadTaskWithRequest_fromFile);
    NG_RESTORE_I(cls, @selector(uploadTaskWithRequest:fromFile:completionHandler:),
                 ng_orig_uploadTaskWithRequest_fromFile_completionHandler);
    NG_RESTORE_I(cls, @selector(uploadTaskWithRequest:fromData:), ng_orig_uploadTaskWithRequest_fromData);
    NG_RESTORE_I(cls, @selector(uploadTaskWithRequest:fromData:completionHandler:),
                 ng_orig_uploadTaskWithRequest_fromData_completionHandler);
    NG_RESTORE_I(cls, @selector(uploadTaskWithStreamedRequest:), ng_orig_uploadTaskWithStreamedRequest);
    NG_RESTORE_I(cls, @selector(uploadTaskWithStreamedRequest:completionHandler:),
                 ng_orig_uploadTaskWithStreamedRequest_completionHandler);
    NG_RESTORE_I(cls, @selector(downloadTaskWithRequest:), ng_orig_downloadTaskWithRequest);
    NG_RESTORE_I(cls, @selector(downloadTaskWithRequest:completionHandler:),
                 ng_orig_downloadTaskWithRequest_completionHandler);
    NG_RESTORE_I(cls, @selector(dataTaskWithURL:), ng_orig_dataTaskWithURL);
    NG_RESTORE_I(cls, @selector(dataTaskWithURL:completionHandler:),
                 ng_orig_dataTaskWithURL_completionHandler);
    NG_RESTORE_I(cls, @selector(downloadTaskWithURL:), ng_orig_downloadTaskWithURL);
    NG_RESTORE_I(cls, @selector(downloadTaskWithURL:completionHandler:),
                 ng_orig_downloadTaskWithURL_completionHandler);

    NG_RESTORE_C(nsc, @selector(sendSynchronousRequest:returningResponse:error:),
                 ng_orig_sendSynchronousRequest);
    NG_RESTORE_C(nsc, @selector(sendAsynchronousRequest:queue:completionHandler:),
                 ng_orig_sendAsynchronousRequest);
    NG_RESTORE_C(nsc, @selector(connectionWithRequest:delegate:), ng_orig_connectionWithRequest);
    NG_RESTORE_I(nsc, @selector(initWithRequest:delegate:startImmediately:),
                 ng_orig_initWithRequest_delegate_startImmediately);

    Class bgCls = NSClassFromString(@"__NSURLBackgroundSession");
    if (bgCls) {
        if (ng_orig_dataTaskWithRequest)
            class_replaceMethod(bgCls, @selector(dataTaskWithRequest:), (IMP)ng_orig_dataTaskWithRequest, NULL);
    }
#undef NG_RESTORE_I
#undef NG_RESTORE_C

    self.installed = NO;
    [[NSUserDefaults standardUserDefaults] setBool:NO forKey:kNGInstalledKey];
}

@end

#pragma mark - NSURLSession (NRNetGuard)

@implementation NSURLSession (NRNetGuard)

+ (NSURLSession*)ng_sessionWithConfiguration:(NSURLSessionConfiguration*)configuration {
    NSURLSessionConfiguration* cfg = [[NRNetGuard class] ng_applyProxyToConfiguration:configuration];
    if (!ng_orig_sessionWithConfiguration) return nil;
    return ng_orig_sessionWithConfiguration(self, @selector(sessionWithConfiguration:), cfg);
}

+ (NSURLSession*)ng_sessionWithConfiguration:(NSURLSessionConfiguration*)configuration
                                    delegate:(id)delegate
                               delegateQueue:(NSOperationQueue*)queue {
    NSURLSessionConfiguration* cfg = [[NRNetGuard class] ng_applyProxyToConfiguration:configuration];
    if (!ng_orig_sessionWithConfiguration_delegate_delegateQueue) return nil;
    return ng_orig_sessionWithConfiguration_delegate_delegateQueue(
        self, @selector(sessionWithConfiguration:delegate:delegateQueue:), cfg, delegate, queue);
}

+ (NSURLSession*)ng_sharedSession {
    if (!ng_orig_sharedSession) return nil;
    return ng_orig_sharedSession(self, @selector(sharedSession));
}

- (NSURLSessionDataTask*)ng_dataTaskWithRequest:(NSURLRequest*)request {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_dataTaskWithRequest) return nil;
    return ng_orig_dataTaskWithRequest(self, @selector(dataTaskWithRequest:), r);
}

- (NSURLSessionDataTask*)ng_dataTaskWithRequest:(NSURLRequest*)request
                              completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_dataTaskWithRequest_completionHandler) return nil;
    return ng_orig_dataTaskWithRequest_completionHandler(
        self, @selector(dataTaskWithRequest:completionHandler:), r, completionHandler);
}

- (NSURLSessionDataTask*)ng_dataTaskWithRequest:(NSURLRequest*)request
                                       delegate:(id)delegate {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_dataTaskWithRequest_delegate) return nil;
    return ng_orig_dataTaskWithRequest_delegate(
        self, @selector(dataTaskWithRequest:delegate:), r, delegate);
}

- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromFile:(NSURL*)fileURL {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_uploadTaskWithRequest_fromFile) return nil;
    return ng_orig_uploadTaskWithRequest_fromFile(
        self, @selector(uploadTaskWithRequest:fromFile:), r, fileURL);
}

- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromFile:(NSURL*)fileURL
                                  completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_uploadTaskWithRequest_fromFile_completionHandler) return nil;
    return ng_orig_uploadTaskWithRequest_fromFile_completionHandler(
        self, @selector(uploadTaskWithRequest:fromFile:completionHandler:), r, fileURL, completionHandler);
}

- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromData:(NSData*)bodyData {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_uploadTaskWithRequest_fromData) return nil;
    return ng_orig_uploadTaskWithRequest_fromData(
        self, @selector(uploadTaskWithRequest:fromData:), r, bodyData);
}

- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromData:(NSData*)bodyData
                                  completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_uploadTaskWithRequest_fromData_completionHandler) return nil;
    return ng_orig_uploadTaskWithRequest_fromData_completionHandler(
        self, @selector(uploadTaskWithRequest:fromData:completionHandler:), r, bodyData, completionHandler);
}

- (NSURLSessionUploadTask*)ng_uploadTaskWithStreamedRequest:(NSURLRequest*)request {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_uploadTaskWithStreamedRequest) return nil;
    return ng_orig_uploadTaskWithStreamedRequest(
        self, @selector(uploadTaskWithStreamedRequest:), r);
}

- (NSURLSessionUploadTask*)ng_uploadTaskWithStreamedRequest:(NSURLRequest*)request
                                          completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_uploadTaskWithStreamedRequest_completionHandler) return nil;
    return ng_orig_uploadTaskWithStreamedRequest_completionHandler(
        self, @selector(uploadTaskWithStreamedRequest:completionHandler:), r, completionHandler);
}

- (NSURLSessionDownloadTask*)ng_downloadTaskWithRequest:(NSURLRequest*)request {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_downloadTaskWithRequest) return nil;
    return ng_orig_downloadTaskWithRequest(
        self, @selector(downloadTaskWithRequest:), r);
}

- (NSURLSessionDownloadTask*)ng_downloadTaskWithRequest:(NSURLRequest*)request
                                     completionHandler:(void (^)(NSURL*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_downloadTaskWithRequest_completionHandler) return nil;
    return ng_orig_downloadTaskWithRequest_completionHandler(
        self, @selector(downloadTaskWithRequest:completionHandler:), r, completionHandler);
}

- (NSURLSessionDataTask*)ng_dataTaskWithURL:(NSURL*)url {
    NSURLRequest* r = NGRewriteURL(url);
    if (!ng_orig_dataTaskWithURL) return nil;
    return ng_orig_dataTaskWithURL(self, @selector(dataTaskWithURL:), r.URL ?: url);
}

- (NSURLSessionDataTask*)ng_dataTaskWithURL:(NSURL*)url
                          completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NGRewriteURL(url);
    if (!ng_orig_dataTaskWithURL_completionHandler) return nil;
    return ng_orig_dataTaskWithURL_completionHandler(
        self, @selector(dataTaskWithURL:completionHandler:), r.URL ?: url, completionHandler);
}

- (NSURLSessionDownloadTask*)ng_downloadTaskWithURL:(NSURL*)url {
    NSURLRequest* r = NGRewriteURL(url);
    if (!ng_orig_downloadTaskWithURL) return nil;
    return ng_orig_downloadTaskWithURL(self, @selector(downloadTaskWithURL:), r.URL ?: url);
}

- (NSURLSessionDownloadTask*)ng_downloadTaskWithURL:(NSURL*)url
                                 completionHandler:(void (^)(NSURL*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NGRewriteURL(url);
    if (!ng_orig_downloadTaskWithURL_completionHandler) return nil;
    return ng_orig_downloadTaskWithURL_completionHandler(
        self, @selector(downloadTaskWithURL:completionHandler:), r.URL ?: url, completionHandler);
}

@end

#pragma mark - NSURLConnection (NRNetGuard)

@implementation NSURLConnection (NRNetGuard)

+ (NSData*)ng_sendSynchronousRequest:(NSURLRequest*)request
                   returningResponse:(NSURLResponse**)response
                               error:(NSError**)error {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_sendSynchronousRequest) return nil;
    return ng_orig_sendSynchronousRequest(
        self, @selector(sendSynchronousRequest:returningResponse:error:), r, response, error);
}

+ (void)ng_sendAsynchronousRequest:(NSURLRequest*)request
                             queue:(NSOperationQueue*)queue
                 completionHandler:(void (^)(NSURLResponse*, NSData*, NSError*))handler {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_sendAsynchronousRequest) return;
    ng_orig_sendAsynchronousRequest(
        self, @selector(sendAsynchronousRequest:queue:completionHandler:), r, queue, handler);
}

+ (NSURLConnection*)ng_connectionWithRequest:(NSURLRequest*)request delegate:(id)delegate {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_connectionWithRequest) return nil;
    return ng_orig_connectionWithRequest(
        self, @selector(connectionWithRequest:delegate:), r, delegate);
}

- (instancetype)ng_initWithRequest:(NSURLRequest*)request
                          delegate:(id)delegate
                startImmediately:(BOOL)startImmediately {
    NSURLRequest* r = NGRewrite(request);
    if (!ng_orig_initWithRequest_delegate_startImmediately) return nil;
    return ng_orig_initWithRequest_delegate_startImmediately(
        self, @selector(initWithRequest:delegate:startImmediately:),
        r, delegate, startImmediately);
}

@end
