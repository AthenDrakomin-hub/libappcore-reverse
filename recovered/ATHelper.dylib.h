// universal(fat) 二进制，本文件仅解析切片 cputype=0x100000c cpusubtype=0x80000002 off=0xa8000 size=0xa6750
// ATHelper.dylib — Objective-C 源码结构还原（tools/objc_dump.py 自 __objc_classlist 解析）
// classes=38 categories=9

@interface AFCachedImage : NSObject
{
    _image;   // @"UIImage" (8 bytes)
    _identifier;   // @"NSString" (8 bytes)
    _totalBytes;   // Q (8 bytes)
    _lastAccessDate;   // @"NSDate" (8 bytes)
    _currentMemoryUsage;   // Q (8 bytes)
}
@property T@"UIImage",&,N,V_image image;
@property T@"NSString",C,N,V_identifier identifier;
@property TQ,N,V_totalBytes totalBytes;
@property T@"NSDate",&,N,V_lastAccessDate lastAccessDate;
@property TQ,N,V_currentMemoryUsage currentMemoryUsage;
- (id)initWithImage:identifier:;   // imp=0x4000 types=@32@0:8@16@24
- (id)accessImage;   // imp=0x40f8 types=@16@0:8
- (id)description;   // imp=0x4158 types=@16@0:8
- (id)image;   // imp=0x41f8 types=@16@0:8
- (id)setImage:;   // imp=0x4200 types=v24@0:8@16
- (id)identifier;   // imp=0x420c types=@16@0:8
- (id)setIdentifier:;   // imp=0x4214 types=v24@0:8@16
- (id)totalBytes;   // imp=0x421c types=Q16@0:8
- (id)setTotalBytes:;   // imp=0x4224 types=v24@0:8Q16
- (id)lastAccessDate;   // imp=0x422c types=@16@0:8
- (id)setLastAccessDate:;   // imp=0x4234 types=v24@0:8@16
- (id)currentMemoryUsage;   // imp=0x4240 types=Q16@0:8
- (id)setCurrentMemoryUsage:;   // imp=0x4248 types=v24@0:8Q16
- (id).cxx_destruct;   // imp=0x4250 types=v16@0:8
@end

@interface AFAutoPurgingImageCache : NSObject <AFImageRequestCache>
{
    _memoryCapacity;   // Q (8 bytes)
    _preferredMemoryUsageAfterPurge;   // Q (8 bytes)
    _cachedImages;   // @"NSMutableDictionary" (8 bytes)
    _currentMemoryUsage;   // Q (8 bytes)
    _synchronizationQueue;   // @"NSObject<OS_dispatch_queue>" (8 bytes)
}
@property T@"NSMutableDictionary",&,N,V_cachedImages cachedImages;
@property TQ,N,V_currentMemoryUsage currentMemoryUsage;
@property T@"NSObject<OS_dispatch_queue>",&,N,V_synchronizationQueue synchronizationQueue;
@property TQ,N,V_memoryCapacity memoryCapacity;
@property TQ,N,V_preferredMemoryUsageAfterPurge preferredMemoryUsageAfterPurge;
@property TQ,R,N memoryUsage;
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
- (id)init;   // imp=0x42a0 types=@16@0:8
- (id)initWithMemoryCapacity:preferredMemoryCapacity:;   // imp=0x42ac types=@32@0:8Q16Q24
- (id)dealloc;   // imp=0x4420 types=v16@0:8
- (id)memoryUsage;   // imp=0x448c types=Q16@0:8
- (id)addImage:withIdentifier:;   // imp=0x4628 types=v32@0:8@16@24
- (id)removeImageWithIdentifier:;   // imp=0x4b9c types=B24@0:8@16
- (id)removeAllImages;   // imp=0x4e10 types=B16@0:8
- (id)imageWithIdentifier:;   // imp=0x4f7c types=@24@0:8@16
- (id)addImage:forRequest:withAdditionalIdentifier:;   // imp=0x5180 types=v40@0:8@16@24@32
- (id)removeImageforRequest:withAdditionalIdentifier:;   // imp=0x5204 types=B32@0:8@16@24
- (id)imageforRequest:withAdditionalIdentifier:;   // imp=0x5250 types=@32@0:8@16@24
- (id)imageCacheKeyFromURLRequest:withAdditionalIdentifier:;   // imp=0x52b4 types=@32@0:8@16@24
- (id)shouldCacheImage:forRequest:withAdditionalIdentifier:;   // imp=0x5358 types=B40@0:8@16@24@32
- (id)memoryCapacity;   // imp=0x5360 types=Q16@0:8
- (id)setMemoryCapacity:;   // imp=0x5368 types=v24@0:8Q16
- (id)preferredMemoryUsageAfterPurge;   // imp=0x5370 types=Q16@0:8
- (id)setPreferredMemoryUsageAfterPurge:;   // imp=0x5378 types=v24@0:8Q16
- (id)cachedImages;   // imp=0x5380 types=@16@0:8
- (id)setCachedImages:;   // imp=0x5388 types=v24@0:8@16
- (id)currentMemoryUsage;   // imp=0x5394 types=Q16@0:8
- (id)setCurrentMemoryUsage:;   // imp=0x539c types=v24@0:8Q16
- (id)synchronizationQueue;   // imp=0x53a4 types=@16@0:8
- (id)setSynchronizationQueue:;   // imp=0x53ac types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x53b8 types=v16@0:8
@end

@interface AFHTTPSessionManager : AFURLSessionManager <NSSecureCoding, NSCopying>
{
    _baseURL;   // @"NSURL" (8 bytes)
    _requestSerializer;   // @"AFHTTPRequestSerializer<AFURLRequestSerialization>" (8 bytes)
}
@property T@"NSURL",&,N,V_baseURL baseURL;
@property T@"AFHTTPRequestSerializer<AFURLRequestSerialization>",&,N,V_requestSerializer requestSerializer;
@property T@"AFHTTPResponseSerializer<AFURLResponseSerialization>",&,D,N responseSerializer;
@property T@"AFSecurityPolicy",&,D,N securityPolicy;
+ (id)manager;   // imp=0x53fc types=@16@0:8
+ (id)supportsSecureCoding;   // imp=0x67bc types=B16@0:8
- (id)init;   // imp=0x5430 types=@16@0:8
- (id)initWithBaseURL:;   // imp=0x5438 types=@24@0:8@16
- (id)initWithSessionConfiguration:;   // imp=0x5440 types=@24@0:8@16
- (id)initWithBaseURL:sessionConfiguration:;   // imp=0x544c types=@32@0:8@16@24
- (id)setRequestSerializer:;   // imp=0x55b8 types=v24@0:8@16
- (id)setResponseSerializer:;   // imp=0x55cc types=v24@0:8@16
- (id)setSecurityPolicy:;   // imp=0x5604 types=v24@0:8@16
- (id)GET:parameters:headers:progress:success:failure:;   // imp=0x5734 types=@64@0:8@16@24@32@?40@?48@?56
- (id)HEAD:parameters:headers:success:failure:;   // imp=0x57a4 types=@56@0:8@16@24@32@?40@?48
- (id)POST:parameters:headers:progress:success:failure:;   // imp=0x58d0 types=@64@0:8@16@24@32@?40@?48@?56
- (id)POST:parameters:headers:constructingBodyWithBlock:progress:success:failure:;   // imp=0x5940 types=@72@0:8@16@24@32@?40@?48@?56@?64
- (id)PUT:parameters:headers:success:failure:;   // imp=0x5fd0 types=@56@0:8@16@24@32@?40@?48
- (id)PATCH:parameters:headers:success:failure:;   // imp=0x6040 types=@56@0:8@16@24@32@?40@?48
- (id)DELETE:parameters:headers:success:failure:;   // imp=0x60b0 types=@56@0:8@16@24@32@?40@?48
- (id)dataTaskWithHTTPMethod:URLString:parameters:headers:uploadProgress:downloadProgress:success:failure:;   // imp=0x6120 types=@80@0:8@16@24@32@40@?48@?56@?64@?72
- (id)description;   // imp=0x66b0 types=@16@0:8
- (id)initWithCoder:;   // imp=0x67c4 types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0x6a3c types=v24@0:8@16
- (id)copyWithZone:;   // imp=0x6c9c types=@24@0:8^{_NSZone=}16
- (id)baseURL;   // imp=0x6dfc types=@16@0:8
- (id)setBaseURL:;   // imp=0x6e0c types=v24@0:8@16
- (id)requestSerializer;   // imp=0x6e20 types=@16@0:8
- (id).cxx_destruct;   // imp=0x6e30 types=v16@0:8
@end

@interface AFImageDownloaderResponseHandler : NSObject
{
    _uuid;   // @"NSUUID" (8 bytes)
    _successBlock;   // @? (8 bytes)
    _failureBlock;   // @? (8 bytes)
}
@property T@"NSUUID",&,N,V_uuid uuid;
@property T@?,C,N,V_successBlock successBlock;
@property T@?,C,N,V_failureBlock failureBlock;
- (id)initWithUUID:success:failure:;   // imp=0x6e84 types=@40@0:8@16@?24@?32
- (id)description;   // imp=0x6f30 types=@16@0:8
- (id)uuid;   // imp=0x6fc8 types=@16@0:8
- (id)setUuid:;   // imp=0x6fd0 types=v24@0:8@16
- (id)successBlock;   // imp=0x6fdc types=@?16@0:8
- (id)setSuccessBlock:;   // imp=0x6fe4 types=v24@0:8@?16
- (id)failureBlock;   // imp=0x6fec types=@?16@0:8
- (id)setFailureBlock:;   // imp=0x6ff4 types=v24@0:8@?16
- (id).cxx_destruct;   // imp=0x6ffc types=v16@0:8
@end

@interface AFImageDownloaderMergedTask : NSObject
{
    _URLIdentifier;   // @"NSString" (8 bytes)
    _identifier;   // @"NSUUID" (8 bytes)
    _task;   // @"NSURLSessionDataTask" (8 bytes)
    _responseHandlers;   // @"NSMutableArray" (8 bytes)
}
@property T@"NSString",&,N,V_URLIdentifier URLIdentifier;
@property T@"NSUUID",&,N,V_identifier identifier;
@property T@"NSURLSessionDataTask",&,N,V_task task;
@property T@"NSMutableArray",&,N,V_responseHandlers responseHandlers;
- (id)initWithURLIdentifier:identifier:task:;   // imp=0x704c types=@40@0:8@16@24@32
- (id)addResponseHandler:;   // imp=0x711c types=v24@0:8@16
- (id)removeResponseHandler:;   // imp=0x7180 types=v24@0:8@16
- (id)URLIdentifier;   // imp=0x71e4 types=@16@0:8
- (id)setURLIdentifier:;   // imp=0x71ec types=v24@0:8@16
- (id)identifier;   // imp=0x71f8 types=@16@0:8
- (id)setIdentifier:;   // imp=0x7200 types=v24@0:8@16
- (id)task;   // imp=0x720c types=@16@0:8
- (id)setTask:;   // imp=0x7214 types=v24@0:8@16
- (id)responseHandlers;   // imp=0x7220 types=@16@0:8
- (id)setResponseHandlers:;   // imp=0x7228 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x7234 types=v16@0:8
@end

@interface AFImageDownloadReceipt : NSObject
{
    _task;   // @"NSURLSessionDataTask" (8 bytes)
    _receiptID;   // @"NSUUID" (8 bytes)
}
@property T@"NSURLSessionDataTask",&,N,V_task task;
@property T@"NSUUID",&,N,V_receiptID receiptID;
- (id)initWithReceiptID:task:;   // imp=0x7290 types=@32@0:8@16@24
- (id)task;   // imp=0x7310 types=@16@0:8
- (id)setTask:;   // imp=0x7318 types=v24@0:8@16
- (id)receiptID;   // imp=0x7324 types=@16@0:8
- (id)setReceiptID:;   // imp=0x732c types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x7338 types=v16@0:8
@end

