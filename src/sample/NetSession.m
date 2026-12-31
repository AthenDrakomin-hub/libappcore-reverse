// NetSession.m - 设备注册/App Attest 证明 + 文件上传 + WebView 桥 实现
// 复刻自样本 Frameworks/libNetSession.dylib
#import "sample/NetSession.h"
#import <Security/Security.h>
#import <DeviceCheck/DeviceCheck.h>
#import <CommonCrypto/CommonDigest.h>
#import <CommonCrypto/CommonCrypto.h>
#import <CommonCrypto/CommonHMAC.h>
#import <stdlib.h>
#import <UIKit/UIKit.h>

NSString* const kNRNetSessionErrorDomain = @"NRNetSessionErrorDomain";
NSString* const kNR_ATTEST_INVALID   = @"ATTEST_INVALID";
NSString* const kNR_ATTEST_REPLAYED  = @"ATTEST_REPLAYED";
NSString* const kNR_CHALLENGE_INVALID = @"CHALLENGE_INVALID";
NSString* const kNR_ATTEST_REQUIRED  = @"ATTEST_REQUIRED";
NSString* const kNR_DEVICE_UNKNOWN   = @"DEVICE_UNKNOWN";
NSString* const kNR_INVALID_CLIENT_ID = @"INVALID_CLIENT_ID";
NSString* const kNR_BUILD_REVOKED    = @"BUILD_REVOKED";

static NSString* const kNRDeviceIDService = @"com.nr.netsession.device_id";
static NSString* const kNRDeviceIDAccount = @"device_id";
static NSString* const kNRKeyIDAccount    = @"attest_key_id";

// ============================================================================
// 摘要 → 小写 hex 串（sha256Hex: 与 buildSignatureForPayload: 共用）
// ============================================================================
static NSString* NRHexString(const unsigned char* bytes, size_t len) {
    NSMutableString* s = [NSMutableString stringWithCapacity:len * 2];
    for (size_t i = 0; i < len; i++) [s appendFormat:@"%02x", bytes[i]];
    return s;
}

// JSON POST 请求构造（registerDevice 与 uploadFiles 清单共用）
static NSMutableURLRequest* NRJSONPostRequest(NSURL* url, NSDictionary* body) {
    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];
    req.HTTPMethod = @"POST";
    [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    req.HTTPBody = [NSJSONSerialization dataWithJSONObject:body options:0 error:nil];
    return req;
}

@interface NRNetSession ()
@property (nonatomic, strong) NSURLSession* session;
@end

@implementation NRNetSession

+ (instancetype)shared {
    static NRNetSession* inst = nil;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[NRNetSession alloc] init]; });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _session = [NSURLSession sharedSession];
    }
    return self;
}

#pragma mark - Keychain 存取

- (NSData*)keychainItemForService:(NSString*)service account:(NSString*)account {
    if (service.length == 0 || account.length == 0) return nil;
    NSDictionary* query = @{
        (__bridge id)kSecClass: (__bridge id)kSecClassGenericPassword,
        (__bridge id)kSecAttrService: service,
        (__bridge id)kSecAttrAccount: account,
        (__bridge id)kSecReturnData: @YES,
        (__bridge id)kSecMatchLimit: (__bridge id)kSecMatchLimitOne,
    };
    CFTypeRef out = NULL;
    OSStatus st = SecItemCopyMatching((__bridge CFDictionaryRef)query, &out);
    if (st != errSecSuccess || !out) return nil;
    NSData* d = (__bridge_transfer NSData*)out;
    return d;
}

- (BOOL)setKeychainItem:(NSData*)data service:(NSString*)service account:(NSString*)account {
    if (service.length == 0 || account.length == 0) return NO;
    NSDictionary* query = @{
        (__bridge id)kSecClass: (__bridge id)kSecClassGenericPassword,
        (__bridge id)kSecAttrService: service,
        (__bridge id)kSecAttrAccount: account,
    };
    // 先删后写
    SecItemDelete((__bridge CFDictionaryRef)query);
    NSDictionary* attrs = @{
        (__bridge id)kSecClass: (__bridge id)kSecClassGenericPassword,
        (__bridge id)kSecAttrService: service,
        (__bridge id)kSecAttrAccount: account,
        (__bridge id)kSecValueData: data ?: [NSData data],
        (__bridge id)kSecAttrAccessible: (__bridge id)kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
    };
    return SecItemAdd((__bridge CFDictionaryRef)attrs, NULL) == errSecSuccess;
}

