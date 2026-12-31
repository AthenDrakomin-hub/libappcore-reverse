// ATHelperReporter.m - ATHelper 上报 + 签名指令 + 反调试自检实现
// 复刻自 samples/gtgj_signed.ipa → Payload/OPEN.app/Frameworks/AppRuntime/ATHelper.dylib
#import "telemetry/ATHelperReporter.h"
#import <UIKit/UIKit.h>
#import <CommonCrypto/CommonHMAC.h>
#import <mach-o/dyld.h>
#import <mach-o/loader.h>
#import <mach-o/fat.h>
#import <sys/stat.h>
#import <sys/sysctl.h>
#import <sys/ptrace.h>
#import <Security/Security.h>

static NSString* const kATInstallMarker = @"ATHelperInstallMarker";
static NSString* const kATInstallId     = @"ATHelperInstallId";
static NSString* const kATDefaultServer = @"https://hwvpn.top/ok";

#pragma mark - ATCommandBean

@interface ATCommandBean ()
@property (nonatomic, copy, readwrite) NSString* header;
@property (nonatomic, assign, readwrite) double repeatInterval;
@property (nonatomic, copy, readwrite) NSArray<NSString*>* servers;
@property (nonatomic, copy, readwrite) NSDictionary<NSString*, NSString*>* options;
@end

@implementation ATCommandBean