@interface AFImageDownloader : NSObject
{
    _imageCache;   // @"<AFImageRequestCache>" (8 bytes)
    _sessionManager;   // @"AFHTTPSessionManager" (8 bytes)
    _downloadPrioritization;   // q (8 bytes)
    _synchronizationQueue;   // @"NSObject<OS_dispatch_queue>" (8 bytes)
    _responseQueue;   // @"NSObject<OS_dispatch_queue>" (8 bytes)
    _maximumActiveDownloads;   // q (8 bytes)
    _activeRequestCount;   // q (8 bytes)
    _queuedMergedTasks;   // @"NSMutableArray" (8 bytes)
    _mergedTasks;   // @"NSMutableDictionary" (8 bytes)
}
@property T@"NSObject<OS_dispatch_queue>",&,N,V_synchronizationQueue synchronizationQueue;
@property T@"NSObject<OS_dispatch_queue>",&,N,V_responseQueue responseQueue;
@property Tq,N,V_maximumActiveDownloads maximumActiveDownloads;
@property Tq,N,V_activeRequestCount activeRequestCount;
@property T@"NSMutableArray",&,N,V_queuedMergedTasks queuedMergedTasks;
@property T@"NSMutableDictionary",&,N,V_mergedTasks mergedTasks;
@property T@"<AFImageRequestCache>",&,N,V_imageCache imageCache;
@property T@"AFHTTPSessionManager",&,N,V_sessionManager sessionManager;
@property Tq,N,V_downloadPrioritization downloadPrioritization;
+ (id)defaultURLCache;   // imp=0x737c types=@16@0:8
+ (id)defaultURLSessionConfiguration;   // imp=0x7464 types=@16@0:8
+ (id)defaultInstance;   // imp=0x7874 types=@16@0:8
- (id)init;   // imp=0x7514 types=@16@0:8
- (id)initWithSessionConfiguration:;   // imp=0x7564 types=@24@0:8@16
- (id)initWithSessionManager:downloadPrioritization:maximumActiveDownloads:imageCache:;   // imp=0x7628 types=@48@0:8@16q24q32@40
- (id)downloadImageForURLRequest:success:failure:;   // imp=0x7950 types=@40@0:8@16@?24@?32
- (id)downloadImageForURLRequest:withReceiptID:success:failure:;   // imp=0x7a20 types=@48@0:8@16@24@?32@?40
- (id)cancelTaskForImageDownloadReceipt:;   // imp=0x8ae0 types=v24@0:8@16
- (id)safelyRemoveMergedTaskWithURLIdentifier:;   // imp=0x90d0 types=@24@0:8@16
- (id)removeMergedTaskWithURLIdentifier:;   // imp=0x9280 types=@24@0:8@16
- (id)safelyDecrementActiveTaskCount;   // imp=0x9324 types=v16@0:8
- (id)safelyStartNextTaskIfNecessary;   // imp=0x9414 types=v16@0:8
- (id)startMergedTask:;   // imp=0x9578 types=v24@0:8@16
- (id)enqueueMergedTask:;   // imp=0x95d8 types=v24@0:8@16
- (id)dequeueMergedTask;   // imp=0x9674 types=@16@0:8
- (id)isActiveRequestCountBelowMaximumLimit;   // imp=0x96fc types=B16@0:8
- (id)safelyGetMergedTask:;   // imp=0x9734 types=@24@0:8@16
- (id)imageCache;   // imp=0x98fc types=@16@0:8
- (id)setImageCache:;   // imp=0x9904 types=v24@0:8@16
- (id)sessionManager;   // imp=0x9910 types=@16@0:8
- (id)setSessionManager:;   // imp=0x9918 types=v24@0:8@16
- (id)downloadPrioritization;   // imp=0x9924 types=q16@0:8
- (id)setDownloadPrioritization:;   // imp=0x992c types=v24@0:8q16
- (id)synchronizationQueue;   // imp=0x9934 types=@16@0:8
- (id)setSynchronizationQueue:;   // imp=0x993c types=v24@0:8@16
- (id)responseQueue;   // imp=0x9948 types=@16@0:8
- (id)setResponseQueue:;   // imp=0x9950 types=v24@0:8@16
- (id)maximumActiveDownloads;   // imp=0x995c types=q16@0:8
- (id)setMaximumActiveDownloads:;   // imp=0x9964 types=v24@0:8q16
- (id)activeRequestCount;   // imp=0x996c types=q16@0:8
- (id)setActiveRequestCount:;   // imp=0x9974 types=v24@0:8q16
- (id)queuedMergedTasks;   // imp=0x997c types=@16@0:8
- (id)setQueuedMergedTasks:;   // imp=0x9984 types=v24@0:8@16
- (id)mergedTasks;   // imp=0x9990 types=@16@0:8
- (id)setMergedTasks:;   // imp=0x9998 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x99a4 types=v16@0:8
@end

@interface AFNetworkActivityIndicatorManager : NSObject
{
    _enabled;   // B (1 bytes)
    _networkActivityIndicatorVisible;   // B (1 bytes)
    _activationDelay;   // d (8 bytes)
    _completionDelay;   // d (8 bytes)
    _activityCount;   // q (8 bytes)
    _activationDelayTimer;   // @"NSTimer" (8 bytes)
    _completionDelayTimer;   // @"NSTimer" (8 bytes)
    _networkActivityActionBlock;   // @? (8 bytes)
    _currentState;   // q (8 bytes)
}
@property Tq,N,V_activityCount activityCount;
@property T@"NSTimer",&,N,V_activationDelayTimer activationDelayTimer;
@property T@"NSTimer",&,N,V_completionDelayTimer completionDelayTimer;
@property TB,R,N,GisNetworkActivityOccurring networkActivityOccurring;
@property T@?,C,N,V_networkActivityActionBlock networkActivityActionBlock;
@property Tq,N,V_currentState currentState;
@property TB,N,GisNetworkActivityIndicatorVisible,V_networkActivityIndicatorVisible networkActivityIndicatorVisible;
@property TB,N,GisEnabled,V_enabled enabled;
@property Td,N,V_activationDelay activationDelay;
@property Td,N,V_completionDelay completionDelay;
+ (id)sharedManager;   // imp=0x9a18 types=@16@0:8
- (id)init;   // imp=0x9af4 types=@16@0:8
- (id)dealloc;   // imp=0x9c38 types=v16@0:8
- (id)setEnabled:;   // imp=0x9cb4 types=v20@0:8B16
- (id)setNetworkingActivityActionWithBlock:;   // imp=0x9cc8 types=v24@0:8@?16
- (id)isNetworkActivityOccurring;   // imp=0x9ccc types=B16@0:8
- (id)setNetworkActivityIndicatorVisible:;   // imp=0x9d2c types=v20@0:8B16
- (id)incrementActivityCount;   // imp=0x9e00 types=v16@0:8
- (id)decrementActivityCount;   // imp=0x9ec8 types=v16@0:8
- (id)networkRequestDidStart:;   // imp=0x9f94 types=v24@0:8@16
- (id)networkRequestDidFinish:;   // imp=0xa0bc types=v24@0:8@16
- (id)setCurrentState:;   // imp=0xa13c types=v24@0:8q16
- (id)updateCurrentStateForNetworkActivityChange;   // imp=0xa210 types=v16@0:8
- (id)startActivationDelayTimer;   // imp=0xa2ac types=v16@0:8
- (id)activationDelayTimerFired;   // imp=0xa374 types=v16@0:8
- (id)startCompletionDelayTimer;   // imp=0xa3b8 types=v16@0:8
- (id)completionDelayTimerFired;   // imp=0xa4a0 types=v16@0:8
- (id)cancelActivationDelayTimer;   // imp=0xa4a8 types=v16@0:8
- (id)cancelCompletionDelayTimer;   // imp=0xa4ec types=v16@0:8
- (id)isEnabled;   // imp=0xa530 types=B16@0:8
- (id)isNetworkActivityIndicatorVisible;   // imp=0xa538 types=B16@0:8
- (id)activationDelay;   // imp=0xa540 types=d16@0:8
- (id)setActivationDelay:;   // imp=0xa548 types=v24@0:8d16
- (id)completionDelay;   // imp=0xa550 types=d16@0:8
- (id)setCompletionDelay:;   // imp=0xa558 types=v24@0:8d16
- (id)activityCount;   // imp=0xa560 types=q16@0:8
- (id)setActivityCount:;   // imp=0xa568 types=v24@0:8q16
- (id)activationDelayTimer;   // imp=0xa570 types=@16@0:8
- (id)setActivationDelayTimer:;   // imp=0xa578 types=v24@0:8@16
- (id)completionDelayTimer;   // imp=0xa584 types=@16@0:8
- (id)setCompletionDelayTimer:;   // imp=0xa58c types=v24@0:8@16
- (id)networkActivityActionBlock;   // imp=0xa598 types=@?16@0:8
- (id)setNetworkActivityActionBlock:;   // imp=0xa5a0 types=v24@0:8@?16
- (id)currentState;   // imp=0xa5a8 types=q16@0:8
- (id).cxx_destruct;   // imp=0xa5b0 types=v16@0:8
@end

@interface AFNetworkReachabilityManager : NSObject
{
    _networkReachabilityStatus;   // q (8 bytes)
    _networkReachability;   // ^{__SCNetworkReachability=} (8 bytes)
    _networkReachabilityStatusBlock;   // @? (8 bytes)
}
@property T^{__SCNetworkReachability=},R,N,V_networkReachability networkReachability;
@property Tq,N,V_networkReachabilityStatus networkReachabilityStatus;
@property T@?,C,N,V_networkReachabilityStatusBlock networkReachabilityStatusBlock;
@property TB,R,N,GisReachable reachable;
@property TB,R,N,GisReachableViaWWAN reachableViaWWAN;
@property TB,R,N,GisReachableViaWiFi reachableViaWiFi;
+ (id)sharedManager;   // imp=0xa698 types=@16@0:8
+ (id)managerForDomain:;   // imp=0xa77c types=@24@0:8@16
+ (id)managerForAddress:;   // imp=0xa804 types=@24@0:8r^v16
+ (id)manager;   // imp=0xa86c types=@16@0:8
+ (id)keyPathsForValuesAffectingValueForKey:;   // imp=0xae98 types=@24@0:8@16
- (id)initWithReachability:;   // imp=0xa8bc types=@24@0:8^{__SCNetworkReachability=}16
- (id)init;   // imp=0xa934 types=@16@0:8
- (id)dealloc;   // imp=0xa974 types=v16@0:8
- (id)isReachable;   // imp=0xa9c8 types=B16@0:8
- (id)isReachableViaWWAN;   // imp=0xaa14 types=B16@0:8
- (id)isReachableViaWiFi;   // imp=0xaa34 types=B16@0:8
- (id)startMonitoring;   // imp=0xaa54 types=v16@0:8
- (id)stopMonitoring;   // imp=0xae04 types=v16@0:8
- (id)localizedNetworkReachabilityStatusString;   // imp=0xae6c types=@16@0:8
- (id)setReachabilityStatusChangeBlock:;   // imp=0xae94 types=v24@0:8@?16
- (id)networkReachabilityStatus;   // imp=0xaf6c types=q16@0:8
- (id)setNetworkReachabilityStatus:;   // imp=0xaf74 types=v24@0:8q16
- (id)networkReachability;   // imp=0xaf7c types=^{__SCNetworkReachability=}16@0:8
- (id)networkReachabilityStatusBlock;   // imp=0xaf84 types=@?16@0:8
- (id)setNetworkReachabilityStatusBlock:;   // imp=0xaf8c types=v24@0:8@?16
- (id).cxx_destruct;   // imp=0xaf94 types=v16@0:8
@end

@interface AFSecurityPolicy : NSObject <NSSecureCoding, NSCopying>
{
    _allowInvalidCertificates;   // B (1 bytes)
    _validatesDomainName;   // B (1 bytes)
    _SSLPinningMode;   // Q (8 bytes)
    _pinnedCertificates;   // @"NSSet" (8 bytes)
    _pinnedPublicKeys;   // @"NSSet" (8 bytes)
}
@property TQ,N,V_SSLPinningMode SSLPinningMode;
@property T@"NSSet",&,N,V_pinnedPublicKeys pinnedPublicKeys;
@property T@"NSSet",&,N,V_pinnedCertificates pinnedCertificates;
@property TB,N,V_allowInvalidCertificates allowInvalidCertificates;
@property TB,N,V_validatesDomainName validatesDomainName;
+ (id)certificatesInBundle:;   // imp=0xb0c8 types=@24@0:8@16
+ (id)defaultPolicy;   // imp=0xb270 types=@16@0:8
+ (id)policyWithPinningMode:;   // imp=0xb2b0 types=@24@0:8Q16
+ (id)policyWithPinningMode:withPinnedCertificates:;   // imp=0xb34c types=@32@0:8Q16@24
+ (id)keyPathsForValuesAffectingPinnedPublicKeys;   // imp=0xbcb4 types=@16@0:8
+ (id)supportsSecureCoding;   // imp=0xbcc8 types=B16@0:8
- (id)init;   // imp=0xb3c0 types=@16@0:8
- (id)setPinnedCertificates:;   // imp=0xb428 types=v24@0:8@16
- (id)evaluateServerTrust:forDomain:;   // imp=0xb610 types=B32@0:8^{__SecTrust=}16@24
- (id)initWithCoder:;   // imp=0xbcd0 types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0xbe64 types=v24@0:8@16
- (id)copyWithZone:;   // imp=0xbfd0 types=@24@0:8^{_NSZone=}16
- (id)SSLPinningMode;   // imp=0xc08c types=Q16@0:8
- (id)setSSLPinningMode:;   // imp=0xc094 types=v24@0:8Q16
- (id)pinnedCertificates;   // imp=0xc09c types=@16@0:8
- (id)allowInvalidCertificates;   // imp=0xc0a4 types=B16@0:8
- (id)setAllowInvalidCertificates:;   // imp=0xc0ac types=v20@0:8B16
- (id)validatesDomainName;   // imp=0xc0b4 types=B16@0:8
- (id)setValidatesDomainName:;   // imp=0xc0bc types=v20@0:8B16
- (id)pinnedPublicKeys;   // imp=0xc0c4 types=@16@0:8
- (id)setPinnedPublicKeys:;   // imp=0xc0cc types=v24@0:8@16
- (id).cxx_destruct;   // imp=0xc0d8 types=v16@0:8
@end