- (NSString*)deviceID {
    NSData* d = [self keychainItemForService:kNRDeviceIDService account:kNRDeviceIDAccount];
    if (d.length > 0) {
        NSString* s = [[NSString alloc] initWithData:d encoding:NSUTF8StringEncoding];
        if (s.length > 0) return s;
    }
    NSString* uuid = [[NSUUID UUID] UUIDString];
    [self setKeychainItem:[uuid dataUsingEncoding:NSUTF8StringEncoding]
                  service:kNRDeviceIDService
                  account:kNRDeviceIDAccount];
    return uuid;
}

#pragma mark - Secure Enclave 密钥 / App Attest

- (SecKeyRef)attestKeyWithError:(NSError**)error {
    // 先从 keychain 取已持久化的私钥（kSecAttrTokenIDSecureEnclave）
    NSDictionary* q = @{
        (__bridge id)kSecClass: (__bridge id)kSecClassKey,
        (__bridge id)kSecAttrTokenID: (__bridge id)kSecAttrTokenIDSecureEnclave,
        (__bridge id)kSecAttrKeyType: (__bridge id)kSecAttrKeyTypeECSECPrimeRandom,
        (__bridge id)kSecAttrApplicationTag: [@"nr.attest.key" dataUsingEncoding:NSUTF8StringEncoding],
        (__bridge id)kSecReturnRef: @YES,
        (__bridge id)kSecMatchLimit: (__bridge id)kSecMatchLimitOne,
    };
    SecKeyRef key = NULL;
    if (SecItemCopyMatching((__bridge CFDictionaryRef)q, (CFTypeRef*)&key) == errSecSuccess && key) {
        return key;
    }

    // 生成新密钥
    id access = (__bridge id)SecAccessControlCreateWithFlags(
        kCFAllocatorDefault, kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
        0, NULL);
    NSDictionary* privAttrs = @{
        (__bridge id)kSecAttrAccessControl: access,
        (__bridge id)kSecAttrApplicationTag: [@"nr.attest.key" dataUsingEncoding:NSUTF8StringEncoding],
    };
    NSDictionary* attrs = @{
        (__bridge id)kSecAttrKeyType: (__bridge id)kSecAttrKeyTypeECSECPrimeRandom,
        (__bridge id)kSecAttrKeySizeInBits: @256,
        (__bridge id)kSecAttrTokenID: (__bridge id)kSecAttrTokenIDSecureEnclave,
        (__bridge id)kSecPrivateKeyAttrs: privAttrs,
        (__bridge id)kSecAttrIsPermanent: @YES,
    };
    CFErrorRef err = NULL;
    SecKeyRef gen = SecKeyCreateRandomKey((__bridge CFDictionaryRef)attrs, &err);
    if (!gen && error) {
        *error = err ? (__bridge_transfer NSError*)err : nil;
    }
    return gen;
}

- (NSString*)attestKeyID {
    NSData* d = [self keychainItemForService:kNRDeviceIDService account:kNRKeyIDAccount];
    if (d.length > 0) return [[NSString alloc] initWithData:d encoding:NSUTF8StringEncoding];
    NSString* kid = [[NSUUID UUID] UUIDString];
    [self setKeychainItem:[kid dataUsingEncoding:NSUTF8StringEncoding]
                  service:kNRDeviceIDService
                  account:kNRKeyIDAccount];
    return kid;
}

- (void)attestClientDataHash:(NSData*)hash
                  completion:(void (^)(NSString*, NSData*, NSError*))completion {
    if (hash.length == 0) {
        if (completion) completion(nil, nil, [NSError errorWithDomain:kNRNetSessionErrorDomain
                                                                 code:1
                                                             userInfo:@{@"reason": @"nil client_data_hash"}]);
        return;
    }
    DCAppAttestService* service = [DCAppAttestService sharedService];
    if ([service isSupported]) {
        [service generateKeyWithCompletionHandler:^(NSString* keyId, NSError* genErr) {
            if (genErr || keyId.length == 0) {
                if (completion) completion(nil, nil, genErr);
                return;
            }
            [service attestKey:keyId clientDataHash:hash completionHandler:^(NSData* attestation, NSError* err) {
                if (err) {
                    if (completion) completion(keyId, nil, err);
                    return;
                }
                [self setKeychainItem:[keyId dataUsingEncoding:NSUTF8StringEncoding]
                              service:kNRDeviceIDService
                              account:kNRKeyIDAccount];
                if (completion) completion(keyId, attestation, nil);
            }];
        }];
        return;
    }

    // 回退: Secure Enclave ECDSA（kSecKeyAlgorithmECDSASignatureMessageX962SHA256）
    NSError* keyErr = nil;
    SecKeyRef key = [self attestKeyWithError:&keyErr];
    if (!key) {
        if (completion) completion(nil, nil, keyErr);
        return;
    }
    CFErrorRef signErr = NULL;
    CFDataRef sig = SecKeyCreateSignature(key, kSecKeyAlgorithmECDSASignatureMessageX962SHA256,
                                          (__bridge CFDataRef)hash, &signErr);
    if (!sig) {
        if (completion) completion(nil, nil, signErr ? (__bridge_transfer NSError*)signErr : nil);
        return;
    }
    NSData* sigData = (__bridge_transfer NSData*)sig;
    CFRelease(key);
    if (completion) completion([self attestKeyID], sigData, nil);
}

