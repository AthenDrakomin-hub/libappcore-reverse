// ATHelperReporter.h - ATHelper 上报 + 签名指令 + 反调试自检（复刻自 AppRuntime/ATHelper.dylib）
// 端点: https://hwvpn.top/ok
// 配置: main bundle 内 flag（header|repeatInterval|servers|options）+ agent.txt
#pragma once
#import <Foundation/Foundation.h>

// 指令配置对象（对应 ATCommandBean）
@interface ATCommandBean : NSObject

@property (nonatomic, copy, readonly) NSString* header;
@property (nonatomic, assign, readonly) double repeatInterval;
@property (nonatomic, copy, readonly) NSArray<NSString*>* servers;   // 上报服务器列表
@property (nonatomic, copy, readonly) NSDictionary<NSString*, NSString*>* options;
@property (nonatomic, assign, readonly) BOOL strictMode;             // strict
@property (nonatomic, assign, readonly) BOOL signedResponseMode;     // signed
@property (nonatomic, assign, readonly) BOOL hardlockMode;           // hardlock
@property (nonatomic, assign, readonly) NSData* flagSignature;       // flagsign / flag_sig
@property (nonatomic, copy, readonly) NSString* dylibSHA256;

// 从 main bundle 读取 flag / agent.txt
+ (instancetype)loadFromMainBundle;

// 解析 flag 文本: @"header|repeatInterval|servers|options"
+ (instancetype)beanWithFlagString:(NSString*)flagString;

// 归一化签名载荷（header、repeatInterval、servers、options 排序拼接）
- (NSData*)canonicalFlagPayload;

@end

// 上报 + 自检工具（对应 ATTools）
@interface ATTools : NSObject

+ (instancetype)shared;

// 启动时调用（对应 appStart / appHotStart）
- (void)appStart;
- (void)appHotStart;

// HMAC 计算（Key = flag header 或内嵌 secret）
- (NSData*)hmacDataForPayload:(NSData*)payload;
- (NSString*)hmacBase64ForPayload:(NSData*)payload;
- (NSString*)hmacHexForPayload:(NSData*)payload;

// 签名响应体：payload + timestamp + nonce 拼接后签名
- (NSData*)signedResponsePayloadForDictionary:(NSDictionary*)dict
                                    timestamp:(NSString*)ts
                                        nonce:(NSString*)nonce;
- (BOOL)constantTimeString:(NSString*)a equals:(NSString*)b;

// 上报（AFNetworking 等价实现，使用 NSURLSession）
- (void)reportWithCompletion:(void (^)(BOOL ok, NSDictionary* response, NSError* error))completion;

// 反调试 / 反注入自检
- (BOOL)isBeingDebugged;
- (BOOL)hasSuspiciousInjectedImage;
- (BOOL)hasDyldInsertedLibraries;
- (BOOL)mainExecutableHasStrongDylibLoadCommandNamed:(NSString*)dylibName
                                         bundlePath:(NSString*)bundlePath;
- (BOOL)machoData:(NSData*)data hasStrongLoadForPaths:(NSArray<NSString*>*)paths
                                             validMachO:(BOOL*)valid;
- (NSArray<NSString*>*)expectedDylibLoadPathsForDylibPath:(NSString*)dylibPath
                                               bundlePath:(NSString*)bundlePath;
- (NSDictionary*)embeddedProvisionInfo;

// 严格自检流程（失败即锁窗）
- (BOOL)performStrictLocalCheckWithFailure:(void (^)(NSString* reason))failure;
- (BOOL)performHardlockLocalCheckWithDylibPath:(NSString*)dylibPath
                                    bundlePath:(NSString*)bundlePath
                                       failure:(void (^)(NSString* reason))failure;

// 安装标识
- (NSString*)currentInstallMarker;
- (NSString*)currentInstallId;
- (void)prepareInstallInfo;

// 周期重试
- (NSTimeInterval)nextRetryDelay;
- (void)scheduleRetry;
- (void)invalidateRetryTimer;

@end