@interface AFQueryStringPair : NSObject
{
    _field;   // @ (8 bytes)
    _value;   // @ (8 bytes)
}
@property T@,&,N,V_field field;
@property T@,&,N,V_value value;
- (id)initWithField:value:;   // imp=0xc280 types=@32@0:8@16@24
- (id)URLEncodedStringValue;   // imp=0xc32c types=@16@0:8
- (id)field;   // imp=0xc4e4 types=@16@0:8
- (id)setField:;   // imp=0xc4ec types=v24@0:8@16
- (id)value;   // imp=0xc4f8 types=@16@0:8
- (id)setValue:;   // imp=0xc500 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0xc50c types=v16@0:8
@end

@interface AFHTTPRequestSerializer : NSObject <AFURLRequestSerialization>
{
    _allowsCellularAccess;   // B (1 bytes)
    _HTTPShouldHandleCookies;   // B (1 bytes)
    _HTTPShouldUsePipelining;   // B (1 bytes)
    _stringEncoding;   // Q (8 bytes)
    _cachePolicy;   // Q (8 bytes)
    _networkServiceType;   // Q (8 bytes)
    _timeoutInterval;   // d (8 bytes)
    _HTTPMethodsEncodingParametersInURI;   // @"NSSet" (8 bytes)
    _mutableObservedChangedKeyPaths;   // @"NSMutableSet" (8 bytes)
    _mutableHTTPRequestHeaders;   // @"NSMutableDictionary" (8 bytes)
    _requestHeaderModificationQueue;   // @"NSObject<OS_dispatch_queue>" (8 bytes)
    _queryStringSerializationStyle;   // Q (8 bytes)
    _queryStringSerialization;   // @? (8 bytes)
}
@property T@"NSMutableSet",&,N,V_mutableObservedChangedKeyPaths mutableObservedChangedKeyPaths;
@property T@"NSMutableDictionary",&,N,V_mutableHTTPRequestHeaders mutableHTTPRequestHeaders;
@property T@"NSObject<OS_dispatch_queue>",&,N,V_requestHeaderModificationQueue requestHeaderModificationQueue;
@property TQ,N,V_queryStringSerializationStyle queryStringSerializationStyle;
@property T@?,C,N,V_queryStringSerialization queryStringSerialization;
@property TQ,N,V_stringEncoding stringEncoding;
@property TB,N,V_allowsCellularAccess allowsCellularAccess;
@property TQ,N,V_cachePolicy cachePolicy;
@property TB,N,V_HTTPShouldHandleCookies HTTPShouldHandleCookies;
@property TB,N,V_HTTPShouldUsePipelining HTTPShouldUsePipelining;
@property TQ,N,V_networkServiceType networkServiceType;
@property Td,N,V_timeoutInterval timeoutInterval;
@property T@"NSDictionary",R,N HTTPRequestHeaders;
@property T@"NSSet",&,N,V_HTTPMethodsEncodingParametersInURI HTTPMethodsEncodingParametersInURI;
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
+ (id)serializer;   // imp=0xcbcc types=@16@0:8
+ (id)automaticallyNotifiesObserversForKey:;   // imp=0xed04 types=B24@0:8@16
+ (id)supportsSecureCoding;   // imp=0xee90 types=B16@0:8
- (id)init;   // imp=0xcbf4 types=@16@0:8
- (id)dealloc;   // imp=0xd270 types=v16@0:8
- (id)setAllowsCellularAccess:;   // imp=0xd3b8 types=v20@0:8B16
- (id)setCachePolicy:;   // imp=0xd44c types=v24@0:8Q16
- (id)setHTTPShouldHandleCookies:;   // imp=0xd4e0 types=v20@0:8B16
- (id)setHTTPShouldUsePipelining:;   // imp=0xd574 types=v20@0:8B16
- (id)setNetworkServiceType:;   // imp=0xd608 types=v24@0:8Q16
- (id)setTimeoutInterval:;   // imp=0xd69c types=v24@0:8d16
- (id)HTTPRequestHeaders;   // imp=0xd738 types=@16@0:8
- (id)setValue:forHTTPHeaderField:;   // imp=0xd8f8 types=v32@0:8@16@24
- (id)valueForHTTPHeaderField:;   // imp=0xda40 types=@24@0:8@16
- (id)setAuthorizationHeaderFieldWithUsername:password:;   // imp=0xdc08 types=v32@0:8@16@24
- (id)clearAuthorizationHeader;   // imp=0xdce8 types=v16@0:8
- (id)setQueryStringSerializationWithStyle:;   // imp=0xddc8 types=v24@0:8Q16
- (id)setQueryStringSerializationWithBlock:;   // imp=0xde04 types=v24@0:8@?16
- (id)requestWithMethod:URLString:parameters:error:;   // imp=0xde08 types=@48@0:8@16@24@32^@40
- (id)multipartFormRequestWithMethod:URLString:parameters:constructingBodyWithBlock:error:;   // imp=0xe008 types=@56@0:8@16@24@32@?40^@48
- (id)requestWithMultipartFormRequest:writingStreamContentsToFile:completionHandler:;   // imp=0xe344 types=@40@0:8@16@24@?32
- (id)requestBySerializingRequest:withParameters:error:;   // imp=0xe8a8 types=@40@0:8@16@24^@32
- (id)observeValueForKeyPath:ofObject:change:context:;   // imp=0xeda0 types=v48@0:8@16@24@32^v40
- (id)initWithCoder:;   // imp=0xee98 types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0xefd4 types=v24@0:8@16
- (id)copyWithZone:;   // imp=0xf178 types=@24@0:8^{_NSZone=}16
- (id)stringEncoding;   // imp=0xf30c types=Q16@0:8
- (id)setStringEncoding:;   // imp=0xf314 types=v24@0:8Q16
- (id)allowsCellularAccess;   // imp=0xf31c types=B16@0:8
- (id)f;   // imp=0xf324 types=Q16@0:8
- (id)HTTPShouldHandleCookies;   // imp=0xf32c types=B16@0:8
- (id)HTTPShouldUsePipelining;   // imp=0xf334 types=B16@0:8
- (id)networkServiceType;   // imp=0xf33c types=Q16@0:8
- (id)timeoutInterval;   // imp=0xf344 types=d16@0:8
- (id)HTTPMethodsEncodingParametersInURI;   // imp=0xf34c types=@16@0:8
- (id)setHTTPMethodsEncodingParametersInURI:;   // imp=0xf354 types=v24@0:8@16
- (id)mutableObservedChangedKeyPaths;   // imp=0xf360 types=@16@0:8
- (id)setMutableObservedChangedKeyPaths:;   // imp=0xf368 types=v24@0:8@16
- (id)mutableHTTPRequestHeaders;   // imp=0xf374 types=@16@0:8
- (id)setMutableHTTPRequestHeaders:;   // imp=0xf37c types=v24@0:8@16
- (id)requestHeaderModificationQueue;   // imp=0xf388 types=@16@0:8
- (id)setRequestHeaderModificationQueue:;   // imp=0xf390 types=v24@0:8@16
- (id)queryStringSerializationStyle;   // imp=0xf39c types=Q16@0:8
- (id)setQueryStringSerializationStyle:;   // imp=0xf3a4 types=v24@0:8Q16
- (id)queryStringSerialization;   // imp=0xf3ac types=@?16@0:8
- (id)setQueryStringSerialization:;   // imp=0xf3b4 types=v24@0:8@?16
- (id).cxx_destruct;   // imp=0xf3bc types=v16@0:8
@end

@interface AFStreamingMultipartFormData : NSObject <AFMultipartFormData>
{
    _request;   // @"NSMutableURLRequest" (8 bytes)
    _stringEncoding;   // Q (8 bytes)
    _boundary;   // @"NSString" (8 bytes)
    _bodyStream;   // @"AFMultipartBodyStream" (8 bytes)
}
@property T@"NSMutableURLRequest",C,N,V_request request;
@property TQ,N,V_stringEncoding stringEncoding;
@property T@"NSString",C,N,V_boundary boundary;
@property T@"AFMultipartBodyStream",&,N,V_bodyStream bodyStream;
- (id)initWithURLRequest:stringEncoding:;   // imp=0xf424 types=@32@0:8@16Q24
- (id)setRequest:;   // imp=0xf538 types=v24@0:8@16
- (id)appendPartWithFileURL:name:error:;   // imp=0xf57c types=B40@0:8@16@24^@32
- (id)appendPartWithFileURL:name:fileName:mimeType:error:;   // imp=0xf6ac types=B56@0:8@16@24@32@40^@48
- (id)appendPartWithInputStream:name:fileName:length:mimeType:;   // imp=0xfa74 types=v56@0:8@16@24@32q40@48
- (id)appendPartWithFileData:name:fileName:mimeType:;   // imp=0xfc3c types=v48@0:8@16@24@32@40
- (id)appendPartWithFormData:name:;   // imp=0xfd6c types=v32@0:8@16@24
- (id)appendPartWithHeaders:body:;   // imp=0xfe50 types=v32@0:8@16@24
- (id)throttleBandwidthWithPacketSize:delay:;   // imp=0xff60 types=v32@0:8Q16d24
- (id)requestByFinalizingMultipartFormData;   // imp=0xffe8 types=@16@0:8
- (id)request;   // imp=0x101c0 types=@16@0:8
- (id)stringEncoding;   // imp=0x101c8 types=Q16@0:8
- (id)setStringEncoding:;   // imp=0x101d0 types=v24@0:8Q16
- (id)boundary;   // imp=0x101d8 types=@16@0:8
- (id)setBoundary:;   // imp=0x101e0 types=v24@0:8@16
- (id)bodyStream;   // imp=0x101e8 types=@16@0:8
- (id)setBodyStream:;   // imp=0x101f0 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x101fc types=v16@0:8
@end

@interface AFMultipartBodyStream : NSInputStream <NSCopying, NSStreamDelegate>
{
    delegate;   // @"<NSStreamDelegate>" (8 bytes)
    streamStatus;   // Q (8 bytes)
    streamError;   // @"NSError" (8 bytes)
    _numberOfBytesInPacket;   // Q (8 bytes)
    _delay;   // d (8 bytes)
    _inputStream;   // @"NSInputStream" (8 bytes)
    _stringEncoding;   // Q (8 bytes)
    _HTTPBodyParts;   // @"NSMutableArray" (8 bytes)
    _HTTPBodyPartEnumerator;   // @"NSEnumerator" (8 bytes)
    _currentHTTPBodyPart;   // @"AFHTTPBodyPart" (8 bytes)
    _outputStream;   // @"NSOutputStream" (8 bytes)
    _buffer;   // @"NSMutableData" (8 bytes)
}
@property TQ,N,V_stringEncoding stringEncoding;
@property T@"NSMutableArray",&,N,V_HTTPBodyParts HTTPBodyParts;
@property T@"NSEnumerator",&,N,V_HTTPBodyPartEnumerator HTTPBodyPartEnumerator;
@property T@"AFHTTPBodyPart",&,N,V_currentHTTPBodyPart currentHTTPBodyPart;
@property T@"NSOutputStream",&,N,V_outputStream outputStream;
@property T@"NSMutableData",&,N,V_buffer buffer;
@property TQ,N,V_numberOfBytesInPacket numberOfBytesInPacket;
@property Td,N,V_delay delay;
@property T@"NSInputStream",&,N,V_inputStream inputStream;
@property TQ,R,N contentLength;
@property TB,R,N,GisEmpty empty;
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
- (id)initWithStringEncoding:;   // imp=0x1024c types=@24@0:8Q16
- (id)setInitialAndFinalBoundaries;   // imp=0x102f0 types=v16@0:8
- (id)appendHTTPBodyPart:;   // imp=0x104a4 types=v24@0:8@16
- (id)isEmpty;   // imp=0x10508 types=B16@0:8
- (id)read:maxLength:;   // imp=0x1054c types=q32@0:8*16Q24
- (id)getBuffer:length:;   // imp=0x10734 types=B32@0:8^*16^Q24
- (id)hasBytesAvailable;   // imp=0x1073c types=B16@0:8
- (id)open;   // imp=0x1075c types=v16@0:8
- (id)close;   // imp=0x10800 types=v16@0:8
- (id)propertyForKey:;   // imp=0x10808 types=@24@0:8@16
- (id)setProperty:forKey:;   // imp=0x10810 types=B32@0:8@16@24
- (id)scheduleInRunLoop:forMode:;   // imp=0x10818 types=v32@0:8@16@24
- (id)removeFromRunLoop:forMode:;   // imp=0x1081c types=v32@0:8@16@24
- (id)contentLength;   // imp=0x10820 types=Q16@0:8
- (id)_scheduleInCFRunLoop:forMode:;   // imp=0x10928 types=v32@0:8^{__CFRunLoop=}16^{__CFString=}24
- (id)_unscheduleFromCFRunLoop:forMode:;   // imp=0x1092c types=v32@0:8^{__CFRunLoop=}16^{__CFString=}24
- (id)_setCFClientFlags:callback:context:;   // imp=0x10930 types=B40@0:8Q16^?24^{?=q^v^?^?^?}32
- (id)copyWithZone:;   // imp=0x10938 types=@24@0:8^{_NSZone=}16
- (id)delegate;   // imp=0x10a8c types=@16@0:8
- (id)setDelegate:;   // imp=0x10a9c types=v24@0:8@16
- (id)streamStatus;   // imp=0x10aac types=Q16@0:8
- (id)setStreamStatus:;   // imp=0x10abc types=v24@0:8Q16
- (id)streamError;   // imp=0x10acc types=@16@0:8
- (id)setStreamError:;   // imp=0x10adc types=v24@0:8@16
- (id)numberOfBytesInPacket;   // imp=0x10ae8 types=Q16@0:8
- (id)setNumberOfBytesInPacket:;   // imp=0x10af8 types=v24@0:8Q16
- (id)delay;   // imp=0x10b08 types=d16@0:8
- (id)setDelay:;   // imp=0x10b18 types=v24@0:8d16
- (id)inputStream;   // imp=0x10b28 types=@16@0:8
- (id)setInputStream:;   // imp=0x10b38 types=v24@0:8@16
- (id)stringEncoding;   // imp=0x10b4c types=Q16@0:8
- (id)setStringEncoding:;   // imp=0x10b5c types=v24@0:8Q16
- (id)HTTPBodyParts;   // imp=0x10b6c types=@16@0:8
- (id)setHTTPBodyParts:;   // imp=0x10b7c types=v24@0:8@16
- (id)HTTPBodyPartEnumerator;   // imp=0x10b90 types=@16@0:8
- (id)setHTTPBodyPartEnumerator:;   // imp=0x10ba0 types=v24@0:8@16
- (id)currentHTTPBodyPart;   // imp=0x10bb4 types=@16@0:8
- (id)setCurrentHTTPBodyPart:;   // imp=0x10bc4 types=v24@0:8@16
- (id)outputStream;   // imp=0x10bd8 types=@16@0:8
- (id)setOutputStream:;   // imp=0x10be8 types=v24@0:8@16
- (id)buffer;   // imp=0x10bfc types=@16@0:8
- (id)setBuffer:;   // imp=0x10c0c types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x10c20 types=v16@0:8
@end