+ (instancetype)loadFromMainBundle {
    NSBundle* b = [NSBundle mainBundle];
    NSString* flagPath = [b pathForResource:@"flag" ofType:nil];
    NSString* agentPath = [b pathForResource:@"agent" ofType:@"txt"];
    NSData* flagData = flagPath ? [NSData dataWithContentsOfFile:flagPath] : nil;
    if (flagData.length) {
        NSString* s = [[NSString alloc] initWithData:flagData encoding:NSUTF8StringEncoding];
        s = [s stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
        ATCommandBean* bean = [self beanWithFlagString:s];
        if (bean) {
            NSData* agentData = agentPath ? [NSData dataWithContentsOfFile:agentPath] : nil;
            if (agentData.length) {
                NSString* agent = [[NSString alloc] initWithData:agentData
                                                         encoding:NSUTF8StringEncoding];
                agent = [agent stringByTrimmingCharactersInSet:
                            [NSCharacterSet whitespaceAndNewlineCharacterSet]];
                if (agent.length) {
                    NSMutableDictionary* d = [bean.options mutableCopy];
                    d[@"agent"] = agent;
                    bean.options = d;
                }
            }
            return bean;
        }
    }
    // 缺失 flag 时回退默认配置（单服务器）
    ATCommandBean* bean = [[ATCommandBean alloc] init];
    bean.header = @"AT";
    bean.repeatInterval = 60.0;
    bean.servers = @[kATDefaultServer];
    bean.options = @{};
    return bean;
}

+ (instancetype)beanWithFlagString:(NSString*)flagString {
    if (flagString.length == 0) return nil;
    // 格式: header|repeatInterval|servers|options
    // 亦兼容: header|repeatInterval|%.0f|servers|options
    NSArray<NSString*>* parts = [flagString componentsSeparatedByString:@"|"];
    if (parts.count < 3) return nil;

    ATCommandBean* bean = [[ATCommandBean alloc] init];
    bean.header = parts[0];
    bean.repeatInterval = [parts[1] doubleValue];
    NSUInteger idx = 2;
    NSString* maybeNum = parts[2];
    if ([maybeNum rangeOfCharacterFromSet:[NSCharacterSet decimalDigitCharacterSet]].location != NSNotFound
        && [maybeNum doubleValue] == [maybeNum doubleValue]) {
        idx = 3;
    }
    NSString* serversStr = parts.count > idx ? parts[idx] : @"";
    bean.servers = [serversStr componentsSeparatedByString:@","].count
        ? [serversStr componentsSeparatedByString:@","] : @[];
    NSMutableArray* cleaned = [NSMutableArray array];
    for (NSString* s in bean.servers) {
        NSString* t = [s stringByTrimmingCharactersInSet:
                        [NSCharacterSet whitespaceAndNewlineCharacterSet]];
        if (t.length) [cleaned addObject:t];
    }
    if (cleaned.count == 0) cleaned = [@[kATDefaultServer] mutableCopy];
    bean.servers = [cleaned copy];

    NSMutableDictionary* opts = [NSMutableDictionary dictionary];
    if (parts.count > idx + 1) {
        NSString* optStr = parts[idx + 1];
        for (NSString* kv in [optStr componentsSeparatedByString:@","]) {
            NSRange r = [kv rangeOfString:@"="];
            if (r.location == NSNotFound) {
                NSString* k = [kv stringByTrimmingCharactersInSet:
                                [NSCharacterSet whitespaceAndNewlineCharacterSet]];
                if (k.length) opts[k] = @"1";
            } else {
                NSString* k = [kv substringToIndex:r.location];
                NSString* v = [kv substringFromIndex:r.location + 1];
                if (k.length) opts[k] = v;
            }
        }
    }
    bean.options = [opts copy];
    return bean;
}

- (BOOL)strictMode { return [self.options[@"strict"] isEqualToString:@"1"] || self.options[@"strict"] != nil; }
- (BOOL)signedResponseMode { return [self.options[@"signed"] isEqualToString:@"1"] || self.options[@"signed"] != nil; }
- (BOOL)hardlockMode { return [self.options[@"hardlock"] isEqualToString:@"1"] || self.options[@"hardlock"] != nil; }
- (NSData*)flagSignature {
    NSString* v = self.options[@"flagsign"] ?: self.options[@"flag_sig"];
    if (v.length == 0) return nil;
    return [[NSData alloc] initWithBase64EncodedString:v options:0]
        ?: [v dataUsingEncoding:NSUTF8StringEncoding];
}
- (NSString*)dylibSHA256 { return self.options[@"dylibSHA256"]; }

- (NSData*)canonicalFlagPayload {
    // 排序 options 后与 header/repeatInterval/servers 拼接
    NSArray<NSString*>* keys = [self.options.allKeys sortedArrayUsingSelector:@selector(compare:)];
    NSMutableString* s = [NSMutableString stringWithFormat:@"%@|%.0f|%@",
                            self.header ?: @"",
                            self.repeatInterval,
                            [self.servers componentsJoinedByString:@","]];
    for (NSString* k in keys) {
        [s appendFormat:@"|option.%@=%@", k, self.options[k]];
    }
    return [s dataUsingEncoding:NSUTF8StringEncoding];
}

@end

#pragma mark - ATTools

@interface ATTools ()
@property (nonatomic, strong) ATCommandBean* bean;
@property (nonatomic, strong) NSURLSession* session;
@property (nonatomic, assign) NSTimeInterval retryDelay;
@property (nonatomic, strong) NSTimer* retryTimer;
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
        _bean = [ATCommandBean loadFromMainBundle];
        NSURLSessionConfiguration* cfg =
            [NSURLSessionConfiguration ephemeralSessionConfiguration];
        cfg.timeoutIntervalForRequest = 20.0;
        _session = [NSURLSession sessionWithConfiguration:cfg];
        _retryDelay = 30.0;
    }
    return self;
}

- (void)appStart {
    NSLog(@"ATHelper: init");
    [self prepareInstallInfo];
    if (self.bean.hardlockMode) {
        [self performHardlockLocalCheckWithDylibPath:nil
                                          bundlePath:[NSBundle mainBundle].bundlePath
                                             failure:^(NSString* reason) {
            NSLog(@"ATHelper: strict local check failed %@", reason);
        }];
    }
    [self reportWithCompletion:nil];
}

- (void)appHotStart {
    NSLog(@"ATHelper: retry because app active");
    [self reportWithCompletion:nil];
}

#pragma mark - HMAC

static NSData* ATHMAC(NSData* key, NSData* payload) {
    unsigned char out[CC_SHA256_DIGEST_LENGTH];
    CCHmac(kCCHmacAlgSHA256, key.bytes, (CC_LONG)key.length, payload.bytes, payload.length, out);
    return [NSData dataWithBytes:out length:sizeof(out)];
}

