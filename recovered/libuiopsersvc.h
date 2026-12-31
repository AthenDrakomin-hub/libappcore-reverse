// libuiopsersvc — Objective-C 源码结构还原（tools/objc_dump.py 自 __objc_classlist 解析）
// classes=8 categories=0

@interface LKBoundHTTP : NSObject <NSURLSessionDataDelegate>
{
    _tooBig;   // B (1 bytes)
    _stalled;   // B (1 bytes)
    _buf;   // @"NSMutableData" (8 bytes)
    _http;   // @"NSHTTPURLResponse" (8 bytes)
    _error;   // @"NSError" (8 bytes)
    _maxBytes;   // Q (8 bytes)
    _lastDataAt;   // d (8 bytes)
    _lastLogged;   // Q (8 bytes)
    _sem;   // @"NSObject<OS_dispatch_semaphore>" (8 bytes)
    _session;   // @"NSURLSession" (8 bytes)
    _task;   // @"NSURLSessionTask" (8 bytes)
    _watchdog;   // @"NSObject<OS_dispatch_source>" (8 bytes)
}
@property T@"NSMutableData",&,N,V_buf buf;
@property T@"NSHTTPURLResponse",&,N,V_http http;
@property T@"NSError",&,N,V_error error;
@property TQ,N,V_maxBytes maxBytes;
@property TB,N,V_tooBig tooBig;
@property TB,N,V_stalled stalled;
@property Td,N,V_lastDataAt lastDataAt;
@property TQ,N,V_lastLogged lastLogged;
@property T@"NSObject<OS_dispatch_semaphore>",&,N,V_sem sem;
@property T@"NSURLSession",&,N,V_session session;
@property T@"NSURLSessionTask",&,N,V_task task;
@property T@"NSObject<OS_dispatch_source>",&,N,V_watchdog watchdog;
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
- (id)armWatchdog;   // imp=0x6b38 types=v16@0:8
- (id)disarmWatchdog;   // imp=0x6d7c types=v16@0:8
- (id)URLSession:dataTask:didReceiveResponse:completionHandler:;   // imp=0x6de4 types=v48@0:8@16@24@32@?40
- (id)URLSession:dataTask:didReceiveData:;   // imp=0x6e8c types=v40@0:8@16@24@32
- (id)URLSession:task:didCompleteWithError:;   // imp=0x6f64 types=v40@0:8@16@24@32
- (id)buf;   // imp=0x6fe0 types=@16@0:8
- (id)setBuf:;   // imp=0x6fe8 types=v24@0:8@16
- (id)http;   // imp=0x7018 types=@16@0:8
- (id)setHttp:;   // imp=0x7020 types=v24@0:8@16
- (id)error;   // imp=0x7050 types=@16@0:8
- (id)setError:;   // imp=0x7058 types=v24@0:8@16
- (id)maxBytes;   // imp=0x7088 types=Q16@0:8
- (id)setMaxBytes:;   // imp=0x7090 types=v24@0:8Q16
- (id)tooBig;   // imp=0x7098 types=B16@0:8
- (id)setTooBig:;   // imp=0x70a0 types=v20@0:8B16
- (id)stalled;   // imp=0x70a8 types=B16@0:8
- (id)setStalled:;   // imp=0x70b0 types=v20@0:8B16
- (id)lastDataAt;   // imp=0x70b8 types=d16@0:8
- (id)setLastDataAt:;   // imp=0x70c0 types=v24@0:8d16
- (id)lastLogged;   // imp=0x70c8 types=Q16@0:8
- (id)setLastLogged:;   // imp=0x70d0 types=v24@0:8Q16
- (id)sem;   // imp=0x70d8 types=@16@0:8
- (id)setSem:;   // imp=0x70e0 types=v24@0:8@16
- (id)session;   // imp=0x7110 types=@16@0:8
- (id)setSession:;   // imp=0x7118 types=v24@0:8@16
- (id)task;   // imp=0x7148 types=@16@0:8
- (id)setTask:;   // imp=0x7150 types=v24@0:8@16
- (id)watchdog;   // imp=0x7180 types=@16@0:8
- (id)setWatchdog:;   // imp=0x7188 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x71b8 types=v16@0:8
@end

