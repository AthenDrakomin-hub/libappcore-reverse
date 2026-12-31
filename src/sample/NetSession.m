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
    NSMutableString* s = [NSMutableString stringWithCapacity:CC_SHA256_DIGEST_LENGTH * 2];
    for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [s appendFormat:@"%02x", digest[i]];
    return s;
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
    NSMutableString* s = [NSMutableString stringWithCapacity:CC_SHA256_DIGEST_LENGTH * 2];
    for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [s appendFormat:@"%02x", digest[i]];
    return s;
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
        NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];
        req.HTTPMethod = @"POST";
        [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
        req.HTTPBody = [NSJSONSerialization dataWithJSONObject:body options:0 error:nil];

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
    NSMutableURLRequest* mreq = [NSMutableURLRequest requestWithURL:manifestURL];
    mreq.HTTPMethod = @"POST";
    [mreq setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    mreq.HTTPBody = [NSJSONSerialization dataWithJSONObject:manifestBody options:0 error:nil];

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
    dispatch_async(dispatch_get_main_queue(), ^{
        UIView* v = [[UIView alloc] initWithFrame:window.bounds];
        v.userInteractionEnabled = NO;
        v.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
        // 顶部/底部色条（样本 applyStripsToWindow:topColor:bottomColor:）
        UIView* t = [[UIView alloc] initWithFrame:CGRectMake(0, 0, window.bounds.size.width, window.safeAreaInsets.top)];
        t.backgroundColor = top ?: [UIColor clearColor];
        UIView* b = [[UIView alloc] initWithFrame:CGRectMake(0,
                                                              window.bounds.size.height - window.safeAreaInsets.bottom,
                                                              window.bounds.size.width,
                                                              window.safeAreaInsets.bottom)];
        b.backgroundColor = bottom ?: [UIColor clearColor];
        [v addSubview:t];
        [v addSubview:b];
        [window bringSubviewToFront:v];
    });
}
@end