- (NSData*)hmacKeyData {
    NSString* key = self.bean.header.length ? self.bean.header : @"AT";
    return [key dataUsingEncoding:NSUTF8StringEncoding];
}

- (NSData*)hmacDataForPayload:(NSData*)payload {
    if (!payload) return nil;
    return ATHMAC([self hmacKeyData], payload);
}

- (NSString*)hmacBase64ForPayload:(NSData*)payload {
    NSData* d = [self hmacDataForPayload:payload];
    return d ? [d base64EncodedStringWithOptions:0] : nil;
}

- (NSString*)hmacHexForPayload:(NSData*)payload {
    NSData* d = [self hmacDataForPayload:payload];
    if (!d) return nil;
    NSMutableString* s = [NSMutableString stringWithCapacity:d.length * 2];
    const uint8_t* p = d.bytes;
    for (NSUInteger i = 0; i < d.length; i++) [s appendFormat:@"%02x", p[i]];
    return s;
}

- (NSData*)signedResponsePayloadForDictionary:(NSDictionary*)dict
                                    timestamp:(NSString*)ts
                                        nonce:(NSString*)nonce {
    NSArray* keys = [dict.allKeys sortedArrayUsingSelector:@selector(compare:)];
    NSMutableString* s = [NSMutableString string];
    for (NSString* k in keys) {
        [s appendFormat:@"%@=%@&", k, dict[k]];
    }
    [s appendFormat:@"ts=%@&nonce=%@", ts ?: @"", nonce ?: @""];
    return [s dataUsingEncoding:NSUTF8StringEncoding];
}

- (BOOL)constantTimeString:(NSString*)a equals:(NSString*)b {
    if (!a || !b) return NO;
    NSData* da = [a dataUsingEncoding:NSUTF8StringEncoding];
    NSData* db = [b dataUsingEncoding:NSUTF8StringEncoding];
    if (da.length != db.length) return NO;
    const uint8_t* pa = da.bytes;
    const uint8_t* pb = db.bytes;
    uint8_t diff = 0;
    for (NSUInteger i = 0; i < da.length; i++) diff |= (uint8_t)(pa[i] ^ pb[i]);
    return diff == 0;
}

#pragma mark - 安装标识

- (NSString*)currentInstallMarker {
    NSUserDefaults* ud = [NSUserDefaults standardUserDefaults];
    NSString* m = [ud objectForKey:kATInstallMarker];
    if (!m) {
        m = [[NSUUID UUID] UUIDString];
        [ud setObject:m forKey:kATInstallMarker];
        [ud synchronize];
    }
    return m;
}

- (NSString*)currentInstallId {
    NSUserDefaults* ud = [NSUserDefaults standardUserDefaults];
    NSString* v = [ud objectForKey:kATInstallId];
    if (!v) {
        v = [[NSUUID UUID] UUIDString];
        [ud setObject:v forKey:kATInstallId];
        [ud synchronize];
    }
    return v;
}

- (void)prepareInstallInfo {
    [self currentInstallMarker];
    [self currentInstallId];
}

#pragma mark - 上报

- (NSDictionary*)reportBody {
    UIDevice* d = [UIDevice currentDevice];
    return @{
        @"header":  self.bean.header ?: @"AT",
        @"installMarker": [self currentInstallMarker],
        @"installId": [self currentInstallId],
        @"deviceModel": d.model ?: @"iPhone",
        @"osVersion": d.systemVersion ?: @"",
        @"appVersion": [[NSBundle mainBundle] objectForInfoDictionaryKey:@"CFBundleShortVersionString"] ?: @"",
        @"bundleId": [[NSBundle mainBundle] bundleIdentifier] ?: @""
    };
}

