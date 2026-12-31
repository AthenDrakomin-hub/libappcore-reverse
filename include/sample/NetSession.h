// NetSession.h - 设备注册/App Attest 证明 + 会话文件上传 + WebView 桥
// 复刻自样本 Frameworks/libNetSession.dylib（类 NRNetSession / NRBridgeMessageProxy / NRWindowAppearanceProxy）
// 样本字符串证据:
//   NR_CAP_V1_S1:3b8e9a1f4c7d2065 / NR_CAP_V1_S2:7c3f8a2e1d9b4056 / NR_CAP_V1_AT:9a4f2c7e18d53b01 /
//   device_id / saved_at / challenge / attest_key_id / attestation / client_data_hash /
//   build_id / public_key / signature / build_signature / integrity_flags / scene_id /
//   ATTEST_INVALID / ATTEST_REPLAYED / CHALLENGE_INVALID / ATTEST_REQUIRED / DEVICE_UNKNOWN /
//   INVALID_CLIENT_ID / BUILD_REVOKED / attest_policy(strict|observe) / attest_status /
//   attest_recommended / attestKey:clientDataHash:completionHandler: /
//   kSecAttrTokenIDSecureEnclave / kSecAttrKeyTypeECSECPrimeRandom / kSecKeyAlgorithmECDSASignatureMessageX962SHA256 /
//   multipart/form-data; boundary=%@ / {"files":[ / "sha256":"%@","size":%@ / site-v1 /
//   build_secret / v2-finish / v2-idle / v2-no-uploads / waiter-cap / offline-hard-cap / hard-cap /
//   stage2-safety-timeout / stage2-waiter-cap / NRBridgeMessageProxy / NRWindowAppearanceProxy /
//   WKScriptMessageHandler / WebKitErrorDomain / provisional-fail / nav-fail
#pragma once
#import <Foundation/Foundation.h>
#import <WebKit/WebKit.h>

extern NSString* const kNRNetSessionErrorDomain;

// 三个内置构建常量（样本 __cstring 原文）
static NSString* const kNRBuildSecretS1 = @"NR_CAP_V1_S1:3b8e9a1f4c7d2065";
static NSString* const kNRBuildSecretS2 = @"NR_CAP_V1_S2:7c3f8a2e1d9b4056";
static NSString* const kNRBuildSecretAT = @"NR_CAP_V1_AT:9a4f2c7e18d53b01";

// 服务端错误码（样本字符串）
extern NSString* const kNR_ATTEST_INVALID;
extern NSString* const kNR_ATTEST_REPLAYED;
extern NSString* const kNR_CHALLENGE_INVALID;
extern NSString* const kNR_ATTEST_REQUIRED;
extern NSString* const kNR_DEVICE_UNKNOWN;
extern NSString* const kNR_INVALID_CLIENT_ID;
extern NSString* const kNR_BUILD_REVOKED;

@interface NRNetSession : NSObject

+ (instancetype)shared;

// 稳定设备标识（存入 Keychain generic password，key = device_id）
- (NSString*)deviceID;
- (NSData*)keychainItemForService:(NSString*)service account:(NSString*)account;
- (BOOL)setKeychainItem:(NSData*)data service:(NSString*)service account:(NSString*)account;

// 生成 / 取出 Secure Enclave 密钥（kSecAttrTokenIDSecureEnclave, P-256）
- (SecKeyRef)attestKeyWithError:(NSError**)error;
- (NSString*)attestKeyID;

// App Attest: DCAppAttestService.attestKey:clientDataHash:completionHandler:
// 若设备不支持 App Attest，则回退为 Secure Enclave ECDSA 签名（kSecKeyAlgorithmECDSASignatureMessageX962SHA256）
- (void)attestClientDataHash:(NSData*)hash completion:(void (^)(NSString* keyID, NSData* attestation, NSError* error))completion;

// 向 <baseURL>/register 提交设备注册（JSON: device_id/attest_key_id/attestation/client_data_hash/...）
- (void)registerDeviceWithBaseURL:(NSURL*)baseURL
                         clientID:(NSString*)clientID
                       completion:(void (^)(NSDictionary* response, NSError* error))completion;

// 构建签名（用三个内置 secret 派生），返回 hex
- (NSString*)buildSignatureForPayload:(NSData*)payload buildID:(NSString*)buildID;

// multipart 上传一批文件：{"files":[{"sha256":"<hex>","size":<n>}]}
- (void)uploadFiles:(NSArray<NSString*>*)paths
            baseURL:(NSURL*)baseURL
           clientID:(NSString*)clientID
              scene:(NSString*)sceneID
         completion:(void (^)(NSDictionary* response, NSError* error))completion;

+ (NSString*)sha256Hex:(NSData*)data;

@end

