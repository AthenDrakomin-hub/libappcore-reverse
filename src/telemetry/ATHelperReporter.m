// ATHelperReporter.m - ATHelper 上报 + 签名指令 + 反调试自检（按样本符号全量复刻）
// 复刻自 samples/unpacked/Payload/OPEN.app/Frameworks/AppRuntime/ATHelper.dylib
// 类: ATCommandBean(6 类方法 + 9 属性) / ATTools(57 方法 + 19 ivar)
// 字符串证据见 .slb-scratch/strings/Frameworks_AppRuntime_ATHelper.dylib.txt
#import "telemetry/ATHelperReporter.h"
#import <UIKit/UIKit.h>
#import <CommonCrypto/CommonHMAC.h>
#import <CommonCrypto/CommonDigest.h>
#import <mach-o/dyld.h>
#import <mach-o/loader.h>
#import <mach-o/fat.h>
#import <sys/stat.h>
#import <sys/sysctl.h>
#import <sys/ptrace.h>
#import <Security/Security.h>

static NSString* const kATInstallMarker  = @"ATHelperInstallMarker";
static NSString* const kATInstallId      = @"ATHelperInstallId";
static NSString* const kATDefaultServer  = @"https://hwvpn.top/ok";
static NSString* const kATDefaultHeader  = @"fde5j1f8a9e6b818";   // 样本内常量串
static NSString* const kATDylibName      = @"ATHelper.dylib";
static NSString* const kATSysInfoMachine = @"hw.machine";

#pragma mark - ATCommandBean

@interface ATCommandBean ()
@property (nonatomic, copy, readwrite) NSString* header;
@property (nonatomic, assign, readwrite) NSUInteger repeatInterval;
@property (nonatomic, copy, readwrite) NSArray* servers;
@property (nonatomic, assign, readwrite) BOOL strictMode;
@property (nonatomic, assign, readwrite) BOOL signedResponseMode;
@property (nonatomic, assign, readwrite) BOOL hardlockMode;
@property (nonatomic, copy, readwrite) NSString* flagSignature;
@property (nonatomic, copy, readwrite) NSString* dylibSHA256;
@property (nonatomic, copy, readwrite) NSString* canonicalFlagPayload;
@end

@implementation ATCommandBean

// +[ATCommandBean optionsFromComponents:]  imp=0x1ae54
// 组件形如 "k=v"，无 '=' 的组件记为 k=1；空串忽略。
+ (NSDictionary*)optionsFromComponents:(NSArray*)components {
    NSMutableDictionary* opts = [NSMutableDictionary dictionary];
    if (![components isKindOfClass:[NSArray class]]) return [opts copy];
    for (id item in components) {
        if (![item isKindOfClass:[NSString class]]) continue;
        NSString* kv = [(NSString*)item stringByTrimmingCharactersInSet:
                            [NSCharacterSet whitespaceAndNewlineCharacterSet]];
        if (kv.length == 0) continue;
        NSRange r = [kv rangeOfString:@"="];
        if (r.location == NSNotFound) {
            opts[kv] = @"1";
        } else {
            NSString* k = [kv substringToIndex:r.location];
            NSString* v = [kv substringFromIndex:r.location + 1];
            k = [k stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceCharacterSet]];
            if (k.length) opts[k] = v ?: @"";
        }
    }
    return [opts copy];
}

// +[ATCommandBean boolValueForOptions:key:]  imp=0x1b1a4
+ (BOOL)boolValueForOptions:(NSDictionary*)options key:(NSString*)key {
    if (key.length == 0 || ![options isKindOfClass:[NSDictionary class]]) return NO;
    id v = options[key];
    if (!v) return NO;
    if ([v isKindOfClass:[NSString class]]) {
        NSString* s = [(NSString*)v lowercaseString];
        if (s.length == 0) return NO;
        if ([s isEqualToString:@"0"] || [s isEqualToString:@"false"] ||
            [s isEqualToString:@"no"] || [s isEqualToString:@"off"]) return NO;
        return YES;
    }
    if ([v isKindOfClass:[NSNumber class]]) return [(NSNumber*)v boolValue];
    return v != nil;
}

// +[ATCommandBean stringValueForOptions:keys:]  imp=0x1b294
+ (NSString*)stringValueForOptions:(NSDictionary*)options keys:(NSArray*)keys {
    if (![options isKindOfClass:[NSDictionary class]]) return nil;
    for (id k in keys) {
        if (![k isKindOfClass:[NSString class]]) continue;
        id v = options[k];
        if (v == nil) continue;
        if ([v isKindOfClass:[NSString class]] && [(NSString*)v length] == 0) continue;
        if ([v isKindOfClass:[NSNumber class]]) return [(NSNumber*)v stringValue];
        if ([v isKindOfClass:[NSString class]]) return v;
        return [v description];
    }
    return nil;
}

// +[ATCommandBean base64StringForString:]  imp=0x1b424
+ (NSString*)base64StringForString:(NSString*)string {
    if (![string isKindOfClass:[NSString class]] || string.length == 0) return @"";
    NSData* d = [string dataUsingEncoding:NSUTF8StringEncoding];
    return d ? [d base64EncodedStringWithOptions:0] : @"";
}

// +[ATCommandBean canonicalFlagPayloadWithHeader:repeatIntervalText:servers:options:]  imp=0x1b4d8
// 样本串: "header=%@" "repeat=%@" "servers=%@" "option.%@=%@" "|" 拼装；
// 载荷格式串证据: @"%@|%@|%.0f|%@|%@"
+ (NSString*)canonicalFlagPayloadWithHeader:(NSString*)header
                         repeatIntervalText:(NSString*)repeatIntervalText
                                    servers:(NSArray*)servers
                                    options:(NSDictionary*)options {
    NSMutableArray<NSString*>* parts = [NSMutableArray array];
    NSArray<NSString*>* srv = [servers isKindOfClass:[NSArray class]] ? servers : @[];
    NSMutableArray<NSString*>* cleaned = [NSMutableArray array];
    for (id s in srv) {
        if (![s isKindOfClass:[NSString class]]) continue;
        NSString* t = [(NSString*)s stringByTrimmingCharactersInSet:
                          [NSCharacterSet whitespaceAndNewlineCharacterSet]];
        if (t.length) [cleaned addObject:t];
    }
    [parts addObject:header ?: @""];
    [parts addObject:repeatIntervalText ?: @""];
    [parts addObject:[cleaned componentsJoinedByString:@","]];
    NSDictionary* opts = [options isKindOfClass:[NSDictionary class]] ? options : @{};
    NSArray<NSString*>* keys = [opts.allKeys sortedArrayUsingSelector:@selector(compare:)];
    NSString* optStr = @"";
    if (keys.count) {
        NSMutableArray<NSString*>* kvs = [NSMutableArray array];
        for (NSString* k in keys) {
            id v = opts[k];
            NSString* sv = [v isKindOfClass:[NSString class]] ? v : [v description];
            [kvs addObject:[NSString stringWithFormat:@"option.%@=%@", k, sv ?: @""]];
        }
        optStr = [kvs componentsJoinedByString:@"&"];
    }
    [parts addObject:optStr];
    return [parts componentsJoinedByString:@"|"];
}

