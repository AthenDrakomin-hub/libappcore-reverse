// UIOpserSvc.h - 样本 Frameworks/libuiopsersvc.framework/libuiopsersvc 的 8 个类
// 来源: recovered/libuiopsersvc.h（classes=8 categories=0）
//   LKBoundHTTP <NSURLSessionDataDelegate>   有界 HTTP 取数（maxBytes / 超时看门狗）
//   Legacy1516ExploitChoice                  漏洞 flavor 描述（frameworkName/displayName/flavorName/priority/type）
//   Legacy1516Selector                       版本/机型/build 匹配与 flavor 选型（含 DPSupportedRanges/Devices 口径）
//   RemoteCall                               跨进程远程调用（mach_vm_* / thread / exception port / trojan）
//   RemotePointer                            远程内存指针读写封装
//   MCMLease                                 容器租约（声明在 include/mcm/MCMLease.h，这里只做扩展注释）
//   KeychainRemoteDumpResult                 keychain 远程 dump 结果
//   SDWebuiopser                             资源目录端点 / 图片管线预热
// 样本字符串证据（.slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt）:
//   DPSupportedRanges:279  DPSupportedDevices:280  flavorSupported:version:device:cpu:build:arm64e::3233
//   "only supported offset for iOS 15.0 - 26.0.x"  "iOS 15: deferring hardcoded offsets (legacy1516 / XPF)"
//   "no supported kernel exploit for this device/build"
//   "(rc) Exception received, setting up args and replying: name=%s temp=%d exc=0x%x code=[0x%llx 0x%llx] ..."
//   "(rc) destroyRemoteCall enter success=%d trojanMem=0x%llx creatingExtraThread=%d ..."
//   "securityd trojanMem unavailable for chunked read"
//   "securityd metadata unwrap: dedicated AKS trojan page ok (0x%llx, %zu bytes)"
#pragma once
#import <Foundation/Foundation.h>

// ---------------------------------------------------------------------------
// LKBoundHTTP  （样本 imp=0x6b38 armWatchdog, 0x6d7c disarmWatchdog, 0x6de4/0x6e8c/0x6f64 delegate）
// ---------------------------------------------------------------------------
@interface LKBoundHTTP : NSObject <NSURLSessionDataDelegate>
@property (nonatomic, strong) NSMutableData* buf;
@property (nonatomic, strong) NSHTTPURLResponse* http;
@property (nonatomic, strong) NSError* error;
@property (nonatomic, assign) NSUInteger maxBytes;
@property (nonatomic, assign) BOOL tooBig;
@property (nonatomic, assign) BOOL stalled;
@property (nonatomic, assign) NSTimeInterval lastDataAt;
@property (nonatomic, assign) NSUInteger lastLogged;
@property (nonatomic, strong) dispatch_semaphore_t sem;
@property (nonatomic, strong) NSURLSession* session;
@property (nonatomic, strong) NSURLSessionTask* task;
@property (nonatomic, strong) dispatch_source_t watchdog;

// 简单同步取数：GET url，最多 maxBytes 字节，超时 timeout 秒
- (NSData*)fetchURL:(NSURL*)url maxBytes:(NSUInteger)maxBytes timeout:(NSTimeInterval)timeout;
- (void)armWatchdog;
- (void)disarmWatchdog;
- (void)URLSession:(NSURLSession*)session
          dataTask:(NSURLSessionDataTask*)dataTask
didReceiveResponse:(NSURLResponse*)response
 completionHandler:(void (^)(NSURLSessionResponseDisposition disposition))completionHandler;
- (void)URLSession:(NSURLSession*)session dataTask:(NSURLSessionDataTask*)dataTask
    didReceiveData:(NSData*)data;
- (void)URLSession:(NSURLSession*)session task:(NSURLSessionTask*)task
didCompleteWithError:(NSError*)error;
@end

// ---------------------------------------------------------------------------
// Legacy1516ExploitChoice
// ---------------------------------------------------------------------------
@interface Legacy1516ExploitChoice : NSObject
@property (nonatomic, copy) NSString* frameworkName;   // physpuppet / multicast_bytecopy / weightBufs / dmaFail / momentarius
@property (nonatomic, copy) NSString* displayName;
@property (nonatomic, copy) NSString* flavorName;
@property (nonatomic, assign) NSUInteger priority;
@property (nonatomic, assign) NSInteger type;          // 0=内核 1=PPL 2=PAC 3=越狱 4=文件系统
@end