@interface Legacy1516ExploitChoice : NSObject
{
    _frameworkName;   // @"NSString" (8 bytes)
    _displayName;   // @"NSString" (8 bytes)
    _flavorName;   // @"NSString" (8 bytes)
    _priority;   // Q (8 bytes)
    _type;   // q (8 bytes)
}
@property T@"NSString",C,N,V_frameworkName frameworkName;
@property T@"NSString",C,N,V_displayName displayName;
@property T@"NSString",C,N,V_flavorName flavorName;
@property TQ,N,V_priority priority;
@property Tq,N,V_type type;
- (id)frameworkName;   // imp=0xa700 types=@16@0:8
- (id)setFrameworkName:;   // imp=0xa708 types=v24@0:8@16
- (id)displayName;   // imp=0xa710 types=@16@0:8
- (id)setDisplayName:;   // imp=0xa718 types=v24@0:8@16
- (id)flavorName;   // imp=0xa720 types=@16@0:8
- (id)setFlavorName:;   // imp=0xa728 types=v24@0:8@16
- (id)priority;   // imp=0xa730 types=Q16@0:8
- (id)setPriority:;   // imp=0xa738 types=v24@0:8Q16
- (id)type;   // imp=0xa740 types=q16@0:8
- (id)setType:;   // imp=0xa748 types=v24@0:8q16
- (id).cxx_destruct;   // imp=0xa750 types=v16@0:8
@end

@interface Legacy1516Selector : NSObject
+ (id)systemVersionString;   // imp=0xa78c types=@16@0:8
+ (id)iosBuild;   // imp=0xa814 types=@16@0:8
+ (id)machine;   // imp=0xa8d0 types=@16@0:8
+ (id)cpuFamilyName;   // imp=0xa97c types=@16@0:8
+ (id)isArm64e;   // imp=0xab10 types=B16@0:8
+ (id)isPACBypassRequired;   // imp=0xab60 types=B16@0:8
+ (id)isPPLBypassRequired;   // imp=0xab94 types=B16@0:8
+ (id)version:inStart:end:;   // imp=0xab98 types=B40@0:8@16@24@32
+ (id)flavorSupported:version:device:cpu:build:arm64e:;   // imp=0xac1c types=B60@0:8@16@24@32@40@48B56
+ (id)catalog;   // imp=0xb250 types=@16@0:8
+ (id)availableExploitsForType:;   // imp=0xb25c types=@24@0:8q16
+ (id)preferredExploitForType:;   // imp=0xb798 types=@24@0:8q16
@end