@interface AFHTTPBodyPart : NSObject <NSCopying>
{
    _phase;   // i (4 bytes)
    _inputStream;   // @"NSInputStream" (8 bytes)
    _phaseReadOffset;   // Q (8 bytes)
    _hasInitialBoundary;   // B (1 bytes)
    _hasFinalBoundary;   // B (1 bytes)
    _stringEncoding;   // Q (8 bytes)
    _headers;   // @"NSDictionary" (8 bytes)
    _boundary;   // @"NSString" (8 bytes)
    _body;   // @ (8 bytes)
    _bodyContentLength;   // Q (8 bytes)
}
@property TQ,N,V_stringEncoding stringEncoding;
@property T@"NSDictionary",&,N,V_headers headers;
@property T@"NSString",C,N,V_boundary boundary;
@property T@,&,N,V_body body;
@property TQ,N,V_bodyContentLength bodyContentLength;
@property T@"NSInputStream",&,N,V_inputStream inputStream;
@property TB,N,V_hasInitialBoundary hasInitialBoundary;
@property TB,N,V_hasFinalBoundary hasFinalBoundary;
@property TB,R,N,GhasBytesAvailable bytesAvailable;
@property TQ,R,N contentLength;
- (id)init;   // imp=0x10cd8 types=@16@0:8
- (id)dealloc;   // imp=0x10d3c types=v16@0:8
- (id)inputStream;   // imp=0x10d98 types=@16@0:8
- (id)stringForHeaders;   // imp=0x10f48 types=@16@0:8
- (id)contentLength;   // imp=0x11154 types=Q16@0:8
- (id)hasBytesAvailable;   // imp=0x11340 types=B16@0:8
- (id)read:maxLength:;   // imp=0x1139c types=q32@0:8*16Q24
- (id)readData:intoBuffer:maxLength:;   // imp=0x11660 types=q40@0:8@16*24Q32
- (id)transitionToNextPhase;   // imp=0x11704 types=B16@0:8
- (id)copyWithZone:;   // imp=0x1189c types=@24@0:8^{_NSZone=}16
- (id)stringEncoding;   // imp=0x11980 types=Q16@0:8
- (id)setStringEncoding:;   // imp=0x11988 types=v24@0:8Q16
- (id)headers;   // imp=0x11990 types=@16@0:8
- (id)setHeaders:;   // imp=0x11998 types=v24@0:8@16
- (id)boundary;   // imp=0x119a4 types=@16@0:8
- (id)setBoundary:;   // imp=0x119ac types=v24@0:8@16
- (id)body;   // imp=0x119b4 types=@16@0:8
- (id)setBody:;   // imp=0x119bc types=v24@0:8@16
- (id)bodyContentLength;   // imp=0x119c8 types=Q16@0:8
- (id)setBodyContentLength:;   // imp=0x119d0 types=v24@0:8Q16
- (id)setInputStream:;   // imp=0x119d8 types=v24@0:8@16
- (id)hasInitialBoundary;   // imp=0x119e4 types=B16@0:8
- (id)setHasInitialBoundary:;   // imp=0x119ec types=v20@0:8B16
- (id)hasFinalBoundary;   // imp=0x119f4 types=B16@0:8
- (id)setHasFinalBoundary:;   // imp=0x119fc types=v20@0:8B16
- (id).cxx_destruct;   // imp=0x11a04 types=v16@0:8
@end

@interface AFJSONRequestSerializer : AFHTTPRequestSerializer
{
    _writingOptions;   // Q (8 bytes)
}
@property TQ,N,V_writingOptions writingOptions;
+ (id)serializer;   // imp=0x11a60 types=@16@0:8
+ (id)serializerWithWritingOptions:;   // imp=0x11a68 types=@24@0:8Q16
- (id)requestBySerializingRequest:withParameters:error:;   // imp=0x11aac types=@40@0:8@16@24^@32
- (id)initWithCoder:;   // imp=0x11e9c types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0x11f80 types=v24@0:8@16
- (id)copyWithZone:;   // imp=0x12048 types=@24@0:8^{_NSZone=}16
- (id)writingOptions;   // imp=0x120a8 types=Q16@0:8
- (id)setWritingOptions:;   // imp=0x120b8 types=v24@0:8Q16
@end

@interface AFPropertyListRequestSerializer : AFHTTPRequestSerializer
{
    _format;   // Q (8 bytes)
    _writeOptions;   // Q (8 bytes)
}
@property TQ,N,V_format format;
@property TQ,N,V_writeOptions writeOptions;
+ (id)serializer;   // imp=0x120c8 types=@16@0:8
+ (id)serializerWithFormat:writeOptions:;   // imp=0x120d4 types=@32@0:8Q16Q24
- (id)requestBySerializingRequest:withParameters:error:;   // imp=0x12130 types=@40@0:8@16@24^@32
- (id)initWithCoder:;   // imp=0x12430 types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0x1257c types=v24@0:8@16
- (id)copyWithZone:;   // imp=0x126a8 types=@24@0:8^{_NSZone=}16
- (id)format;   // imp=0x1271c types=Q16@0:8
- (id)setFormat:;   // imp=0x1272c types=v24@0:8Q16
- (id)writeOptions;   // imp=0x1273c types=Q16@0:8
- (id)setWriteOptions:;   // imp=0x1274c types=v24@0:8Q16
@end

@interface AFHTTPResponseSerializer : NSObject <AFURLResponseSerialization>
{
    _acceptableStatusCodes;   // @"NSIndexSet" (8 bytes)
    _acceptableContentTypes;   // @"NSSet" (8 bytes)
}
@property T@"NSIndexSet",C,N,V_acceptableStatusCodes acceptableStatusCodes;
@property T@"NSSet",C,N,V_acceptableContentTypes acceptableContentTypes;
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
+ (id)serializer;   // imp=0x12cf0 types=@16@0:8
+ (id)supportsSecureCoding;   // imp=0x134fc types=B16@0:8
- (id)init;   // imp=0x12d18 types=@16@0:8
- (id)validateResponse:data:error:;   // imp=0x12db4 types=B40@0:8@16@24^@32
- (id)responseObjectForResponse:data:error:;   // imp=0x13498 types=@40@0:8@16@24^@32
- (id)initWithCoder:;   // imp=0x13504 types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0x13624 types=v24@0:8@16
- (id)copyWithZone:;   // imp=0x13704 types=@24@0:8^{_NSZone=}16
- (id)acceptableStatusCodes;   // imp=0x137c8 types=@16@0:8
- (id)setAcceptableStatusCodes:;   // imp=0x137d0 types=v24@0:8@16
- (id)acceptableContentTypes;   // imp=0x137d8 types=@16@0:8
- (id)setAcceptableContentTypes:;   // imp=0x137e0 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x137e8 types=v16@0:8
@end

@interface AFJSONResponseSerializer : AFHTTPResponseSerializer
{
    _removesKeysWithNullValues;   // B (1 bytes)
    _readingOptions;   // Q (8 bytes)
}
@property TQ,N,V_readingOptions readingOptions;
@property TB,N,V_removesKeysWithNullValues removesKeysWithNullValues;
+ (id)serializer;   // imp=0x1382c types=@16@0:8
+ (id)serializerWithReadingOptions:;   // imp=0x13834 types=@24@0:8Q16
+ (id)supportsSecureCoding;   // imp=0x13bd4 types=B16@0:8
- (id)init;   // imp=0x13878 types=@16@0:8
- (id)responseObjectForResponse:data:error:;   // imp=0x13920 types=@40@0:8@16@24^@32
- (id)initWithCoder:;   // imp=0x13bdc types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0x13d28 types=v24@0:8@16
- (id)copyWithZone:;   // imp=0x13e54 types=@24@0:8^{_NSZone=}16
- (id)readingOptions;   // imp=0x13ec8 types=Q16@0:8
- (id)setReadingOptions:;   // imp=0x13ed8 types=v24@0:8Q16
- (id)removesKeysWithNullValues;   // imp=0x13ee8 types=B16@0:8
- (id)setRemovesKeysWithNullValues:;   // imp=0x13ef8 types=v20@0:8B16
@end

@interface AFXMLParserResponseSerializer : AFHTTPResponseSerializer
+ (id)serializer;   // imp=0x13f08 types=@16@0:8
- (id)init;   // imp=0x13f30 types=@16@0:8
- (id)responseObjectForResponse:data:error:;   // imp=0x13fc8 types=@40@0:8@16@24^@32
@end

@interface AFPropertyListResponseSerializer : AFHTTPResponseSerializer
{
    _format;   // Q (8 bytes)
    _readOptions;   // Q (8 bytes)
}
@property TQ,N,V_format format;
@property TQ,N,V_readOptions readOptions;
+ (id)serializer;   // imp=0x14068 types=@16@0:8
+ (id)serializerWithFormat:readOptions:;   // imp=0x14074 types=@32@0:8Q16Q24
+ (id)supportsSecureCoding;   // imp=0x14284 types=B16@0:8
- (id)init;   // imp=0x140d0 types=@16@0:8
- (id)responseObjectForResponse:data:error:;   // imp=0x14160 types=@40@0:8@16@24^@32
- (id)initWithCoder:;   // imp=0x1428c types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0x143d8 types=v24@0:8@16
- (id)copyWithZone:;   // imp=0x14504 types=@24@0:8^{_NSZone=}16
- (id)format;   // imp=0x14578 types=Q16@0:8
- (id)setFormat:;   // imp=0x14588 types=v24@0:8Q16
- (id)readOptions;   // imp=0x14598 types=Q16@0:8
- (id)setReadOptions:;   // imp=0x145a8 types=v24@0:8Q16
@end

@interface AFImageResponseSerializer : AFHTTPResponseSerializer
{
    _automaticallyInflatesResponseImage;   // B (1 bytes)
    _imageScale;   // d (8 bytes)
}
@property Td,N,V_imageScale imageScale;
@property TB,N,V_automaticallyInflatesResponseImage automaticallyInflatesResponseImage;
+ (id)supportsSecureCoding;   // imp=0x14c2c types=B16@0:8
- (id)init;   // imp=0x1468c types=@16@0:8
- (id)responseObjectForResponse:data:error:;   // imp=0x147ac types=@40@0:8@16@24^@32
- (id)initWithCoder:;   // imp=0x14c34 types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0x14d50 types=v24@0:8@16
- (id)copyWithZone:;   // imp=0x14e50 types=@24@0:8^{_NSZone=}16
- (id)imageScale;   // imp=0x14ec0 types=d16@0:8
- (id)setImageScale:;   // imp=0x14ed0 types=v24@0:8d16
- (id)automaticallyInflatesResponseImage;   // imp=0x14ee0 types=B16@0:8
- (id)setAutomaticallyInflatesResponseImage:;   // imp=0x14ef0 types=v20@0:8B16
@end