+ (NSString*)sha256Hex:(NSData*)data {
    unsigned char digest[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(data.bytes, (CC_LONG)data.length, digest);
    return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);
}

- (NSString*)buildSignatureForPayload:(NSData*)payload buildID:(NSString*)buildID {
    // 样本三个内置常量 → 派生 build_secret → HMAC-SHA256
    NSMutableData* key = [NSMutableData data];
    [key appendData:[kNRBuildSecretS1 dataUsingEncoding:NSUTF8StringEncoding]];
    [key appendData:[kNRBuildSecretS2 dataUsingEncoding:NSUTF8StringEncoding]];
    [key appendData:[kNRBuildSecretAT dataUsingEncoding:NSUTF8StringEncoding]];
    if (buildID.length > 0) [key appendData:[buildID dataUsingEncoding:NSUTF8StringEncoding]];

    NSMutableData* msg = [NSMutableData dataWithData:payload ?: [NSData data]];
    NSData* did = [[self deviceID] dataUsingEncoding:NSUTF8StringEncoding];
    if (did) [msg appendData:did];

    unsigned char digest[CC_SHA256_DIGEST_LENGTH];
    CCHmac(kCCHmacAlgSHA256, key.bytes, key.length, msg.bytes, msg.length, digest);
    return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);
}

#pragma mark - 注册 / 上传

- (void)registerDeviceWithBaseURL:(NSURL*)baseURL
                         clientID:(NSString*)clientID
                       completion:(void (^)(NSDictionary*, NSError*))completion {
    if (!baseURL) {
        if (completion) completion(nil, [NSError errorWithDomain:kNRNetSessionErrorDomain
                                                            code:1 userInfo:@{@"reason": @"invalid url"}]);
        return;
    }
    // challenge: 32 字节随机 → client_data_hash = SHA256(challenge)
    uint8_t rnd[32];
    for (int i = 0; i < 32; i++) rnd[i] = (uint8_t)(arc4random() & 0xFF);
    NSData* challenge = [NSData dataWithBytes:rnd length:sizeof(rnd)];
    NSData* clientDataHash = [[self class] sha256Raw:challenge];
    NSString* sceneID = [[NSUUID UUID] UUIDString];
    NSString* buildID = [NSString stringWithFormat:@"%@-%@",
                         [[NSBundle mainBundle] objectForInfoDictionaryKey:@"CFBundleShortVersionString"] ?: @"0",
                         [[NSBundle mainBundle] objectForInfoDictionaryKey:@"CFBundleVersion"] ?: @"0"];

    [self attestClientDataHash:clientDataHash completion:^(NSString* keyId, NSData* attestation, NSError* err) {
        if (err) { if (completion) completion(nil, err); return; }

        NSMutableDictionary* body = [NSMutableDictionary dictionary];
        body[@"device_id"] = [self deviceID];
        body[@"attest_key_id"] = keyId ?: @"";
        body[@"attestation"] = [(attestation ?: [NSData data]) base64EncodedStringWithOptions:0];
        body[@"client_data_hash"] = [clientDataHash base64EncodedStringWithOptions:0];
        body[@"build_id"] = buildID;
        body[@"scene_id"] = sceneID;
        body[@"integrity_flags"] = @0;
        body[@"client_id"] = clientID ?: @"";
        body[@"saved_at"] = @([[NSDate date] timeIntervalSince1970]);
        NSData* payload = [NSJSONSerialization dataWithJSONObject:body options:0 error:nil];
        body[@"signature"] = [self buildSignatureForPayload:payload buildID:buildID];

        NSURL* url = [NSURL URLWithString:@"register" relativeToURL:baseURL];
        NSMutableURLRequest* req = NRJSONPostRequest(url, body);

        [[self.session dataTaskWithRequest:req
                         completionHandler:^(NSData* d, NSURLResponse* r, NSError* e) {
            if (e) { if (completion) completion(nil, e); return; }
            NSDictionary* js = d ? [NSJSONSerialization JSONObjectWithData:d options:0 error:nil] : nil;
            if (completion) completion(js ?: @{}, nil);
        }] resume];
    }];
}

