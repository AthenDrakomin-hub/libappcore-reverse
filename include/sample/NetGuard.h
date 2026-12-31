// NetGuard.h - NSURLSession 请求拦截/代理改写（复刻自样本 Frameworks/libNetGuard.dylib）
// 样本字符串证据:
//   NRNetGuard / ng_dataTaskWithRequest: / ng_uploadTaskWithRequest:fromData: /
//   ng_downloadTaskWithRequest: / ng_sendSynchronousRequest:returningResponse:error: /
//   ng_connectionWithRequest:delegate: / ng_sharedSession / ng_sessionWithConfiguration: /
//   127.0.0.1 / localhost / app.local / hw.machine / %@(%@) / connectionProxyDictionary /
//   systemVersion / host / port / scheme / percentEncodedPath / NSURLBackgroundSession
// 行为: 对 NSURLSession 的创建/任务方法做 method swizzling（ng_ 前缀实现），
//       把应用侧请求统一接入 NRNetGuard 的通道（可选 HTTP 代理），
//       对本地回环与 app.local 直接放行；UA 改写为 "%@(%@)" (系统版本 / 机型)。
#pragma once
#import <Foundation/Foundation.h>

@interface NRNetGuard : NSObject

// 单例
+ (instancetype)shared;

// 安装/卸载 swizzle（幂等）
- (void)install;
- (void)uninstall;
- (BOOL)isInstalled;

// 代理设置（nil 表示直连）
@property (nonatomic, copy) NSString* proxyHost;
@property (nonatomic, assign) uint16_t proxyPort;

// 拦截过滤
- (BOOL)shouldBypassHost:(NSString*)host;         // 127.0.0.1 / localhost / app.local
- (BOOL)shouldBypassURL:(NSURL*)url;
- (NSString*)userAgent;                           // 还原 "版本(机型)"

// 请求改写（设置 UA、Host、scheme/port，必要时替换为代理地址）
- (NSURLRequest*)rewriteRequest:(NSURLRequest*)request;

// 上报一个被拦截的请求（写到 NSUserDefaults 的 ring buffer，供后续上传）
- (void)recordInterceptedRequest:(NSURLRequest*)request;
- (NSArray<NSDictionary*>*)interceptedRequests;
- (void)clearInterceptedRequests;

@end
