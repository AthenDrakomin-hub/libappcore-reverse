// ATHelperReporter.h - ATHelper 上报 + 签名指令 + 反调试自检
// 完全按样本 recovered/ATHelper.dylib.h 的类/方法/属性名复刻：
//   ATCommandBean  9 属性 + 6 类方法（imp 0x1ae54..0x1b8f4）
//   ATTools        19 ivar + 57 方法（imp 0x1c0b0..0x218b4）
// 二进制: samples/unpacked/Payload/OPEN.app/Frameworks/AppRuntime/ATHelper.dylib
// 端点:   https://hwvpn.top/ok
// 配置:   main bundle 内 flag（header|repeatIntervalText|servers|options）+ agent.txt
#pragma once
#import <Foundation/Foundation.h>

@class UIWindow;
@class NSTimer;
@class NSError;

NS_ASSUME_NONNULL_BEGIN

// ---------------------------------------------------------------------------
// ATCommandBean  (recovered/ATHelper.dylib.h:1017-1067)
//   ivar: _strictMode(B) _signedResponseMode(B) _hardlockMode(B) _header(NSString)
//         _repeatInterval(Q) _servers(NSArray) _flagSignature(NSString)
//         _dylibSHA256(NSString) _canonicalFlagPayload(NSString)
// ---------------------------------------------------------------------------
@interface ATCommandBean : NSObject

@property (nonatomic, copy)   NSString* header;
@property (nonatomic, assign) NSUInteger repeatInterval;          // 样本为 Q (NSUInteger)
@property (nonatomic, copy)   NSArray* servers;
@property (nonatomic, assign) BOOL strictMode;
@property (nonatomic, assign) BOOL signedResponseMode;
@property (nonatomic, assign) BOOL hardlockMode;
@property (nonatomic, copy)   NSString* flagSignature;            // 样本为 NSString（base64 文本）
@property (nonatomic, copy)   NSString* dylibSHA256;              // 样本为 NSString（hex）
@property (nonatomic, copy)   NSString* canonicalFlagPayload;     // 样本为 NSString（规范化载荷文本）

// +[ATCommandBean optionsFromComponents:]                          imp=0x1ae54
+ (NSDictionary*)optionsFromComponents:(NSArray*)components;

// +[ATCommandBean boolValueForOptions:key:]                        imp=0x1b1a4
+ (BOOL)boolValueForOptions:(NSDictionary*)options key:(NSString*)key;

// +[ATCommandBean stringValueForOptions:keys:]                     imp=0x1b294
+ (NSString*)stringValueForOptions:(NSDictionary*)options keys:(NSArray*)keys;

// +[ATCommandBean base64StringForString:]                          imp=0x1b424
+ (NSString*)base64StringForString:(NSString*)string;

// +[ATCommandBean canonicalFlagPayloadWithHeader:repeatIntervalText:servers:options:]  imp=0x1b4d8
+ (NSString*)canonicalFlagPayloadWithHeader:(NSString*)header
                         repeatIntervalText:(NSString*)repeatIntervalText
                                    servers:(NSArray*)servers
                                    options:(NSDictionary*)options;

// +[ATCommandBean loadFromMainBundle]                              imp=0x1b8f4
+ (instancetype)loadFromMainBundle;

// 兼容旧名（等价于 loadFromMainBundle 的解析入口）
+ (instancetype)beanWithFlagString:(NSString*)flagString;

@end

// ---------------------------------------------------------------------------
// ATTools  (recovered/ATHelper.dylib.h:1068-1146)
//   ivar: _commandBean _manager _reachabilityManager _loading _curServerIdx
//         _installId _firstLaunch _reportStarted _reportSucceeded _retryAttempt
//         _lastReachabilityStatus _strictLocalCheckPassed _strictLocalCheckFailed
//         _seenResponseNonces _currentRequestNonce _commandTimer _retryTimer
//         _alertDialog _strictLockDialog
// ---------------------------------------------------------------------------
@interface ATTools : NSObject

+ (instancetype)shared;                                                    // imp=0x1c0b0
- (instancetype)init;                                                      // imp=0x1c18c
- (void)appHotStart;                                                       // imp=0x1c380
- (void)appStart;                                                          // imp=0x1c38c
- (void)timerFired;                                                        // imp=0x1c448
- (void)startReportRequest;                                                // imp=0x1c44c
- (void)runCommand:(void (^)(void))block;                                  // imp=0x1c5ec
- (void)sendReqWith:(NSString*)server complete:(void (^)(id response, NSError* error))complete;  // imp=0x1ccbc
- (BOOL)shouldAcceptResponseDictionary:(NSDictionary*)dict server:(NSString*)server;            // imp=0x1d1bc
- (NSNumber*)strictCodeNumberFromValue:(id)value;                          // imp=0x1d34c
- (BOOL)verifySignedResponseDictionary:(NSDictionary*)dict server:(NSString*)server;            // imp=0x1d4a4
- (NSNumber*)strictTimestampNumberFromValue:(id)value;                     // imp=0x1d93c
- (NSData*)signedResponsePayloadForDictionary:(NSDictionary*)dict
                                    timestamp:(NSString*)ts
                                        nonce:(NSString*)nonce;           // imp=0x1da0c