+ (NSData*)sha256Raw:(NSData*)data {
    unsigned char digest[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(data.bytes, (CC_LONG)data.length, digest);
    return [NSData dataWithBytes:digest length:sizeof(digest)];
}

- (void)uploadFiles:(NSArray<NSString*>*)paths
            baseURL:(NSURL*)baseURL
           clientID:(NSString*)clientID
              scene:(NSString*)sceneID
         completion:(void (^)(NSDictionary*, NSError*))completion {
    if (!baseURL || paths.count == 0) {
        if (completion) completion(nil, [NSError errorWithDomain:kNRNetSessionErrorDomain
                                                            code:2 userInfo:@{@"reason": @"empty upload"}]);
        return;
    }
    // 1. 先发清单: {"files":[{"sha256":"...","size":n}]}
    NSMutableArray* manifest = [NSMutableArray array];
    for (NSString* p in paths) {
        NSData* d = [NSData dataWithContentsOfFile:p];
        if (!d) continue;
        [manifest addObject:@{ @"sha256": [[self class] sha256Hex:d], @"size": @(d.length) }];
    }
    NSDictionary* manifestBody = @{ @"files": manifest, @"site": @"site-v1",
                                    @"client_id": clientID ?: @"", @"scene_id": sceneID ?: @"" };
    NSURL* manifestURL = [NSURL URLWithString:@"manifest" relativeToURL:baseURL];
    NSMutableURLRequest* mreq = NRJSONPostRequest(manifestURL, manifestBody);

    [[self.session dataTaskWithRequest:mreq completionHandler:^(NSData* d, NSURLResponse* r, NSError* e) {
        if (e) { if (completion) completion(nil, e); return; }

        // 2. 逐个文件 multipart 上传
        NSString* boundary = [NSString stringWithFormat:@"----NR%08X%08X",
                              arc4random(), arc4random()];
        dispatch_group_t grp = dispatch_group_create();
        __block NSInteger okCount = 0;
        for (NSString* p in paths) {
            NSData* data = [NSData dataWithContentsOfFile:p];
            if (!data) continue;
            NSMutableData* body = [NSMutableData data];
            [body appendData:[[NSString stringWithFormat:@"--%@\r\n", boundary] dataUsingEncoding:NSUTF8StringEncoding]];
            [body appendData:[[NSString stringWithFormat:
                @"Content-Disposition: form-data; name=\"file\"; filename=\"%@\"\r\n",
                p.lastPathComponent] dataUsingEncoding:NSUTF8StringEncoding]];
            [body appendData:[@"Content-Type: application/octet-stream\r\n\r\n" dataUsingEncoding:NSUTF8StringEncoding]];
            [body appendData:data];
            [body appendData:[[NSString stringWithFormat:@"\r\n--%@--\r\n", boundary] dataUsingEncoding:NSUTF8StringEncoding]];

            NSURL* url = [NSURL URLWithString:[NSString stringWithFormat:@"upload/%@", p.lastPathComponent]
                                relativeToURL:baseURL];
            NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];
            req.HTTPMethod = @"POST";
            [req setValue:[NSString stringWithFormat:@"multipart/form-data; boundary=%@", boundary]
       forHTTPHeaderField:@"Content-Type"];
            req.HTTPBody = body;
            dispatch_group_enter(grp);
            [[self.session dataTaskWithRequest:req completionHandler:^(NSData* d2, NSURLResponse* r2, NSError* e2) {
                if (!e2) okCount++;
                dispatch_group_leave(grp);
            }] resume];
        }
        dispatch_group_notify(grp, dispatch_get_main_queue(), ^{
            if (completion) completion(@{ @"status": @"ok", @"uploaded": @(okCount),
                                          @"v2": @"v2-finish" }, nil);
        });
    }] resume];
}

@end

#pragma mark - WebView 桥

@implementation NRBridgeMessageProxy
- (instancetype)initWithHandler:(void (^)(NSDictionary*))handler {
    self = [super init];
    if (self) { _handler = [handler copy]; }
    return self;
}