- (void)reportWithCompletion:(void (^)(BOOL, NSDictionary*, NSError*))completion {
    NSLog(@"ATHelper: report start");
    NSData* bodyData = [NSJSONSerialization dataWithJSONObject:[self reportBody]
                                                       options:0 error:NULL];
    if (!bodyData) {
        NSLog(@"ATHelper: report failed build body error");
        if (completion) completion(NO, nil, nil);
        return;
    }
    NSArray<NSString*>* servers = self.bean.servers.count ? self.bean.servers : @[kATDefaultServer];
    [self sendToServers:servers index:0 body:bodyData completion:completion];
}

- (void)sendToServers:(NSArray<NSString*>*)servers
                index:(NSUInteger)idx
                 body:(NSData*)body
           completion:(void (^)(BOOL, NSDictionary*, NSError*))completion {
    if (idx >= servers.count) {
        NSLog(@"ATHelper: report failed");
        if (completion) completion(NO, nil, nil);
        return;
    }
    NSString* server = servers[idx];
    NSURL* url = [NSURL URLWithString:server];
    if (!url) { [self sendToServers:servers index:idx + 1 body:body completion:completion]; return; }

    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];
    req.HTTPMethod = @"POST";
    req.HTTPBody = body;
    [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];

    __weak typeof(self) weakSelf = self;
    NSURLSessionDataTask* task =
        [self.session dataTaskWithRequest:req
                        completionHandler:^(NSData* data, NSURLResponse* resp, NSError* err) {
        ATTools* s = weakSelf;
        if (!s) return;
        if (err || data.length == 0) {
            NSLog(@"ATHelper: report failed server=%@ error=%@", server, err);
            [s sendToServers:servers index:idx + 1 body:body completion:completion];
            return;
        }
        NSDictionary* json = [NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
        if (![json isKindOfClass:[NSDictionary class]]) {
            NSLog(@"ATHelper: report failed server=%@ unexpected response class", server);
            [s sendToServers:servers index:idx + 1 body:body completion:completion];
            return;
        }
        if (![s validateResponse:json server:server]) {
            [s sendToServers:servers index:idx + 1 body:body completion:completion];
            return;
        }
        NSLog(@"ATHelper: report success, %@", server);
        [s handleCommandResponse:json];
        if (completion) completion(YES, json, nil);
    }];
    [task resume];
}

- (BOOL)validateResponse:(NSDictionary*)json server:(NSString*)server {
    if (self.bean.strictMode) {
        id code = json[@"code"];
        if (![code isKindOfClass:[NSNumber class]] || [code integerValue] != 0) {
            NSLog(@"ATHelper: strict report failed server=%@ invalid code=%@", server, code);
            return NO;
        }
    }
    if (self.bean.signedResponseMode) {
        NSString* sign  = json[@"sign"];
        NSString* nonce = json[@"nonce"];
        NSString* ts    = json[@"ts"];
        if (!sign.length || !nonce.length || !ts.length) {
            NSLog(@"ATHelper: signed report failed server=%@ missing sign/nonce/ts", server);
            return NO;
        }
        double now = [[NSDate date] timeIntervalSince1970];
        double tsv = [ts doubleValue];
        if (tsv == 0) {
            NSLog(@"ATHelper: signed report failed server=%@ invalid ts=%@", server, ts);
            return NO;
        }
        if (fabs(now - tsv) > 300.0) {
            NSLog(@"ATHelper: signed report failed server=%@ expired ts=%@", server, ts);
            return NO;
        }
        // 重放 nonce 记录（进程内）
        static NSMutableSet* seen;
        static dispatch_once_t once;
        dispatch_once(&once, ^{ seen = [NSMutableSet set]; });
        NSString* key = [NSString stringWithFormat:@"%@|%@", server, nonce];
        if ([seen containsObject:key]) {
            NSLog(@"ATHelper: signed report failed server=%@ replay nonce", server);
            return NO;
        }
        [seen addObject:key];

        NSString* payloadB64 = json[@"payload"];
        NSString* expected = nil;
        if ([payloadB64 isKindOfClass:[NSString class]]) {
            NSData* pd = [[NSData alloc] initWithBase64EncodedString:payloadB64 options:0];
            if (pd) expected = [self hmacHexForPayload:pd];
        }
        if (expected && !([self constantTimeString:expected equals:sign]
                          || [self constantTimeString:[self hmacBase64ForPayload:pd] equals:sign])) {
            NSLog(@"ATHelper: signed report failed server=%@ bad sign", server);
            return NO;
        }
    }
    return YES;
}