// +[ATCommandBean loadFromMainBundle]  imp=0x1b8f4
// 读取 main bundle 内 flag 文件（或 Info.plist 的 ATFlag 键），解析为 header|repeat|servers|options
+ (instancetype)loadFromMainBundle {
    NSBundle* b = [NSBundle mainBundle];
    NSString* flagString = nil;
    NSArray<NSString*>* candidates = @[@"flag", @"flag.txt", @"ATFlag", @"ATHelper.flag"];
    for (NSString* name in candidates) {
        NSString* p = [b pathForResource:name.stringByDeletingPathExtension
                                  ofType:name.pathExtension.length ? name.pathExtension : nil];
        if (!p) {
            p = [[b bundlePath] stringByAppendingPathComponent:name];
            if (![[NSFileManager defaultManager] fileExistsAtPath:p]) continue;
        }
        NSData* d = [NSData dataWithContentsOfFile:p];
        if (!d.length) continue;
        flagString = [[NSString alloc] initWithData:d encoding:NSUTF8StringEncoding];
        if (flagString.length) break;
    }
    if (flagString.length == 0) {
        id v = [b objectForInfoDictionaryKey:@"ATFlag"];
        if ([v isKindOfClass:[NSString class]]) flagString = v;
    }
    ATCommandBean* bean = nil;
    if (flagString.length) {
        flagString = [flagString stringByTrimmingCharactersInSet:
                          [NSCharacterSet whitespaceAndNewlineCharacterSet]];
        bean = [self beanWithFlagString:flagString];
    }
    if (!bean) {
        bean = [[ATCommandBean alloc] init];
        bean.header = kATDefaultHeader;
        bean.repeatInterval = 60;
        bean.servers = @[kATDefaultServer];
        bean.strictMode = NO;
        bean.signedResponseMode = NO;
        bean.hardlockMode = NO;
        bean.canonicalFlagPayload =
            [self canonicalFlagPayloadWithHeader:bean.header
                             repeatIntervalText:[NSString stringWithFormat:@"%.0f",
                                                     (double)bean.repeatInterval]
                                        servers:bean.servers
                                        options:@{}];
    }
    // agent.txt（可选，覆盖 agent 选项）
    NSString* agentPath = [b pathForResource:@"agent" ofType:@"txt"];
    NSData* agentData = agentPath ? [NSData dataWithContentsOfFile:agentPath] : nil;
    if (agentData.length) {
        NSString* agent = [[NSString alloc] initWithData:agentData
                                                encoding:NSUTF8StringEncoding];
        agent = [agent stringByTrimmingCharactersInSet:
                    [NSCharacterSet whitespaceAndNewlineCharacterSet]];
        if (agent.length) {
            NSLog(@"ATHelper: agent=%@", agent);
        }
    }
    return bean;
}

// 兼容旧名
+ (instancetype)beanWithFlagString:(NSString*)flagString {
    if (![flagString isKindOfClass:[NSString class]] || flagString.length == 0) return nil;
    NSArray<NSString*>* parts = [flagString componentsSeparatedByString:@"|"];
    if (parts.count < 2) {
        // 只有一段：视为 header
        ATCommandBean* bean = [[ATCommandBean alloc] init];
        bean.header = parts.firstObject ?: @"";
        bean.repeatInterval = 60;
        bean.servers = @[];
        return bean;
    }
    NSString* header = parts[0];
    NSString* repeatText = parts.count > 1 ? parts[1] : @"60";
    NSInteger idx = 2;
    NSString* serversStr = parts.count > idx ? parts[idx] : @"";
    NSArray<NSString*>* rawServers = serversStr.length
        ? [serversStr componentsSeparatedByString:@","] : @[];
    NSMutableArray<NSString*>* servers = [NSMutableArray array];
    for (NSString* s in rawServers) {
        NSString* t = [s stringByTrimmingCharactersInSet:
                          [NSCharacterSet whitespaceAndNewlineCharacterSet]];
        if (t.length == 0) continue;
        if (![t hasPrefix:@"http://"] && ![t hasPrefix:@"https://"]) {
            t = [@"https://" stringByAppendingString:t];
        }
        [servers addObject:t];
    }
    idx += 1;
    NSDictionary* opts = @{};
    if (parts.count > idx) {
        NSString* optStr = parts[idx];
        opts = [self optionsFromComponents:[optStr componentsSeparatedByString:@","]];
    }
    ATCommandBean* bean = [[ATCommandBean alloc] init];
    bean.header = header;
    bean.repeatInterval = (NSUInteger)MAX(1.0, [repeatText doubleValue]);
    bean.servers = [servers copy];
    bean.strictMode = [self boolValueForOptions:opts key:@"strict"];
    bean.signedResponseMode = [self boolValueForOptions:opts key:@"signed"];
    bean.hardlockMode = [self boolValueForOptions:opts key:@"hardlock"];
    bean.flagSignature = [self stringValueForOptions:opts keys:@[@"flagsign", @"flag_sig"]];
    bean.dylibSHA256 = [self stringValueForOptions:opts
                                              keys:@[@"dylibsha256", @"dylibhash", @"dylib_hash"]];
    bean.canonicalFlagPayload =
        [self canonicalFlagPayloadWithHeader:header
                         repeatIntervalText:repeatText
                                    servers:servers
                                    options:opts];
    return bean;
}

@end

#pragma mark - ATTools

@interface ATTools ()
@property (nonatomic, strong) ATCommandBean* commandBean;
@property (nonatomic, strong) NSURLSession* manager;          // 样本为 AFHTTPSessionManager
@property (nonatomic, strong) id reachabilityManager;         // 样本为 AFNetworkReachabilityManager
@property (nonatomic, assign) BOOL loading;
@property (nonatomic, assign) NSInteger curServerIdx;
@property (nonatomic, copy)   NSString* installId;
@property (nonatomic, assign) BOOL firstLaunch;
@property (nonatomic, assign) BOOL reportStarted;
@property (nonatomic, assign) BOOL reportSucceeded;
@property (nonatomic, assign) NSUInteger retryAttempt;
@property (nonatomic, assign) NSInteger lastReachabilityStatus;
@property (nonatomic, assign) BOOL strictLocalCheckPassed;
@property (nonatomic, assign) BOOL strictLocalCheckFailed;
@property (nonatomic, strong) NSMutableSet<NSString*>* seenResponseNonces;
@property (nonatomic, copy)   NSString* currentRequestNonce;
@property (nonatomic, strong) NSTimer* commandTimer;
@property (nonatomic, strong) NSTimer* retryTimer;
@property (nonatomic, strong) id alertDialog;                 // 样本为 GrantViewController
@property (nonatomic, strong) id strictLockDialog;            // 样本为 GrantViewController
// 第 80 轮：mainExecutableReferencesDylibLoadPath: / mainExecutableHasStrongDylibLoadCommand:
// 开头 4 行逐字同形 → 私有 helper（读主程序整文件 + 期望加载路径集合）
- (NSData*)mainExecutableDataWithLoadPaths:(NSArray<NSString*>**)outPaths
                                 dylibPath:(NSString*)dylibPath
                                bundlePath:(NSString*)bundlePath;
@end

@implementation ATTools

+ (instancetype)shared {
    static ATTools* inst;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[ATTools alloc] init]; });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _commandBean = [ATCommandBean loadFromMainBundle];
        NSURLSessionConfiguration* cfg = [NSURLSessionConfiguration ephemeralSessionConfiguration];
        cfg.timeoutIntervalForRequest = 20.0;
        _manager = [NSURLSession sessionWithConfiguration:cfg];
        _seenResponseNonces = [NSMutableSet set];
        _curServerIdx = 0;
        _retryAttempt = 0;
        _firstLaunch = YES;
        _currentRequestNonce = [[NSUUID UUID] UUIDString];
    }
    return self;
}

- (void)appStart {
    NSLog(@"ATHelper: init");
    [self prepareInstallInfo];
    [self setupReachabilityMonitor];
    if (self.commandBean.hardlockMode) {
        if (![self performHardlockLocalCheckWithDylibPath:[self currentDylibPath]
                                              bundlePath:[NSBundle mainBundle].bundlePath
                                                 failure:nil]) {
            return;
        }
    } else if (self.commandBean.strictMode) {
        if (![self ensureStrictLocalCheck]) return;
    }
    [self startReportRequest];
}