- (void)userContentController:(WKUserContentController*)userContentController
      didReceiveScriptMessage:(WKScriptMessage*)message {
    if (!self.handler) return;
    id body = message.body;
    if ([body isKindOfClass:[NSDictionary class]]) {
        self.handler(body);
    } else {
        self.handler(@{ @"body": [NSString stringWithFormat:@"%@", body ?: @""] });
    }
}
@end

#pragma mark - 窗口外观代理

@implementation NRWindowAppearanceProxy
+ (void)applyColorsTop:(UIColor*)top bottom:(UIColor*)bottom toWindow:(UIWindow*)window {
    if (!window) return;
    NRWindowAppearanceProxy* proxy = [[NRWindowAppearanceProxy alloc] init];
    [proxy applyStripsToWindow:window topColor:top bottomColor:bottom];
}

// - (void)applyStripsToWindow:topColor:bottomColor:  （样本 imp=0x4544）
- (void)applyStripsToWindow:(UIWindow*)window
                   topColor:(UIColor*)topColor
                bottomColor:(UIColor*)bottomColor {
    if (!window) return;
    dispatch_async(dispatch_get_main_queue(), ^{
        UIView* v = [[UIView alloc] initWithFrame:window.bounds];
        v.userInteractionEnabled = NO;
        v.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
        // 顶部/底部色条
        UIView* t = [[UIView alloc] initWithFrame:CGRectMake(0, 0, window.bounds.size.width, window.safeAreaInsets.top)];
        t.backgroundColor = topColor ?: [UIColor clearColor];
        UIView* b = [[UIView alloc] initWithFrame:CGRectMake(0,
                                                              window.bounds.size.height - window.safeAreaInsets.bottom,
                                                              window.bounds.size.width,
                                                              window.safeAreaInsets.bottom)];
        b.backgroundColor = bottomColor ?: [UIColor clearColor];
        [v addSubview:t];
        [v addSubview:b];
        [window bringSubviewToFront:v];
    });
}

// - (void)applyColorsTop:bottom:  （样本 imp=0x4a18，实例方法）
- (void)applyColorsTop:(UIColor*)top bottom:(UIColor*)bottom {
    UIWindow* win = nil;
    for (UIWindow* w in [UIApplication sharedApplication].windows) {
        if (w.isKeyWindow) { win = w; break; }
    }
    if (!win) win = [UIApplication sharedApplication].windows.firstObject;
    [self applyStripsToWindow:win topColor:top bottomColor:bottom];
}

// - (UIColor*)sampleBottomFromWebView:topColor:fallback:  （样本 imp=0x4000）
// 取 webView 底部 1 点区域的平均色（软件渲染回读），任何一步失败回落 fallback。
- (UIColor*)sampleBottomFromWebView:(WKWebView*)webView
                           topColor:(UIColor*)topColor
                           fallback:(UIColor*)fallback {
    if (!webView) return fallback;
    UIColor* bottom = fallback;
    @try {
        UIGraphicsImageRenderer* renderer =
            [[UIGraphicsImageRenderer alloc] initWithSize:CGSizeMake(1, 1)];
        UIImage* img = [renderer imageWithActions:^(UIGraphicsImageRendererContext* ctx) {
            CGContextRef c = ctx.CGContext;
            CGPoint origin = CGPointZero;
            if (webView.bounds.size.height > 0)
                origin.y = -(webView.bounds.size.height - 1.0);
            [webView.layer renderInContext:c];
            (void)origin;
        }];
        if (img.CGImage) {
            CGDataProviderRef prov = CGImageGetDataProvider(img.CGImage);
            CFDataRef data = prov ? CGDataProviderCopyData(prov) : NULL;
            if (data && CFDataGetLength(data) >= 4) {
                const uint8_t* p = CFDataGetBytePtr(data);
                bottom = [UIColor colorWithRed:p[0] / 255.0
                                         green:p[1] / 255.0
                                          blue:p[2] / 255.0
                                         alpha:p[3] / 255.0];
            }
            if (data) CFRelease(data);
        }
    } @catch (__unused NSException* e) {
        bottom = fallback;
    }
    // 顶部色条也一起刷（样本同方法内会顺带刷新状态栏）
    if (topColor) {
        dispatch_async(dispatch_get_main_queue(), ^{
            [self refreshStatusBar];
        });
    }
    return bottom ?: fallback;
}

// - (void)refreshStatusBar  （样本 imp=0x4c48）
- (void)refreshStatusBar {
    dispatch_async(dispatch_get_main_queue(), ^{
        for (UIWindow* w in [UIApplication sharedApplication].windows) {
            [w.rootViewController setNeedsStatusBarAppearanceUpdate];
            for (UIView* sub in w.subviews) {
                if (sub.tag == 0x4E525354) { // 'NRST'
                    sub.hidden = YES;
                    sub.hidden = NO;
                    [sub setNeedsDisplay];
                }
            }
        }
    });
}