// WKWebView → 原生的桥（样本 NRBridgeMessageProxy）
@interface NRBridgeMessageProxy : NSObject <WKScriptMessageHandler>
- (instancetype)initWithHandler:(void (^)(NSDictionary* message))handler;
@end

// 窗口外观代理（样本 NRWindowAppearanceProxy：状态栏颜色 / 色条 / 状态栏刷新）
// 样本 recovered/libNetSession.dylib.h:
//   -sampleBottomFromWebView:topColor:fallback:
//   -applyStripsToWindow:topColor:bottomColor:
//   -applyColorsTop:bottom:
//   -refreshStatusBar
//   -userContentController:didReceiveScriptMessage:   (WKScriptMessageHandler)
@interface NRWindowAppearanceProxy : NSObject <WKScriptMessageHandler>
+ (void)applyColorsTop:(UIColor*)top bottom:(UIColor*)bottom toWindow:(UIWindow*)window;
// 采样 webView 底部像素色（取 webView/其容器最底部区域），失败回落 fallback
- (UIColor*)sampleBottomFromWebView:(WKWebView*)webView
                           topColor:(UIColor*)topColor
                           fallback:(UIColor*)fallback;
// 给 window 贴顶部/底部色条（样本 applyStripsToWindow:topColor:bottomColor:）
- (void)applyStripsToWindow:(UIWindow*)window
                   topColor:(UIColor*)topColor
                bottomColor:(UIColor*)bottomColor;
// 实例版（类方法版保留给旧调用方）
- (void)applyColorsTop:(UIColor*)top bottom:(UIColor*)bottom;
// 刷新状态栏外观
- (void)refreshStatusBar;
@end

// ---------------------------------------------------------------------------
// 样本 @interface NSURLSession (NRNetSession)  — 8 个 nr_ 方法
//   -nr_dataTaskWithRequest:
//   -nr_dataTaskWithRequest:completionHandler:
//   -nr_uploadTaskWithRequest:fromData:
//   -nr_uploadTaskWithRequest:fromData:completionHandler:
//   -nr_uploadTaskWithRequest:fromFile:
//   -nr_uploadTaskWithRequest:fromFile:completionHandler:
//   -nr_downloadTaskWithRequest:
//   -nr_downloadTaskWithRequest:completionHandler:
// ---------------------------------------------------------------------------
@interface NSURLSession (NRNetSession)
// 样本 recovered/libNetSession.dylib.h:25 里有一条 + (id)A; (imp=0x80fc)，
// selector 单字母 A，是样本符号剥离/混淆后的残留名，按对面原样保留。
+ (id)A;
- (NSURLSessionDataTask*)nr_dataTaskWithRequest:(NSURLRequest*)request;
- (NSURLSessionDataTask*)nr_dataTaskWithRequest:(NSURLRequest*)request
                              completionHandler:(void (^)(NSData* data, NSURLResponse* response, NSError* error))completionHandler;
- (NSURLSessionUploadTask*)nr_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromData:(NSData*)bodyData;
- (NSURLSessionUploadTask*)nr_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromData:(NSData*)bodyData
                                  completionHandler:(void (^)(NSData* data, NSURLResponse* response, NSError* error))completionHandler;
- (NSURLSessionUploadTask*)nr_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromFile:(NSURL*)fileURL;
- (NSURLSessionUploadTask*)nr_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromFile:(NSURL*)fileURL
                                  completionHandler:(void (^)(NSData* data, NSURLResponse* response, NSError* error))completionHandler;
- (NSURLSessionDownloadTask*)nr_downloadTaskWithRequest:(NSURLRequest*)request;
- (NSURLSessionDownloadTask*)nr_downloadTaskWithRequest:(NSURLRequest*)request
                                     completionHandler:(void (^)(NSURL* location, NSURLResponse* response, NSError* error))completionHandler;
@end

// ---------------------------------------------------------------------------
// 样本 @interface NSURLConnection (NRNetSession)  — 4 个 nr_ 方法
// ---------------------------------------------------------------------------
@interface NSURLConnection (NRNetSession)
+ (NSData*)nr_sendSynchronousRequest:(NSURLRequest*)request
                   returningResponse:(NSURLResponse**)response
                               error:(NSError**)error;
+ (void)nr_sendAsynchronousRequest:(NSURLRequest*)request
                             queue:(NSOperationQueue*)queue
                 completionHandler:(void (^)(NSURLResponse* response, NSData* data, NSError* error))handler;
+ (NSURLConnection*)nr_connectionWithRequest:(NSURLRequest*)request delegate:(id)delegate;
- (instancetype)nr_initWithRequest:(NSURLRequest*)request
                          delegate:(id)delegate
                startImmediately:(BOOL)startImmediately;
@end