- (void)appHotStart {
    NSLog(@"ATHelper: retry because app active");
    [self retryReportNowWithLog:@"retry because app active"];
}

- (void)timerFired {
    [self startReportRequest];
}

#pragma mark - 上报主流程

- (void)runCommand:(void (^)(void))block {
    if (!block) return;
    if ([NSThread isMainThread]) block();
    else dispatch_async(dispatch_get_main_queue(), block);
}

- (void)startReportRequest {
    if (self.loading || self.reportStarted) return;
    self.loading = YES;
    self.reportStarted = YES;
    self.reportSucceeded = NO;
    self.curServerIdx = 0;
    self.currentRequestNonce = [[NSUUID UUID] UUIDString];
    NSLog(@"ATHelper: report start");

    NSDictionary* body = nil;
    @try {
        body = [self reportBody];
    } @catch (NSException* e) {
        NSLog(@"ATHelper: report failed build body exception=%@", e);
        self.loading = NO;
        [self scheduleReportRetry];
        return;
    }
    NSError* err = nil;
    NSData* bodyData = nil;
    @try {
        bodyData = [NSJSONSerialization dataWithJSONObject:body options:0 error:&err];
    } @catch (NSException* e) {
        NSLog(@"ATHelper: report failed build body exception=%@", e);
    }
    if (!bodyData) {
        NSLog(@"ATHelper: report failed build body error=%@", err);
        self.loading = NO;
        [self scheduleReportRetry];
        return;
    }
    [self sendReportBody:bodyData serverIdx:0];
}

- (void)sendReportBody:(NSData*)bodyData serverIdx:(NSInteger)idx {
    NSArray* servers = self.commandBean.servers.count ? self.commandBean.servers : @[kATDefaultServer];
    if (idx < 0 || (NSUInteger)idx >= servers.count) {
        NSLog(@"ATHelper: report failed");
        self.loading = NO;
        self.reportStarted = NO;
        [self scheduleReportRetry];
        return;
    }
    NSString* server = servers[idx];
    self.curServerIdx = idx;
    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:[NSURL URLWithString:server]];
    req.HTTPMethod = @"POST";
    req.HTTPBody = bodyData;
    [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    [req setValue:self.commandBean.header ?: kATDefaultHeader forHTTPHeaderField:@"X-AT-Header"];

    __weak typeof(self) weakSelf = self;
    NSURLSessionDataTask* task =
        [self.manager dataTaskWithRequest:req
                        completionHandler:^(NSData* data, NSURLResponse* resp, NSError* error) {
        ATTools* s = weakSelf;
        if (!s) return;
        if (error) {
            NSLog(@"ATHelper: report failed server=%@ error=%@", server, error);
            [s sendReportBody:bodyData serverIdx:idx + 1];
            return;
        }
        if (data.length == 0) {
            NSLog(@"ATHelper: report failed server=%@ empty response", server);
            [s sendReportBody:bodyData serverIdx:idx + 1];
            return;
        }
        NSDictionary* json = [s reportResponseDictionaryFromData:data server:server];
        if (![json isKindOfClass:[NSDictionary class]]) {
            NSLog(@"ATHelper: report failed server=%@ response=%@", server,
                  [s readableResponseFromData:data]);
            [s sendReportBody:bodyData serverIdx:idx + 1];
            return;
        }
        if (![s shouldAcceptResponseDictionary:json server:server]) {
            [s sendReportBody:bodyData serverIdx:idx + 1];
            return;
        }
        s.loading = NO;
        s.reportSucceeded = YES;
        s.reportStarted = NO;
        NSLog(@"ATHelper: report success, %@", server);
        [s runCommand:^{
            [s handleCommandResponse:json];
        }];
        [s scheduleCommandTimer];
    }];
    [task resume];
}

// -[ATTools sendReqWith:complete:]  imp=0x1ccbc
- (void)sendReqWith:(NSString*)server complete:(void (^)(id response, NSError* error))complete {
    NSData* bodyData = [NSJSONSerialization dataWithJSONObject:[self reportBody] options:0 error:NULL];
    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:[NSURL URLWithString:server]];
    req.HTTPMethod = @"POST";
    req.HTTPBody = bodyData;
    [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    NSURLSessionDataTask* task = [self.manager dataTaskWithRequest:req
                                                 completionHandler:^(NSData* data,
                                                                     NSURLResponse* resp,
                                                                     NSError* error) {
        if (complete) complete(data, error);
    }];
    [task resume];
}

// -[ATTools shouldAcceptResponseDictionary:server:]  imp=0x1d1bc
- (BOOL)shouldAcceptResponseDictionary:(NSDictionary*)dict server:(NSString*)server {
    if (![dict isKindOfClass:[NSDictionary class]]) return NO;
    if (self.commandBean.strictMode) {
        NSNumber* code = [self strictCodeNumberFromValue:dict[@"code"]];
        if (!code) {
            NSLog(@"ATHelper: strict report failed server=%@ invalid code=%@", server, dict[@"code"]);
            return NO;
        }
        if (code.integerValue != 0) {
            NSLog(@"ATHelper: strict report failed server=%@ unsupported code=%@", server, code);
            return NO;
        }
    }
    if (self.commandBean.signedResponseMode) {
        if (![self verifySignedResponseDictionary:dict server:server]) return NO;
    }
    return YES;
}

// -[ATTools strictCodeNumberFromValue:]  imp=0x1d34c
- (NSNumber*)strictCodeNumberFromValue:(id)value {
    if ([value isKindOfClass:[NSNumber class]]) return value;
    if ([value isKindOfClass:[NSString class]]) {
        NSString* s = [(NSString*)value stringByTrimmingCharactersInSet:
                          [NSCharacterSet whitespaceAndNewlineCharacterSet]];
        if (s.length == 0) return nil;
        NSNumberFormatter* f = [[NSNumberFormatter alloc] init];
        f.numberStyle = NSNumberFormatterDecimalStyle;
        return [f numberFromString:s];
    }
    return nil;
}

// -[ATTools strictTimestampNumberFromValue:]  imp=0x1d93c
- (NSNumber*)strictTimestampNumberFromValue:(id)value {
    return [self strictCodeNumberFromValue:value];
}

// -[ATTools signedResponsePayloadForDictionary:timestamp:nonce:]  imp=0x1da0c
- (NSData*)signedResponsePayloadForDictionary:(NSDictionary*)dict
                                    timestamp:(NSString*)ts
                                        nonce:(NSString*)nonce {
    NSArray* keys = [dict.allKeys sortedArrayUsingSelector:@selector(compare:)];
    NSMutableArray<NSString*>* parts = [NSMutableArray array];
    for (NSString* k in keys) {
        [parts addObject:[NSString stringWithFormat:@"%@=%@", k, [self reportStringFromValue:dict[k]]]];
    }
    [parts addObject:[NSString stringWithFormat:@"ts=%@", ts ?: @""]];
    [parts addObject:[NSString stringWithFormat:@"nonce=%@", nonce ?: @""]];
    NSString* s = [parts componentsJoinedByString:@"&"];
    return [s dataUsingEncoding:NSUTF8StringEncoding];
}