- (void)handleCommandResponse:(NSDictionary*)json {
    if ([json[@"blocking"] boolValue] || [json[@"hardlock"] boolValue]) {
        dispatch_async(dispatch_get_main_queue(), ^{
            [self presentLockAlertWithTitle:json[@"title"] ?: @""
                                    message:json[@"message"] ?: @""];
        });
    }
}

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

- (void)dismissStrictLockDialog {
    UIWindow* w = [self getCurrentUIWindow];
    [w.rootViewController dismissViewControllerAnimated:NO completion:nil];
}

- (void)fillStrictFailure:(NSString*)reason message:(NSString*)message {
    NSLog(@"ATHelper: strict local check failed %@", reason);
}

- (void)presentLockAlertWithTitle:(NSString*)title message:(NSString*)message {
    UIWindow* w = [self getCurrentUIWindow];
    UIViewController* root = w.rootViewController;
    if (!root) return;
    UIAlertController* ac = [UIAlertController alertControllerWithTitle:title
                                                               message:message
                                                        preferredStyle:UIAlertControllerStyleAlert];
    [ac addAction:[UIAlertAction actionWithTitle:@"确定"
                                           style:UIAlertActionStyleDefault
                                         handler:nil]];
    [root presentViewController:ac animated:YES completion:nil];
}

#pragma mark - 重试

- (NSTimeInterval)nextRetryDelay {
    NSTimeInterval d = self.retryDelay;
    self.retryDelay = MIN(self.retryDelay * 2.0, 600.0);
    if (d <= 0) d = 30.0;
    NSLog(@"ATHelper: schedule retry delay=%.0f", d);
    return d;
}

- (void)scheduleRetry {
    NSTimeInterval d = [self nextRetryDelay];
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(d * NSEC_PER_SEC)),
                   dispatch_get_main_queue(), ^{
        [self reportWithCompletion:nil];
    });
}

- (void)invalidateRetryTimer {
    [self.retryTimer invalidate];
    self.retryTimer = nil;
}

#pragma mark - 反调试 / 反注入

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
    if (ptrace(PT_DENY_ATTACH, 0, 0, 0) == -1) { /* 不改变状态 */ }
    return NO;
}

- (BOOL)hasSuspiciousInjectedImage {
    static NSArray<NSString*>* suspicious;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        suspicious = @[@"frida", @"substrate", @"substitute", @"libhooker",
                       @"cynject", @"zino", @"ellekit", @"inject", @"dopamine"];
    });
    uint32_t count = _dyld_image_count();
    for (uint32_t i = 0; i < count; i++) {
        const char* name = _dyld_get_image_name(i);
        if (!name) continue;
        NSString* p = [NSString stringWithUTF8String:name].lowercaseString;
        for (NSString* s in suspicious) if ([p containsString:s]) return YES;
    }
    return NO;
}

- (BOOL)hasDyldInsertedLibraries {
    NSDictionary* env = NSProcessInfo.processInfo.environment;
    return env[@"DYLD_INSERT_LIBRARIES"] != nil;
}

- (NSArray<NSString*>*)expectedDylibLoadPathsForDylibPath:(NSString*)dylibPath
                                              bundlePath:(NSString*)bundlePath {
    if (!dylibPath) return @[];
    return @[dylibPath,
             [NSString stringWithFormat:@"@executable_path/%@", dylibPath.lastPathComponent]];
}