// ---------------------------------------------------------------------------
// Legacy1516Selector  （样本 12 个类方法）
// ---------------------------------------------------------------------------
@interface Legacy1516Selector : NSObject
+ (NSString*)systemVersionString;
+ (NSString*)iosBuild;
+ (NSString*)machine;
+ (NSString*)cpuFamilyName;
+ (BOOL)isArm64e;
+ (BOOL)isPACBypassRequired;
+ (BOOL)isPPLBypassRequired;
+ (BOOL)version:(NSString*)version inStart:(NSString*)start end:(NSString*)end;
+ (BOOL)flavorSupported:(NSString*)flavor
                version:(NSString*)version
                 device:(NSString*)device
                    cpu:(NSString*)cpu
                  build:(NSString*)build
                 arm64e:(BOOL)arm64e;
+ (NSArray<Legacy1516ExploitChoice*>*)catalog;
+ (NSArray<Legacy1516ExploitChoice*>*)availableExploitsForType:(NSInteger)type;
+ (Legacy1516ExploitChoice*)preferredExploitForType:(NSInteger)type;

// 样本 DPSupportedRanges / DPSupportedDevices（iOS 15.0 - 26.0.x）
+ (NSDictionary<NSString*, NSString*>*)DPSupportedRanges;
+ (NSArray<NSString*>*)DPSupportedDevices;
@end

// ---------------------------------------------------------------------------
// RemoteCall
// ---------------------------------------------------------------------------
@interface RemoteCall : NSObject
@property (nonatomic, copy) NSString* lastError;
@property (nonatomic, strong) NSMutableArray* threadList;   // 远程线程地址列表（NSNumber）
@property (nonatomic, assign) uint64_t trojanMem;
@property (nonatomic, assign) BOOL trojanMemIsStackFallback;
@property (nonatomic, assign) uint64_t trojanMemScratchOffset;
@property (nonatomic, assign) int pid;
@property (nonatomic, assign) uint64_t callThreadAddr;
@property (nonatomic, assign) uint64_t trojanThreadAddr;

+ (NSString*)lastInitError;
+ (BOOL)isLiveContainerRuntime;
+ (BOOL)isLiveProcessRuntime;

- (instancetype)initWithProcess:(NSString*)process useMigFilterBypass:(BOOL)bypass;
- (int)initRemoteCallForProcess:(const char*)process useMigFilterBypass:(BOOL)bypass;
- (int)initRemoteCallForProcessIOS16:(const char*)process useMigFilterBypass:(BOOL)bypass;
- (int)destroyRemoteCall;
- (void)rcEmergencyCleanupThreads;

- (BOOL)setExceptionPortOnThread:(uint32_t)port forThread:(uint64_t)thread useMigFilterBypass:(BOOL)bypass;
- (BOOL)setExceptionPortOnThreadIOS16:(uint32_t)port forThread:(uint64_t)thread useMigFilterBypass:(BOOL)bypass;
- (BOOL)installIOS16SharedDummyExceptionActionsForThread:(uint64_t)thread
                                           exceptionPort:(uint32_t)port
                                           exceptionMask:(uint32_t)mask;
- (void)rememberIOS16ExceptionActionsForThreadRo:(uint64_t)threadRo originalActions:(uint64_t)actions;
- (void)restoreIOS16ExceptionActions;
- (void)restoreIOS16ExceptionActionsSkippingThreadRo:(uint64_t)threadRo;
- (BOOL)verifyIOS16ExceptionActionsForThread:(uint64_t)thread
                               exceptionPort:(uint32_t)port
                                       stage:(const char*)stage;
- (BOOL)preflightRemotePaciaGadgetForProcessIOS16:(const char*)process result:(NSString**)result;

- (uint64_t)doRemoteCallInternalTimeout:(int)timeout
                          exceptionPort:(uint32_t)port
                               lrMarker:(uint64_t)lrMarker
                           functionName:(const char*)name
                        functionPointer:(void*)fn
                                   args:(uint64_t*)args
                               argCount:(uint64_t)argCount;
- (uint64_t)doRemoteCallWithPendingException:(void*)pendingExc
                                     timeout:(int)timeout
                               exceptionPort:(uint32_t)port
                                    lrMarker:(uint64_t)lrMarker
                                functionName:(const char*)name
                             functionPointer:(void*)fn
                                        args:(uint64_t*)args
                                    argCount:(uint64_t)argCount;
- (uint64_t)doRemoteCallStableWithTimeout:(int)timeout
                             functionName:(const char*)name
                          functionPointer:(void*)fn
                                     args:(uint64_t*)args
                                 argCount:(uint64_t)argCount;
- (uint64_t)doRemoteCallTempWithTimeout:(int)timeout
                           functionName:(const char*)name
                        functionPointer:(void*)fn
                                   args:(uint64_t*)args
                               argCount:(uint64_t)argCount;
- (BOOL)doRemoteCallSyncOnMainThread:(void (^)(void))block;