// -[ATTools verifySignedResponseDictionary:server:]  imp=0x1d4a4
- (BOOL)verifySignedResponseDictionary:(NSDictionary*)dict server:(NSString*)server {
    NSString* sign  = [self reportStringFromValue:dict[@"sign"]];
    NSString* nonce = [self reportStringFromValue:dict[@"nonce"]];
    NSString* ts    = [self reportStringFromValue:dict[@"ts"]];
    if (sign.length == 0 || nonce.length == 0 || ts.length == 0) {
        NSLog(@"ATHelper: signed report failed server=%@ missing sign/nonce/ts", server);
        return NO;
    }
    NSString* reqNonce = [self reportStringFromValue:dict[@"requestNonce"]];
    if (self.currentRequestNonce.length && reqNonce.length &&
        ![reqNonce isEqualToString:self.currentRequestNonce]) {
        NSLog(@"ATHelper: signed report failed server=%@ invalid requestNonce", server);
        return NO;
    }
    NSNumber* tsNum = [self strictTimestampNumberFromValue:ts];
    double now = [[NSDate date] timeIntervalSince1970];
    if (!tsNum || tsNum.doubleValue <= 0) {
        NSLog(@"ATHelper: signed report failed server=%@ invalid ts=%@", server, ts);
        return NO;
    }
    if (fabs(now - tsNum.doubleValue) > 300.0) {
        NSLog(@"ATHelper: signed report failed server=%@ expired ts=%@", server, ts);
        return NO;
    }
    if (![self rememberSignedResponseNonce:nonce server:server timestamp:ts]) {
        NSLog(@"ATHelper: signed report failed server=%@ replay nonce", server);
        return NO;
    }
    // 载荷: payload(base64) 优先，否则用响应字典本身
    NSData* payload = nil;
    id payloadVal = dict[@"payload"];
    if ([payloadVal isKindOfClass:[NSString class]] && [(NSString*)payloadVal length]) {
        @try {
            payload = [[NSData alloc] initWithBase64EncodedString:payloadVal options:0];
        } @catch (NSException* e) {
            NSLog(@"ATHelper: report failed server=%@ base64 exception=%@", server, e);
        }
    }
    if (!payload) {
        payload = [self signedResponsePayloadForDictionary:dict
                                                  timestamp:ts
                                                      nonce:nonce];
    }
    NSString* hex = [self hmacHexForPayload:payload];
    NSString* b64 = [self hmacBase64ForPayload:payload];
    if (![self constantTimeString:hex equals:sign] &&
        ![self constantTimeString:b64 equals:sign]) {
        NSLog(@"ATHelper: signed report failed server=%@ bad sign", server);
        return NO;
    }
    return YES;
}

// -[ATTools rememberSignedResponseNonce:server:timestamp:]  imp=0x1e2f0
- (BOOL)rememberSignedResponseNonce:(NSString*)nonce
                              server:(NSString*)server
                           timestamp:(NSString*)timestamp {
    if (nonce.length == 0 || server.length == 0) return NO;
    if (!self.seenResponseNonces) self.seenResponseNonces = [NSMutableSet set];
    NSString* key = [NSString stringWithFormat:@"%@|%@|%@", server, nonce, timestamp ?: @""];
    if ([self.seenResponseNonces containsObject:key]) return NO;
    if (self.seenResponseNonces.count > 4096) [self.seenResponseNonces removeAllObjects];
    [self.seenResponseNonces addObject:key];
    return YES;
}

#pragma mark - HMAC

static NSData* ATHMAC(NSData* key, NSData* payload) {
    unsigned char out[CC_SHA256_DIGEST_LENGTH];
    CCHmac(kCCHmacAlgSHA256, key.bytes, (CC_LONG)key.length,
           payload.bytes, (size_t)payload.length, out);
    return [NSData dataWithBytes:out length:sizeof(out)];
}

- (NSData*)hmacKeyData {
    NSString* key = self.commandBean.header.length ? self.commandBean.header : kATDefaultHeader;
    return [key dataUsingEncoding:NSUTF8StringEncoding];
}

// -[ATTools hmacDataForPayload:]  imp=0x1e0b8
- (NSData*)hmacDataForPayload:(NSData*)payload {
    if (!payload) return nil;
    return ATHMAC([self hmacKeyData], payload);
}

// -[ATTools hmacBase64ForPayload:]  imp=0x1df70
- (NSString*)hmacBase64ForPayload:(NSData*)payload {
    NSData* d = [self hmacDataForPayload:payload];
    return d ? [d base64EncodedStringWithOptions:0] : nil;
}

// -[ATTools hmacHexForPayload:]  imp=0x1dfe4
- (NSString*)hmacHexForPayload:(NSData*)payload {
    NSData* d = [self hmacDataForPayload:payload];
    if (!d) return nil;
    const uint8_t* p = d.bytes;
    NSMutableString* s = [NSMutableString stringWithCapacity:d.length * 2];
    for (NSUInteger i = 0; i < d.length; i++) [s appendFormat:@"%02x", p[i]];
    return s;
}

// -[ATTools constantTimeString:equals:]  imp=0x1e1c8
- (BOOL)constantTimeString:(NSString*)a equals:(NSString*)b {
    if (![a isKindOfClass:[NSString class]] || ![b isKindOfClass:[NSString class]]) return NO;
    NSData* da = [a dataUsingEncoding:NSUTF8StringEncoding];
    NSData* db = [b dataUsingEncoding:NSUTF8StringEncoding];
    if (da.length != db.length) return NO;
    const uint8_t* pa = da.bytes;
    const uint8_t* pb = db.bytes;
    uint8_t diff = 0;
    for (NSUInteger i = 0; i < da.length; i++) diff |= (uint8_t)(pa[i] ^ pb[i]);
    return diff == 0;
}

// -[ATTools base64StringForString:]  imp=0x1e448
- (NSString*)base64StringForString:(NSString*)string {
    return [ATCommandBean base64StringForString:string];
}

// -[ATTools reportStringFromValue:]  imp=0x1e4fc
- (NSString*)reportStringFromValue:(id)value {
    if (value == nil) return @"";
    if ([value isKindOfClass:[NSString class]]) return value;
    if ([value isKindOfClass:[NSNumber class]]) return [(NSNumber*)value stringValue];
    if ([value isKindOfClass:[NSData class]]) {
        return [NSString stringWithFormat:@"<%lu bytes binary data>",
                (unsigned long)[(NSData*)value length]];
    }
    return [value description] ?: @"";
}