@interface RemoteCall : NSObject
{
    _taskAddr;   // Q (8 bytes)
    _creatingExtraThread;   // B (1 bytes)
    _firstExceptionPort;   // I (4 bytes)
    _secondExceptionPort;   // I (4 bytes)
    _firstExceptionPortAddr;   // Q (8 bytes)
    _secondExceptionPortAddr;   // Q (8 bytes)
    _dummyThread;   // ^{_opaque_pthread_t=q^{__darwin_pthread_handler_rec}[8176c]} (8 bytes)
    _dummyThreadMach;   // I (4 bytes)
    _dummyThreadAddr;   // Q (8 bytes)
    _dummyThreadTro;   // Q (8 bytes)
    _selfThreadAddr;   // Q (8 bytes)
    _selfThreadCtid;   // I (4 bytes)
    _originalState;   // {?="__x"[29Q]"__fp"Q"__lr"Q"__sp"Q"__pc"Q"__cpsr"I"__flags"I} (272 bytes)
    _originalThreadNeedsRestore;   // B (1 bytes)
    _firstThreadReturnTrap;   // Q (8 bytes)
    _secondThreadReturnTrap;   // Q (8 bytes)
    _liveContainerRuntime;   // B (1 bytes)
    _vmMap;   // Q (8 bytes)
    _trojanMemIsStackFallback;   // B (1 bytes)
    _trojanMemScratchOffset;   // Q (8 bytes)
    _success;   // B (1 bytes)
    _shmemCache;   // [100{vmshmem="port"Q"remoteAddress"Q"localAddress"Q"used"B}] (3200 bytes)
    _pendingFirstExc;   // {?="Head"{?="msgh_bits"I"msgh_size"I"msgh_remote_port"I"msgh_local_port"I"msgh_voucher_port"I"msgh_id"i}"NDR"Q"exception"I"codeCnt"I"codeFirst"Q"codeSecond"Q"flavor"I"old_stateCnt"I"threadState"{?="__x"[29Q]"__fp"Q"__lr"Q"__sp"Q"__pc"Q"__cpsr"I"__flags"I}"padding"[2Q]} (352 bytes)
    _hasPendingFirstExc;   // B (1 bytes)
    _fragileUIReleased;   // B (1 bytes)
    _pid;   // i (4 bytes)
    _lastError;   // @"NSString" (8 bytes)
    _threadList;   // @"NSMutableArray" (8 bytes)
    _trojanMem;   // Q (8 bytes)
    _callThreadAddr;   // Q (8 bytes)
    _trojanThreadAddr;   // Q (8 bytes)
}
@property T@"NSString",&,N,V_lastError lastError;
@property T@"NSMutableArray",&,N,V_threadList threadList;
@property TQ,N,V_trojanMem trojanMem;
@property TB,N,V_trojanMemIsStackFallback trojanMemIsStackFallback;
@property TQ,N,V_trojanMemScratchOffset trojanMemScratchOffset;
@property Ti,N,V_pid pid;
@property TQ,N,V_callThreadAddr callThreadAddr;
@property TQ,N,V_trojanThreadAddr trojanThreadAddr;
+ (id)lastInitError;   // imp=0x1a350 types=@16@0:8
+ (id)isLiveContainerRuntime;   // imp=0x1a37c types=B16@0:8
+ (id)isLiveProcessRuntime;   // imp=0x1a380 types=B16@0:8
- (id)runFirstLandingPaciaProbeWithResult:exceptionPort:exception:thread:firstPortAddr:;   // imp=0x21cf4 types=B52@0:8@16I24^{?={?=IIIIIi}QIIQQII{?=[29Q]QQQQII}[2Q]}28Q36Q44
- (id)preflightRemotePaciaGadgetForProcessIOS16:result:;   // imp=0x222e8 types=B32@0:8r*16@24
- (id)rememberIOS16ExceptionActionsForThreadRo:originalActions:;   // imp=0x22b68 types=v32@0:8Q16Q24
- (id)restoreIOS16ExceptionActions;   // imp=0x22bd0 types=v16@0:8
- (id)restoreIOS16ExceptionActionsSkippingThreadRo:;   // imp=0x22bd8 types=v24@0:8Q16
- (id)verifyIOS16ExceptionActionsForThread:exceptionPort:stage:;   // imp=0x22d1c types=B36@0:8Q16I24r*28
- (id)installIOS16SharedDummyExceptionActionsForThread:exceptionPort:exceptionMask:;   // imp=0x22e28 types=B32@0:8Q16I24I28
- (id)setExceptionPortOnThreadIOS16:forThread:useMigFilterBypass:;   // imp=0x22f38 types=B32@0:8I16Q20B28
- (id)initRemoteCallForProcessIOS16:useMigFilterBypass:;   // imp=0x236f0 types=i28@0:8r*16B24
- (id)setExceptionPortOnThread:forThread:useMigFilterBypass:;   // imp=0x1a59c types=B32@0:8I16Q20B28
- (id)rcEmergencyCleanupThreads;   // imp=0x1ac44 types=v16@0:8
- (id)rcReplyPendingFirstExceptionWithState:;   // imp=0x1ad64 types=B24@0:8^{?=[29Q]QQQQII}16
- (id)isFragileMinimalRemoteCall;   // imp=0x1adec types=B16@0:8
- (id)fragileRemoteCallUIReleased;   // imp=0x1ae10 types=B16@0:8
- (id)releaseFragileRemoteThreadForUI;   // imp=0x1ae18 types=B16@0:8
- (id)reacquireFragileRemoteThread;   // imp=0x1af10 types=B16@0:8
- (id)rcParkTrojanThreadFromException:;   // imp=0x1b044 types=B24@0:8^{?={?=IIIIIi}QIIQQII{?=[29Q]QQQQII}[2Q]}16
- (id)rcReleaseSuspendedRemoteThreads;   // imp=0x1b190 types=v16@0:8
- (id)remotePacSignInThread:modifier:savedState:exceptionPort:lrTrap:syncExc:;   // imp=0x1b2bc types=Q60@0:8Q16Q24r^{?=[29Q]QQQQII}32I40Q44^{?={?=IIIIIi}QIIQQII{?=[29Q]QQQQII}[2Q]}52
- (id)applySignedCallToState:pc:lr:exceptionPort:lrMarker:syncExc:;   // imp=0x1b5b8 types=B60@0:8^{?=[29Q]QQQQII}16Q24Q32I40Q44^{?={?=IIIIIi}QIIQQII{?=[29Q]QQQQII}[2Q]}52
- (id)signState:withState:pc:lr:;   // imp=0x1b84c types=v48@0:8Q16^{?=[29Q]QQQQII}24Q32Q40
- (id)doRemoteCallTempWithTimeout:functionName:functionPointer:args:argCount:;   // imp=0x1bb48 types=Q52@0:8i16*20^v28^Q36Q44
- (id)doRemoteCallWithPendingException:timeout:exceptionPort:lrMarker:functionName:functionPointer:args:argCount:;   // imp=0x1bb8c types=Q72@0:8^{?={?=IIIIIi}QIIQQII{?=[29Q]QQQQII}[2Q]}16i24I28Q32*40^v48^Q56Q64
- (id)doRemoteCallStableWithTimeout:functionName:functionPointer:args:argCount:;   // imp=0x1be0c types=Q52@0:8i16*20^v28^Q36Q44
- (id)doRemoteCallInternalTimeout:exceptionPort:lrMarker:functionName:functionPointer:args:argCount:;   // imp=0x1be68 types=Q64@0:8i16I20Q24*32^v40^Q48Q56
- (id)doRemoteCallSyncOnMainThread:;   // imp=0x1c5bc types=B24@0:8@?16
- (id)restoreTrojanThreadWithState:;   // imp=0x1c798 types=B24@0:8^{?=[29Q]QQQQII}16
- (id)destroyRemoteCall;   // imp=0x1c82c types=i16@0:8
- (id)dealloc;   // imp=0x1cb54 types=v16@0:8
- (id)getShmemFromCache:;   // imp=0x1cbb8 types=^{vmshmem=QQQB}24@0:8Q16
- (id)putShmemInCache:;   // imp=0x1cbec types=^{vmshmem=QQQB}24@0:8^{vmshmem=QQQB}16
- (id)get_shmemForPage:;   // imp=0x1cc3c types=^{vmshmem=QQQB}24@0:8Q16
- (id)remoteRead:to:size:;   // imp=0x1cc98 types=B40@0:8Q16^v24Q32
- (id)remoteRead64From:;   // imp=0x1cd74 types=Q24@0:8Q16
- (id)remoteHexdumpFrom:size:;   // imp=0x1cda8 types=v32@0:8Q16Q24
- (id)remote_write:from:size:;   // imp=0x1cf74 types=B40@0:8Q16r^v24Q32
- (id)remote_write64:value:;   // imp=0x1d050 types=B32@0:8Q16Q24
- (id)remote_write:string:;   // imp=0x1d078 types=B32@0:8Q16r*24
- (id)retryFirstThreadWithMigFilterBypass:;   // imp=0x1d0c8 types=Q20@0:8B16
- (id)initRemoteCallForProcess:useMigFilterBypass:;   // imp=0x1d100 types=i28@0:8r*16B24
- (id)initWithProcess:useMigFilterBypass:;   // imp=0x20d8c types=@28@0:8@16B24
- (id)objectAtIndexedSubscript:;   // imp=0x20f18 types=@24@0:8Q16
- (id)lastError;   // imp=0x20f50 types=@16@0:8
- (id)setLastError:;   // imp=0x20f58 types=v24@0:8@16
- (id)threadList;   // imp=0x20f88 types=@16@0:8
- (id)setThreadList:;   // imp=0x20f90 types=v24@0:8@16
- (id)trojanMem;   // imp=0x20fc0 types=Q16@0:8
- (id)setTrojanMem:;   // imp=0x20fc8 types=v24@0:8Q16
- (id)trojanMemIsStackFallback;   // imp=0x20fd0 types=B16@0:8
- (id)setTrojanMemIsStackFallback:;   // imp=0x20fd8 types=v20@0:8B16
- (id)trojanMemScratchOffset;   // imp=0x20fe0 types=Q16@0:8
- (id)setTrojanMemScratchOffset:;   // imp=0x20fe8 types=v24@0:8Q16
- (id)pid;   // imp=0x20ff0 types=i16@0:8
- (id)setPid:;   // imp=0x20ff8 types=v20@0:8i16
- (id)callThreadAddr;   // imp=0x21000 types=Q16@0:8
- (id)setCallThreadAddr:;   // imp=0x21008 types=v24@0:8Q16
- (id)trojanThreadAddr;   // imp=0x21010 types=Q16@0:8
- (id)setTrojanThreadAddr:;   // imp=0x21018 types=v24@0:8Q16
- (id).cxx_destruct;   // imp=0x21020 types=v16@0:8
@end