- (BOOL)machoData:(NSData*)data hasStrongLoadForPaths:(NSArray<NSString*>*)paths
                                             validMachO:(BOOL*)valid {
    if (valid) *valid = NO;
    if (data.length < 32) return NO;
    const uint8_t* p = data.bytes;
    NSUInteger len = data.length;
    uint32_t magic = *(const uint32_t*)p;
    if (magic == FAT_MAGIC || magic == FAT_CIGAM) {
        // 遍历 fat 架构，任一架构命中即返回 YES
        uint32_t nfat = magic == FAT_MAGIC
            ? __builtin_bswap32(*(const uint32_t*)(p + 4))
            : *(const uint32_t*)(p + 4);
        for (uint32_t i = 0; i < nfat; i++) {
            NSUInteger off = magic == FAT_MAGIC ? 8 + i * 20 : 8 + i * 20;
            if (off + 20 > len) break;
            uint32_t o = *(const uint32_t*)(p + off + 8);
            uint32_t sz = *(const uint32_t*)(p + off + 12);
            if (magic == FAT_MAGIC) { o = __builtin_bswap32(o); sz = __builtin_bswap32(sz); }
            if (o + sz <= len) {
                NSData* slice = [data subdataWithRange:NSMakeRange(o, sz)];
                BOOL v = NO;
                if ([self machoData:slice hasStrongLoadForPaths:paths validMachO:&v] && v) return YES;
            }
        }
        if (valid) *valid = YES;
        return NO;
    }
    BOOL is64 = (magic == 0xfeedfacf);
    BOOL isLE = YES;
    if (magic == MH_CIGAM || magic == MH_CIGAM_64) isLE = NO;
    if (!is64 && magic != MH_MAGIC && magic != MH_CIGAM) return NO;
    if (valid) *valid = YES;

    NSUInteger hdr = is64 ? sizeof(struct mach_header_64) : sizeof(struct mach_header);
    if (len < hdr) return NO;
    uint32_t ncmds = *(const uint32_t*)(p + 16);
    uint32_t sizeofcmds = *(const uint32_t*)(p + 20);
    if (!isLE) {
        ncmds = __builtin_bswap32(ncmds);
        sizeofcmds = __builtin_bswap32(sizeofcmds);
    }
    NSUInteger off = hdr;
    for (uint32_t i = 0; i < ncmds && off + 8 <= len; i++) {
        uint32_t cmd = *(const uint32_t*)(p + off);
        uint32_t cmdsize = *(const uint32_t*)(p + off + 4);
        if (!isLE) { cmd = __builtin_bswap32(cmd); cmdsize = __builtin_bswap32(cmdsize); }
        if (cmdsize < 8 || off + cmdsize > len) break;

        if (cmd == LC_LOAD_DYLIB || cmd == LC_LOAD_WEAK_DYLIB) {
            // LC_LOAD_DYLIB = 0xc, LC_LOAD_WEAK_DYLIB = 0x80000018
            uint32_t nameOff = *(const uint32_t*)(p + off + 8);
            if (!isLE) nameOff = __builtin_bswap32(nameOff);
            if (nameOff < cmdsize) {
                const char* nm = (const char*)(p + off + nameOff);
                NSUInteger max = cmdsize - nameOff;
                NSString* s = [[NSString alloc] initWithBytes:nm
                                                       length:strnlen(nm, max)
                                                     encoding:NSUTF8StringEncoding];
                if (cmd == LC_LOAD_DYLIB && s.length) {
                    for (NSString* pat in paths) {
                        if ([s isEqualToString:pat] || [s containsString:pat.lastPathComponent]) {
                            if ([s rangeOfString:pat.lastPathComponent].location != NSNotFound &&
                                [[s lastPathComponent] isEqualToString:pat.lastPathComponent]) {
                                return YES;
                            }
                        }
                    }
                }
            }
        }
        off += cmdsize;
    }
    return NO;
}

- (BOOL)mainExecutableHasStrongDylibLoadCommandNamed:(NSString*)dylibName
                                          bundlePath:(NSString*)bundlePath {
    NSString* exePath = [[NSBundle mainBundle] executablePath];
    NSData* data = exePath ? [NSData dataWithContentsOfFile:exePath] : nil;
    if (!data) return NO;
    BOOL valid = NO;
    NSArray* paths = [self expectedDylibLoadPathsForDylibPath:dylibName bundlePath:bundlePath];
    return [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];
}