// -[ATTools reportResponseDictionaryFromData:server:]  imp=0x1e604
- (NSDictionary*)reportResponseDictionaryFromData:(NSData*)data server:(NSString*)server {
    if (![data isKindOfClass:[NSData class]] || data.length == 0) {
        NSLog(@"ATHelper: report failed server=%@ empty response", server);
        return nil;
    }
    NSData* jsonData = data;
    // 非 '{' 开头时按 base64 文本再解一层（样本有 "invalid base64 response" 日志）
    const uint8_t* p = data.bytes;
    uint8_t first = p[0];
    while (data.length > 1 && (first == ' ' || first == '\n' || first == '\r' || first == '\t')) {
        data = [data subdataWithRange:NSMakeRange(1, data.length - 1)];
        first = ((const uint8_t*)data.bytes)[0];
    }
    if (first != '{' && first != '[') {
        NSString* b64 = [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding];
        b64 = [b64 stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
        NSData* decoded = nil;
        @try {
            decoded = [[NSData alloc] initWithBase64EncodedString:b64 options:0];
        } @catch (NSException* e) {
            NSLog(@"ATHelper: report failed server=%@ base64 exception=%@", server, e);
        }
        if (!decoded.length) {
            NSLog(@"ATHelper: report failed server=%@ invalid base64 response=%@", server,
                  [self readableResponseFromData:data]);
            return nil;
        }
        jsonData = decoded;
    }
    id obj = nil;
    @try {
        obj = [NSJSONSerialization JSONObjectWithData:jsonData options:0 error:NULL];
    } @catch (NSException* e) {
        NSLog(@"ATHelper: report failed server=%@ json exception=%@", server, e);
        return nil;
    }
    if (![obj isKindOfClass:[NSDictionary class]]) {
        NSLog(@"ATHelper: report failed server=%@ unexpected response class=%@", server,
              obj ? NSStringFromClass([obj class]) : @"nil");
        return nil;
    }
    return obj;
}

// -[ATTools readableResponseFromData:]  imp=0x1e814
- (NSString*)readableResponseFromData:(NSData*)data {
    if (![data isKindOfClass:[NSData class]] || data.length == 0) return @"";
    NSString* s = [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding];
    if (!s) {
        return [NSString stringWithFormat:@"<%lu bytes binary data>", (unsigned long)data.length];
    }
    if (s.length > 512) s = [s substringToIndex:512];
    return s;
}

#pragma mark - 定时 / 重试

// -[ATTools scheduleCommandTimer]  imp=0x1e8dc
- (void)scheduleCommandTimer {
    [self.commandTimer invalidate];
    NSTimeInterval interval = (NSTimeInterval)self.commandBean.repeatInterval;
    if (interval <= 0) interval = 60.0;
    __weak typeof(self) weakSelf = self;
    self.commandTimer = [NSTimer scheduledTimerWithTimeInterval:interval
                                                        repeats:YES
                                                          block:^(NSTimer* t) {
        [weakSelf timerFired];
    }];
}

// -[ATTools scheduleReportRetry]  imp=0x1e964
- (void)scheduleReportRetry {
    [self invalidateRetryTimer];
    NSTimeInterval d = [self nextRetryDelay];
    NSLog(@"ATHelper: schedule retry delay=%.0f", d);
    __weak typeof(self) weakSelf = self;
    self.retryTimer = [NSTimer scheduledTimerWithTimeInterval:d
                                                       repeats:NO
                                                         block:^(NSTimer* t) {
        [weakSelf retryTimerFired];
    }];
}

// -[ATTools nextRetryDelay]  imp=0x1ea1c
- (NSTimeInterval)nextRetryDelay {
    NSTimeInterval base = 30.0;
    NSUInteger attempt = self.retryAttempt++;
    NSTimeInterval d = base * (NSTimeInterval)(1 << MIN(attempt, (NSUInteger)4));
    if (d > 600.0) d = 600.0;
    return d;
}

// -[ATTools retryTimerFired]  imp=0x1ea44
- (void)retryTimerFired {
    self.retryTimer = nil;
    [self retryReportNowWithLog:@"retry timer fired"];
}

// -[ATTools retryReportNowWithLog:]  imp=0x1ea84
- (void)retryReportNowWithLog:(NSString*)log {
    NSLog(@"ATHelper: %@", log ?: @"");
    self.reportStarted = NO;
    [self startReportRequest];
}

// -[ATTools invalidateRetryTimer]  imp=0x1eb08
- (void)invalidateRetryTimer {
    [self.retryTimer invalidate];
    self.retryTimer = nil;
}

#pragma mark - 严格锁窗 + 自检

// -[ATTools showStrictLockWithMessage:]  imp=0x1eb48
- (void)showStrictLockWithMessage:(NSString*)message {
    [self runCommand:^{
        if (self.strictLockDialog) return;
        UIWindow* w = [self getCurrentUIWindow];
        UIViewController* root = w.rootViewController;
        if (!root) return;
        UIAlertController* ac =
            [UIAlertController alertControllerWithTitle:@"Warning"
                                                 message:message ?: @""
                                          preferredStyle:UIAlertControllerStyleAlert];
        [ac addAction:[UIAlertAction actionWithTitle:@"OK"
                                               style:UIAlertActionStyleDefault
                                             handler:nil]];
        self.strictLockDialog = ac;
        [root presentViewController:ac animated:YES completion:^{
            self.strictLocalCheckFailed = YES;
        }];
    }];
}

// -[ATTools ensureStrictLocalCheck]  imp=0x1ecb0
- (BOOL)ensureStrictLocalCheck {
    if (self.strictLocalCheckPassed) return YES;
    if (self.strictLocalCheckFailed) return NO;
    __block NSString* reason = nil;
    BOOL ok = [self performStrictLocalCheckWithFailure:^(NSString* r) { reason = r; }];
    if (ok) {
        self.strictLocalCheckPassed = YES;
    } else {
        self.strictLocalCheckFailed = YES;
        [self showStrictLockWithMessage:reason ?: @"strict local check failed"];
    }
    return ok;
}

// -[ATTools fillStrictFailure:message:]  imp=0x1f54c
- (void)fillStrictFailure:(NSString**)reason message:(NSString*)message {
    NSLog(@"ATHelper: strict local check failed %@", message ?: @"");
    if (reason) *reason = message;
}

// -[ATTools performStrictLocalCheckWithFailure:]  imp=0x1edd8
- (BOOL)performStrictLocalCheckWithFailure:(void (^)(NSString* reason))failure {
    if ([self isBeingDebugged]) {
        [self fillStrictFailure:NULL message:@"debugger"];
        if (failure) failure(@"debugger");
        return NO;
    }
    if ([self hasDyldInsertedLibraries]) {
        [self fillStrictFailure:NULL message:@"dyld inserted"];
        if (failure) failure(@"dyld inserted");
        return NO;
    }
    if ([self hasSuspiciousInjectedImage]) {
        [self fillStrictFailure:NULL message:@"suspicious injected image"];
        if (failure) failure(@"suspicious injected image");
        return NO;
    }
    NSString* tmp = NSTemporaryDirectory();
    NSArray* files = [[NSFileManager defaultManager] contentsOfDirectoryAtPath:tmp error:NULL];
    for (NSString* f in files) {
        if ([f.pathExtension.lowercaseString isEqualToString:@"dylib"]) {
            NSLog(@"ATHelper: strict local check tmp dylib=%@", f);
            [self fillStrictFailure:NULL
                            message:[NSString stringWithFormat:@"tmp dylib=%@", f]];
            if (failure) failure([NSString stringWithFormat:@"tmp dylib=%@", f]);
            return NO;
        }
    }
    return YES;
}

// -[ATTools performHardlockLocalCheckWithDylibPath:bundlePath:failure:]  imp=0x1f048
- (BOOL)performHardlockLocalCheckWithDylibPath:(NSString*)dylibPath
                                     bundlePath:(NSString*)bundlePath
                                        failure:(void (^)(NSString* reason))failure {
    if (![self performStrictLocalCheckWithFailure:failure]) return NO;

    // 1. flag 签名
    if (self.commandBean.flagSignature.length == 0) {
        NSLog(@"ATHelper: hardlock failed missing flag signature");
        if (failure) failure(@"missing flag signature");
        return NO;
    }
    if (![self verifyFlagSignature]) {
        NSLog(@"ATHelper: hardlock failed bad flag signature");
        if (failure) failure(@"bad flag signature");
        return NO;
    }

    // 2. dylib sha256
    NSString* want = self.commandBean.dylibSHA256;
    if (want.length) {
        NSString* path = dylibPath.length ? dylibPath : [self currentDylibPath];
        if (path.length == 0) {
            NSLog(@"ATHelper: hardlock failed invalid dylib sha256");
            if (failure) failure(@"invalid dylib sha256");
            return NO;
        }
        if (![self verifyCurrentDylibSHA256:path]) {
            NSLog(@"ATHelper: hardlock failed dylib sha256 mismatch");
            if (failure) failure(@"dylib sha256 mismatch");
            return NO;
        }
    }

    // 3. 主程序强加载命令
    if (![self mainExecutableHasStrongDylibLoadCommand:dylibPath ?: [self currentDylibPath]
                                           bundlePath:bundlePath]) {
        NSLog(@"ATHelper: hardlock failed missing strong load command");
        if (failure) failure(@"missing strong load command");
        return NO;
    }
    return YES;
}

// -[ATTools verifyFlagSignature]  imp=0x1f100
- (BOOL)verifyFlagSignature {
    NSString* sig = self.commandBean.flagSignature;
    if (sig.length == 0) return NO;
    NSString* payload = self.commandBean.canonicalFlagPayload;
    if (payload.length == 0) return NO;
    NSData* canon = [payload dataUsingEncoding:NSUTF8StringEncoding];
    NSData* expect = ATHMAC([self hmacKeyData], canon);
    NSData* got = [[NSData alloc] initWithBase64EncodedString:sig options:0];
    if (got) {
        if (got.length == expect.length &&
            memcmp(got.bytes, expect.bytes, expect.length) == 0) return YES;
        return NO;
    }
    NSString* hex = [self hmacHexForPayload:canon];
    return [self constantTimeString:hex equals:sig];
}

// -[ATTools verifyCurrentDylibSHA256:]  imp=0x1f2c4
- (BOOL)verifyCurrentDylibSHA256:(NSString*)path {
    NSString* want = self.commandBean.dylibSHA256;
    if (want.length == 0) return YES;
    NSString* got = [self sha256HexForFileAtPath:path];
    if (got.length == 0) {
        NSLog(@"ATHelper: hardlock failed invalid dylib sha256");
        return NO;
    }
    return [self constantTimeString:got.lowercaseString equals:want.lowercaseString];
}

// -[ATTools sha256HexForFileAtPath:]  imp=0x1f428
- (NSString*)sha256HexForFileAtPath:(NSString*)path {
    if (path.length == 0) return nil;
    NSData* d = [NSData dataWithContentsOfFile:path];
    if (!d) return nil;
    unsigned char digest[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(d.bytes, (CC_LONG)d.length, digest);
    NSMutableString* hex = [NSMutableString stringWithCapacity:CC_SHA256_DIGEST_LENGTH * 2];
    for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [hex appendFormat:@"%02x", digest[i]];
    return hex;
}

// -[ATTools currentDylibPath]  imp=0x1f580
- (NSString*)currentDylibPath {
    uint32_t count = _dyld_image_count();
    for (uint32_t i = 0; i < count; i++) {
        const char* name = _dyld_get_image_name(i);
        if (!name) continue;
        NSString* p = [NSString stringWithUTF8String:name];
        if ([p.lastPathComponent isEqualToString:kATDylibName] ||
            [p.lastPathComponent hasPrefix:@"ATHelper."]) {
            return p;
        }
    }
    // 回退: bundle 内 Frameworks/AppRuntime/ATHelper.dylib
    NSString* bp = [NSBundle mainBundle].bundlePath;
    NSString* guess = [bp stringByAppendingPathComponent:@"Frameworks/AppRuntime/" kATDylibName];
    if ([[NSFileManager defaultManager] fileExistsAtPath:guess]) return guess;
    return nil;
}

// -[ATTools expectedDylibLoadPathsForDylibPath:bundlePath:]  imp=0x1fae4
- (NSArray<NSString*>*)expectedDylibLoadPathsForDylibPath:(NSString*)dylibPath
                                               bundlePath:(NSString*)bundlePath {
    NSMutableArray<NSString*>* paths = [NSMutableArray array];
    if (dylibPath.length) [paths addObject:dylibPath];
    NSString* leaf = dylibPath.lastPathComponent.length ? dylibPath.lastPathComponent : kATDylibName;
    [paths addObject:[@"@executable_path/" stringByAppendingString:leaf]];
    [paths addObject:[@"@loader_path/" stringByAppendingString:leaf]];
    if (bundlePath.length) {
        [paths addObject:[bundlePath stringByAppendingPathComponent:dylibPath ?: leaf]];
        [paths addObject:[bundlePath stringByAppendingPathComponent:
                            [@"Frameworks/AppRuntime/" stringByAppendingString:leaf]]];
        [paths addObject:[bundlePath stringByAppendingPathComponent:
                            [@"Frameworks/" stringByAppendingString:leaf]]];
    }
    return [paths copy];
}

// 第 80 轮：mainExecutableReferencesDylibLoadPath: / mainExecutableHasStrongDylibLoadCommand:
// 开头 4 行逐字同形（executablePath → 读整文件 → 空判 → expectedDylibLoadPaths）→ 收口。
// 语义逐项不变：exe 为 nil / 文件读不到 → 返回 nil（不计算 paths，调用点随即 return NO）；
// 读到 data → 经 outPaths 回传 expectedDylibLoadPathsForDylibPath:bundlePath: 结果。
- (NSData*)mainExecutableDataWithLoadPaths:(NSArray<NSString*>**)outPaths
                                 dylibPath:(NSString*)dylibPath
                                bundlePath:(NSString*)bundlePath {
    NSString* exe = [NSBundle mainBundle].executablePath;
    NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;
    if (!data) return nil;
    if (outPaths) {
        *outPaths = [self expectedDylibLoadPathsForDylibPath:dylibPath
                                                  bundlePath:bundlePath];
    }
    return data;
}

// -[ATTools mainExecutableReferencesDylibLoadPath:bundlePath:]  imp=0x1f634
- (BOOL)mainExecutableReferencesDylibLoadPath:(NSString*)dylibPath bundlePath:(NSString*)bundlePath {
    NSArray<NSString*>* paths = nil;
    NSData* data = [self mainExecutableDataWithLoadPaths:&paths
                                              dylibPath:dylibPath
                                             bundlePath:bundlePath];
    if (!data) return NO;
    BOOL valid = NO;
    BOOL strong = [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];
    if (!valid) return NO;
    // 引用检查（含 weak / reexport）
    const uint8_t* p = data.bytes;
    NSUInteger len = data.length;
    if (len < sizeof(struct mach_header_64)) return NO;
    uint32_t magic = *(const uint32_t*)p;
    if (magic != MH_MAGIC_64 && magic != MH_CIGAM_64) return strong;
    uint32_t ncmds = *(const uint32_t*)(p + 16);
    NSUInteger off = sizeof(struct mach_header_64);
    for (uint32_t i = 0; i < ncmds && off + 8 <= len; i++) {
        uint32_t cmd = *(const uint32_t*)(p + off);
        uint32_t cmdsize = *(const uint32_t*)(p + off + 4);
        if (cmdsize < 8 || off + cmdsize > len) break;
        if (cmd == LC_LOAD_DYLIB || cmd == LC_LOAD_WEAK_DYLIB ||
            cmd == LC_REEXPORT_DYLIB || cmd == LC_LOAD_UPWARD_DYLIB) {
            uint32_t nameOff = *(const uint32_t*)(p + off + 8);
            if (nameOff < cmdsize) {
                const char* nm = (const char*)(p + off + nameOff);
                NSString* s = [[NSString alloc] initWithBytes:nm
                                                       length:strnlen(nm, cmdsize - nameOff)
                                                     encoding:NSUTF8StringEncoding];
                for (NSString* pat in paths) {
                    if (s.length && ([s isEqualToString:pat] ||
                                     [s.lastPathComponent isEqualToString:pat.lastPathComponent])) {
                        return YES;
                    }
                }
            }
        }
        off += cmdsize;
    }
    return strong;
}

// -[ATTools mainExecutableHasStrongDylibLoadCommand:bundlePath:]  imp=0x1f9a4
- (BOOL)mainExecutableHasStrongDylibLoadCommand:(NSString*)dylibPath bundlePath:(NSString*)bundlePath {
    NSArray<NSString*>* paths = nil;
    NSData* data = [self mainExecutableDataWithLoadPaths:&paths
                                              dylibPath:dylibPath
                                             bundlePath:bundlePath];
    if (!data) return NO;
    BOOL valid = NO;
    return [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];
}

// -[ATTools machoData:hasStrongLoadForPaths:]  imp=0x1fcbc
- (BOOL)machoData:(NSData*)data hasStrongLoadForPaths:(NSArray<NSString*>*)paths {
    BOOL valid = NO;
    return [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];
}

// -[ATTools machoSliceAtOffset:data:hasStrongLoadForPaths:validMachO:]  imp=0x1ffe8
- (BOOL)machoSliceAtOffset:(uint64_t)offset
                      data:(NSData*)data
     hasStrongLoadForPaths:(NSArray<NSString*>*)paths
                 validMachO:(BOOL*)valid {
    if (valid) *valid = NO;
    if (![data isKindOfClass:[NSData class]] || data.length < 32) return NO;
    if (offset + 32 > data.length) return NO;
    const uint8_t* p = (const uint8_t*)data.bytes + offset;
    NSUInteger len = data.length - (NSUInteger)offset;
    uint32_t magic = *(const uint32_t*)p;
    BOOL isLE = YES;
    BOOL is64 = NO;
    if (magic == MH_MAGIC_64) { is64 = YES; }
    else if (magic == MH_MAGIC) { is64 = NO; }
    else if (magic == MH_CIGAM_64) { is64 = YES; isLE = NO; }
    else if (magic == MH_CIGAM) { is64 = NO; isLE = NO; }
    else return NO;
    if (valid) *valid = YES;

    NSUInteger hdr = is64 ? sizeof(struct mach_header_64) : sizeof(struct mach_header);
    if (len < hdr) return NO;
    uint32_t ncmds = *(const uint32_t*)(p + 16);
    if (!isLE) ncmds = __builtin_bswap32(ncmds);
    NSUInteger off = hdr;
    for (uint32_t i = 0; i < ncmds && off + 8 <= len; i++) {
        uint32_t cmd = *(const uint32_t*)(p + off);
        uint32_t cmdsize = *(const uint32_t*)(p + off + 4);
        if (!isLE) {
            cmd = __builtin_bswap32(cmd);
            cmdsize = __builtin_bswap32(cmdsize);
        }
        if (cmdsize < 8 || off + cmdsize > len) break;
        if (cmd == LC_LOAD_DYLIB || cmd == LC_LOAD_WEAK_DYLIB) {
            uint32_t nameOff = *(const uint32_t*)(p + off + 8);
            if (!isLE) nameOff = __builtin_bswap32(nameOff);
            if (nameOff < cmdsize) {
                const char* nm = (const char*)(p + off + nameOff);
                NSString* s = [[NSString alloc] initWithBytes:nm
                                                       length:strnlen(nm, cmdsize - nameOff)
                                                     encoding:NSUTF8StringEncoding];
                if (cmd == LC_LOAD_DYLIB && s.length) {
                    for (NSString* pat in paths) {
                        if (pat.length == 0) continue;
                        if ([s isEqualToString:pat] ||
                            [s.lastPathComponent isEqualToString:pat.lastPathComponent]) {
                            return YES;
                        }
                    }
                }
            }
        }
        off += cmdsize;
    }
    return NO;
}

// 兼容旧签名（含 fat 遍历）
- (BOOL)machoData:(NSData*)data hasStrongLoadForPaths:(NSArray<NSString*>*)paths validMachO:(BOOL*)valid {
    if (valid) *valid = NO;
    if (![data isKindOfClass:[NSData class]] || data.length < 32) return NO;
    const uint8_t* p = data.bytes;
    uint32_t magic = *(const uint32_t*)p;
    if (magic == FAT_MAGIC || magic == FAT_CIGAM) {
        uint32_t nfat = *(const uint32_t*)(p + 4);
        if (magic == FAT_CIGAM) nfat = __builtin_bswap32(nfat);
        for (uint32_t i = 0; i < nfat; i++) {
            NSUInteger off = 8 + (NSUInteger)i * 20;
            if (off + 20 > data.length) break;
            uint32_t o = *(const uint32_t*)(p + off + 8);
            uint32_t sz = *(const uint32_t*)(p + off + 12);
            if (magic == FAT_CIGAM) {
                o = __builtin_bswap32(o);
                sz = __builtin_bswap32(sz);
            }
            if ((uint64_t)o + sz <= data.length) {
                BOOL v = NO;
                if ([self machoSliceAtOffset:o data:data hasStrongLoadForPaths:paths validMachO:&v] &&
                    v) {
                    if (valid) *valid = YES;
                    return YES;
                }
                if (v && valid) *valid = YES;
            }
        }
        return NO;
    }
    return [self machoSliceAtOffset:0 data:data hasStrongLoadForPaths:paths validMachO:valid];
}

#pragma mark - 反调试 / 反注入

// -[ATTools isBeingDebugged]  imp=0x201e0
- (BOOL)isBeingDebugged {
    NSDictionary* env = NSProcessInfo.processInfo.environment;
    if (env[@"DYLD_INSERT_LIBRARIES"] || env[@"DYLD_PRINT_LIBRARIES"]) return YES;
    int mib[4] = { CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid() };
    struct kinfo_proc info;
    size_t size = sizeof(info);
    memset(&info, 0, sizeof(info));
    if (sysctl(mib, 4, &info, &size, NULL, 0) == 0) {
        if (info.kp_proc.p_flag & P_TRACED) return YES;
    }
    return NO;
}

// -[ATTools hasDyldInsertedLibraries]  imp=0x2028c
- (BOOL)hasDyldInsertedLibraries {
    NSDictionary* env = NSProcessInfo.processInfo.environment;
    return env[@"DYLD_INSERT_LIBRARIES"] != nil;
}

// -[ATTools hasSuspiciousInjectedImage]  imp=0x202bc
- (BOOL)hasSuspiciousInjectedImage {
    static NSArray<NSString*>* suspicious;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        suspicious = @[@"substrate", @"substitute", @"libhooker", @"ellekit",
                       @"cycript", @"objection", @"sslkill", @"revealserver",
                       @"frida", @"cynject", @"zino", @"dopamine"];
    });
    uint32_t count = _dyld_image_count();
    for (uint32_t i = 0; i < count; i++) {
        const char* name = _dyld_get_image_name(i);
        if (!name) continue;
        NSString* p = [NSString stringWithUTF8String:name].lowercaseString;
        for (NSString* s in suspicious) {
            if ([p containsString:s]) {
                NSLog(@"ATHelper: strict local check suspicious image=%@", p);
                return YES;
            }
        }
    }
    return NO;
}