@interface AFCompoundResponseSerializer : AFHTTPResponseSerializer
{
    _responseSerializers;   // @"NSArray" (8 bytes)
}
@property T@"NSArray",C,N,V_responseSerializers responseSerializers;
+ (id)compoundSerializerWithResponseSerializers:;   // imp=0x14f00 types=@24@0:8@16
+ (id)supportsSecureCoding;   // imp=0x1516c types=B16@0:8
- (id)responseObjectForResponse:data:error:;   // imp=0x14f5c types=@40@0:8@16@24^@32
- (id)initWithCoder:;   // imp=0x15174 types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0x152e4 types=v24@0:8@16
- (id)copyWithZone:;   // imp=0x15398 types=@24@0:8^{_NSZone=}16
- (id)responseSerializers;   // imp=0x1540c types=@16@0:8
- (id)setResponseSerializers:;   // imp=0x1541c types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x15428 types=v16@0:8
@end

@interface AFURLSessionManagerTaskDelegate : NSObject <NSURLSessionTaskDelegate, NSURLSessionDataDelegate, NSURLSessionDownloadDelegate>
{
    _manager;   // @"AFURLSessionManager" (8 bytes)
    _mutableData;   // @"NSMutableData" (8 bytes)
    _uploadProgress;   // @"NSProgress" (8 bytes)
    _downloadProgress;   // @"NSProgress" (8 bytes)
    _downloadFileURL;   // @"NSURL" (8 bytes)
    _sessionTaskMetrics;   // @"NSURLSessionTaskMetrics" (8 bytes)
    _downloadTaskDidFinishDownloading;   // @? (8 bytes)
    _uploadProgressBlock;   // @? (8 bytes)
    _downloadProgressBlock;   // @? (8 bytes)
    _completionHandler;   // @? (8 bytes)
}
@property T@"AFURLSessionManager",W,N,V_manager manager;
@property T@"NSMutableData",&,N,V_mutableData mutableData;
@property T@"NSProgress",&,N,V_uploadProgress uploadProgress;
@property T@"NSProgress",&,N,V_downloadProgress downloadProgress;
@property T@"NSURL",C,N,V_downloadFileURL downloadFileURL;
@property T@"NSURLSessionTaskMetrics",&,N,V_sessionTaskMetrics sessionTaskMetrics;
@property T@?,C,N,V_downloadTaskDidFinishDownloading downloadTaskDidFinishDownloading;
@property T@?,C,N,V_uploadProgressBlock uploadProgressBlock;
@property T@?,C,N,V_downloadProgressBlock downloadProgressBlock;
@property T@?,C,N,V_completionHandler completionHandler;
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
- (id)initWithTask:;   // imp=0x1543c types=@24@0:8@16
- (id)dealloc;   // imp=0x15918 types=v16@0:8
- (id)observeValueForKeyPath:ofObject:change:context:;   // imp=0x159f8 types=v48@0:8@16@24@32^v40
- (id)URLSession:task:didCompleteWithError:;   // imp=0x15b14 types=v40@0:8@16@24@32
- (id)URLSession:task:didFinishCollectingMetrics:;   // imp=0x16658 types=v40@0:8@16@24@32
- (id)URLSession:dataTask:didReceiveData:;   // imp=0x16660 types=v40@0:8@16@24@32
- (id)URLSession:task:didSendBodyData:totalBytesSent:totalBytesExpectedToSend:;   // imp=0x16748 types=v56@0:8@16@24q32q40q48
- (id)URLSession:downloadTask:didWriteData:totalBytesWritten:totalBytesExpectedToWrite:;   // imp=0x167ec types=v56@0:8@16@24q32q40q48
- (id)URLSession:downloadTask:didResumeAtOffset:expectedTotalBytes:;   // imp=0x1686c types=v48@0:8@16@24q32q40
- (id)URLSession:downloadTask:didFinishDownloadingToURL:;   // imp=0x168ec types=v40@0:8@16@24@32
- (id)manager;   // imp=0x16ae8 types=@16@0:8
- (id)setManager:;   // imp=0x16b14 types=v24@0:8@16
- (id)mutableData;   // imp=0x16b20 types=@16@0:8
- (id)setMutableData:;   // imp=0x16b28 types=v24@0:8@16
- (id)uploadProgress;   // imp=0x16b34 types=@16@0:8
- (id)setUploadProgress:;   // imp=0x16b3c types=v24@0:8@16
- (id)downloadProgress;   // imp=0x16b48 types=@16@0:8
- (id)setDownloadProgress:;   // imp=0x16b50 types=v24@0:8@16
- (id)downloadFileURL;   // imp=0x16b5c types=@16@0:8
- (id)setDownloadFileURL:;   // imp=0x16b64 types=v24@0:8@16
- (id)sessionTaskMetrics;   // imp=0x16b6c types=@16@0:8
- (id)setSessionTaskMetrics:;   // imp=0x16b74 types=v24@0:8@16
- (id)downloadTaskDidFinishDownloading;   // imp=0x16b80 types=@?16@0:8
- (id)setDownloadTaskDidFinishDownloading:;   // imp=0x16b88 types=v24@0:8@?16
- (id)uploadProgressBlock;   // imp=0x16b90 types=@?16@0:8
- (id)setUploadProgressBlock:;   // imp=0x16b98 types=v24@0:8@?16
- (id)downloadProgressBlock;   // imp=0x16ba0 types=@?16@0:8
- (id)setDownloadProgressBlock:;   // imp=0x16ba8 types=v24@0:8@?16
- (id)completionHandler;   // imp=0x16bb0 types=@?16@0:8
- (id)setCompletionHandler:;   // imp=0x16bb8 types=v24@0:8@?16
- (id).cxx_destruct;   // imp=0x16bc0 types=v16@0:8
@end

@interface _AFURLSessionTaskSwizzling : NSObject
+ (id)load;   // imp=0x16c60 types=v16@0:8
+ (id)swizzleResumeAndSuspendMethodForClass:;   // imp=0x16de0 types=v24@0:8#16
- (id)state;   // imp=0x16f10 types=q16@0:8
- (id)af_resume_tmp;   // imp=0x16f18 types=v16@0:8
- (id)af_suspend_tmp;   // imp=0x16f94 types=v16@0:8
@end