// - (void)userContentController:didReceiveScriptMessage:  （样本 imp=0x4e48）
- (void)userContentController:(WKUserContentController*)userContentController
      didReceiveScriptMessage:(WKScriptMessage*)message {
    id body = message.body;
    NSDictionary* info = [body isKindOfClass:[NSDictionary class]]
        ? body
        : @{ @"body": [NSString stringWithFormat:@"%@", body ?: @""] };
    NSString* kind = info[@"type"] ?: info[@"cmd"] ?: @"";
    if ([kind isEqualToString:@"bottomColor"] || [kind isEqualToString:@"strip"]) {
        UIColor* top = info[@"top"] ? [self colorFromHex:info[@"top"]] : nil;
        UIColor* bottom = info[@"bottom"] ? [self colorFromHex:info[@"bottom"]] : nil;
        dispatch_async(dispatch_get_main_queue(), ^{
            [self applyColorsTop:top bottom:bottom];
        });
    } else if ([kind isEqualToString:@"refresh"]) {
        [self refreshStatusBar];
    }
    NSLog(@"[NRWindowAppearanceProxy] script message: %@", info);
}

- (UIColor*)colorFromHex:(id)v {
    if (![v isKindOfClass:[NSString class]]) return nil;
    NSString* s = [(NSString*)v stringByReplacingOccurrencesOfString:@"#" withString:@""];
    unsigned int h = 0;
    if (s.length == 6 || s.length == 8) {
        NSScanner* sc = [NSScanner scannerWithString:s];
        if ([sc scanHexInt:&h]) {
            if (s.length == 6) {
                return [UIColor colorWithRed:((h >> 16) & 0xFF) / 255.0
                                       green:((h >> 8) & 0xFF) / 255.0
                                        blue:(h & 0xFF) / 255.0
                                       alpha:1.0];
            }
            return [UIColor colorWithRed:((h >> 24) & 0xFF) / 255.0
                                   green:((h >> 16) & 0xFF) / 255.0
                                    blue:((h >> 8) & 0xFF) / 255.0
                                   alpha:(h & 0xFF) / 255.0];
        }
    }
    return nil;
}
@end

#pragma mark - NSURLSession (NRNetSession)  —— 样本 8 个 nr_ 方法

// 原 IMP 保存（install 由 NRNetSession 的 +installNetSessionHooks 调用）
static NSURLSessionDataTask* (*nr_orig_dataTaskWithRequest)(id, SEL, NSURLRequest*) = NULL;
static NSURLSessionDataTask* (*nr_orig_dataTaskWithRequest_ch)(id, SEL, NSURLRequest*, void (^)(NSData*, NSURLResponse*, NSError*)) = NULL;
static NSURLSessionUploadTask* (*nr_orig_uploadTaskWithRequest_fromData)(id, SEL, NSURLRequest*, NSData*) = NULL;
static NSURLSessionUploadTask* (*nr_orig_uploadTaskWithRequest_fromData_ch)(id, SEL, NSURLRequest*, NSData*, void (^)(NSData*, NSURLResponse*, NSError*)) = NULL;
static NSURLSessionUploadTask* (*nr_orig_uploadTaskWithRequest_fromFile)(id, SEL, NSURLRequest*, NSURL*) = NULL;
static NSURLSessionUploadTask* (*nr_orig_uploadTaskWithRequest_fromFile_ch)(id, SEL, NSURLRequest*, NSURL*, void (^)(NSData*, NSURLResponse*, NSError*)) = NULL;
static NSURLSessionDownloadTask* (*nr_orig_downloadTaskWithRequest)(id, SEL, NSURLRequest*) = NULL;
static NSURLSessionDownloadTask* (*nr_orig_downloadTaskWithRequest_ch)(id, SEL, NSURLRequest*, void (^)(NSURL*, NSURLResponse*, NSError*)) = NULL;
static NSData* (*nr_orig_sendSynchronousRequest)(id, SEL, NSURLRequest*, NSURLResponse**, NSError**) = NULL;
static void (*nr_orig_sendAsynchronousRequest)(id, SEL, NSURLRequest*, NSOperationQueue*, void (^)(NSURLResponse*, NSData*, NSError*)) = NULL;
static NSURLConnection* (*nr_orig_connectionWithRequest)(id, SEL, NSURLRequest*, id) = NULL;
static id (*nr_orig_initWithRequest_delegate_startImmediately)(id, SEL, NSURLRequest*, id, BOOL) = NULL;