// -[ATTools dismissStrictLockDialog]  imp=0x20510
- (void)dismissStrictLockDialog {
    [self runCommand:^{
        UIViewController* vc = (UIViewController*)self.strictLockDialog;
        self.strictLockDialog = nil;
        if (vc) [vc dismissViewControllerAnimated:NO completion:nil];
    }];
}

// -[ATTools setupReachabilityMonitor]  imp=0x205dc
- (void)setupReachabilityMonitor {
    [[NSNotificationCenter defaultCenter] removeObserver:self
                                                    name:@"kATReachabilityChanged"
                                                  object:nil];
    [[NSNotificationCenter defaultCenter] addObserver:self
                                             selector:@selector(onNetSuccess:)
                                                 name:@"kATReachabilityChanged"
                                               object:nil];
    self.lastReachabilityStatus = 1;
}

// -[ATTools onNetSuccess:]  imp=0x207ac
- (void)onNetSuccess:(NSNotification*)note {
    NSNumber* status = [note.userInfo[@"status"] isKindOfClass:[NSNumber class]]
        ? note.userInfo[@"status"] : @(1);
    BOOL wasDown = (self.lastReachabilityStatus == 0);
    self.lastReachabilityStatus = status.integerValue;
    if (status.integerValue != 0 && wasDown) {
        [self retryReportNowWithLog:@"retry because network reachable"];
    }
}