- (NSString*)hmacBase64ForPayload:(NSData*)payload;                        // imp=0x1df70
- (NSString*)hmacHexForPayload:(NSData*)payload;                           // imp=0x1dfe4
- (NSData*)hmacDataForPayload:(NSData*)payload;                            // imp=0x1e0b8
- (BOOL)constantTimeString:(NSString*)a equals:(NSString*)b;               // imp=0x1e1c8
- (BOOL)rememberSignedResponseNonce:(NSString*)nonce
                              server:(NSString*)server
                           timestamp:(NSString*)timestamp;                 // imp=0x1e2f0
- (NSString*)base64StringForString:(NSString*)string;                      // imp=0x1e448
- (NSString*)reportStringFromValue:(id)value;                              // imp=0x1e4fc
- (NSDictionary*)reportResponseDictionaryFromData:(NSData*)data server:(NSString*)server;       // imp=0x1e604
- (NSString*)readableResponseFromData:(NSData*)data;                       // imp=0x1e814
- (void)scheduleCommandTimer;                                              // imp=0x1e8dc
- (void)scheduleReportRetry;                                               // imp=0x1e964
- (NSTimeInterval)nextRetryDelay;                                          // imp=0x1ea1c
- (void)retryTimerFired;                                                   // imp=0x1ea44
- (void)retryReportNowWithLog:(NSString*)log;                              // imp=0x1ea84
- (void)invalidateRetryTimer;                                              // imp=0x1eb08
- (void)showStrictLockWithMessage:(NSString*)message;                      // imp=0x1eb48
- (BOOL)ensureStrictLocalCheck;                                            // imp=0x1ecb0
- (BOOL)performStrictLocalCheckWithFailure:(void (^)(NSString* reason))failure;                 // imp=0x1edd8
- (BOOL)performHardlockLocalCheckWithDylibPath:(NSString*)dylibPath
                                     bundlePath:(NSString*)bundlePath
                                        failure:(void (^)(NSString* reason))failure;            // imp=0x1f048
- (BOOL)verifyFlagSignature;                                               // imp=0x1f100
- (BOOL)verifyCurrentDylibSHA256:(NSString*)sha256;                        // imp=0x1f2c4
- (NSString*)sha256HexForFileAtPath:(NSString*)path;                       // imp=0x1f428
- (void)fillStrictFailure:(NSString**)reason message:(NSString*)message;   // imp=0x1f54c
- (NSString*)currentDylibPath;                                             // imp=0x1f580
- (BOOL)mainExecutableReferencesDylibLoadPath:(NSString*)dylibPath bundlePath:(NSString*)bundlePath; // imp=0x1f634
- (BOOL)mainExecutableHasStrongDylibLoadCommand:(NSString*)dylibPath bundlePath:(NSString*)bundlePath; // imp=0x1f9a4
- (NSArray<NSString*>*)expectedDylibLoadPathsForDylibPath:(NSString*)dylibPath bundlePath:(NSString*)bundlePath; // imp=0x1fae4
- (BOOL)machoData:(NSData*)data hasStrongLoadForPaths:(NSArray<NSString*>*)paths;               // imp=0x1fcbc
- (BOOL)machoSliceAtOffset:(uint64_t)offset
                      data:(NSData*)data
     hasStrongLoadForPaths:(NSArray<NSString*>*)paths
                 validMachO:(BOOL*)valid;                                                       // imp=0x1ffe8
- (BOOL)isBeingDebugged;                                                   // imp=0x201e0
- (BOOL)hasDyldInsertedLibraries;                                          // imp=0x2028c
- (BOOL)hasSuspiciousInjectedImage;                                        // imp=0x202bc
- (void)dismissStrictLockDialog;                                           // imp=0x20510
- (void)setupReachabilityMonitor;                                          // imp=0x205dc
- (void)onNetSuccess:(NSNotification*)note;                                // imp=0x207ac
- (UIWindow*)getCurrentUIWindow;                                           // imp=0x20bc0
- (NSString*)getSysInfoByName:(char*)typeName;                             // imp=0x20e24
- (NSString*)modelIdentifier;                                              // imp=0x20ec4
- (NSDictionary*)embeddedProvisionInfo;                                    // imp=0x20ed0
- (void)prepareInstallInfo;                                                // imp=0x21458
- (NSString*)currentInstallMarker;                                         // imp=0x215d8
- (NSString*)stringForInfoDictionaryKey:(NSString*)key;                    // imp=0x217cc

// 兼容旧名（等价实现，非样本符号）
- (void)reportWithCompletion:(void (^)(BOOL ok, NSDictionary* response, NSError* error))completion;
- (NSString*)currentInstallId;
- (BOOL)mainExecutableHasStrongDylibLoadCommandNamed:(NSString*)dylibName bundlePath:(NSString*)bundlePath;
- (BOOL)machoData:(NSData*)data hasStrongLoadForPaths:(NSArray<NSString*>*)paths validMachO:(BOOL*)valid;

@end

NS_ASSUME_NONNULL_END