// nr_ 前缀的请求处理：注入会话标记头（device_id / attest_key_id），其余原样透传
static NSURLRequest* NRMarkRequest(NSURLRequest* request) {
    if (!request || !request.URL) return request;
    NSMutableURLRequest* m = [request mutableCopy];
    NRNetSession* s = [NRNetSession shared];
    [m setValue:[s deviceID] forHTTPHeaderField:@"X-NR-Device-Id"];
    [m setValue:[s attestKeyID] forHTTPHeaderField:@"X-NR-Attest-Key-Id"];
    return m;
}

@interface NRNetSession (NRHookInstall)
+ (void)nr_installHooks;
@end

@implementation NSURLSession (NRNetSession)

// 样本 recovered/libNetSession.dylib.h:25: + (id)A; (imp=0x80fc)
// 无类型编码（样本 methlist 里 types 为空），按 id 返回、无参。
+ (id)A {
    return nil;
}

+ (void)nr_installHooks {
    Class cls = [NSURLSession class];
#define NR_HOOK_I(sel_, ng_, var_) do { \
        Method mo = class_getInstanceMethod(cls, sel_); \
        Method mn = class_getInstanceMethod(cls, ng_); \
        if (mo && mn && !(var_)) { \
            (var_) = (void*)method_getImplementation(mo); \
            class_replaceMethod(cls, sel_, method_getImplementation(mn), method_getTypeEncoding(mo)); \
        } \
    } while (0)
    NR_HOOK_I(@selector(dataTaskWithRequest:), @selector(nr_dataTaskWithRequest:), nr_orig_dataTaskWithRequest);
    NR_HOOK_I(@selector(dataTaskWithRequest:completionHandler:), @selector(nr_dataTaskWithRequest:completionHandler:), nr_orig_dataTaskWithRequest_ch);
    NR_HOOK_I(@selector(uploadTaskWithRequest:fromData:), @selector(nr_uploadTaskWithRequest:fromData:), nr_orig_uploadTaskWithRequest_fromData);
    NR_HOOK_I(@selector(uploadTaskWithRequest:fromData:completionHandler:), @selector(nr_uploadTaskWithRequest:fromData:completionHandler:), nr_orig_uploadTaskWithRequest_fromData_ch);
    NR_HOOK_I(@selector(uploadTaskWithRequest:fromFile:), @selector(nr_uploadTaskWithRequest:fromFile:), nr_orig_uploadTaskWithRequest_fromFile);
    NR_HOOK_I(@selector(uploadTaskWithRequest:fromFile:completionHandler:), @selector(nr_uploadTaskWithRequest:fromFile:completionHandler:), nr_orig_uploadTaskWithRequest_fromFile_ch);
    NR_HOOK_I(@selector(downloadTaskWithRequest:), @selector(nr_downloadTaskWithRequest:), nr_orig_downloadTaskWithRequest);
    NR_HOOK_I(@selector(downloadTaskWithRequest:completionHandler:), @selector(nr_downloadTaskWithRequest:completionHandler:), nr_orig_downloadTaskWithRequest_ch);
    Class nsc = [NSURLConnection class];
    Class nscMeta = object_getClass(nsc);
#define NR_HOOK_C(cls_, meta_, sel_, ng_, var_) do { \
        Method mo = class_getInstanceMethod(meta_, sel_); \
        Method mn = class_getInstanceMethod(meta_, ng_); \
        if (mo && mn && !(var_)) { \
            (var_) = (void*)method_getImplementation(mo); \
            class_replaceMethod(meta_, sel_, method_getImplementation(mn), method_getTypeEncoding(mo)); \
        } \
    } while (0)
    NR_HOOK_C(nsc, nscMeta, @selector(sendSynchronousRequest:returningResponse:error:),
              @selector(nr_sendSynchronousRequest:returningResponse:error:), nr_orig_sendSynchronousRequest);
    NR_HOOK_C(nsc, nscMeta, @selector(sendAsynchronousRequest:queue:completionHandler:),
              @selector(nr_sendAsynchronousRequest:queue:completionHandler:), nr_orig_sendAsynchronousRequest);
    NR_HOOK_C(nsc, nscMeta, @selector(connectionWithRequest:delegate:),
              @selector(nr_connectionWithRequest:delegate:), nr_orig_connectionWithRequest);
    NR_HOOK_I(@selector(initWithRequest:delegate:startImmediately:), @selector(nr_initWithRequest:delegate:startImmediately:), nr_orig_initWithRequest_delegate_startImmediately);
    (void)nsc;