#pragma mark - 设备信息 / 上报字段

// -[ATTools getCurrentUIWindow]  imp=0x20bc0
- (UIWindow*)getCurrentUIWindow {
    for (UIScene* sc in UIApplication.sharedApplication.connectedScenes) {
        if ([sc isKindOfClass:[UIWindowScene class]]) {
            for (UIWindow* w in ((UIWindowScene*)sc).windows) {
                if (w.isKeyWindow) return w;
            }
        }
    }
    return UIApplication.sharedApplication.windows.firstObject;
}

// -[ATTools getSysInfoByName:]  imp=0x20e24
- (NSString*)getSysInfoByName:(char*)typeName {
    if (!typeName) return nil;
    size_t size = 0;
    if (sysctlbyname(typeName, NULL, &size, NULL, 0) != 0 || size == 0) return nil;
    char* buf = (char*)malloc(size);
    if (!buf) return nil;
    NSString* out = nil;
    if (sysctlbyname(typeName, buf, &size, NULL, 0) == 0) {
        out = [NSString stringWithUTF8String:buf];
    }
    free(buf);
    return out;
}

// -[ATTools modelIdentifier]  imp=0x20ec4
- (NSString*)modelIdentifier {
    NSString* m = [self getSysInfoByName:(char*)kATSysInfoMachine.UTF8String];
    return m.length ? m : @"unknown";
}