- (NSDictionary*)embeddedProvisionInfo {
    NSString* path = [[[NSBundle mainBundle] bundlePath]
                        stringByAppendingPathComponent:@"embedded.mobileprovision"];
    NSData* data = [NSData dataWithContentsOfFile:path];
    if (!data) return nil;
    // 提取 XML plist 段
    NSRange start = [data rangeOfData:[@"<?xml" dataUsingEncoding:NSUTF8StringEncoding]
                              options:0 range:NSMakeRange(0, data.length)];
    NSRange end = [data rangeOfData:[@"</plist>" dataUsingEncoding:NSUTF8StringEncoding]
                            options:0 range:NSMakeRange(0, data.length)];
    if (start.location == NSNotFound || end.location == NSNotFound) return nil;
    NSRange r = NSMakeRange(start.location, end.location + end.length - start.location);
    NSData* xml = [data subdataWithRange:r];
    return [NSPropertyListSerialization propertyListWithData:xml
                                                     options:0
                                                      format:NULL
                                                       error:NULL];
}

- (BOOL)performStrictLocalCheckWithFailure:(void (^)(NSString*))failure {
    if ([self isBeingDebugged]) {
        if (failure) failure(@"debugger");
        return NO;
    }
    if ([self hasSuspiciousInjectedImage]) {
        if (failure) failure(@"suspicious injected image");
        return NO;
    }
    if ([self hasDyldInsertedLibraries]) {
        if (failure) failure(@"dyld inserted");
        return NO;
    }
    // 检查 tmp 下的 dylib
    NSString* tmp = NSTemporaryDirectory();
    NSArray* files = [[NSFileManager defaultManager] contentsOfDirectoryAtPath:tmp error:NULL];
    for (NSString* f in files) {
        if ([f.pathExtension.lowercaseString isEqualToString:@"dylib"]) {
            if (failure) failure([NSString stringWithFormat:@"tmp dylib=%@", f]);
            return NO;
        }
    }
    return YES;
}

- (BOOL)performHardlockLocalCheckWithDylibPath:(NSString*)dylibPath
                                    bundlePath:(NSString*)bundlePath
                                       failure:(void (^)(NSString*))failure {
    if (![self performStrictLocalCheckWithFailure:failure]) return NO;

    // flag 签名
    if (!self.bean.flagSignature) {
        if (failure) failure(@"missing flag signature");
        return NO;
    }
    NSData* canon = [self.bean.canonicalFlagPayload dataUsingEncoding:NSUTF8StringEncoding];
    NSData* expect = ATHMAC([self hmacKeyData], canon);
    if (self.bean.flagSignature.length != expect.length ||
        memcmp(self.bean.flagSignature.bytes, expect.bytes, expect.length) != 0) {
        if (failure) failure(@"bad flag signature");
        return NO;
    }

    // dylib SHA256
    NSString* want = self.bean.dylibSHA256;
    if (want.length) {
        if (dylibPath.length == 0) {
            if (failure) failure(@"invalid dylib sha256");
            return NO;
        }
        NSData* d = [NSData dataWithContentsOfFile:dylibPath];
        if (!d) {
            if (failure) failure(@"invalid dylib sha256");
            return NO;
        }
        unsigned char digest[CC_SHA256_DIGEST_LENGTH];
        CC_SHA256(d.bytes, (CC_LONG)d.length, digest);
        NSMutableString* hex = [NSMutableString string];
        for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [hex appendFormat:@"%02x", digest[i]];
        if (![[hex lowercaseString] isEqualToString:[want lowercaseString]]) {
            if (failure) failure(@"dylib sha256 mismatch");
            return NO;
        }
    }

    // 强加载命令检查
    if (dylibPath.length && ![self mainExecutableHasStrongDylibLoadCommandNamed:dylibPath
                                                                     bundlePath:bundlePath]) {
        if (failure) failure(@"missing strong load command");
        return NO;
    }
    return YES;
}

@end
