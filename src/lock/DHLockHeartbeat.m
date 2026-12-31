// DHLockHeartbeat.m - 远程锁机心跳模块实现（复刻自 36ca0ba29f16.dylib）
#import "lock/DHLockHeartbeat.h"
#import <UIKit/UIKit.h>
#import <Security/Security.h>
#import <sys/stat.h>
#import <mach-o/dyld.h>

static NSString* const kSvcDevice = @"com.quanneng.ioslock.device";
static NSString* const kDefFirstLaunchAt    = @"dhlock.firstLaunchAt";
static NSString* const kDefLastAllowAt      = @"dhlock.lastAllowAt";
static NSString* const kDefLastDecisionAllow= @"dhlock.lastDecisionAllow";
static NSString* const kDefLastBlocking     = @"dhlock.lastBlocking";
static NSString* const kDefLastTitle        = @"dhlock.lastTitle";
static NSString* const kDefLastMessage      = @"dhlock.lastMessage";
static NSString* const kDefLastNetworkAck   = @"dhlock.lastNetworkAck";
static NSString* const kDefaultAPI   = @"https://swotzz.cn/api/ios-lock/heartbeat";
static NSString* const kDefaultBackup= @"https://nmksuz.cn/api/ios-lock/heartbeat";
static NSString* const kDefaultTemplate = @"DHLOCK_TEMPLATE_Q3_STANDARD";

#pragma mark - Keychain 设备标识

static NSString* DHLockLoadDeviceIdFromKeychain(void) {
    NSDictionary* q = @{
        (__bridge id)kSecClass: (__bridge id)kSecClassGenericPassword,
        (__bridge id)kSecAttrService: kSvcDevice,
        (__bridge id)kSecReturnData: @YES,
        (__bridge id)kSecMatchLimit: (__bridge id)kSecMatchLimitOne
    };
    CFTypeRef result = NULL;
    OSStatus st = SecItemCopyMatching((__bridge CFDictionaryRef)q, &result);
    if (st == errSecSuccess && result) {
        NSData* d = (__bridge_transfer NSData*)result;
        return [[NSString alloc] initWithData:d encoding:NSUTF8StringEncoding];
    }
    NSString* uuid = [[NSUUID UUID] UUIDString];
    NSData* d = [uuid dataUsingEncoding:NSUTF8StringEncoding];
    NSDictionary* add = @{
        (__bridge id)kSecClass: (__bridge id)kSecClassGenericPassword,
        (__bridge id)kSecAttrService: kSvcDevice,
        (__bridge id)kSecAttrAccount: @"device",
        (__bridge id)kSecValueData: d,
        (__bridge id)kSecAttrAccessible: (__bridge id)kSecAttrAccessibleAfterFirstUnlock
    };
    SecItemAdd((__bridge CFDictionaryRef)add, NULL);
    return uuid;
}

@interface DHLockHeartbeatDelegate () <NSURLSessionDelegate>
@property (nonatomic, strong) NSURLSession* session;
@property (nonatomic, strong) id observer;
@property (nonatomic, assign) NSTimeInterval retryDelay;
@property (nonatomic, assign) BOOL started;
@end

// applyResponse: 为 @implementation 内私有方法，helper 前置声明（避免未声明方法告警）
@interface DHLockHeartbeatDelegate (DHLockHeartbeatPrivate)
- (void)applyResponse:(NSDictionary*)json;
@end

// ============================================================================
// 心跳 POST 请求构造（sendHeartbeatWithCompletion / sendHeartbeatToURL:body:completion: 共用）
// ============================================================================
static NSMutableURLRequest* DHLockJSONPostRequest(NSURL* url, NSData* body) {
    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];
    req.HTTPMethod = @"POST";
    req.HTTPBody = body;
    [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    return req;
}

// applyResponse → 决策 → 回调 尾段（主站 / 备用域名两条回调共用）
static void DHLockApplyJSONAndComplete(DHLockHeartbeatDelegate* s, NSDictionary* json,
                                       void (^completion)(DHLockDecision, NSDictionary*, NSError*)) {
    [s applyResponse:json];
    DHLockDecision d = s.blocking ? DHLockDecisionBlock : DHLockDecisionAllow;
    if (completion) completion(d, json, nil);
}

@implementation DHLockHeartbeatDelegate