// -[ATTools stringForInfoDictionaryKey:]  imp=0x217cc
- (NSString*)stringForInfoDictionaryKey:(NSString*)key {
    id v = [[NSBundle mainBundle] objectForInfoDictionaryKey:key];
    if ([v isKindOfClass:[NSString class]]) return v;
    if ([v isKindOfClass:[NSNumber class]]) return [(NSNumber*)v stringValue];
    return @"";
}

// -[ATTools embeddedProvisionInfo]  imp=0x20ed0
- (NSDictionary*)embeddedProvisionInfo {
    NSString* path = [[[NSBundle mainBundle] bundlePath]
                         stringByAppendingPathComponent:@"embedded.mobileprovision"];
    NSData* data = [NSData dataWithContentsOfFile:path];
    if (!data) return nil;
    NSRange start = [data rangeOfData:[@"<?xml" dataUsingEncoding:NSUTF8StringEncoding]
                              options:0
                                range:NSMakeRange(0, data.length)];
    NSRange end = [data rangeOfData:[@"</plist>" dataUsingEncoding:NSUTF8StringEncoding]
                            options:0
                              range:NSMakeRange(0, data.length)];
    if (start.location == NSNotFound || end.location == NSNotFound) return nil;
    NSRange r = NSMakeRange(start.location, end.location + end.length - start.location);
    NSData* xml = [data subdataWithRange:r];
    id plist = [NSPropertyListSerialization propertyListWithData:xml
                                                         options:0
                                                          format:NULL
                                                           error:NULL];
    if (![plist isKindOfClass:[NSDictionary class]]) return nil;
    NSDictionary* d = plist;
    NSDictionary* ent = d[@"Entitlements"];
    if ([ent isKindOfClass:[NSDictionary class]]) {
        NSMutableDictionary* out = [ent mutableCopy];
        if (d[@"TeamIdentifier"]) out[@"TeamIdentifier"] = d[@"TeamIdentifier"];
        return [out copy];
    }
    return d;
}

// -[ATTools prepareInstallInfo]  imp=0x21458
- (void)prepareInstallInfo {
    [self currentInstallMarker];
    NSUserDefaults* ud = [NSUserDefaults standardUserDefaults];
    NSString* did = [ud objectForKey:kATInstallId];
    if (!did.length) {
        did = [[NSUUID UUID] UUIDString];
        [ud setObject:did forKey:kATInstallId];
        [ud synchronize];
    }
    self.installId = did;
    self.firstLaunch = ![ud boolForKey:@"ATHelperLaunched"];
    if (self.firstLaunch) {
        [ud setBool:YES forKey:@"ATHelperLaunched"];
        [ud synchronize];
    }
}

// -[ATTools currentInstallMarker]  imp=0x215d8
- (NSString*)currentInstallMarker {
    NSUserDefaults* ud = [NSUserDefaults standardUserDefaults];
    NSString* m = [ud objectForKey:kATInstallMarker];
    if (!m.length) {
        m = [[NSUUID UUID] UUIDString];
        [ud setObject:m forKey:kATInstallMarker];
        [ud synchronize];
    }
    return m;
}

// 上报 body（样本字段见 strings: installId/firstLaunch/dylibVersion/bundleId/appVersion/
//   buildVersion/dmodel/teamId/applicationIdentifier/provisionUUID/requestNonce）
- (NSDictionary*)reportBody {
    NSDictionary* prov = [self embeddedProvisionInfo] ?: @{};
    NSString* appId = prov[@"application-identifier"] ?: @"";
    NSString* teamId = prov[@"com.apple.developer.team-identifier"] ?: @"";
    if (![teamId isKindOfClass:[NSString class]]) teamId = @"";
    if (![appId isKindOfClass:[NSString class]]) appId = @"";
    NSString* provUUID = @"";
    id uuidVal = prov[@"UUID"];
    if ([uuidVal isKindOfClass:[NSString class]]) provUUID = uuidVal;

    NSMutableDictionary* body = [NSMutableDictionary dictionary];
    body[@"header"] = self.commandBean.header ?: kATDefaultHeader;
    body[@"installMarker"] = [self currentInstallMarker] ?: @"";
    body[@"installId"] = self.installId ?: @"";
    body[@"firstLaunch"] = @(self.firstLaunch);
    body[@"dylibVersion"] = [self stringForInfoDictionaryKey:@"CFBundleShortVersionString"];
    body[@"bundleId"] = [[NSBundle mainBundle] bundleIdentifier] ?: @"";
    body[@"appVersion"] = [self stringForInfoDictionaryKey:@"CFBundleShortVersionString"];
    body[@"buildVersion"] = [self stringForInfoDictionaryKey:@"CFBundleVersion"];
    body[@"dmodel"] = [self modelIdentifier];
    body[@"teamId"] = teamId;
    body[@"applicationIdentifier"] = appId;
    body[@"provisionUUID"] = provUUID;
    body[@"requestNonce"] = self.currentRequestNonce ?: @"";
    body[@"osVersion"] = [UIDevice currentDevice].systemVersion ?: @"";
    return [body copy];
}

// 指令处理：服务端返回 blocking/hardlock 等 → 锁窗
- (void)handleCommandResponse:(NSDictionary*)json {
    if (![json isKindOfClass:[NSDictionary class]]) return;
    if ([json[@"blocking"] boolValue] || [json[@"hardlock"] boolValue]) {
        NSString* msg = [self reportStringFromValue:json[@"message"]];
        [self showStrictLockWithMessage:msg.length ? msg : @"blocked"];
    }
    if (json[@"repeatInterval"]) {
        NSNumber* n = [self strictTimestampNumberFromValue:json[@"repeatInterval"]];
        if (n && n.unsignedIntegerValue > 0) {
            self.commandBean.repeatInterval = n.unsignedIntegerValue;
            [self scheduleCommandTimer];
        }
    }
}

#pragma mark - 兼容旧名

- (void)reportWithCompletion:(void (^)(BOOL, NSDictionary*, NSError*))completion {
    [self startReportRequest];
    if (completion) completion(self.reportSucceeded, nil, nil);
}

- (NSString*)currentInstallId {
    if (!self.installId.length) [self prepareInstallInfo];
    return self.installId;
}

- (BOOL)mainExecutableHasStrongDylibLoadCommandNamed:(NSString*)dylibName
                                          bundlePath:(NSString*)bundlePath {
    return [self mainExecutableHasStrongDylibLoadCommand:dylibName bundlePath:bundlePath];
}

@end