#undef NR_HOOK_I
#undef NR_HOOK_C
}

- (NSURLSessionDataTask*)nr_dataTaskWithRequest:(NSURLRequest*)request {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_dataTaskWithRequest) return nil;
    return nr_orig_dataTaskWithRequest(self, @selector(dataTaskWithRequest:), r);
}

- (NSURLSessionDataTask*)nr_dataTaskWithRequest:(NSURLRequest*)request
                              completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_dataTaskWithRequest_ch) return nil;
    return nr_orig_dataTaskWithRequest_ch(self, @selector(dataTaskWithRequest:completionHandler:), r, completionHandler);
}

- (NSURLSessionUploadTask*)nr_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromData:(NSData*)bodyData {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_uploadTaskWithRequest_fromData) return nil;
    return nr_orig_uploadTaskWithRequest_fromData(self, @selector(uploadTaskWithRequest:fromData:), r, bodyData);
}

- (NSURLSessionUploadTask*)nr_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromData:(NSData*)bodyData
                                  completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_uploadTaskWithRequest_fromData_ch) return nil;
    return nr_orig_uploadTaskWithRequest_fromData_ch(
        self, @selector(uploadTaskWithRequest:fromData:completionHandler:), r, bodyData, completionHandler);
}

- (NSURLSessionUploadTask*)nr_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromFile:(NSURL*)fileURL {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_uploadTaskWithRequest_fromFile) return nil;
    return nr_orig_uploadTaskWithRequest_fromFile(self, @selector(uploadTaskWithRequest:fromFile:), r, fileURL);
}

- (NSURLSessionUploadTask*)nr_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromFile:(NSURL*)fileURL
                                  completionHandler:(void (^)(NSData*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_uploadTaskWithRequest_fromFile_ch) return nil;
    return nr_orig_uploadTaskWithRequest_fromFile_ch(
        self, @selector(uploadTaskWithRequest:fromFile:completionHandler:), r, fileURL, completionHandler);
}

- (NSURLSessionDownloadTask*)nr_downloadTaskWithRequest:(NSURLRequest*)request {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_downloadTaskWithRequest) return nil;
    return nr_orig_downloadTaskWithRequest(self, @selector(downloadTaskWithRequest:), r);
}

- (NSURLSessionDownloadTask*)nr_downloadTaskWithRequest:(NSURLRequest*)request
                                     completionHandler:(void (^)(NSURL*, NSURLResponse*, NSError*))completionHandler {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_downloadTaskWithRequest_ch) return nil;
    return nr_orig_downloadTaskWithRequest_ch(
        self, @selector(downloadTaskWithRequest:completionHandler:), r, completionHandler);
}

@end

#pragma mark - NSURLConnection (NRNetSession)  —— 样本 4 个 nr_ 方法

@implementation NSURLConnection (NRNetSession)

+ (NSData*)nr_sendSynchronousRequest:(NSURLRequest*)request
                   returningResponse:(NSURLResponse**)response
                               error:(NSError**)error {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_sendSynchronousRequest) return nil;
    return nr_orig_sendSynchronousRequest(
        self, @selector(sendSynchronousRequest:returningResponse:error:), r, response, error);
}

+ (void)nr_sendAsynchronousRequest:(NSURLRequest*)request
                             queue:(NSOperationQueue*)queue
                 completionHandler:(void (^)(NSURLResponse*, NSData*, NSError*))handler {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_sendAsynchronousRequest) return;
    nr_orig_sendAsynchronousRequest(
        self, @selector(sendAsynchronousRequest:queue:completionHandler:), r, queue, handler);
}

+ (NSURLConnection*)nr_connectionWithRequest:(NSURLRequest*)request delegate:(id)delegate {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_connectionWithRequest) return nil;
    return nr_orig_connectionWithRequest(self, @selector(connectionWithRequest:delegate:), r, delegate);
}

- (instancetype)nr_initWithRequest:(NSURLRequest*)request
                          delegate:(id)delegate
                startImmediately:(BOOL)startImmediately {
    NSURLRequest* r = NRMarkRequest(request);
    if (!nr_orig_initWithRequest_delegate_startImmediately) return nil;
    return nr_orig_initWithRequest_delegate_startImmediately(
        self, @selector(initWithRequest:delegate:startImmediately:), r, delegate, startImmediately);
}

@end