+ (instancetype)shared {
    static DHLockHeartbeatDelegate* inst;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[DHLockHeartbeatDelegate alloc] init]; });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _deviceId = DHLockLoadDeviceIdFromKeychain();
        NSBundle* b = [NSBundle mainBundle];
        _appVersion = [b objectForInfoDictionaryKey:@"CFBundleShortVersionString"] ?: @"0";
        UIDevice* dev = [UIDevice currentDevice];
        _osVersion = dev.systemVersion ?: @"";
        _deviceModel = dev.model ?: @"iPhone";

        NSDictionary* env = NSProcessInfo.processInfo.environment;
        NSString* api = env[@"DHLOCK_API_URL"] ?: kDefaultAPI;
        NSString* bak = env[@"DHLOCK_BACKUP_URL"] ?: kDefaultBackup;
        _apiURL = [NSURL URLWithString:api];
        _backupURL = [NSURL URLWithString:bak];
        _token = env[@"DHLOCK_TOKEN"];
        _retryDelay = 30.0;

        NSURLSessionConfiguration* cfg =
            [NSURLSessionConfiguration ephemeralSessionConfiguration];
        cfg.timeoutIntervalForRequest = 15.0;
        cfg.HTTPAdditionalHeaders = @{ @"Content-Type": @"application/json" };
        _session = [NSURLSession sessionWithConfiguration:cfg
                                                 delegate:self
                                             delegateQueue:nil];
        [self recordFirstLaunchIfNeeded];
    }
    return self;
}

- (void)recordFirstLaunchIfNeeded {
    NSUserDefaults* ud = [NSUserDefaults standardUserDefaults];
    if (![ud objectForKey:kDefFirstLaunchAt]) {
        [ud setObject:@([[NSDate date] timeIntervalSince1970]) forKey:kDefFirstLaunchAt];
        [ud synchronize];
    }
}

- (void)start {
    if (self.started) return;
    self.started = YES;
    __weak typeof(self) weakSelf = self;
    self.observer = [[NSNotificationCenter defaultCenter]
        addObserverForName:UIApplicationDidBecomeActiveNotification
                    object:nil
                     queue:[NSOperationQueue mainQueue]
                usingBlock:^(NSNotification* n) {
                    [weakSelf sendHeartbeatWithCompletion:^(DHLockDecision decision,
                                                           NSDictionary* response,
                                                           NSError* error) {
                        if (error) {
                            [weakSelf scheduleRetry];
                        }
                    }];
                }];
}

- (NSDictionary*)heartbeatPayload {
    NSMutableDictionary* body = [NSMutableDictionary dictionary];
    body[@"deviceId"]      = self.deviceId ?: @"";
    body[@"appVersion"]    = self.appVersion ?: @"";
    body[@"osVersion"]     = self.osVersion ?: @"";
    body[@"deviceModel"]   = self.deviceModel ?: @"";
    body[@"template"]      = kDefaultTemplate;
    if (self.token.length) body[@"token"] = self.token;
    body[@"firstLaunchAt"] = [[NSUserDefaults standardUserDefaults]
                                objectForKey:kDefFirstLaunchAt] ?: @0;
    return body;
}

- (void)sendHeartbeatWithCompletion:(void (^)(DHLockDecision, NSDictionary*, NSError*))completion {
    NSData* data = [NSJSONSerialization dataWithJSONObject:[self heartbeatPayload]
                                                   options:0 error:NULL];
    if (!data) {
        if (completion) completion(DHLockDecisionUnknown, nil, nil);
        return;
    }

    NSMutableURLRequest* req = DHLockJSONPostRequest(self.apiURL, data);

    __weak typeof(self) weakSelf = self;
    NSURLSessionDataTask* task =
        [self.session dataTaskWithRequest:req
                        completionHandler:^(NSData* respData, NSURLResponse* resp, NSError* err) {
        DHLockHeartbeatDelegate* s = weakSelf;
        if (!s) return;

        if (err || respData.length == 0) {
            // 主站失败 → 切备用域名
            if (s.backupURL && ![s.backupURL isEqual:req.URL]) {
                [s sendHeartbeatToURL:s.backupURL body:data completion:completion];
                return;
            }
            if (completion) completion(DHLockDecisionUnknown, nil, err);
            return;
        }
        NSInteger code = [(NSHTTPURLResponse*)resp statusCode];
        NSDictionary* json = [NSJSONSerialization JSONObjectWithData:respData options:0 error:NULL];
        if (code != 200 || ![json isKindOfClass:[NSDictionary class]]) {
            if (completion) completion(DHLockDecisionUnknown, nil, err ?: [NSError errorWithDomain:@"dhlock" code:code userInfo:nil]);
            return;
        }
        DHLockApplyJSONAndComplete(s, json, completion);
    }];
    [task resume];
}

- (void)sendHeartbeatToURL:(NSURL*)url
                      body:(NSData*)data
                completion:(void (^)(DHLockDecision, NSDictionary*, NSError*))completion {
    NSMutableURLRequest* req = DHLockJSONPostRequest(url, data);

    __weak typeof(self) weakSelf = self;
    NSURLSessionDataTask* task =
        [self.session dataTaskWithRequest:req
                        completionHandler:^(NSData* respData, NSURLResponse* resp, NSError* err) {
        DHLockHeartbeatDelegate* s = weakSelf;
        if (!s) return;
        if (err || respData.length == 0) {
            if (completion) completion(DHLockDecisionUnknown, nil, err);
            return;
        }
        NSDictionary* json = [NSJSONSerialization JSONObjectWithData:respData options:0 error:NULL];
        if (![json isKindOfClass:[NSDictionary class]]) {
            if (completion) completion(DHLockDecisionUnknown, nil, err);
            return;
        }
        DHLockApplyJSONAndComplete(s, json, completion);
    }];
    [task resume];
}