@interface RemotePointer : NSObject
{
    _remoteCall;   // @"RemoteCall" (8 bytes)
    _address;   // Q (8 bytes)
}
@property T@"RemoteCall",R,N,V_remoteCall remoteCall;
@property TQ,R,N,V_address address;
- (id)initWithRemoteCall:address:;   // imp=0x21050 types=@32@0:8@16Q24
- (id)setString:;   // imp=0x210c0 types=v24@0:8@16
- (id)setValue8:;   // imp=0x21134 types=v20@0:8C16
- (id)setValue16:;   // imp=0x21184 types=v20@0:8S16
- (id)setValue32:;   // imp=0x211d4 types=v20@0:8I16
- (id)setValue64:;   // imp=0x21224 types=v24@0:8Q16
- (id)setValueDouble:;   // imp=0x21274 types=v24@0:8d16
- (id)string;   // imp=0x212c4 types=@16@0:8
- (id)value8;   // imp=0x213d0 types=C16@0:8
- (id)value16;   // imp=0x21424 types=S16@0:8
- (id)value32;   // imp=0x21478 types=I16@0:8
- (id)value64;   // imp=0x214cc types=Q16@0:8
- (id)valueDouble;   // imp=0x21520 types=d16@0:8
- (id)remoteCall;   // imp=0x21574 types=@16@0:8
- (id)address;   // imp=0x2157c types=Q16@0:8
- (id).cxx_destruct;   // imp=0x21584 types=v16@0:8
@end