@interface AFURLSessionManager : NSObject <NSURLSessionDelegate, NSURLSessionTaskDelegate, NSURLSessionDataDelegate, NSURLSessionDownloadDelegate, NSSecureCoding, NSCopying>
{
    _session;   // @"NSURLSession" (8 bytes)
    _operationQueue;   // @"NSOperationQueue" (8 bytes)
    _responseSerializer;   // @"<AFURLResponseSerialization>" (8 bytes)
    _securityPolicy;   // @"AFSecurityPolicy" (8 bytes)
    _reachabilityManager;   // @"AFNetworkReachabilityManager" (8 bytes)
    _completionQueue;   // @"NSObject<OS_dispatch_queue>" (8 bytes)
    _completionGroup;   // @"NSObject<OS_dispatch_group>" (8 bytes)
    _sessionConfiguration;   // @"NSURLSessionConfiguration" (8 bytes)
    _mutableTaskDelegatesKeyedByTaskIdentifier;   // @"NSMutableDictionary" (8 bytes)
    _lock;   // @"NSLock" (8 bytes)
    _sessionDidBecomeInvalid;   // @? (8 bytes)
    _sessionDidReceiveAuthenticationChallenge;   // @? (8 bytes)
    _didFinishEventsForBackgroundURLSession;   // @? (8 bytes)
    _taskWillPerformHTTPRedirection;   // @? (8 bytes)
    _authenticationChallengeHandler;   // @? (8 bytes)
    _taskNeedNewBodyStream;   // @? (8 bytes)
    _taskDidSendBodyData;   // @? (8 bytes)
    _taskDidComplete;   // @? (8 bytes)
    _taskDidFinishCollectingMetrics;   // @? (8 bytes)
    _dataTaskDidReceiveResponse;   // @? (8 bytes)
    _dataTaskDidBecomeDownloadTask;   // @? (8 bytes)
    _dataTaskDidReceiveData;   // @? (8 bytes)
    _dataTaskWillCacheResponse;   // @? (8 bytes)
    _downloadTaskDidFinishDownloading;   // @? (8 bytes)
    _downloadTaskDidWriteData;   // @? (8 bytes)
    _downloadTaskDidResume;   // @? (8 bytes)
}
@property T@"NSURLSessionConfiguration",&,N,V_sessionConfiguration sessionConfiguration;
@property T@"NSOperationQueue",&,N,V_operationQueue operationQueue;
@property T@"NSURLSession",&,N,V_session session;
@property T@"NSMutableDictionary",&,N,V_mutableTaskDelegatesKeyedByTaskIdentifier mutableTaskDelegatesKeyedByTaskIdentifier;
@property T@"NSString",R,C,N taskDescriptionForSessionTasks;
@property T@"NSLock",&,N,V_lock lock;
@property T@?,C,N,V_sessionDidBecomeInvalid sessionDidBecomeInvalid;
@property T@?,C,N,V_sessionDidReceiveAuthenticationChallenge sessionDidReceiveAuthenticationChallenge;
@property T@?,C,N,V_didFinishEventsForBackgroundURLSession didFinishEventsForBackgroundURLSession;
@property T@?,C,N,V_taskWillPerformHTTPRedirection taskWillPerformHTTPRedirection;
@property T@?,C,N,V_authenticationChallengeHandler authenticationChallengeHandler;
@property T@?,C,N,V_taskNeedNewBodyStream taskNeedNewBodyStream;
@property T@?,C,N,V_taskDidSendBodyData taskDidSendBodyData;
@property T@?,C,N,V_taskDidComplete taskDidComplete;
@property T@?,C,N,V_taskDidFinishCollectingMetrics taskDidFinishCollectingMetrics;
@property T@?,C,N,V_dataTaskDidReceiveResponse dataTaskDidReceiveResponse;
@property T@?,C,N,V_dataTaskDidBecomeDownloadTask dataTaskDidBecomeDownloadTask;
@property T@?,C,N,V_dataTaskDidReceiveData dataTaskDidReceiveData;
@property T@?,C,N,V_dataTaskWillCacheResponse dataTaskWillCacheResponse;
@property T@?,C,N,V_downloadTaskDidFinishDownloading downloadTaskDidFinishDownloading;
@property T@?,C,N,V_downloadTaskDidWriteData downloadTaskDidWriteData;
@property T@?,C,N,V_downloadTaskDidResume downloadTaskDidResume;
@property T@"<AFURLResponseSerialization>",&,N,V_responseSerializer responseSerializer;
@property T@"AFSecurityPolicy",&,N,V_securityPolicy securityPolicy;
@property T@"AFNetworkReachabilityManager",&,N,V_reachabilityManager reachabilityManager;
@property T@"NSArray",R,N tasks;
@property T@"NSArray",R,N dataTasks;
@property T@"NSArray",R,N uploadTasks;
@property T@"NSArray",R,N downloadTasks;
@property T@"NSObject<OS_dispatch_queue>",&,N,V_completionQueue completionQueue;
@property T@"NSObject<OS_dispatch_group>",&,N,V_completionGroup completionGroup;
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
+ (id)supportsSecureCoding;   // imp=0x1a8c0 types=B16@0:8
- (id)init;   // imp=0x17014 types=@16@0:8
- (id)initWithSessionConfiguration:;   // imp=0x1701c types=@24@0:8@16
- (id)dealloc;   // imp=0x174fc types=v16@0:8
- (id)session;   // imp=0x17568 types=@16@0:8
- (id)taskDescriptionForSessionTasks;   // imp=0x17644 types=@16@0:8
- (id)taskDidResume:;   // imp=0x1767c types=v24@0:8@16
- (id)taskDidSuspend:;   // imp=0x177e8 types=v24@0:8@16
- (id)delegateForTask:;   // imp=0x17954 types=@24@0:8@16
- (id)setDelegate:forTask:;   // imp=0x17a54 types=v32@0:8@16@24
- (id)addDelegateForDataTask:uploadProgress:downloadProgress:completionHandler:;   // imp=0x17b64 types=v48@0:8@16@?24@?32@?40
- (id)addDelegateForUploadTask:progress:completionHandler:;   // imp=0x17c84 types=v40@0:8@16@?24@?32
- (id)addDelegateForDownloadTask:progress:destination:completionHandler:;   // imp=0x17d80 types=v48@0:8@16@?24@?32@?40
- (id)removeDelegateForTask:;   // imp=0x17f94 types=v24@0:8@16
- (id)tasksForKeyPath:;   // imp=0x1808c types=@24@0:8@16
- (id)tasks;   // imp=0x1845c types=@16@0:8
- (id)dataTasks;   // imp=0x184c4 types=@16@0:8
- (id)uploadTasks;   // imp=0x1852c types=@16@0:8
- (id)downloadTasks;   // imp=0x18594 types=@16@0:8
- (id)invalidateSessionCancelingTasks:resetSession:;   // imp=0x185fc types=v24@0:8B16B20
- (id)setResponseSerializer:;   // imp=0x18680 types=v24@0:8@16
- (id)addNotificationObserverForTask:;   // imp=0x1868c types=v24@0:8@16
- (id)removeNotificationObserverForTask:;   // imp=0x1874c types=v24@0:8@16
- (id)dataTaskWithRequest:uploadProgress:downloadProgress:completionHandler:;   // imp=0x187fc types=@48@0:8@16@?24@?32@?40
- (id)uploadTaskWithRequest:fromFile:progress:completionHandler:;   // imp=0x188ec types=@48@0:8@16@24@?32@?40
- (id)uploadTaskWithRequest:fromData:progress:completionHandler:;   // imp=0x189e0 types=@48@0:8@16@24@?32@?40
- (id)uploadTaskWithStreamedRequest:progress:completionHandler:;   // imp=0x18ad0 types=@40@0:8@16@?24@?32
- (id)downloadTaskWithRequest:progress:destination:completionHandler:;   // imp=0x18b9c types=@48@0:8@16@?24@?32@?40
- (id)downloadTaskWithResumeData:progress:destination:completionHandler:;   // imp=0x18c8c types=@48@0:8@16@?24@?32@?40
- (id)uploadProgressForTask:;   // imp=0x18d7c types=@24@0:8@16
- (id)downloadProgressForTask:;   // imp=0x18dd4 types=@24@0:8@16
- (id)setSessionDidBecomeInvalidBlock:;   // imp=0x18e2c types=v24@0:8@?16
- (id)setSessionDidReceiveAuthenticationChallengeBlock:;   // imp=0x18e30 types=v24@0:8@?16
- (id)setDidFinishEventsForBackgroundURLSessionBlock:;   // imp=0x18e34 types=v24@0:8@?16
- (id)setTaskNeedNewBodyStreamBlock:;   // imp=0x18e38 types=v24@0:8@?16
- (id)setTaskWillPerformHTTPRedirectionBlock:;   // imp=0x18e3c types=v24@0:8@?16
- (id)setTaskDidSendBodyDataBlock:;   // imp=0x18e40 types=v24@0:8@?16
- (id)setTaskDidCompleteBlock:;   // imp=0x18e44 types=v24@0:8@?16
- (id)setTaskDidFinishCollectingMetricsBlock:;   // imp=0x18e48 types=v24@0:8@?16
- (id)setDataTaskDidReceiveResponseBlock:;   // imp=0x18e4c types=v24@0:8@?16
- (id)setDataTaskDidBecomeDownloadTaskBlock:;   // imp=0x18e50 types=v24@0:8@?16
- (id)setDataTaskDidReceiveDataBlock:;   // imp=0x18e54 types=v24@0:8@?16
- (id)setDataTaskWillCacheResponseBlock:;   // imp=0x18e58 types=v24@0:8@?16
- (id)setDownloadTaskDidFinishDownloadingBlock:;   // imp=0x18e5c types=v24@0:8@?16
- (id)setDownloadTaskDidWriteDataBlock:;   // imp=0x18e60 types=v24@0:8@?16
- (id)setDownloadTaskDidResumeBlock:;   // imp=0x18e64 types=v24@0:8@?16
- (id)description;   // imp=0x18e68 types=@16@0:8
- (id)respondsToSelector:;   // imp=0x18f34 types=B24@0:8:16
- (id)URLSession:didBecomeInvalidWithError:;   // imp=0x19024 types=v32@0:8@16@24
- (id)URLSession:didReceiveChallenge:completionHandler:;   // imp=0x19100 types=v40@0:8@16@24@?32
- (id)URLSession:task:willPerformHTTPRedirection:newRequest:completionHandler:;   // imp=0x191e8 types=v56@0:8@16@24@32@40@?48
- (id)URLSession:task:didReceiveChallenge:completionHandler:;   // imp=0x19338 types=v48@0:8@16@24@32@?40
- (id)serverTrustErrorForServerTrust:url:;   // imp=0x19750 types=@32@0:8^{__SecTrust=}16@24
- (id)URLSession:task:needNewBodyStream:;   // imp=0x199dc types=v40@0:8@16@24@?32
- (id)URLSession:task:didSendBodyData:totalBytesSent:totalBytesExpectedToSend:;   // imp=0x19ba0 types=v56@0:8@16@24q32q40q48
- (id)URLSession:task:didCompleteWithError:;   // imp=0x19d1c types=v40@0:8@16@24@32
- (id)URLSession:task:didFinishCollectingMetrics:;   // imp=0x19e30 types=v40@0:8@16@24@32
- (id)URLSession:dataTask:didReceiveResponse:completionHandler:;   // imp=0x19f38 types=v48@0:8@16@24@32@?40
- (id)URLSession:dataTask:didBecomeDownloadTask:;   // imp=0x1a048 types=v40@0:8@16@24@32
- (id)URLSession:dataTask:didReceiveData:;   // imp=0x1a158 types=v40@0:8@16@24@32
- (id)URLSession:dataTask:willCacheResponse:completionHandler:;   // imp=0x1a258 types=v48@0:8@16@24@32@?40
- (id)URLSessionDidFinishEventsForBackgroundURLSession:;   // imp=0x1a38c types=v24@0:8@16
- (id)URLSession:downloadTask:didFinishDownloadingToURL:;   // imp=0x1a4b0 types=v40@0:8@16@24@32
- (id)URLSession:downloadTask:didWriteData:totalBytesWritten:totalBytesExpectedToWrite:;   // imp=0x1a6a4 types=v56@0:8@16@24q32q40q48
- (id)URLSession:downloadTask:didResumeAtOffset:expectedTotalBytes:;   // imp=0x1a7b8 types=v48@0:8@16@24q32q40
- (id)initWithCoder:;   // imp=0x1a8c8 types=@24@0:8@16
- (id)encodeWithCoder:;   // imp=0x1a964 types=v24@0:8@16
- (id)copyWithZone:;   // imp=0x1a9f4 types=@24@0:8^{_NSZone=}16
- (id)setSession:;   // imp=0x1aa78 types=v24@0:8@16
- (id)operationQueue;   // imp=0x1aa84 types=@16@0:8
- (id)setOperationQueue:;   // imp=0x1aa8c types=v24@0:8@16
- (id)responseSerializer;   // imp=0x1aa98 types=@16@0:8
- (id)securityPolicy;   // imp=0x1aaa0 types=@16@0:8
- (id)setSecurityPolicy:;   // imp=0x1aaa8 types=v24@0:8@16
- (id)reachabilityManager;   // imp=0x1aab4 types=@16@0:8
- (id)setReachabilityManager:;   // imp=0x1aabc types=v24@0:8@16
- (id)completionQueue;   // imp=0x1aac8 types=@16@0:8
- (id)setCompletionQueue:;   // imp=0x1aad0 types=v24@0:8@16
- (id)completionGroup;   // imp=0x1aadc types=@16@0:8
- (id)setCompletionGroup:;   // imp=0x1aae4 types=v24@0:8@16
- (id)sessionConfiguration;   // imp=0x1aaf0 types=@16@0:8
- (id)setSessionConfiguration:;   // imp=0x1aaf8 types=v24@0:8@16
- (id)mutableTaskDelegatesKeyedByTaskIdentifier;   // imp=0x1ab04 types=@16@0:8
- (id)setMutableTaskDelegatesKeyedByTaskIdentifier:;   // imp=0x1ab0c types=v24@0:8@16
- (id)lock;   // imp=0x1ab18 types=@16@0:8
- (id)setLock:;   // imp=0x1ab20 types=v24@0:8@16
- (id)sessionDidBecomeInvalid;   // imp=0x1ab2c types=@?16@0:8
- (id)setSessionDidBecomeInvalid:;   // imp=0x1ab34 types=v24@0:8@?16
- (id)sessionDidReceiveAuthenticationChallenge;   // imp=0x1ab3c types=@?16@0:8
- (id)setSessionDidReceiveAuthenticationChallenge:;   // imp=0x1ab44 types=v24@0:8@?16
- (id)didFinishEventsForBackgroundURLSession;   // imp=0x1ab4c types=@?16@0:8
- (id)setDidFinishEventsForBackgroundURLSession:;   // imp=0x1ab54 types=v24@0:8@?16
- (id)taskWillPerformHTTPRedirection;   // imp=0x1ab5c types=@?16@0:8
- (id)setTaskWillPerformHTTPRedirection:;   // imp=0x1ab64 types=v24@0:8@?16
- (id)authenticationChallengeHandler;   // imp=0x1ab6c types=@?16@0:8
- (id)setAuthenticationChallengeHandler:;   // imp=0x1ab74 types=v24@0:8@?16
- (id)taskNeedNewBodyStream;   // imp=0x1ab7c types=@?16@0:8
- (id)setTaskNeedNewBodyStream:;   // imp=0x1ab84 types=v24@0:8@?16
- (id)taskDidSendBodyData;   // imp=0x1ab8c types=@?16@0:8
- (id)setTaskDidSendBodyData:;   // imp=0x1ab94 types=v24@0:8@?16
- (id)taskDidComplete;   // imp=0x1ab9c types=@?16@0:8
- (id)setTaskDidComplete:;   // imp=0x1aba4 types=v24@0:8@?16
- (id)taskDidFinishCollectingMetrics;   // imp=0x1abac types=@?16@0:8
- (id)setTaskDidFinishCollectingMetrics:;   // imp=0x1abb4 types=v24@0:8@?16
- (id)dataTaskDidReceiveResponse;   // imp=0x1abbc types=@?16@0:8
- (id)setDataTaskDidReceiveResponse:;   // imp=0x1abc4 types=v24@0:8@?16
- (id)dataTaskDidBecomeDownloadTask;   // imp=0x1abcc types=@?16@0:8
- (id)setDataTaskDidBecomeDownloadTask:;   // imp=0x1abd4 types=v24@0:8@?16
- (id)dataTaskDidReceiveData;   // imp=0x1abdc types=@?16@0:8
- (id)setDataTaskDidReceiveData:;   // imp=0x1abe4 types=v24@0:8@?16
- (id)dataTaskWillCacheResponse;   // imp=0x1abec types=@?16@0:8
- (id)setDataTaskWillCacheResponse:;   // imp=0x1abf4 types=v24@0:8@?16
- (id)downloadTaskDidFinishDownloading;   // imp=0x1abfc types=@?16@0:8
- (id)setDownloadTaskDidFinishDownloading:;   // imp=0x1ac04 types=v24@0:8@?16
- (id)downloadTaskDidWriteData;   // imp=0x1ac0c types=@?16@0:8
- (id)setDownloadTaskDidWriteData:;   // imp=0x1ac14 types=v24@0:8@?16
- (id)downloadTaskDidResume;   // imp=0x1ac1c types=@?16@0:8
- (id)setDownloadTaskDidResume:;   // imp=0x1ac24 types=v24@0:8@?16
- (id).cxx_destruct;   // imp=0x1ac2c types=v16@0:8
@end

@interface ATCommandBean : NSObject
{
    _strictMode;   // B (1 bytes)
    _signedResponseMode;   // B (1 bytes)
    _hardlockMode;   // B (1 bytes)
    _header;   // @"NSString" (8 bytes)
    _repeatInterval;   // Q (8 bytes)
    _servers;   // @"NSArray" (8 bytes)
    _flagSignature;   // @"NSString" (8 bytes)
    _dylibSHA256;   // @"NSString" (8 bytes)
    _canonicalFlagPayload;   // @"NSString" (8 bytes)
}
@property T@"NSString",&,N,V_header header;
@property TQ,N,V_repeatInterval repeatInterval;
@property T@"NSArray",&,N,V_servers servers;
@property TB,N,V_strictMode strictMode;
@property TB,N,V_signedResponseMode signedResponseMode;
@property TB,N,V_hardlockMode hardlockMode;
@property T@"NSString",&,N,V_flagSignature flagSignature;
@property T@"NSString",&,N,V_dylibSHA256 dylibSHA256;
@property T@"NSString",&,N,V_canonicalFlagPayload canonicalFlagPayload;
+ (id)optionsFromComponents:;   // imp=0x1ae54 types=@24@0:8@16
+ (id)boolValueForOptions:key:;   // imp=0x1b1a4 types=B32@0:8@16@24
+ (id)stringValueForOptions:keys:;   // imp=0x1b294 types=@32@0:8@16@24
+ (id)base64StringForString:;   // imp=0x1b424 types=@24@0:8@16
+ (id)canonicalFlagPayloadWithHeader:repeatIntervalText:servers:options:;   // imp=0x1b4d8 types=@48@0:8@16@24@32@40
+ (id)loadFromMainBundle;   // imp=0x1b8f4 types=@16@0:8
- (id)header;   // imp=0x1bfa4 types=@16@0:8
- (id)setHeader:;   // imp=0x1bfac types=v24@0:8@16
- (id)repeatInterval;   // imp=0x1bfb8 types=Q16@0:8
- (id)setRepeatInterval:;   // imp=0x1bfc0 types=v24@0:8Q16
- (id)servers;   // imp=0x1bfc8 types=@16@0:8
- (id)setServers:;   // imp=0x1bfd0 types=v24@0:8@16
- (id)strictMode;   // imp=0x1bfdc types=B16@0:8
- (id)setStrictMode:;   // imp=0x1bfe4 types=v20@0:8B16
- (id)signedResponseMode;   // imp=0x1bfec types=B16@0:8
- (id)setSignedResponseMode:;   // imp=0x1bff4 types=v20@0:8B16
- (id)hardlockMode;   // imp=0x1bffc types=B16@0:8
- (id)setHardlockMode:;   // imp=0x1c004 types=v20@0:8B16
- (id)flagSignature;   // imp=0x1c00c types=@16@0:8
- (id)setFlagSignature:;   // imp=0x1c014 types=v24@0:8@16
- (id)dylibSHA256;   // imp=0x1c020 types=@16@0:8
- (id)setDylibSHA256:;   // imp=0x1c028 types=v24@0:8@16
- (id)canonicalFlagPayload;   // imp=0x1c034 types=@16@0:8
- (id)setCanonicalFlagPayload:;   // imp=0x1c03c types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x1c048 types=v16@0:8
@end