- (void)applyResponse:(NSDictionary*)json {
    NSUserDefaults* ud = [NSUserDefaults standardUserDefaults];
    BOOL blocking = [json[@"blocking"] boolValue];
    NSString* title   = [json[@"title"] isKindOfClass:[NSString class]] ? json[@"title"] : @"";
    NSString* message = [json[@"message"] isKindOfClass:[NSString class]] ? json[@"message"] : @"";
    self.blocking    = blocking;
    self.lastTitle   = title;
    self.lastMessage = message;

    [ud setBool:blocking forKey:kDefLastBlocking];
    [ud setBool:!blocking forKey:kDefLastDecisionAllow];
    [ud setObject:(title ?: @"") forKey:kDefLastTitle];
    [ud setObject:(message ?: @"") forKey:kDefLastMessage];
    [ud setObject:@([[NSDate date] timeIntervalSince1970]) forKey:kDefLastNetworkAck];
    if (!blocking) {
        [ud setObject:@([[NSDate date] timeIntervalSince1970]) forKey:kDefLastAllowAt];
    }
    [ud synchronize];

    if (blocking) {
        dispatch_async(dispatch_get_main_queue(), ^{
            [self presentBlockingAlertWithTitle:title message:message];
        });
        if ([json[@"terminate"] boolValue] || [json[@"exit"] boolValue]) {
            [self terminateProcess];
        }
    }
}

- (void)presentBlockingAlertWithTitle:(NSString*)title message:(NSString*)message {
    UIViewController* root = nil;
    for (UIScene* sc in UIApplication.sharedApplication.connectedScenes) {
        if ([sc isKindOfClass:[UIWindowScene class]]) {
            for (UIWindow* w in ((UIWindowScene*)sc).windows) {
                if (w.isKeyWindow) { root = w.rootViewController; break; }
            }
        }
        if (root) break;
    }
    if (!root) return;

    UIAlertController* ac =
        [UIAlertController alertControllerWithTitle:title ?: @""
                                            message:message ?: @""
                                     preferredStyle:UIAlertControllerStyleAlert];
    // 无 handler 的 action：不可关闭，复刻远端锁机弹窗
    UIAlertAction* act = [UIAlertAction actionWithTitle:@"确定"
                                                 style:UIAlertActionStyleDefault
                                               handler:nil];
    [ac addAction:act];
    [root presentViewController:ac animated:YES completion:nil];
}

- (void)scheduleRetry {
    __weak typeof(self) weakSelf = self;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(self.retryDelay * NSEC_PER_SEC)),
                   dispatch_get_main_queue(), ^{
        [weakSelf sendHeartbeatWithCompletion:^(DHLockDecision d, NSDictionary* r, NSError* e) {
            if (e) [weakSelf scheduleRetry];
        }];
    });
}

- (void)terminateProcess {
    // 对应原 dylib imported _exit
    _exit(0);
}

#pragma mark - NSURLSessionDelegate

- (void)URLSession:(NSURLSession*)session didReceiveChallenge:(NSURLAuthenticationChallenge*)challenge
 completionHandler:(void (^)(NSURLSessionAuthChallengeDisposition, NSURLCredential*))completionHandler {
    completionHandler(NSURLSessionAuthChallengePerformDefaultHandling, nil);
}

#pragma mark - NSURLSessionTaskDelegate（样本 36ca0ba29f16.dylib 唯一方法）

// - (void)URLSession:task:willPerformHTTPRedirection:newRequest:completionHandler:
// 样本 imp=0x4000 types=v56@0:8@16@24@32@40@?48
// 行为：跟踪重定向（允许继续），把 3xx 目标记到 lastMessage 里，避免心跳被重定向到未知域后丢失。
- (void)URLSession:(NSURLSession*)session
              task:(NSURLSessionTask*)task
willPerformHTTPRedirection:(NSHTTPURLResponse*)response
        newRequest:(NSURLRequest*)request
 completionHandler:(void (^)(NSURLRequest* _Nullable))completionHandler {
    NSURL* from = task.originalRequest.URL;
    NSURL* to = request.URL;
    NSLog(@"[DHLockHeartbeat] redirect %@ -> %@ (status=%ld)",
          from, to, (long)response.statusCode);
    if (to.absoluteString.length > 0) {
        self.lastMessage = [NSString stringWithFormat:@"redirect:%@", to.host ?: @""];
    }
    // 只跟随到 http/https；其它 scheme 拒绝（cancel）
    NSString* scheme = to.scheme.lowercaseString ?: @"";
    if ([scheme isEqualToString:@"http"] || [scheme isEqualToString:@"https"]) {
        completionHandler(request);
    } else {
        completionHandler(nil);
    }
}

@end
