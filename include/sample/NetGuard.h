// NetGuard.h - NSURLSession / NSURLConnection 请求拦截/代理改写
// 复刻自样本 Frameworks/libNetGuard.dylib（类 NRNetGuard + 2 个 category）
// 样本证据（recovered/libNetGuard.dylib.h）:
//   @interface NSURLSession (NRNetGuard) 18 个 ng_ 方法
//   @interface NSURLConnection (NRNetGuard) 4 个 ng_ 方法
// 样本字符串证据:
//   127.0.0.1 / localhost / ::1 / app.local / hw.machine / %@(%@) /
//   connectionProxyDictionary / systemVersion / host / port / scheme /
//   percentEncodedPath / __NSURLBackgroundSession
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
- (BOOL)shouldBypassHost:(NSString*)host;         // 127.0.0.1 / localhost / ::1 / app.local
- (BOOL)shouldBypassURL:(NSURL*)url;
- (NSString*)userAgent;                           // "版本(机型)"
+ (NSString*)hardwareMachine;

// 请求改写（设置 UA、Host、scheme/port，必要时替换为代理地址）
- (NSURLRequest*)rewriteRequest:(NSURLRequest*)request;

// 代理配置（用于 sessionWithConfiguration: 系列）
+ (NSURLSessionConfiguration*)ng_configurationWithProxy;

// 请求记录（NSUserDefaults ring buffer）
- (void)recordInterceptedRequest:(NSURLRequest*)request;
- (NSArray<NSDictionary*>*)interceptedRequests;
- (void)clearInterceptedRequests;

@end

// ---------------------------------------------------------------------------
// 样本：@interface NSURLSession (NRNetGuard)  — 18 个方法
//   +ng_sessionWithConfiguration:
//   +ng_sessionWithConfiguration:delegate:delegateQueue:
//   +ng_sharedSession
//   -ng_dataTaskWithRequest:
//   -ng_dataTaskWithRequest:completionHandler:
//   -ng_dataTaskWithRequest:delegate:
//   -ng_uploadTaskWithRequest:fromFile:
//   -ng_uploadTaskWithRequest:fromFile:completionHandler:
//   -ng_uploadTaskWithRequest:fromData:
//   -ng_uploadTaskWithRequest:fromData:completionHandler:
//   -ng_uploadTaskWithStreamedRequest:
//   -ng_uploadTaskWithStreamedRequest:completionHandler:
//   -ng_downloadTaskWithRequest:
//   -ng_downloadTaskWithRequest:completionHandler:
//   -ng_dataTaskWithURL:
//   -ng_dataTaskWithURL:completionHandler:
//   -ng_downloadTaskWithURL:
//   -ng_downloadTaskWithURL:completionHandler:
// ---------------------------------------------------------------------------
@interface NSURLSession (NRNetGuard)
+ (NSURLSession*)ng_sessionWithConfiguration:(NSURLSessionConfiguration*)configuration;
+ (NSURLSession*)ng_sessionWithConfiguration:(NSURLSessionConfiguration*)configuration
                                    delegate:(id)delegate
                               delegateQueue:(NSOperationQueue*)queue;
+ (NSURLSession*)ng_sharedSession;

- (NSURLSessionDataTask*)ng_dataTaskWithRequest:(NSURLRequest*)request;
- (NSURLSessionDataTask*)ng_dataTaskWithRequest:(NSURLRequest*)request
                              completionHandler:(void (^)(NSData* data, NSURLResponse* response, NSError* error))completionHandler;
- (NSURLSessionDataTask*)ng_dataTaskWithRequest:(NSURLRequest*)request
                                       delegate:(id)delegate;
- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromFile:(NSURL*)fileURL;
- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromFile:(NSURL*)fileURL
                                  completionHandler:(void (^)(NSData* data, NSURLResponse* response, NSError* error))completionHandler;
- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromData:(NSData*)bodyData;
- (NSURLSessionUploadTask*)ng_uploadTaskWithRequest:(NSURLRequest*)request
                                           fromData:(NSData*)bodyData
                                  completionHandler:(void (^)(NSData* data, NSURLResponse* response, NSError* error))completionHandler;
- (NSURLSessionUploadTask*)ng_uploadTaskWithStreamedRequest:(NSURLRequest*)request;
- (NSURLSessionUploadTask*)ng_uploadTaskWithStreamedRequest:(NSURLRequest*)request
                                          completionHandler:(void (^)(NSData* data, NSURLResponse* response, NSError* error))completionHandler;
- (NSURLSessionDownloadTask*)ng_downloadTaskWithRequest:(NSURLRequest*)request;
- (NSURLSessionDownloadTask*)ng_downloadTaskWithRequest:(NSURLRequest*)request
                                     completionHandler:(void (^)(NSURL* location, NSURLResponse* response, NSError* error))completionHandler;
- (NSURLSessionDataTask*)ng_dataTaskWithURL:(NSURL*)url;
- (NSURLSessionDataTask*)ng_dataTaskWithURL:(NSURL*)url
                          completionHandler:(void (^)(NSData* data, NSURLResponse* response, NSError* error))completionHandler;
- (NSURLSessionDownloadTask*)ng_downloadTaskWithURL:(NSURL*)url;
- (NSURLSessionDownloadTask*)ng_downloadTaskWithURL:(NSURL*)url
                                 completionHandler:(void (^)(NSURL* location, NSURLResponse* response, NSError* error))completionHandler;
@end

// ---------------------------------------------------------------------------
// 样本：@interface NSURLConnection (NRNetGuard)  — 4 个方法
// ---------------------------------------------------------------------------
@interface NSURLConnection (NRNetGuard)
+ (NSData*)ng_sendSynchronousRequest:(NSURLRequest*)request
                   returningResponse:(NSURLResponse**)response
                               error:(NSError**)error;
+ (void)ng_sendAsynchronousRequest:(NSURLRequest*)request
                             queue:(NSOperationQueue*)queue
                 completionHandler:(void (^)(NSURLResponse* response, NSData* data, NSError* error))handler;
+ (NSURLConnection*)ng_connectionWithRequest:(NSURLRequest*)request delegate:(id)delegate;
- (instancetype)ng_initWithRequest:(NSURLRequest*)request
                          delegate:(id)delegate
                startImmediately:(BOOL)startImmediately;
@end