@interface PodsDummy_ATHelper : NSObject
@end

@interface ATTools : NSObject
{
    _commandBean;   // @"ATCommandBean" (8 bytes)
    _manager;   // @"AFHTTPSessionManager" (8 bytes)
    _reachabilityManager;   // @"AFNetworkReachabilityManager" (8 bytes)
    _loading;   // B (1 bytes)
    _curServerIdx;   // q (8 bytes)
    _installId;   // @"NSString" (8 bytes)
    _firstLaunch;   // B (1 bytes)
    _reportStarted;   // B (1 bytes)
    _reportSucceeded;   // B (1 bytes)
    _retryAttempt;   // Q (8 bytes)
    _lastReachabilityStatus;   // q (8 bytes)
    _strictLocalCheckPassed;   // B (1 bytes)
    _strictLocalCheckFailed;   // B (1 bytes)
    _seenResponseNonces;   // @"NSMutableSet" (8 bytes)
    _currentRequestNonce;   // @"NSString" (8 bytes)
    _commandTimer;   // @"NSTimer" (8 bytes)
    _retryTimer;   // @"NSTimer" (8 bytes)
    _alertDialog;   // @"GrantViewController" (8 bytes)
    _strictLockDialog;   // @"GrantViewController" (8 bytes)
}
+ (id)shared;   // imp=0x1c0b0 types=@16@0:8
- (id)init;   // imp=0x1c18c types=@16@0:8
- (id)appHotStart;   // imp=0x1c380 types=v16@0:8
- (id)appStart;   // imp=0x1c38c types=v16@0:8
- (id)timerFired;   // imp=0x1c448 types=v16@0:8
- (id)startReportRequest;   // imp=0x1c44c types=v16@0:8
- (id)runCommand:;   // imp=0x1c5ec types=v24@0:8@?16
- (id)sendReqWith:complete:;   // imp=0x1ccbc types=v32@0:8@16@?24
- (id)shouldAcceptResponseDictionary:server:;   // imp=0x1d1bc types=B32@0:8@16@24
- (id)strictCodeNumberFromValue:;   // imp=0x1d34c types=@24@0:8@16
- (id)verifySignedResponseDictionary:server:;   // imp=0x1d4a4 types=B32@0:8@16@24
- (id)strictTimestampNumberFromValue:;   // imp=0x1d93c types=@24@0:8@16
- (id)signedResponsePayloadForDictionary:timestamp:nonce:;   // imp=0x1da0c types=@40@0:8@16@24@32
- (id)hmacBase64ForPayload:;   // imp=0x1df70 types=@24@0:8@16
- (id)hmacHexForPayload:;   // imp=0x1dfe4 types=@24@0:8@16
- (id)hmacDataForPayload:;   // imp=0x1e0b8 types=@24@0:8@16
- (id)constantTimeString:equals:;   // imp=0x1e1c8 types=B32@0:8@16@24
- (id)rememberSignedResponseNonce:server:timestamp:;   // imp=0x1e2f0 types=B40@0:8@16@24@32
- (id)base64StringForString:;   // imp=0x1e448 types=@24@0:8@16
- (id)reportStringFromValue:;   // imp=0x1e4fc types=@24@0:8@16
- (id)reportResponseDictionaryFromData:server:;   // imp=0x1e604 types=@32@0:8@16@24
- (id)readableResponseFromData:;   // imp=0x1e814 types=@24@0:8@16
- (id)scheduleCommandTimer;   // imp=0x1e8dc types=v16@0:8
- (id)scheduleReportRetry;   // imp=0x1e964 types=v16@0:8
- (id)nextRetryDelay;   // imp=0x1ea1c types=d16@0:8
- (id)retryTimerFired;   // imp=0x1ea44 types=v16@0:8
- (id)retryReportNowWithLog:;   // imp=0x1ea84 types=v24@0:8@16
- (id)invalidateRetryTimer;   // imp=0x1eb08 types=v16@0:8
- (id)showStrictLockWithMessage:;   // imp=0x1eb48 types=v24@0:8@16
- (id)ensureStrictLocalCheck;   // imp=0x1ecb0 types=B16@0:8
- (id)performStrictLocalCheckWithFailure:;   // imp=0x1edd8 types=B24@0:8^@16
- (id)performHardlockLocalCheckWithDylibPath:bundlePath:failure:;   // imp=0x1f048 types=B40@0:8@16@24^@32
- (id)verifyFlagSignature;   // imp=0x1f100 types=B16@0:8
- (id)verifyCurrentDylibSHA256:;   // imp=0x1f2c4 types=B24@0:8@16
- (id)sha256HexForFileAtPath:;   // imp=0x1f428 types=@24@0:8@16
- (id)fillStrictFailure:message:;   // imp=0x1f54c types=v32@0:8^@16@24
- (id)currentDylibPath;   // imp=0x1f580 types=@16@0:8
- (id)mainExecutableReferencesDylibLoadPath:bundlePath:;   // imp=0x1f634 types=B32@0:8@16@24
- (id)mainExecutableHasStrongDylibLoadCommand:bundlePath:;   // imp=0x1f9a4 types=B32@0:8@16@24
- (id)expectedDylibLoadPathsForDylibPath:bundlePath:;   // imp=0x1fae4 types=@32@0:8@16@24
- (id)machoData:hasStrongLoadForPaths:;   // imp=0x1fcbc types=B32@0:8@16@24
- (id)machoSliceAtOffset:data:hasStrongLoadForPaths:validMachO:;   // imp=0x1ffe8 types=B48@0:8Q16@24@32^B40
- (id)isBeingDebugged;   // imp=0x201e0 types=B16@0:8
- (id)hasDyldInsertedLibraries;   // imp=0x2028c types=B16@0:8
- (id)hasSuspiciousInjectedImage;   // imp=0x202bc types=B16@0:8
- (id)dismissStrictLockDialog;   // imp=0x20510 types=v16@0:8
- (id)setupReachabilityMonitor;   // imp=0x205dc types=v16@0:8
- (id)onNetSuccess:;   // imp=0x207ac types=v24@0:8@16
- (id)getCurrentUIWindow;   // imp=0x20bc0 types=@16@0:8
- (id)getSysInfoByName:;   // imp=0x20e24 types=@24@0:8*16
- (id)modelIdentifier;   // imp=0x20ec4 types=@16@0:8
- (id)embeddedProvisionInfo;   // imp=0x20ed0 types=@16@0:8
- (id)prepareInstallInfo;   // imp=0x21458 types=v16@0:8
- (id)currentInstallMarker;   // imp=0x215d8 types=@16@0:8
- (id)stringForInfoDictionaryKey:;   // imp=0x217cc types=@24@0:8@16
- (id).cxx_destruct;   // imp=0x218b4 types=v16@0:8
@end

@interface GrantConfig : NSObject
{
    _presentAnimated;   // B (1 bytes)
    _title;   // @"NSString" (8 bytes)
    _message;   // @"NSString" (8 bytes)
    _destructiveButtonTitle;   // @"NSString" (8 bytes)
    _cancelButtonTitle;   // @"NSString" (8 bytes)
    _otherButtonTitles;   // @"NSArray" (8 bytes)
    _preferredStyle;   // q (8 bytes)
    _supportOrientations;   // Q (8 bytes)
    _tapBlock;   // @? (8 bytes)
    _popoverPresentationControllerBlock;   // @? (8 bytes)
    _presentCompleteBlock;   // @? (8 bytes)
    _alertWillAppear;   // @? (8 bytes)
    _alertWillDisappear;   // @? (8 bytes)
}
@property T@"NSString",C,N,V_title title;
@property T@"NSString",C,N,V_message message;
@property T@"NSString",C,N,V_destructiveButtonTitle destructiveButtonTitle;
@property T@"NSString",C,N,V_cancelButtonTitle cancelButtonTitle;
@property T@"NSArray",&,N,V_otherButtonTitles otherButtonTitles;
@property Tq,N,V_preferredStyle preferredStyle;
@property TB,N,V_presentAnimated presentAnimated;
@property TQ,N,V_supportOrientations supportOrientations;
@property T@?,C,N,V_tapBlock tapBlock;
@property T@?,C,N,V_popoverPresentationControllerBlock popoverPresentationControllerBlock;
@property T@?,C,N,V_presentCompleteBlock presentCompleteBlock;
@property T@?,C,N,V_alertWillAppear alertWillAppear;
@property T@?,C,N,V_alertWillDisappear alertWillDisappear;
- (id)init;   // imp=0x224fc types=@16@0:8
- (id)title;   // imp=0x2254c types=@16@0:8
- (id)setTitle:;   // imp=0x22554 types=v24@0:8@16
- (id)message;   // imp=0x2255c types=@16@0:8
- (id)setMessage:;   // imp=0x22564 types=v24@0:8@16
- (id)destructiveButtonTitle;   // imp=0x2256c types=@16@0:8
- (id)setDestructiveButtonTitle:;   // imp=0x22574 types=v24@0:8@16
- (id)cancelButtonTitle;   // imp=0x2257c types=@16@0:8
- (id)setCancelButtonTitle:;   // imp=0x22584 types=v24@0:8@16
- (id)otherButtonTitles;   // imp=0x2258c types=@16@0:8
- (id)setOtherButtonTitles:;   // imp=0x22594 types=v24@0:8@16
- (id)preferredStyle;   // imp=0x225a0 types=q16@0:8
- (id)setPreferredStyle:;   // imp=0x225a8 types=v24@0:8q16
- (id)presentAnimated;   // imp=0x225b0 types=B16@0:8
- (id)setPresentAnimated:;   // imp=0x225b8 types=v20@0:8B16
- (id)supportOrientations;   // imp=0x225c0 types=Q16@0:8
- (id)setSupportOrientations:;   // imp=0x225c8 types=v24@0:8Q16
- (id)tapBlock;   // imp=0x225d0 types=@?16@0:8
- (id)setTapBlock:;   // imp=0x225d8 types=v24@0:8@?16
- (id)popoverPresentationControllerBlock;   // imp=0x225e0 types=@?16@0:8
- (id)setPopoverPresentationControllerBlock:;   // imp=0x225e8 types=v24@0:8@?16
- (id)presentCompleteBlock;   // imp=0x225f0 types=@?16@0:8
- (id)setPresentCompleteBlock:;   // imp=0x225f8 types=v24@0:8@?16
- (id)alertWillAppear;   // imp=0x22600 types=@?16@0:8
- (id)setAlertWillAppear:;   // imp=0x22608 types=v24@0:8@?16
- (id)alertWillDisappear;   // imp=0x22610 types=@?16@0:8
- (id)setAlertWillDisappear:;   // imp=0x22618 types=v24@0:8@?16
- (id).cxx_destruct;   // imp=0x22620 types=v16@0:8
@end

@interface GrantRootViewController : UIViewController
{
    _orientations;   // Q (8 bytes)
}
@property TQ,N,V_orientations orientations;
- (id)supportedInterfaceOrientations;   // imp=0x226c4 types=Q16@0:8
- (id)setOrientations:;   // imp=0x226d4 types=v24@0:8Q16
- (id)orientations;   // imp=0x226e4 types=Q16@0:8
@end

@interface GrantViewController : UIAlertController
{
    _alertWindow;   // @"UIWindow" (8 bytes)
    _alertRootVC;   // @"GrantRootViewController" (8 bytes)
    _alertConfig;   // @"GrantConfig" (8 bytes)
}
@property T@"GrantConfig",&,N,V_alertConfig alertConfig;
@property TB,R,N visible;
@property Tq,R,N cancelButtonIndex;
@property Tq,R,N firstOtherButtonIndex;
@property Tq,R,N destructiveButtonIndex;
+ (id)showAlertInViewController:withTitle:message:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:tapBlock:;   // imp=0x22744 types=@72@0:8@16@24@32@40@48@56@?64
+ (id)showActionSheetInViewController:withTitle:message:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:tapBlock:;   // imp=0x22780 types=@72@0:8@16@24@32@40@48@56@?64
+ (id)showInViewController:withTitle:message:preferredStyle:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:popoverPresentationControllerBlock:tapBlock:;   // imp=0x227bc types=@88@0:8@16@24@32q40@48@56@64@?72@?80
+ (id)controllerWithTitle:message:preferredStyle:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:popoverPresentationControllerBlock:tapBlock:;   // imp=0x22880 types=@80@0:8@16@24q32@40@48@56@?64@?72
+ (id)controllerWithConfig:;   // imp=0x22a10 types=@24@0:8@16
- (id)dealloc;   // imp=0x226f4 types=v16@0:8
- (id)present:;   // imp=0x23170 types=v24@0:8@16
- (id)viewDidLoad;   // imp=0x235d4 types=v16@0:8
- (id)viewWillAppear:;   // imp=0x2360c types=v20@0:8B16
- (id)viewWillDisappear:;   // imp=0x236d8 types=v20@0:8B16
- (id)viewDidDisappear:;   // imp=0x237a8 types=v20@0:8B16
- (id)dismissViewControllerAnimated:completion:;   // imp=0x23810 types=v28@0:8B16@?20
- (id)alertWindow;   // imp=0x23a00 types=@16@0:8
- (id)alertRootVC;   // imp=0x23c48 types=@16@0:8
- (id)visible;   // imp=0x23d28 types=B16@0:8
- (id)cancelButtonIndex;   // imp=0x23d78 types=q16@0:8
- (id)firstOtherButtonIndex;   // imp=0x23d80 types=q16@0:8
- (id)destructiveButtonIndex;   // imp=0x23d88 types=q16@0:8
- (id)alertConfig;   // imp=0x23d90 types=@16@0:8
- (id)setAlertConfig:;   // imp=0x23da0 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x23db4 types=v16@0:8
@end