@interface MCMLease : NSObject
{
    _query;   // ^v (8 bytes)
    _activation;   // ^v (8 bytes)
    _groupIdentifier;   // B (1 bytes)
    _tokenPresent;   // B (1 bytes)
    _activated;   // B (1 bytes)
    _containerClass;   // Q (8 bytes)
    _identifier;   // @"NSString" (8 bytes)
    _rootPath;   // @"NSString" (8 bytes)
}
@property TQ,N,V_containerClass containerClass;
@property T@"NSString",C,N,V_identifier identifier;
@property T@"NSString",C,N,V_rootPath rootPath;
@property TB,N,V_groupIdentifier groupIdentifier;
@property TB,N,V_tokenPresent tokenPresent;
@property TB,N,V_activated activated;
+ (id)leaseForClass:identifier:group:part:flags:error:;   // imp=0x32f30 types=@60@0:8Q16@24B32Q36Q44^@52
+ (id)leaseForClass:identifier:group:part:partDomain:flags:error:;   // imp=0x32f5c types=@68@0:8Q16@24B32Q36@44Q52^@60
- (id)activate:;   // imp=0x332f4 types=B24@0:8^@16
- (id)invalidate;   // imp=0x33540 types=v16@0:8
- (id)dealloc;   // imp=0x335ac types=v16@0:8
- (id)containerClass;   // imp=0x335f0 types=Q16@0:8
- (id)setContainerClass:;   // imp=0x335f8 types=v24@0:8Q16
- (id)identifier;   // imp=0x33600 types=@16@0:8
- (id)setIdentifier:;   // imp=0x33608 types=v24@0:8@16
- (id)rootPath;   // imp=0x33610 types=@16@0:8
- (id)setRootPath:;   // imp=0x33618 types=v24@0:8@16
- (id)groupIdentifier;   // imp=0x33620 types=B16@0:8
- (id)setGroupIdentifier:;   // imp=0x33628 types=v20@0:8B16
- (id)tokenPresent;   // imp=0x33630 types=B16@0:8
- (id)setTokenPresent:;   // imp=0x33638 types=v20@0:8B16
- (id)activated;   // imp=0x33640 types=B16@0:8
- (id)setActivated:;   // imp=0x33648 types=v20@0:8B16
- (id).cxx_destruct;   // imp=0x33650 types=v16@0:8
@end