- (BOOL)remoteRead:(uint64_t)remoteAddr to:(void*)local size:(uint64_t)size;
- (uint64_t)remoteRead64From:(uint64_t)remoteAddr;
- (void)remoteHexdumpFrom:(uint64_t)remoteAddr size:(uint64_t)size;
- (BOOL)remote_write:(uint64_t)remoteAddr from:(const void*)local size:(uint64_t)size;
- (BOOL)remote_write64:(uint64_t)remoteAddr value:(uint64_t)value;
- (BOOL)remote_write:(uint64_t)remoteAddr string:(const char*)str;

- (void*)getShmemFromCache:(uint64_t)page;
- (void*)putShmemInCache:(void*)shmem;
- (void*)get_shmemForPage:(uint64_t)page;

// --- 样本剩余 13 个方法（recovered/libuiopsersvc.h:153-191） ---
// imp=0x21cf4 types=B52@0:8@16I24^{...}28Q36Q44
- (BOOL)runFirstLandingPaciaProbeWithResult:(NSString**)result
                              exceptionPort:(uint32_t)port
                                  exception:(void*)exc
                                     thread:(uint64_t)thread
                             firstPortAddr:(uint64_t)firstPortAddr;
// imp=0x1adec
- (BOOL)isFragileMinimalRemoteCall;
// imp=0x1ae10
- (BOOL)fragileRemoteCallUIReleased;
// imp=0x1ae18
- (BOOL)releaseFragileRemoteThreadForUI;
// imp=0x1af10
- (BOOL)reacquireFragileRemoteThread;
// imp=0x1b044
- (BOOL)rcParkTrojanThreadFromException:(void*)exc;
// imp=0x1b190
- (void)rcReleaseSuspendedRemoteThreads;
// imp=0x1b2bc types=Q60@0:8Q16Q24r^{...}32I40Q44^{...}52
- (uint64_t)remotePacSignInThread:(uint64_t)thread
                         modifier:(uint64_t)modifier
                       savedState:(void*)state
                    exceptionPort:(uint32_t)port
                           lrTrap:(uint64_t)lrTrap
                          syncExc:(void*)exc;
// imp=0x1b5b8 types=B60@0:8^{...}16Q24Q32I40Q44^{...}52
- (BOOL)applySignedCallToState:(void*)state
                            pc:(uint64_t)pc
                            lr:(uint64_t)lr
                 exceptionPort:(uint32_t)port
                      lrMarker:(uint64_t)lrMarker
                       syncExc:(void*)exc;
// imp=0x1b84c types=v48@0:8Q16^{...}24Q32Q40
- (void)signState:(uint64_t)startState
        withState:(void*)state
               pc:(uint64_t)pc
               lr:(uint64_t)lr;
// imp=0x1ad64
- (BOOL)rcReplyPendingFirstExceptionWithState:(void*)state;
// imp=0x1c798
- (BOOL)restoreTrojanThreadWithState:(void*)state;
// imp=0x1d0c8 types=Q20@0:8B16
- (uint64_t)retryFirstThreadWithMigFilterBypass:(BOOL)bypass;

- (instancetype)objectAtIndexedSubscript:(NSUInteger)idx;
@end

// ---------------------------------------------------------------------------
// RemotePointer
// ---------------------------------------------------------------------------
@interface RemotePointer : NSObject
@property (nonatomic, strong, readonly) RemoteCall* remoteCall;
@property (nonatomic, assign, readonly) uint64_t address;
- (instancetype)initWithRemoteCall:(RemoteCall*)rc address:(uint64_t)address;
- (void)setString:(NSString*)string;
- (void)setValue8:(uint8_t)v;
- (void)setValue16:(uint16_t)v;
- (void)setValue32:(uint32_t)v;
- (void)setValue64:(uint64_t)v;
- (void)setValueDouble:(double)v;
- (NSString*)string;
- (uint8_t)value8;
- (uint16_t)value16;
- (uint32_t)value32;
- (uint64_t)value64;
- (double)valueDouble;
@end

// ---------------------------------------------------------------------------
// KeychainRemoteDumpResult
// ---------------------------------------------------------------------------
@interface KeychainRemoteDumpResult : NSObject
@property (nonatomic, copy) NSString* processName;
@property (nonatomic, copy) NSString* secClassLabel;
@property (nonatomic, assign) int status;
@property (nonatomic, copy) NSString* statusMessage;
@property (nonatomic, strong) NSData* plistData;
@property (nonatomic, copy) NSString* remoteInitError;
@end

// ---------------------------------------------------------------------------
// SDWebuiopser
// ---------------------------------------------------------------------------
@interface SDWebuiopser : NSObject
+ (NSURL*)assetCatalogEndpoint;
+ (void)warmupImagePipeline;
+ (BOOL)isPipelineReady;
@end