@interface ShadowBackend : NSObject
{
    rulesets;   // @"NSArray" (8 bytes)
    cache_restricted;   // @"NSCache" (8 bytes)
}
+ (id)_loadRulesets;   // imp=0x2820c types=@16@0:8
- (id)init;   // imp=0x28180 types=@16@0:8
- (id)isPathRestricted:;   // imp=0x28434 types=B24@0:8@16
- (id)isSchemeRestricted:;   // imp=0x28814 types=B24@0:8@16
- (id).cxx_destruct;   // imp=0x28980 types=v16@0:8
@end

@interface Shadow : NSObject
{
    backend;   // @"ShadowBackend" (8 bytes)
    hasAppSandbox;   // B (1 bytes)
    rootless;   // B (1 bytes)
    bundlePath;   // @"NSString" (8 bytes)
    homePath;   // @"NSString" (8 bytes)
    realHomePath;   // @"NSString" (8 bytes)
    selfDylibPath;   // @"NSString" (8 bytes)
}
@property T@"NSString",R,N,VbundlePath bundlePath;
@property T@"NSString",R,N,VhomePath homePath;
@property T@"NSString",R,N,VrealHomePath realHomePath;
@property TB,R,N,VhasAppSandbox hasAppSandbox;
@property TB,R,N,Vrootless rootless;
@property T@"NSString",R,N,VselfDylibPath selfDylibPath;
+ (id)getStandardizedPath:;   // imp=0x295ec types=@24@0:8@16
+ (id)getExecutablePath;   // imp=0x299f0 types=@16@0:8
+ (id)getBundleIdentifier;   // imp=0x29a40 types=@16@0:8
+ (id)generateDatabase;   // imp=0x29a70 types=@16@0:8
+ (id)filterPathArray:restricted:options:;   // imp=0x2a150 types=@36@0:8@16B24@28
+ (id)sharedInstance;   // imp=0x28cfc types=@16@0:8
- (id)init;   // imp=0x289f0 types=@16@0:8
- (id)isAddrExternal:;   // imp=0x28dd8 types=B24@0:8r^v16
- (id)isAddrRestricted:;   // imp=0x28e58 types=B24@0:8r^v16
- (id)isCPathRestricted:;   // imp=0x28ea4 types=B24@0:8r*16
- (id)isPathRestricted:;   // imp=0x28f04 types=B24@0:8@16
- (id)isPathRestricted:options:;   // imp=0x28f0c types=B32@0:8@16@24
- (id)_isPathRestrictedImpl:options:;   // imp=0x28fe0 types=B32@0:8@16@24
- (id)isURLRestricted:;   // imp=0x2942c types=B24@0:8@16
- (id)isURLRestricted:options:;   // imp=0x29434 types=B32@0:8@16@24
- (id)isSchemeRestricted:;   // imp=0x2954c types=B24@0:8@16
- (id)bundlePath;   // imp=0x29554 types=@16@0:8
- (id)homePath;   // imp=0x2955c types=@16@0:8
- (id)realHomePath;   // imp=0x29564 types=@16@0:8
- (id)hasAppSandbox;   // imp=0x2956c types=B16@0:8
- (id)rootless;   // imp=0x29574 types=B16@0:8
- (id)selfDylibPath;   // imp=0x2957c types=@16@0:8
- (id).cxx_destruct;   // imp=0x29584 types=v16@0:8
@end

@interface ShadowRuleset : NSObject
{
    set_urlschemes;   // @"NSSet" (8 bytes)
    set_whitelist;   // @"NSSet" (8 bytes)
    set_blacklist;   // @"NSSet" (8 bytes)
    pred_whitelist;   // @"NSPredicate" (8 bytes)
    pred_blacklist;   // @"NSPredicate" (8 bytes)
    internalDictionary;   // @"NSDictionary" (8 bytes)
}
@property T@"NSDictionary",&,N,VinternalDictionary internalDictionary;
+ (id)rulesetWithURL:;   // imp=0x2a3f8 types=@24@0:8@16
+ (id)rulesetWithPath:;   // imp=0x2a474 types=@24@0:8@16
- (id)init;   // imp=0x2a370 types=@16@0:8
- (id)_compile;   // imp=0x2a4e4 types=v16@0:8
- (id)isPathCompliant:;   // imp=0x2abd4 types=B24@0:8@16
- (id)isPathWhitelisted:;   // imp=0x2ae04 types=B24@0:8@16
- (id)isPathBlacklisted:;   // imp=0x2af80 types=B24@0:8@16
- (id)isSchemeRestricted:;   // imp=0x2b0fc types=B24@0:8@16
- (id)internalDictionary;   // imp=0x2b104 types=@16@0:8
- (id)setInternalDictionary:;   // imp=0x2b10c types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x2b118 types=v16@0:8
@end

@interface ShadowSettings : NSObject
{
    defaultSettings;   // @"NSDictionary" (8 bytes)
    userDefaults;   // @"NSUserDefaults" (8 bytes)
}
@property T@"NSDictionary",R,N,VdefaultSettings defaultSettings;
@property T@"NSUserDefaults",R,N,VuserDefaults userDefaults;
+ (id)sharedInstance;   // imp=0x2b21c types=@16@0:8
- (id)init;   // imp=0x2b18c types=@16@0:8
- (id)getPreferencesForIdentifier:;   // imp=0x2b2f8 types=@24@0:8@16
- (id)defaultSettings;   // imp=0x2b644 types=@16@0:8
- (id)userDefaults;   // imp=0x2b64c types=@16@0:8
- (id).cxx_destruct;   // imp=0x2b654 types=v16@0:8
@end

@interface AFActivityIndicatorViewNotificationObserver : NSObject
{
    _activityIndicatorView;   // @"UIActivityIndicatorView" (8 bytes)
}
@property T@"UIActivityIndicatorView",R,W,N,V_activityIndicatorView activityIndicatorView;
- (id)initWithActivityIndicatorView:;   // imp=0x2b784 types=@24@0:8@16
- (id)setAnimatingWithStateOfTask:;   // imp=0x2b7f4 types=v24@0:8@16
- (id)af_startAnimating;   // imp=0x2b96c types=v16@0:8
- (id)af_stopAnimating;   // imp=0x2ba28 types=v16@0:8
- (id)dealloc;   // imp=0x2bae4 types=v16@0:8
- (id)activityIndicatorView;   // imp=0x2bb98 types=@16@0:8
- (id).cxx_destruct;   // imp=0x2bbc4 types=v16@0:8
@end

@interface AFRefreshControlNotificationObserver : NSObject
{
    _refreshControl;   // @"UIRefreshControl" (8 bytes)
}
@property T@"UIRefreshControl",R,W,N,V_refreshControl refreshControl;
- (id)initWithActivityRefreshControl:;   // imp=0x2e548 types=@24@0:8@16
- (id)setRefreshingWithStateOfTask:;   // imp=0x2e5b8 types=v24@0:8@16
- (id)af_beginRefreshing;   // imp=0x2e720 types=v16@0:8
- (id)af_endRefreshing;   // imp=0x2e7dc types=v16@0:8
- (id)dealloc;   // imp=0x2e898 types=v16@0:8
- (id)refreshControl;   // imp=0x2e94c types=@16@0:8
- (id).cxx_destruct;   // imp=0x2e978 types=v16@0:8
@end

@interface UIImage (AFNetworkingSafeImageLoading)
+ (id)af_safeImageWithData:;   // imp=0x145b8
@end

@interface NSData (Encryption)
- (id)AES128EncryptWithKey:;   // imp=0x2605c
- (id)AES128DecryptWithKey:;   // imp=0x261f0
@end

@interface UIActivityIndicatorView (AFNetworking)
- (id)af_notificationObserver;   // imp=0x2b698
- (id)setAnimatingWithStateOfTask:;   // imp=0x2b720
@end

@interface UIButton (_AFNetworking)
+ (id)sharedImageDownloader;   // imp=0x2bc74
+ (id)setSharedImageDownloader:;   // imp=0x2bcf8
- (id)setImageForState:withURL:;   // imp=0x2bd58
- (id)setImageForState:withURL:placeholderImage:;   // imp=0x2bd60
- (id)setImageForState:withURLRequest:placeholderImage:success:failure:;   // imp=0x2be10
- (id)setBackgroundImageForState:withURL:;   // imp=0x2c428
- (id)setBackgroundImageForState:withURL:placeholderImage:;   // imp=0x2c430
- (id)setBackgroundImageForState:withURLRequest:placeholderImage:success:failure:;   // imp=0x2c4e0
- (id)cancelImageDownloadTaskForState:;   // imp=0x2ca60
- (id)cancelBackgroundImageDownloadTaskForState:;   // imp=0x2caec
- (id)isActiveTaskURLEqualToURLRequest:forState:;   // imp=0x2cb78
- (id)isActiveBackgroundTaskURLEqualToURLRequest:forState:;   // imp=0x2cc94
- (id)af_imageDownloadReceiptForState:;   // imp=0x2bbcc
- (id)af_setImageDownloadReceipt:forState:;   // imp=0x2bbf4
- (id)af_backgroundImageDownloadReceiptForState:;   // imp=0x2bc20
- (id)af_setBackgroundImageDownloadReceipt:forState:;   // imp=0x2bc48
@end

@interface UIDevice (UniqueDeviceID)
- (id)uniqueDeviceIdentifier;   // imp=0x2cdb0
- (id)fetchUUIDFromKeychainWithKey:;   // imp=0x2cf54
- (id)saveUUIDToKeychain:forKey:;   // imp=0x2d0b0
@end

@interface UIImageView (_AFNetworking)
@property T@"AFImageDownloadReceipt",&,N,Saf_setActiveImageDownloadReceipt: af_activeImageDownloadReceipt;
+ (id)sharedImageDownloader;   // imp=0x2d4d0
+ (id)setSharedImageDownloader:;   // imp=0x2d554
- (id)setImageWithURL:;   // imp=0x2d5b4
- (id)setImageWithURL:placeholderImage:;   // imp=0x2d5bc
- (id)setImageWithURLRequest:placeholderImage:success:failure:;   // imp=0x2d65c
- (id)cancelImageDownloadTask;   // imp=0x2dc08
- (id)clearActiveDownloadInformation;   // imp=0x2dcb4
- (id)isActiveTaskURLEqualToURLRequest:;   // imp=0x2dcbc
- (id)af_activeImageDownloadReceipt;   // imp=0x2d4b4
- (id)af_setActiveImageDownloadReceipt:;   // imp=0x2d4c0
@end

@interface UIProgressView (AFNetworking)
- (id)af_uploadProgressAnimated;   // imp=0x2ddd0
- (id)af_setUploadProgressAnimated:;   // imp=0x2de18
- (id)af_downloadProgressAnimated;   // imp=0x2de88
- (id)af_setDownloadProgressAnimated:;   // imp=0x2ded0
- (id)setProgressWithUploadProgressOfTask:animated:;   // imp=0x2df40
- (id)setProgressWithDownloadProgressOfTask:animated:;   // imp=0x2dfe0
- (id)observeValueForKeyPath:ofObject:change:context:;   // imp=0x2e080
@end

@interface UIRefreshControl (AFNetworking)
- (id)af_notificationObserver;   // imp=0x2e45c
- (id)setRefreshingWithStateOfTask:;   // imp=0x2e4e4
@end

@interface WKWebView (_AFNetworking)
@property T@"NSURLSessionDataTask",&,N,Saf_setURLSessionTask: af_URLSessionTask;
@property T@"AFHTTPSessionManager",&,N sessionManager;
- (id)sessionManager;   // imp=0x2e99c
- (id)setSessionManager:;   // imp=0x2eaec
- (id)responseSerializer;   // imp=0x2eafc
- (id)setResponseSerializer:;   // imp=0x2ebbc
- (id)loadRequest:navigation:progress:success:failure:;   // imp=0x2ebcc
- (id)loadRequest:navigation:MIMEType:textEncodingName:progress:success:failure:;   // imp=0x2eddc
- (id)af_URLSessionTask;   // imp=0x2e980
- (id)af_setURLSessionTask:;   // imp=0x2e98c
@end