@interface KeychainRemoteDumpResult : NSObject
{
    _status;   // i (4 bytes)
    _processName;   // @"NSString" (8 bytes)
    _secClassLabel;   // @"NSString" (8 bytes)
    _statusMessage;   // @"NSString" (8 bytes)
    _plistData;   // @"NSData" (8 bytes)
    _remoteInitError;   // @"NSString" (8 bytes)
}
@property T@"NSString",C,N,V_processName processName;
@property T@"NSString",C,N,V_secClassLabel secClassLabel;
@property Ti,N,V_status status;
@property T@"NSString",C,N,V_statusMessage statusMessage;
@property T@"NSData",&,N,V_plistData plistData;
@property T@"NSString",C,N,V_remoteInitError remoteInitError;
- (id)processName;   // imp=0x6cf04 types=@16@0:8
- (id)setProcessName:;   // imp=0x6cf0c types=v24@0:8@16
- (id)secClassLabel;   // imp=0x6cf14 types=@16@0:8
- (id)setSecClassLabel:;   // imp=0x6cf1c types=v24@0:8@16
- (id)status;   // imp=0x6cf24 types=i16@0:8
- (id)setStatus:;   // imp=0x6cf2c types=v20@0:8i16
- (id)statusMessage;   // imp=0x6cf34 types=@16@0:8
- (id)setStatusMessage:;   // imp=0x6cf3c types=v24@0:8@16
- (id)plistData;   // imp=0x6cf44 types=@16@0:8
- (id)setPlistData:;   // imp=0x6cf4c types=v24@0:8@16
- (id)remoteInitError;   // imp=0x6cf7c types=@16@0:8
- (id)setRemoteInitError:;   // imp=0x6cf84 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x6cf8c types=v16@0:8
@end

@interface SDWebuiopser : NSObject
+ (id)assetCatalogEndpoint;   // imp=0x73ba8 types=@16@0:8
+ (id)warmupImagePipeline;   // imp=0x73c40 types=v16@0:8
+ (id)isPipelineReady;   // imp=0x73c5c types=B16@0:8
@end

