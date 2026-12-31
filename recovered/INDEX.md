# recovered/INDEX.md — 样本 ObjC 源码结构还原索引

来源：`tools/objc_dump.py` 解析 `samples/unpacked/Payload/OPEN.app/` 下每个 Mach-O 的 `__objc_classlist` / `__objc_catlist`（chained fixups 已解）。

| Mach-O | 类 | 分类 | 方法 | 属性 | ivar |
|---|---:|---:|---:|---:|---:|
| 36ca0ba29f16.dylib | 1 | 0 | 1 | 4 | 0 |
| ATHelper.dylib | 38 | 9 | 821 | 214 | 200 |
| badRecovery | 0 | 0 | 0 | 0 | 0 |
| dmaFail | 0 | 0 | 0 | 0 | 0 |
| kfd | 0 | 0 | 0 | 0 | 0 |
| libCacheSync.dylib | 0 | 0 | 0 | 0 | 0 |
| libImgCache.dylib | 0 | 0 | 0 | 0 | 0 |
| libMediaBridge.dylib | 0 | 0 | 0 | 0 | 0 |
| libMediaCore.dylib | 5 | 0 | 22 | 7 | 3 |
| libNetGuard.dylib | 0 | 2 | 22 | 0 | 0 |
| libNetSession.dylib | 2 | 2 | 19 | 8 | 0 |
| libchoma.dylib | 0 | 0 | 0 | 0 | 0 |
| libgrabkernel2.dylib | 1 | 1 | 18 | 3 | 9 |
| libuiopsersvc | 8 | 0 | 165 | 43 | 64 |
| libxpf.dylib | 0 | 0 | 0 | 0 | 0 |
| multicast_bytecopy | 0 | 0 | 0 | 0 | 0 |
| weightBufs | 0 | 0 | 0 | 0 | 0 |
| OPEN | 24 | 1 | 17 | 0 | 140 |

## 类清单一览

### 36ca0ba29f16.dylib

- `@interface DHLockHeartbeatDelegate : NSObject` — 1 methods / 4 props / 0 ivars <NSURLSessionTaskDelegate>

<details><summary>方法清单</summary>

```objc
@interface DHLockHeartbeatDelegate : NSObject
  - (v56)URLSession:task:willPerformHTTPRedirection:newRequest:completionHandler:;  // 0x4000
@end
```

</details>

### ATHelper.dylib

- `@interface AFCachedImage : NSObject` — 14 methods / 5 props / 5 ivars
- `@interface AFAutoPurgingImageCache : NSObject` — 24 methods / 10 props / 5 ivars <AFImageRequestCache>
- `@interface AFHTTPSessionManager : AFURLSessionManager` — 25 methods / 4 props / 2 ivars <NSSecureCoding, NSCopying>
- `@interface AFImageDownloaderResponseHandler : NSObject` — 9 methods / 3 props / 3 ivars
- `@interface AFImageDownloaderMergedTask : NSObject` — 12 methods / 4 props / 4 ivars
- `@interface AFImageDownloadReceipt : NSObject` — 6 methods / 2 props / 2 ivars
- `@interface AFImageDownloader : NSObject` — 37 methods / 9 props / 9 ivars
- `@interface AFNetworkActivityIndicatorManager : NSObject` — 35 methods / 10 props / 9 ivars
- `@interface AFNetworkReachabilityManager : NSObject` — 21 methods / 6 props / 3 ivars
- `@interface AFSecurityPolicy : NSObject` — 22 methods / 5 props / 5 ivars <NSSecureCoding, NSCopying>
- `@interface AFQueryStringPair : NSObject` — 7 methods / 2 props / 2 ivars
- `@interface AFHTTPRequestSerializer : NSObject` — 47 methods / 18 props / 13 ivars <AFURLRequestSerialization>
- `@interface AFStreamingMultipartFormData : NSObject` — 18 methods / 4 props / 4 ivars <AFMultipartFormData>
- `@interface AFMultipartBodyStream : NSInputStream` — 43 methods / 15 props / 12 ivars <NSCopying, NSStreamDelegate>
- `@interface AFHTTPBodyPart : NSObject` — 26 methods / 10 props / 10 ivars <NSCopying>
- `@interface AFJSONRequestSerializer : AFHTTPRequestSerializer` — 8 methods / 1 props / 1 ivars
- `@interface AFPropertyListRequestSerializer : AFHTTPRequestSerializer` — 10 methods / 2 props / 2 ivars
- `@interface AFHTTPResponseSerializer : NSObject` — 13 methods / 6 props / 2 ivars <AFURLResponseSerialization>
- `@interface AFJSONResponseSerializer : AFHTTPResponseSerializer` — 12 methods / 2 props / 2 ivars
- `@interface AFXMLParserResponseSerializer : AFHTTPResponseSerializer` — 3 methods / 0 props / 0 ivars
- `@interface AFPropertyListResponseSerializer : AFHTTPResponseSerializer` — 12 methods / 2 props / 2 ivars
- `@interface AFImageResponseSerializer : AFHTTPResponseSerializer` — 10 methods / 2 props / 2 ivars
- `@interface AFCompoundResponseSerializer : AFHTTPResponseSerializer` — 9 methods / 1 props / 1 ivars
- `@interface AFURLSessionManagerTaskDelegate : NSObject` — 31 methods / 14 props / 10 ivars <NSURLSessionTaskDelegate, NSURLSessionDataDelegate, NSURLSessionDownloadDelegate>
- `@interface _AFURLSessionTaskSwizzling : NSObject` — 5 methods / 0 props / 0 ivars
- `@interface AFURLSessionManager : NSObject` — 119 methods / 35 props / 26 ivars <NSURLSessionDelegate, NSURLSessionTaskDelegate, NSURLSessionDataDelegate, NSURLSessionDownloadDelegate, NSSecureCoding, NSCopying>
- `@interface ATCommandBean : NSObject` — 25 methods / 9 props / 9 ivars
- `@interface PodsDummy_ATHelper : NSObject` — 0 methods / 0 props / 0 ivars
- `@interface ATTools : NSObject` — 56 methods / 0 props / 19 ivars
- `@interface GrantConfig : NSObject` — 28 methods / 13 props / 13 ivars
- `@interface GrantRootViewController : UIViewController` — 3 methods / 1 props / 1 ivars
- `@interface GrantViewController : UIAlertController` — 21 methods / 5 props / 3 ivars
- `@interface ShadowBackend : NSObject` — 5 methods / 0 props / 2 ivars
- `@interface Shadow : NSObject` — 23 methods / 6 props / 7 ivars
- `@interface ShadowRuleset : NSObject` — 11 methods / 1 props / 6 ivars
- `@interface ShadowSettings : NSObject` — 6 methods / 2 props / 2 ivars
- `@interface AFActivityIndicatorViewNotificationObserver : NSObject` — 7 methods / 1 props / 1 ivars
- `@interface AFRefreshControlNotificationObserver : NSObject` — 7 methods / 1 props / 1 ivars
- `@interface UIImage (AFNetworkingSafeImageLoading)` — 1 methods
- `@interface NSData (Encryption)` — 2 methods
- `@interface UIActivityIndicatorView (AFNetworking)` — 2 methods
- `@interface UIButton (_AFNetworking)` — 16 methods
- `@interface UIDevice (UniqueDeviceID)` — 3 methods
- `@interface UIImageView (_AFNetworking)` — 10 methods
- `@interface UIProgressView (AFNetworking)` — 7 methods
- `@interface UIRefreshControl (AFNetworking)` — 2 methods
- `@interface WKWebView (_AFNetworking)` — 8 methods

<details><summary>方法清单</summary>

```objc
@interface AFCachedImage : NSObject
  - (@32)initWithImage:identifier:;  // 0x4000
  - (@16)accessImage;  // 0x40f8
  - (@16)description;  // 0x4158
  - (@16)image;  // 0x41f8
  - (v24)setImage:;  // 0x4200
  - (@16)identifier;  // 0x420c
  - (v24)setIdentifier:;  // 0x4214
  - (Q16)totalBytes;  // 0x421c
  - (v24)setTotalBytes:;  // 0x4224
  - (@16)lastAccessDate;  // 0x422c
  - (v24)setLastAccessDate:;  // 0x4234
  - (Q16)currentMemoryUsage;  // 0x4240
  - (v24)setCurrentMemoryUsage:;  // 0x4248
  - (v16).cxx_destruct;  // 0x4250
@end
@interface AFAutoPurgingImageCache : NSObject
  - (@16)init;  // 0x42a0
  - (@32)initWithMemoryCapacity:preferredMemoryCapacity:;  // 0x42ac
  - (v16)dealloc;  // 0x4420
  - (Q16)memoryUsage;  // 0x448c
  - (v32)addImage:withIdentifier:;  // 0x4628
  - (B24)removeImageWithIdentifier:;  // 0x4b9c
  - (B16)removeAllImages;  // 0x4e10
  - (@24)imageWithIdentifier:;  // 0x4f7c
  - (v40)addImage:forRequest:withAdditionalIdentifier:;  // 0x5180
  - (B32)removeImageforRequest:withAdditionalIdentifier:;  // 0x5204
  - (@32)imageforRequest:withAdditionalIdentifier:;  // 0x5250
  - (@32)imageCacheKeyFromURLRequest:withAdditionalIdentifier:;  // 0x52b4
  - (B40)shouldCacheImage:forRequest:withAdditionalIdentifier:;  // 0x5358
  - (Q16)memoryCapacity;  // 0x5360
  - (v24)setMemoryCapacity:;  // 0x5368
  - (Q16)preferredMemoryUsageAfterPurge;  // 0x5370
  - (v24)setPreferredMemoryUsageAfterPurge:;  // 0x5378
  - (@16)cachedImages;  // 0x5380
  - (v24)setCachedImages:;  // 0x5388
  - (Q16)currentMemoryUsage;  // 0x5394
  - (v24)setCurrentMemoryUsage:;  // 0x539c
  - (@16)synchronizationQueue;  // 0x53a4
  - (v24)setSynchronizationQueue:;  // 0x53ac
  - (v16).cxx_destruct;  // 0x53b8
@end
@interface AFHTTPSessionManager : AFURLSessionManager
  + (@16)manager;  // 0x53fc
  + (B16)supportsSecureCoding;  // 0x67bc
  - (@16)init;  // 0x5430
  - (@24)initWithBaseURL:;  // 0x5438
  - (@24)initWithSessionConfiguration:;  // 0x5440
  - (@32)initWithBaseURL:sessionConfiguration:;  // 0x544c
  - (v24)setRequestSerializer:;  // 0x55b8
  - (v24)setResponseSerializer:;  // 0x55cc
  - (v24)setSecurityPolicy:;  // 0x5604
  - (@64)GET:parameters:headers:progress:success:failure:;  // 0x5734
  - (@56)HEAD:parameters:headers:success:failure:;  // 0x57a4
  - (@64)POST:parameters:headers:progress:success:failure:;  // 0x58d0
  - (@72)POST:parameters:headers:constructingBodyWithBlock:progress:success:failure:;  // 0x5940
  - (@56)PUT:parameters:headers:success:failure:;  // 0x5fd0
  - (@56)PATCH:parameters:headers:success:failure:;  // 0x6040
  - (@56)DELETE:parameters:headers:success:failure:;  // 0x60b0
  - (@80)dataTaskWithHTTPMethod:URLString:parameters:headers:uploadProgress:downloadProgress:success:failure:;  // 0x6120
  - (@16)description;  // 0x66b0
  - (@24)initWithCoder:;  // 0x67c4
  - (v24)encodeWithCoder:;  // 0x6a3c
  - (@24)copyWithZone:;  // 0x6c9c
  - (@16)baseURL;  // 0x6dfc
  - (v24)setBaseURL:;  // 0x6e0c
  - (@16)requestSerializer;  // 0x6e20
  - (v16).cxx_destruct;  // 0x6e30
@end
@interface AFImageDownloaderResponseHandler : NSObject
  - (@40)initWithUUID:success:failure:;  // 0x6e84
  - (@16)description;  // 0x6f30
  - (@16)uuid;  // 0x6fc8
  - (v24)setUuid:;  // 0x6fd0
  - (@?16)successBlock;  // 0x6fdc
  - (v24)setSuccessBlock:;  // 0x6fe4
  - (@?16)failureBlock;  // 0x6fec
  - (v24)setFailureBlock:;  // 0x6ff4
  - (v16).cxx_destruct;  // 0x6ffc
@end
@interface AFImageDownloaderMergedTask : NSObject
  - (@40)initWithURLIdentifier:identifier:task:;  // 0x704c
  - (v24)addResponseHandler:;  // 0x711c
  - (v24)removeResponseHandler:;  // 0x7180
  - (@16)URLIdentifier;  // 0x71e4
  - (v24)setURLIdentifier:;  // 0x71ec
  - (@16)identifier;  // 0x71f8
  - (v24)setIdentifier:;  // 0x7200
  - (@16)task;  // 0x720c
  - (v24)setTask:;  // 0x7214
  - (@16)responseHandlers;  // 0x7220
  - (v24)setResponseHandlers:;  // 0x7228
  - (v16).cxx_destruct;  // 0x7234
@end
@interface AFImageDownloadReceipt : NSObject
  - (@32)initWithReceiptID:task:;  // 0x7290
  - (@16)task;  // 0x7310
  - (v24)setTask:;  // 0x7318
  - (@16)receiptID;  // 0x7324
  - (v24)setReceiptID:;  // 0x732c
  - (v16).cxx_destruct;  // 0x7338
@end
@interface AFImageDownloader : NSObject
  + (@16)defaultURLCache;  // 0x737c
  + (@16)defaultURLSessionConfiguration;  // 0x7464
  + (@16)defaultInstance;  // 0x7874
  - (@16)init;  // 0x7514
  - (@24)initWithSessionConfiguration:;  // 0x7564
  - (@48)initWithSessionManager:downloadPrioritization:maximumActiveDownloads:imageCache:;  // 0x7628
  - (@40)downloadImageForURLRequest:success:failure:;  // 0x7950
  - (@48)downloadImageForURLRequest:withReceiptID:success:failure:;  // 0x7a20
  - (v24)cancelTaskForImageDownloadReceipt:;  // 0x8ae0
  - (@24)safelyRemoveMergedTaskWithURLIdentifier:;  // 0x90d0
  - (@24)removeMergedTaskWithURLIdentifier:;  // 0x9280
  - (v16)safelyDecrementActiveTaskCount;  // 0x9324
  - (v16)safelyStartNextTaskIfNecessary;  // 0x9414
  - (v24)startMergedTask:;  // 0x9578
  - (v24)enqueueMergedTask:;  // 0x95d8
  - (@16)dequeueMergedTask;  // 0x9674
  - (B16)isActiveRequestCountBelowMaximumLimit;  // 0x96fc
  - (@24)safelyGetMergedTask:;  // 0x9734
  - (@16)imageCache;  // 0x98fc
  - (v24)setImageCache:;  // 0x9904
  - (@16)sessionManager;  // 0x9910
  - (v24)setSessionManager:;  // 0x9918
  - (q16)downloadPrioritization;  // 0x9924
  - (v24)setDownloadPrioritization:;  // 0x992c
  - (@16)synchronizationQueue;  // 0x9934
  - (v24)setSynchronizationQueue:;  // 0x993c
  - (@16)responseQueue;  // 0x9948
  - (v24)setResponseQueue:;  // 0x9950
  - (q16)maximumActiveDownloads;  // 0x995c
  - (v24)setMaximumActiveDownloads:;  // 0x9964
  - (q16)activeRequestCount;  // 0x996c
  - (v24)setActiveRequestCount:;  // 0x9974
  - (@16)queuedMergedTasks;  // 0x997c
  - (v24)setQueuedMergedTasks:;  // 0x9984
  - (@16)mergedTasks;  // 0x9990
  - (v24)setMergedTasks:;  // 0x9998
  - (v16).cxx_destruct;  // 0x99a4
@end
@interface AFNetworkActivityIndicatorManager : NSObject
  + (@16)sharedManager;  // 0x9a18
  - (@16)init;  // 0x9af4
  - (v16)dealloc;  // 0x9c38
  - (v20)setEnabled:;  // 0x9cb4
  - (v24)setNetworkingActivityActionWithBlock:;  // 0x9cc8
  - (B16)isNetworkActivityOccurring;  // 0x9ccc
  - (v20)setNetworkActivityIndicatorVisible:;  // 0x9d2c
  - (v16)incrementActivityCount;  // 0x9e00
  - (v16)decrementActivityCount;  // 0x9ec8
  - (v24)networkRequestDidStart:;  // 0x9f94
  - (v24)networkRequestDidFinish:;  // 0xa0bc
  - (v24)setCurrentState:;  // 0xa13c
  - (v16)updateCurrentStateForNetworkActivityChange;  // 0xa210
  - (v16)startActivationDelayTimer;  // 0xa2ac
  - (v16)activationDelayTimerFired;  // 0xa374
  - (v16)startCompletionDelayTimer;  // 0xa3b8
  - (v16)completionDelayTimerFired;  // 0xa4a0
  - (v16)cancelActivationDelayTimer;  // 0xa4a8
  - (v16)cancelCompletionDelayTimer;  // 0xa4ec
  - (B16)isEnabled;  // 0xa530
  - (B16)isNetworkActivityIndicatorVisible;  // 0xa538
  - (d16)activationDelay;  // 0xa540
  - (v24)setActivationDelay:;  // 0xa548
  - (d16)completionDelay;  // 0xa550
  - (v24)setCompletionDelay:;  // 0xa558
  - (q16)activityCount;  // 0xa560
  - (v24)setActivityCount:;  // 0xa568
  - (@16)activationDelayTimer;  // 0xa570
  - (v24)setActivationDelayTimer:;  // 0xa578
  - (@16)completionDelayTimer;  // 0xa584
  - (v24)setCompletionDelayTimer:;  // 0xa58c
  - (@?16)networkActivityActionBlock;  // 0xa598
  - (v24)setNetworkActivityActionBlock:;  // 0xa5a0
  - (q16)currentState;  // 0xa5a8
  - (v16).cxx_destruct;  // 0xa5b0
@end
@interface AFNetworkReachabilityManager : NSObject
  + (@16)sharedManager;  // 0xa698
  + (@24)managerForDomain:;  // 0xa77c
  + (@24)managerForAddress:;  // 0xa804
  + (@16)manager;  // 0xa86c
  + (@24)keyPathsForValuesAffectingValueForKey:;  // 0xae98
  - (@24)initWithReachability:;  // 0xa8bc
  - (@16)init;  // 0xa934
  - (v16)dealloc;  // 0xa974
  - (B16)isReachable;  // 0xa9c8
  - (B16)isReachableViaWWAN;  // 0xaa14
  - (B16)isReachableViaWiFi;  // 0xaa34
  - (v16)startMonitoring;  // 0xaa54
  - (v16)stopMonitoring;  // 0xae04
  - (@16)localizedNetworkReachabilityStatusString;  // 0xae6c
  - (v24)setReachabilityStatusChangeBlock:;  // 0xae94
  - (q16)networkReachabilityStatus;  // 0xaf6c
  - (v24)setNetworkReachabilityStatus:;  // 0xaf74
  - (^{__SCNetworkReachability=}16)networkReachability;  // 0xaf7c
  - (@?16)networkReachabilityStatusBlock;  // 0xaf84
  - (v24)setNetworkReachabilityStatusBlock:;  // 0xaf8c
  - (v16).cxx_destruct;  // 0xaf94
@end
@interface AFSecurityPolicy : NSObject
  + (@24)certificatesInBundle:;  // 0xb0c8
  + (@16)defaultPolicy;  // 0xb270
  + (@24)policyWithPinningMode:;  // 0xb2b0
  + (@32)policyWithPinningMode:withPinnedCertificates:;  // 0xb34c
  + (@16)keyPathsForValuesAffectingPinnedPublicKeys;  // 0xbcb4
  + (B16)supportsSecureCoding;  // 0xbcc8
  - (@16)init;  // 0xb3c0
  - (v24)setPinnedCertificates:;  // 0xb428
  - (B32)evaluateServerTrust:forDomain:;  // 0xb610
  - (@24)initWithCoder:;  // 0xbcd0
  - (v24)encodeWithCoder:;  // 0xbe64
  - (@24)copyWithZone:;  // 0xbfd0
  - (Q16)SSLPinningMode;  // 0xc08c
  - (v24)setSSLPinningMode:;  // 0xc094
  - (@16)pinnedCertificates;  // 0xc09c
  - (B16)allowInvalidCertificates;  // 0xc0a4
  - (v20)setAllowInvalidCertificates:;  // 0xc0ac
  - (B16)validatesDomainName;  // 0xc0b4
  - (v20)setValidatesDomainName:;  // 0xc0bc
  - (@16)pinnedPublicKeys;  // 0xc0c4
  - (v24)setPinnedPublicKeys:;  // 0xc0cc
  - (v16).cxx_destruct;  // 0xc0d8
@end
@interface AFQueryStringPair : NSObject
  - (@32)initWithField:value:;  // 0xc280
  - (@16)URLEncodedStringValue;  // 0xc32c
  - (@16)field;  // 0xc4e4
  - (v24)setField:;  // 0xc4ec
  - (@16)value;  // 0xc4f8
  - (v24)setValue:;  // 0xc500
  - (v16).cxx_destruct;  // 0xc50c
@end
@interface AFHTTPRequestSerializer : NSObject
  + (@16)serializer;  // 0xcbcc
  + (B24)automaticallyNotifiesObserversForKey:;  // 0xed04
  + (B16)supportsSecureCoding;  // 0xee90
  - (@16)init;  // 0xcbf4
  - (v16)dealloc;  // 0xd270
  - (v20)setAllowsCellularAccess:;  // 0xd3b8
  - (v24)setCachePolicy:;  // 0xd44c
  - (v20)setHTTPShouldHandleCookies:;  // 0xd4e0
  - (v20)setHTTPShouldUsePipelining:;  // 0xd574
  - (v24)setNetworkServiceType:;  // 0xd608
  - (v24)setTimeoutInterval:;  // 0xd69c
  - (@16)HTTPRequestHeaders;  // 0xd738
  - (v32)setValue:forHTTPHeaderField:;  // 0xd8f8
  - (@24)valueForHTTPHeaderField:;  // 0xda40
  - (v32)setAuthorizationHeaderFieldWithUsername:password:;  // 0xdc08
  - (v16)clearAuthorizationHeader;  // 0xdce8
  - (v24)setQueryStringSerializationWithStyle:;  // 0xddc8
  - (v24)setQueryStringSerializationWithBlock:;  // 0xde04
  - (@48)requestWithMethod:URLString:parameters:error:;  // 0xde08
  - (@56)multipartFormRequestWithMethod:URLString:parameters:constructingBodyWithBlock:error:;  // 0xe008
  - (@40)requestWithMultipartFormRequest:writingStreamContentsToFile:completionHandler:;  // 0xe344
  - (@40)requestBySerializingRequest:withParameters:error:;  // 0xe8a8
  - (v48)observeValueForKeyPath:ofObject:change:context:;  // 0xeda0
  - (@24)initWithCoder:;  // 0xee98
  - (v24)encodeWithCoder:;  // 0xefd4
  - (@24)copyWithZone:;  // 0xf178
  - (Q16)stringEncoding;  // 0xf30c
  - (v24)setStringEncoding:;  // 0xf314
  - (B16)allowsCellularAccess;  // 0xf31c
  - (Q16)f;  // 0xf324
  - (B16)HTTPShouldHandleCookies;  // 0xf32c
  - (B16)HTTPShouldUsePipelining;  // 0xf334
  - (Q16)networkServiceType;  // 0xf33c
  - (d16)timeoutInterval;  // 0xf344
  - (@16)HTTPMethodsEncodingParametersInURI;  // 0xf34c
  - (v24)setHTTPMethodsEncodingParametersInURI:;  // 0xf354
  - (@16)mutableObservedChangedKeyPaths;  // 0xf360
  - (v24)setMutableObservedChangedKeyPaths:;  // 0xf368
  - (@16)mutableHTTPRequestHeaders;  // 0xf374
  - (v24)setMutableHTTPRequestHeaders:;  // 0xf37c
  - (@16)requestHeaderModificationQueue;  // 0xf388
  - (v24)setRequestHeaderModificationQueue:;  // 0xf390
  - (Q16)queryStringSerializationStyle;  // 0xf39c
  - (v24)setQueryStringSerializationStyle:;  // 0xf3a4
  - (@?16)queryStringSerialization;  // 0xf3ac
  - (v24)setQueryStringSerialization:;  // 0xf3b4
  - (v16).cxx_destruct;  // 0xf3bc
@end
@interface AFStreamingMultipartFormData : NSObject
  - (@32)initWithURLRequest:stringEncoding:;  // 0xf424
  - (v24)setRequest:;  // 0xf538
  - (B40)appendPartWithFileURL:name:error:;  // 0xf57c
  - (B56)appendPartWithFileURL:name:fileName:mimeType:error:;  // 0xf6ac
  - (v56)appendPartWithInputStream:name:fileName:length:mimeType:;  // 0xfa74
  - (v48)appendPartWithFileData:name:fileName:mimeType:;  // 0xfc3c
  - (v32)appendPartWithFormData:name:;  // 0xfd6c
  - (v32)appendPartWithHeaders:body:;  // 0xfe50
  - (v32)throttleBandwidthWithPacketSize:delay:;  // 0xff60
  - (@16)requestByFinalizingMultipartFormData;  // 0xffe8
  - (@16)request;  // 0x101c0
  - (Q16)stringEncoding;  // 0x101c8
  - (v24)setStringEncoding:;  // 0x101d0
  - (@16)boundary;  // 0x101d8
  - (v24)setBoundary:;  // 0x101e0
  - (@16)bodyStream;  // 0x101e8
  - (v24)setBodyStream:;  // 0x101f0
  - (v16).cxx_destruct;  // 0x101fc
@end
@interface AFMultipartBodyStream : NSInputStream
  - (@24)initWithStringEncoding:;  // 0x1024c
  - (v16)setInitialAndFinalBoundaries;  // 0x102f0
  - (v24)appendHTTPBodyPart:;  // 0x104a4
  - (B16)isEmpty;  // 0x10508
  - (q32)read:maxLength:;  // 0x1054c
  - (B32)getBuffer:length:;  // 0x10734
  - (B16)hasBytesAvailable;  // 0x1073c
  - (v16)open;  // 0x1075c
  - (v16)close;  // 0x10800
  - (@24)propertyForKey:;  // 0x10808
  - (B32)setProperty:forKey:;  // 0x10810
  - (v32)scheduleInRunLoop:forMode:;  // 0x10818
  - (v32)removeFromRunLoop:forMode:;  // 0x1081c
  - (Q16)contentLength;  // 0x10820
  - (v32)_scheduleInCFRunLoop:forMode:;  // 0x10928
  - (v32)_unscheduleFromCFRunLoop:forMode:;  // 0x1092c
  - (B40)_setCFClientFlags:callback:context:;  // 0x10930
  - (@24)copyWithZone:;  // 0x10938
  - (@16)delegate;  // 0x10a8c
  - (v24)setDelegate:;  // 0x10a9c
  - (Q16)streamStatus;  // 0x10aac
  - (v24)setStreamStatus:;  // 0x10abc
  - (@16)streamError;  // 0x10acc
  - (v24)setStreamError:;  // 0x10adc
  - (Q16)numberOfBytesInPacket;  // 0x10ae8
  - (v24)setNumberOfBytesInPacket:;  // 0x10af8
  - (d16)delay;  // 0x10b08
  - (v24)setDelay:;  // 0x10b18
  - (@16)inputStream;  // 0x10b28
  - (v24)setInputStream:;  // 0x10b38
  - (Q16)stringEncoding;  // 0x10b4c
  - (v24)setStringEncoding:;  // 0x10b5c
  - (@16)HTTPBodyParts;  // 0x10b6c
  - (v24)setHTTPBodyParts:;  // 0x10b7c
  - (@16)HTTPBodyPartEnumerator;  // 0x10b90
  - (v24)setHTTPBodyPartEnumerator:;  // 0x10ba0
  - (@16)currentHTTPBodyPart;  // 0x10bb4
  - (v24)setCurrentHTTPBodyPart:;  // 0x10bc4
  - (@16)outputStream;  // 0x10bd8
  - (v24)setOutputStream:;  // 0x10be8
  - (@16)buffer;  // 0x10bfc
  - (v24)setBuffer:;  // 0x10c0c
  - (v16).cxx_destruct;  // 0x10c20
@end
@interface AFHTTPBodyPart : NSObject
  - (@16)init;  // 0x10cd8
  - (v16)dealloc;  // 0x10d3c
  - (@16)inputStream;  // 0x10d98
  - (@16)stringForHeaders;  // 0x10f48
  - (Q16)contentLength;  // 0x11154
  - (B16)hasBytesAvailable;  // 0x11340
  - (q32)read:maxLength:;  // 0x1139c
  - (q40)readData:intoBuffer:maxLength:;  // 0x11660
  - (B16)transitionToNextPhase;  // 0x11704
  - (@24)copyWithZone:;  // 0x1189c
  - (Q16)stringEncoding;  // 0x11980
  - (v24)setStringEncoding:;  // 0x11988
  - (@16)headers;  // 0x11990
  - (v24)setHeaders:;  // 0x11998
  - (@16)boundary;  // 0x119a4
  - (v24)setBoundary:;  // 0x119ac
  - (@16)body;  // 0x119b4
  - (v24)setBody:;  // 0x119bc
  - (Q16)bodyContentLength;  // 0x119c8
  - (v24)setBodyContentLength:;  // 0x119d0
  - (v24)setInputStream:;  // 0x119d8
  - (B16)hasInitialBoundary;  // 0x119e4
  - (v20)setHasInitialBoundary:;  // 0x119ec
  - (B16)hasFinalBoundary;  // 0x119f4
  - (v20)setHasFinalBoundary:;  // 0x119fc
  - (v16).cxx_destruct;  // 0x11a04
@end
@interface AFJSONRequestSerializer : AFHTTPRequestSerializer
  + (@16)serializer;  // 0x11a60
  + (@24)serializerWithWritingOptions:;  // 0x11a68
  - (@40)requestBySerializingRequest:withParameters:error:;  // 0x11aac
  - (@24)initWithCoder:;  // 0x11e9c
  - (v24)encodeWithCoder:;  // 0x11f80
  - (@24)copyWithZone:;  // 0x12048
  - (Q16)writingOptions;  // 0x120a8
  - (v24)setWritingOptions:;  // 0x120b8
@end
@interface AFPropertyListRequestSerializer : AFHTTPRequestSerializer
  + (@16)serializer;  // 0x120c8
  + (@32)serializerWithFormat:writeOptions:;  // 0x120d4
  - (@40)requestBySerializingRequest:withParameters:error:;  // 0x12130
  - (@24)initWithCoder:;  // 0x12430
  - (v24)encodeWithCoder:;  // 0x1257c
  - (@24)copyWithZone:;  // 0x126a8
  - (Q16)format;  // 0x1271c
  - (v24)setFormat:;  // 0x1272c
  - (Q16)writeOptions;  // 0x1273c
  - (v24)setWriteOptions:;  // 0x1274c
@end
@interface AFHTTPResponseSerializer : NSObject
  + (@16)serializer;  // 0x12cf0
  + (B16)supportsSecureCoding;  // 0x134fc
  - (@16)init;  // 0x12d18
  - (B40)validateResponse:data:error:;  // 0x12db4
  - (@40)responseObjectForResponse:data:error:;  // 0x13498
  - (@24)initWithCoder:;  // 0x13504
  - (v24)encodeWithCoder:;  // 0x13624
  - (@24)copyWithZone:;  // 0x13704
  - (@16)acceptableStatusCodes;  // 0x137c8
  - (v24)setAcceptableStatusCodes:;  // 0x137d0
  - (@16)acceptableContentTypes;  // 0x137d8
  - (v24)setAcceptableContentTypes:;  // 0x137e0
  - (v16).cxx_destruct;  // 0x137e8
@end
@interface AFJSONResponseSerializer : AFHTTPResponseSerializer
  + (@16)serializer;  // 0x1382c
  + (@24)serializerWithReadingOptions:;  // 0x13834
  + (B16)supportsSecureCoding;  // 0x13bd4
  - (@16)init;  // 0x13878
  - (@40)responseObjectForResponse:data:error:;  // 0x13920
  - (@24)initWithCoder:;  // 0x13bdc
  - (v24)encodeWithCoder:;  // 0x13d28
  - (@24)copyWithZone:;  // 0x13e54
  - (Q16)readingOptions;  // 0x13ec8
  - (v24)setReadingOptions:;  // 0x13ed8
  - (B16)removesKeysWithNullValues;  // 0x13ee8
  - (v20)setRemovesKeysWithNullValues:;  // 0x13ef8
@end
@interface AFXMLParserResponseSerializer : AFHTTPResponseSerializer
  + (@16)serializer;  // 0x13f08
  - (@16)init;  // 0x13f30
  - (@40)responseObjectForResponse:data:error:;  // 0x13fc8
@end
@interface AFPropertyListResponseSerializer : AFHTTPResponseSerializer
  + (@16)serializer;  // 0x14068
  + (@32)serializerWithFormat:readOptions:;  // 0x14074
  + (B16)supportsSecureCoding;  // 0x14284
  - (@16)init;  // 0x140d0
  - (@40)responseObjectForResponse:data:error:;  // 0x14160
  - (@24)initWithCoder:;  // 0x1428c
  - (v24)encodeWithCoder:;  // 0x143d8
  - (@24)copyWithZone:;  // 0x14504
  - (Q16)format;  // 0x14578
  - (v24)setFormat:;  // 0x14588
  - (Q16)readOptions;  // 0x14598
  - (v24)setReadOptions:;  // 0x145a8
@end
@interface AFImageResponseSerializer : AFHTTPResponseSerializer
  + (B16)supportsSecureCoding;  // 0x14c2c
  - (@16)init;  // 0x1468c
  - (@40)responseObjectForResponse:data:error:;  // 0x147ac
  - (@24)initWithCoder:;  // 0x14c34
  - (v24)encodeWithCoder:;  // 0x14d50
  - (@24)copyWithZone:;  // 0x14e50
  - (d16)imageScale;  // 0x14ec0
  - (v24)setImageScale:;  // 0x14ed0
  - (B16)automaticallyInflatesResponseImage;  // 0x14ee0
  - (v20)setAutomaticallyInflatesResponseImage:;  // 0x14ef0
@end
@interface AFCompoundResponseSerializer : AFHTTPResponseSerializer
  + (@24)compoundSerializerWithResponseSerializers:;  // 0x14f00
  + (B16)supportsSecureCoding;  // 0x1516c
  - (@40)responseObjectForResponse:data:error:;  // 0x14f5c
  - (@24)initWithCoder:;  // 0x15174
  - (v24)encodeWithCoder:;  // 0x152e4
  - (@24)copyWithZone:;  // 0x15398
  - (@16)responseSerializers;  // 0x1540c
  - (v24)setResponseSerializers:;  // 0x1541c
  - (v16).cxx_destruct;  // 0x15428
@end
@interface AFURLSessionManagerTaskDelegate : NSObject
  - (@24)initWithTask:;  // 0x1543c
  - (v16)dealloc;  // 0x15918
  - (v48)observeValueForKeyPath:ofObject:change:context:;  // 0x159f8
  - (v40)URLSession:task:didCompleteWithError:;  // 0x15b14
  - (v40)URLSession:task:didFinishCollectingMetrics:;  // 0x16658
  - (v40)URLSession:dataTask:didReceiveData:;  // 0x16660
  - (v56)URLSession:task:didSendBodyData:totalBytesSent:totalBytesExpectedToSend:;  // 0x16748
  - (v56)URLSession:downloadTask:didWriteData:totalBytesWritten:totalBytesExpectedToWrite:;  // 0x167ec
  - (v48)URLSession:downloadTask:didResumeAtOffset:expectedTotalBytes:;  // 0x1686c
  - (v40)URLSession:downloadTask:didFinishDownloadingToURL:;  // 0x168ec
  - (@16)manager;  // 0x16ae8
  - (v24)setManager:;  // 0x16b14
  - (@16)mutableData;  // 0x16b20
  - (v24)setMutableData:;  // 0x16b28
  - (@16)uploadProgress;  // 0x16b34
  - (v24)setUploadProgress:;  // 0x16b3c
  - (@16)downloadProgress;  // 0x16b48
  - (v24)setDownloadProgress:;  // 0x16b50
  - (@16)downloadFileURL;  // 0x16b5c
  - (v24)setDownloadFileURL:;  // 0x16b64
  - (@16)sessionTaskMetrics;  // 0x16b6c
  - (v24)setSessionTaskMetrics:;  // 0x16b74
  - (@?16)downloadTaskDidFinishDownloading;  // 0x16b80
  - (v24)setDownloadTaskDidFinishDownloading:;  // 0x16b88
  - (@?16)uploadProgressBlock;  // 0x16b90
  - (v24)setUploadProgressBlock:;  // 0x16b98
  - (@?16)downloadProgressBlock;  // 0x16ba0
  - (v24)setDownloadProgressBlock:;  // 0x16ba8
  - (@?16)completionHandler;  // 0x16bb0
  - (v24)setCompletionHandler:;  // 0x16bb8
  - (v16).cxx_destruct;  // 0x16bc0
@end
@interface _AFURLSessionTaskSwizzling : NSObject
  + (v16)load;  // 0x16c60
  + (v24)swizzleResumeAndSuspendMethodForClass:;  // 0x16de0
  - (q16)state;  // 0x16f10
  - (v16)af_resume_tmp;  // 0x16f18
  - (v16)af_suspend_tmp;  // 0x16f94
@end
@interface AFURLSessionManager : NSObject
  + (B16)supportsSecureCoding;  // 0x1a8c0
  - (@16)init;  // 0x17014
  - (@24)initWithSessionConfiguration:;  // 0x1701c
  - (v16)dealloc;  // 0x174fc
  - (@16)session;  // 0x17568
  - (@16)taskDescriptionForSessionTasks;  // 0x17644
  - (v24)taskDidResume:;  // 0x1767c
  - (v24)taskDidSuspend:;  // 0x177e8
  - (@24)delegateForTask:;  // 0x17954
  - (v32)setDelegate:forTask:;  // 0x17a54
  - (v48)addDelegateForDataTask:uploadProgress:downloadProgress:completionHandler:;  // 0x17b64
  - (v40)addDelegateForUploadTask:progress:completionHandler:;  // 0x17c84
  - (v48)addDelegateForDownloadTask:progress:destination:completionHandler:;  // 0x17d80
  - (v24)removeDelegateForTask:;  // 0x17f94
  - (@24)tasksForKeyPath:;  // 0x1808c
  - (@16)tasks;  // 0x1845c
  - (@16)dataTasks;  // 0x184c4
  - (@16)uploadTasks;  // 0x1852c
  - (@16)downloadTasks;  // 0x18594
  - (v24)invalidateSessionCancelingTasks:resetSession:;  // 0x185fc
  - (v24)setResponseSerializer:;  // 0x18680
  - (v24)addNotificationObserverForTask:;  // 0x1868c
  - (v24)removeNotificationObserverForTask:;  // 0x1874c
  - (@48)dataTaskWithRequest:uploadProgress:downloadProgress:completionHandler:;  // 0x187fc
  - (@48)uploadTaskWithRequest:fromFile:progress:completionHandler:;  // 0x188ec
  - (@48)uploadTaskWithRequest:fromData:progress:completionHandler:;  // 0x189e0
  - (@40)uploadTaskWithStreamedRequest:progress:completionHandler:;  // 0x18ad0
  - (@48)downloadTaskWithRequest:progress:destination:completionHandler:;  // 0x18b9c
  - (@48)downloadTaskWithResumeData:progress:destination:completionHandler:;  // 0x18c8c
  - (@24)uploadProgressForTask:;  // 0x18d7c
  - (@24)downloadProgressForTask:;  // 0x18dd4
  - (v24)setSessionDidBecomeInvalidBlock:;  // 0x18e2c
  - (v24)setSessionDidReceiveAuthenticationChallengeBlock:;  // 0x18e30
  - (v24)setDidFinishEventsForBackgroundURLSessionBlock:;  // 0x18e34
  - (v24)setTaskNeedNewBodyStreamBlock:;  // 0x18e38
  - (v24)setTaskWillPerformHTTPRedirectionBlock:;  // 0x18e3c
  - (v24)setTaskDidSendBodyDataBlock:;  // 0x18e40
  - (v24)setTaskDidCompleteBlock:;  // 0x18e44
  - (v24)setTaskDidFinishCollectingMetricsBlock:;  // 0x18e48
  - (v24)setDataTaskDidReceiveResponseBlock:;  // 0x18e4c
  - (v24)setDataTaskDidBecomeDownloadTaskBlock:;  // 0x18e50
  - (v24)setDataTaskDidReceiveDataBlock:;  // 0x18e54
  - (v24)setDataTaskWillCacheResponseBlock:;  // 0x18e58
  - (v24)setDownloadTaskDidFinishDownloadingBlock:;  // 0x18e5c
  - (v24)setDownloadTaskDidWriteDataBlock:;  // 0x18e60
  - (v24)setDownloadTaskDidResumeBlock:;  // 0x18e64
  - (@16)description;  // 0x18e68
  - (B24)respondsToSelector:;  // 0x18f34
  - (v32)URLSession:didBecomeInvalidWithError:;  // 0x19024
  - (v40)URLSession:didReceiveChallenge:completionHandler:;  // 0x19100
  - (v56)URLSession:task:willPerformHTTPRedirection:newRequest:completionHandler:;  // 0x191e8
  - (v48)URLSession:task:didReceiveChallenge:completionHandler:;  // 0x19338
  - (@32)serverTrustErrorForServerTrust:url:;  // 0x19750
  - (v40)URLSession:task:needNewBodyStream:;  // 0x199dc
  - (v56)URLSession:task:didSendBodyData:totalBytesSent:totalBytesExpectedToSend:;  // 0x19ba0
  - (v40)URLSession:task:didCompleteWithError:;  // 0x19d1c
  - (v40)URLSession:task:didFinishCollectingMetrics:;  // 0x19e30
  - (v48)URLSession:dataTask:didReceiveResponse:completionHandler:;  // 0x19f38
  - (v40)URLSession:dataTask:didBecomeDownloadTask:;  // 0x1a048
  - (v40)URLSession:dataTask:didReceiveData:;  // 0x1a158
  - (v48)URLSession:dataTask:willCacheResponse:completionHandler:;  // 0x1a258
  - (v24)URLSessionDidFinishEventsForBackgroundURLSession:;  // 0x1a38c
  - (v40)URLSession:downloadTask:didFinishDownloadingToURL:;  // 0x1a4b0
  - (v56)URLSession:downloadTask:didWriteData:totalBytesWritten:totalBytesExpectedToWrite:;  // 0x1a6a4
  - (v48)URLSession:downloadTask:didResumeAtOffset:expectedTotalBytes:;  // 0x1a7b8
  - (@24)initWithCoder:;  // 0x1a8c8
  - (v24)encodeWithCoder:;  // 0x1a964
  - (@24)copyWithZone:;  // 0x1a9f4
  - (v24)setSession:;  // 0x1aa78
  - (@16)operationQueue;  // 0x1aa84
  - (v24)setOperationQueue:;  // 0x1aa8c
  - (@16)responseSerializer;  // 0x1aa98
  - (@16)securityPolicy;  // 0x1aaa0
  - (v24)setSecurityPolicy:;  // 0x1aaa8
  - (@16)reachabilityManager;  // 0x1aab4
  - (v24)setReachabilityManager:;  // 0x1aabc
  - (@16)completionQueue;  // 0x1aac8
  - (v24)setCompletionQueue:;  // 0x1aad0
  - (@16)completionGroup;  // 0x1aadc
  - (v24)setCompletionGroup:;  // 0x1aae4
  - (@16)sessionConfiguration;  // 0x1aaf0
  - (v24)setSessionConfiguration:;  // 0x1aaf8
  - (@16)mutableTaskDelegatesKeyedByTaskIdentifier;  // 0x1ab04
  - (v24)setMutableTaskDelegatesKeyedByTaskIdentifier:;  // 0x1ab0c
  - (@16)lock;  // 0x1ab18
  - (v24)setLock:;  // 0x1ab20
  - (@?16)sessionDidBecomeInvalid;  // 0x1ab2c
  - (v24)setSessionDidBecomeInvalid:;  // 0x1ab34
  - (@?16)sessionDidReceiveAuthenticationChallenge;  // 0x1ab3c
  - (v24)setSessionDidReceiveAuthenticationChallenge:;  // 0x1ab44
  - (@?16)didFinishEventsForBackgroundURLSession;  // 0x1ab4c
  - (v24)setDidFinishEventsForBackgroundURLSession:;  // 0x1ab54
  - (@?16)taskWillPerformHTTPRedirection;  // 0x1ab5c
  - (v24)setTaskWillPerformHTTPRedirection:;  // 0x1ab64
  - (@?16)authenticationChallengeHandler;  // 0x1ab6c
  - (v24)setAuthenticationChallengeHandler:;  // 0x1ab74
  - (@?16)taskNeedNewBodyStream;  // 0x1ab7c
  - (v24)setTaskNeedNewBodyStream:;  // 0x1ab84
  - (@?16)taskDidSendBodyData;  // 0x1ab8c
  - (v24)setTaskDidSendBodyData:;  // 0x1ab94
  - (@?16)taskDidComplete;  // 0x1ab9c
  - (v24)setTaskDidComplete:;  // 0x1aba4
  - (@?16)taskDidFinishCollectingMetrics;  // 0x1abac
  - (v24)setTaskDidFinishCollectingMetrics:;  // 0x1abb4
  - (@?16)dataTaskDidReceiveResponse;  // 0x1abbc
  - (v24)setDataTaskDidReceiveResponse:;  // 0x1abc4
  - (@?16)dataTaskDidBecomeDownloadTask;  // 0x1abcc
  - (v24)setDataTaskDidBecomeDownloadTask:;  // 0x1abd4
  - (@?16)dataTaskDidReceiveData;  // 0x1abdc
  - (v24)setDataTaskDidReceiveData:;  // 0x1abe4
  - (@?16)dataTaskWillCacheResponse;  // 0x1abec
  - (v24)setDataTaskWillCacheResponse:;  // 0x1abf4
  - (@?16)downloadTaskDidFinishDownloading;  // 0x1abfc
  - (v24)setDownloadTaskDidFinishDownloading:;  // 0x1ac04
  - (@?16)downloadTaskDidWriteData;  // 0x1ac0c
  - (v24)setDownloadTaskDidWriteData:;  // 0x1ac14
  - (@?16)downloadTaskDidResume;  // 0x1ac1c
  - (v24)setDownloadTaskDidResume:;  // 0x1ac24
  - (v16).cxx_destruct;  // 0x1ac2c
@end
@interface ATCommandBean : NSObject
  + (@24)optionsFromComponents:;  // 0x1ae54
  + (B32)boolValueForOptions:key:;  // 0x1b1a4
  + (@32)stringValueForOptions:keys:;  // 0x1b294
  + (@24)base64StringForString:;  // 0x1b424
  + (@48)canonicalFlagPayloadWithHeader:repeatIntervalText:servers:options:;  // 0x1b4d8
  + (@16)loadFromMainBundle;  // 0x1b8f4
  - (@16)header;  // 0x1bfa4
  - (v24)setHeader:;  // 0x1bfac
  - (Q16)repeatInterval;  // 0x1bfb8
  - (v24)setRepeatInterval:;  // 0x1bfc0
  - (@16)servers;  // 0x1bfc8
  - (v24)setServers:;  // 0x1bfd0
  - (B16)strictMode;  // 0x1bfdc
  - (v20)setStrictMode:;  // 0x1bfe4
  - (B16)signedResponseMode;  // 0x1bfec
  - (v20)setSignedResponseMode:;  // 0x1bff4
  - (B16)hardlockMode;  // 0x1bffc
  - (v20)setHardlockMode:;  // 0x1c004
  - (@16)flagSignature;  // 0x1c00c
  - (v24)setFlagSignature:;  // 0x1c014
  - (@16)dylibSHA256;  // 0x1c020
  - (v24)setDylibSHA256:;  // 0x1c028
  - (@16)canonicalFlagPayload;  // 0x1c034
  - (v24)setCanonicalFlagPayload:;  // 0x1c03c
  - (v16).cxx_destruct;  // 0x1c048
@end
@interface PodsDummy_ATHelper : NSObject
@end
@interface ATTools : NSObject
  + (@16)shared;  // 0x1c0b0
  - (@16)init;  // 0x1c18c
  - (v16)appHotStart;  // 0x1c380
  - (v16)appStart;  // 0x1c38c
  - (v16)timerFired;  // 0x1c448
  - (v16)startReportRequest;  // 0x1c44c
  - (v24)runCommand:;  // 0x1c5ec
  - (v32)sendReqWith:complete:;  // 0x1ccbc
  - (B32)shouldAcceptResponseDictionary:server:;  // 0x1d1bc
  - (@24)strictCodeNumberFromValue:;  // 0x1d34c
  - (B32)verifySignedResponseDictionary:server:;  // 0x1d4a4
  - (@24)strictTimestampNumberFromValue:;  // 0x1d93c
  - (@40)signedResponsePayloadForDictionary:timestamp:nonce:;  // 0x1da0c
  - (@24)hmacBase64ForPayload:;  // 0x1df70
  - (@24)hmacHexForPayload:;  // 0x1dfe4
  - (@24)hmacDataForPayload:;  // 0x1e0b8
  - (B32)constantTimeString:equals:;  // 0x1e1c8
  - (B40)rememberSignedResponseNonce:server:timestamp:;  // 0x1e2f0
  - (@24)base64StringForString:;  // 0x1e448
  - (@24)reportStringFromValue:;  // 0x1e4fc
  - (@32)reportResponseDictionaryFromData:server:;  // 0x1e604
  - (@24)readableResponseFromData:;  // 0x1e814
  - (v16)scheduleCommandTimer;  // 0x1e8dc
  - (v16)scheduleReportRetry;  // 0x1e964
  - (d16)nextRetryDelay;  // 0x1ea1c
  - (v16)retryTimerFired;  // 0x1ea44
  - (v24)retryReportNowWithLog:;  // 0x1ea84
  - (v16)invalidateRetryTimer;  // 0x1eb08
  - (v24)showStrictLockWithMessage:;  // 0x1eb48
  - (B16)ensureStrictLocalCheck;  // 0x1ecb0
  - (B24)performStrictLocalCheckWithFailure:;  // 0x1edd8
  - (B40)performHardlockLocalCheckWithDylibPath:bundlePath:failure:;  // 0x1f048
  - (B16)verifyFlagSignature;  // 0x1f100
  - (B24)verifyCurrentDylibSHA256:;  // 0x1f2c4
  - (@24)sha256HexForFileAtPath:;  // 0x1f428
  - (v32)fillStrictFailure:message:;  // 0x1f54c
  - (@16)currentDylibPath;  // 0x1f580
  - (B32)mainExecutableReferencesDylibLoadPath:bundlePath:;  // 0x1f634
  - (B32)mainExecutableHasStrongDylibLoadCommand:bundlePath:;  // 0x1f9a4
  - (@32)expectedDylibLoadPathsForDylibPath:bundlePath:;  // 0x1fae4
  - (B32)machoData:hasStrongLoadForPaths:;  // 0x1fcbc
  - (B48)machoSliceAtOffset:data:hasStrongLoadForPaths:validMachO:;  // 0x1ffe8
  - (B16)isBeingDebugged;  // 0x201e0
  - (B16)hasDyldInsertedLibraries;  // 0x2028c
  - (B16)hasSuspiciousInjectedImage;  // 0x202bc
  - (v16)dismissStrictLockDialog;  // 0x20510
  - (v16)setupReachabilityMonitor;  // 0x205dc
  - (v24)onNetSuccess:;  // 0x207ac
  - (@16)getCurrentUIWindow;  // 0x20bc0
  - (@24)getSysInfoByName:;  // 0x20e24
  - (@16)modelIdentifier;  // 0x20ec4
  - (@16)embeddedProvisionInfo;  // 0x20ed0
  - (v16)prepareInstallInfo;  // 0x21458
  - (@16)currentInstallMarker;  // 0x215d8
  - (@24)stringForInfoDictionaryKey:;  // 0x217cc
  - (v16).cxx_destruct;  // 0x218b4
@end
@interface GrantConfig : NSObject
  - (@16)init;  // 0x224fc
  - (@16)title;  // 0x2254c
  - (v24)setTitle:;  // 0x22554
  - (@16)message;  // 0x2255c
  - (v24)setMessage:;  // 0x22564
  - (@16)destructiveButtonTitle;  // 0x2256c
  - (v24)setDestructiveButtonTitle:;  // 0x22574
  - (@16)cancelButtonTitle;  // 0x2257c
  - (v24)setCancelButtonTitle:;  // 0x22584
  - (@16)otherButtonTitles;  // 0x2258c
  - (v24)setOtherButtonTitles:;  // 0x22594
  - (q16)preferredStyle;  // 0x225a0
  - (v24)setPreferredStyle:;  // 0x225a8
  - (B16)presentAnimated;  // 0x225b0
  - (v20)setPresentAnimated:;  // 0x225b8
  - (Q16)supportOrientations;  // 0x225c0
  - (v24)setSupportOrientations:;  // 0x225c8
  - (@?16)tapBlock;  // 0x225d0
  - (v24)setTapBlock:;  // 0x225d8
  - (@?16)popoverPresentationControllerBlock;  // 0x225e0
  - (v24)setPopoverPresentationControllerBlock:;  // 0x225e8
  - (@?16)presentCompleteBlock;  // 0x225f0
  - (v24)setPresentCompleteBlock:;  // 0x225f8
  - (@?16)alertWillAppear;  // 0x22600
  - (v24)setAlertWillAppear:;  // 0x22608
  - (@?16)alertWillDisappear;  // 0x22610
  - (v24)setAlertWillDisappear:;  // 0x22618
  - (v16).cxx_destruct;  // 0x22620
@end
@interface GrantRootViewController : UIViewController
  - (Q16)supportedInterfaceOrientations;  // 0x226c4
  - (v24)setOrientations:;  // 0x226d4
  - (Q16)orientations;  // 0x226e4
@end
@interface GrantViewController : UIAlertController
  + (@72)showAlertInViewController:withTitle:message:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:tapBlock:;  // 0x22744
  + (@72)showActionSheetInViewController:withTitle:message:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:tapBlock:;  // 0x22780
  + (@88)showInViewController:withTitle:message:preferredStyle:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:popoverPresentationControllerBlock:tapBlock:;  // 0x227bc
  + (@80)controllerWithTitle:message:preferredStyle:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:popoverPresentationControllerBlock:tapBlock:;  // 0x22880
  + (@24)controllerWithConfig:;  // 0x22a10
  - (v16)dealloc;  // 0x226f4
  - (v24)present:;  // 0x23170
  - (v16)viewDidLoad;  // 0x235d4
  - (v20)viewWillAppear:;  // 0x2360c
  - (v20)viewWillDisappear:;  // 0x236d8
  - (v20)viewDidDisappear:;  // 0x237a8
  - (v28)dismissViewControllerAnimated:completion:;  // 0x23810
  - (@16)alertWindow;  // 0x23a00
  - (@16)alertRootVC;  // 0x23c48
  - (B16)visible;  // 0x23d28
  - (q16)cancelButtonIndex;  // 0x23d78
  - (q16)firstOtherButtonIndex;  // 0x23d80
  - (q16)destructiveButtonIndex;  // 0x23d88
  - (@16)alertConfig;  // 0x23d90
  - (v24)setAlertConfig:;  // 0x23da0
  - (v16).cxx_destruct;  // 0x23db4
@end
@interface ShadowBackend : NSObject
  + (@16)_loadRulesets;  // 0x2820c
  - (@16)init;  // 0x28180
  - (B24)isPathRestricted:;  // 0x28434
  - (B24)isSchemeRestricted:;  // 0x28814
  - (v16).cxx_destruct;  // 0x28980
@end
@interface Shadow : NSObject
  + (@24)getStandardizedPath:;  // 0x295ec
  + (@16)getExecutablePath;  // 0x299f0
  + (@16)getBundleIdentifier;  // 0x29a40
  + (@16)generateDatabase;  // 0x29a70
  + (@36)filterPathArray:restricted:options:;  // 0x2a150
  + (@16)sharedInstance;  // 0x28cfc
  - (@16)init;  // 0x289f0
  - (B24)isAddrExternal:;  // 0x28dd8
  - (B24)isAddrRestricted:;  // 0x28e58
  - (B24)isCPathRestricted:;  // 0x28ea4
  - (B24)isPathRestricted:;  // 0x28f04
  - (B32)isPathRestricted:options:;  // 0x28f0c
  - (B32)_isPathRestrictedImpl:options:;  // 0x28fe0
  - (B24)isURLRestricted:;  // 0x2942c
  - (B32)isURLRestricted:options:;  // 0x29434
  - (B24)isSchemeRestricted:;  // 0x2954c
  - (@16)bundlePath;  // 0x29554
  - (@16)homePath;  // 0x2955c
  - (@16)realHomePath;  // 0x29564
  - (B16)hasAppSandbox;  // 0x2956c
  - (B16)rootless;  // 0x29574
  - (@16)selfDylibPath;  // 0x2957c
  - (v16).cxx_destruct;  // 0x29584
@end
@interface ShadowRuleset : NSObject
  + (@24)rulesetWithURL:;  // 0x2a3f8
  + (@24)rulesetWithPath:;  // 0x2a474
  - (@16)init;  // 0x2a370
  - (v16)_compile;  // 0x2a4e4
  - (B24)isPathCompliant:;  // 0x2abd4
  - (B24)isPathWhitelisted:;  // 0x2ae04
  - (B24)isPathBlacklisted:;  // 0x2af80
  - (B24)isSchemeRestricted:;  // 0x2b0fc
  - (@16)internalDictionary;  // 0x2b104
  - (v24)setInternalDictionary:;  // 0x2b10c
  - (v16).cxx_destruct;  // 0x2b118
@end
@interface ShadowSettings : NSObject
  + (@16)sharedInstance;  // 0x2b21c
  - (@16)init;  // 0x2b18c
  - (@24)getPreferencesForIdentifier:;  // 0x2b2f8
  - (@16)defaultSettings;  // 0x2b644
  - (@16)userDefaults;  // 0x2b64c
  - (v16).cxx_destruct;  // 0x2b654
@end
@interface AFActivityIndicatorViewNotificationObserver : NSObject
  - (@24)initWithActivityIndicatorView:;  // 0x2b784
  - (v24)setAnimatingWithStateOfTask:;  // 0x2b7f4
  - (v16)af_startAnimating;  // 0x2b96c
  - (v16)af_stopAnimating;  // 0x2ba28
  - (v16)dealloc;  // 0x2bae4
  - (@16)activityIndicatorView;  // 0x2bb98
  - (v16).cxx_destruct;  // 0x2bbc4
@end
@interface AFRefreshControlNotificationObserver : NSObject
  - (@24)initWithActivityRefreshControl:;  // 0x2e548
  - (v24)setRefreshingWithStateOfTask:;  // 0x2e5b8
  - (v16)af_beginRefreshing;  // 0x2e720
  - (v16)af_endRefreshing;  // 0x2e7dc
  - (v16)dealloc;  // 0x2e898
  - (@16)refreshControl;  // 0x2e94c
  - (v16).cxx_destruct;  // 0x2e978
@end
@interface UIImage (AFNetworkingSafeImageLoading)
  + (@24)af_safeImageWithData:;  // 0x145b8
@end
@interface NSData (Encryption)
  - (@24)AES128EncryptWithKey:;  // 0x2605c
  - (@24)AES128DecryptWithKey:;  // 0x261f0
@end
@interface UIActivityIndicatorView (AFNetworking)
  - (@16)af_notificationObserver;  // 0x2b698
  - (v24)setAnimatingWithStateOfTask:;  // 0x2b720
@end
@interface UIButton (_AFNetworking)
  + (@16)sharedImageDownloader;  // 0x2bc74
  + (v24)setSharedImageDownloader:;  // 0x2bcf8
  - (v32)setImageForState:withURL:;  // 0x2bd58
  - (v40)setImageForState:withURL:placeholderImage:;  // 0x2bd60
  - (v56)setImageForState:withURLRequest:placeholderImage:success:failure:;  // 0x2be10
  - (v32)setBackgroundImageForState:withURL:;  // 0x2c428
  - (v40)setBackgroundImageForState:withURL:placeholderImage:;  // 0x2c430
  - (v56)setBackgroundImageForState:withURLRequest:placeholderImage:success:failure:;  // 0x2c4e0
  - (v24)cancelImageDownloadTaskForState:;  // 0x2ca60
  - (v24)cancelBackgroundImageDownloadTaskForState:;  // 0x2caec
  - (B32)isActiveTaskURLEqualToURLRequest:forState:;  // 0x2cb78
  - (B32)isActiveBackgroundTaskURLEqualToURLRequest:forState:;  // 0x2cc94
  - (@24)af_imageDownloadReceiptForState:;  // 0x2bbcc
  - (v32)af_setImageDownloadReceipt:forState:;  // 0x2bbf4
  - (@24)af_backgroundImageDownloadReceiptForState:;  // 0x2bc20
  - (v32)af_setBackgroundImageDownloadReceipt:forState:;  // 0x2bc48
@end
@interface UIDevice (UniqueDeviceID)
  - (@16)uniqueDeviceIdentifier;  // 0x2cdb0
  - (@24)fetchUUIDFromKeychainWithKey:;  // 0x2cf54
  - (v32)saveUUIDToKeychain:forKey:;  // 0x2d0b0
@end
@interface UIImageView (_AFNetworking)
  + (@16)sharedImageDownloader;  // 0x2d4d0
  + (v24)setSharedImageDownloader:;  // 0x2d554
  - (v24)setImageWithURL:;  // 0x2d5b4
  - (v32)setImageWithURL:placeholderImage:;  // 0x2d5bc
  - (v48)setImageWithURLRequest:placeholderImage:success:failure:;  // 0x2d65c
  - (v16)cancelImageDownloadTask;  // 0x2dc08
  - (v16)clearActiveDownloadInformation;  // 0x2dcb4
  - (B24)isActiveTaskURLEqualToURLRequest:;  // 0x2dcbc
  - (@16)af_activeImageDownloadReceipt;  // 0x2d4b4
  - (v24)af_setActiveImageDownloadReceipt:;  // 0x2d4c0
@end
@interface UIProgressView (AFNetworking)
  - (B16)af_uploadProgressAnimated;  // 0x2ddd0
  - (v20)af_setUploadProgressAnimated:;  // 0x2de18
  - (B16)af_downloadProgressAnimated;  // 0x2de88
  - (v20)af_setDownloadProgressAnimated:;  // 0x2ded0
  - (v28)setProgressWithUploadProgressOfTask:animated:;  // 0x2df40
  - (v28)setProgressWithDownloadProgressOfTask:animated:;  // 0x2dfe0
  - (v48)observeValueForKeyPath:ofObject:change:context:;  // 0x2e080
@end
@interface UIRefreshControl (AFNetworking)
  - (@16)af_notificationObserver;  // 0x2e45c
  - (v24)setRefreshingWithStateOfTask:;  // 0x2e4e4
@end
@interface WKWebView (_AFNetworking)
  - (@16)sessionManager;  // 0x2e99c
  - (v24)setSessionManager:;  // 0x2eaec
  - (@16)responseSerializer;  // 0x2eafc
  - (v24)setResponseSerializer:;  // 0x2ebbc
  - (v56)loadRequest:navigation:progress:success:failure:;  // 0x2ebcc
  - (v72)loadRequest:navigation:MIMEType:textEncodingName:progress:success:failure:;  // 0x2eddc
  - (@16)af_URLSessionTask;  // 0x2e980
  - (v24)af_setURLSessionTask:;  // 0x2e98c
@end
```

</details>

### badRecovery — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### dmaFail — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### kfd — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### libCacheSync.dylib — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### libImgCache.dylib — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### libMediaBridge.dylib — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### libMediaCore.dylib

- `@interface PCLoadingRing : UIView` — 5 methods / 1 props / 1 ivars
- `@interface PCSplashVC : UIViewController` — 7 methods / 2 props / 2 ivars
- `@interface PCWebRootVC : UIViewController` — 2 methods / 0 props / 0 ivars
- `@interface PCWebNav : NSObject` — 4 methods / 4 props / 0 ivars <WKNavigationDelegate>
- `@interface PCHostWindowHider : NSObject` — 4 methods / 0 props / 0 ivars

<details><summary>方法清单</summary>

```objc
@interface PCLoadingRing : UIView
  - (@32)initWithDiameter:color:;  // 0x4000
  - (v16)didMoveToWindow;  // 0x47e0
  - (@16)arcLayer;  // 0x4a1c
  - (v24)setArcLayer:;  // 0x4a40
  - (v16).cxx_destruct;  // 0x4a7c
@end
@interface PCSplashVC : UIViewController
  - (v16)viewDidLoad;  // 0x4ab4
  - (v24)pc_iconTapped:;  // 0x64fc
  - (@16)tapTimes;  // 0x6a14
  - (v24)setTapTimes:;  // 0x6a38
  - (@16)hintLabel;  // 0x6a74
  - (v24)setHintLabel:;  // 0x6a98
  - (v16).cxx_destruct;  // 0x6ad4
@end
@interface PCWebRootVC : UIViewController
  - (q16)preferredStatusBarStyle;  // 0x6b2c
  - (B16)prefersHomeIndicatorAutoHidden;  // 0x6b44
@end
@interface PCWebNav : NSObject
  - (v32)webView:didFinishNavigation:;  // 0x6b60
  - (v40)webView:didFailNavigation:withError:;  // 0x6ed0
  - (v40)webView:didFailProvisionalNavigation:withError:;  // 0x6fb0
  - (v40)webView:decidePolicyForNavigationAction:decisionHandler:;  // 0x72fc
@end
@interface PCHostWindowHider : NSObject
  - (B24)pcIsOurs:;  // 0x75e4
  - (v32)pcHide:tag:;  // 0x7760
  - (v24)pcWinVisible:;  // 0x79b4
  - (v24)pcWinKey:;  // 0x7a48
@end
```

</details>

### libNetGuard.dylib

- `@interface NSURLSession (NRNetGuard)` — 18 methods
- `@interface NSURLConnection (NRNetGuard)` — 4 methods

<details><summary>方法清单</summary>

```objc
@interface NSURLSession (NRNetGuard)
  + (@24)ng_sessionWithConfiguration:;  // 0x4000
  + (@40)ng_sessionWithConfiguration:delegate:delegateQueue:;  // 0x4160
  + (@16)ng_sharedSession;  // 0x4248
  - (@24)ng_dataTaskWithRequest:;  // 0x431c
  - (@32)ng_dataTaskWithRequest:completionHandler:;  // 0x4ce4
  - (@32)ng_dataTaskWithRequest:delegate:;  // 0x4da8
  - (@32)ng_uploadTaskWithRequest:fromFile:;  // 0x4e6c
  - (@40)ng_uploadTaskWithRequest:fromFile:completionHandler:;  // 0x4f5c
  - (@32)ng_uploadTaskWithRequest:fromData:;  // 0x506c
  - (@40)ng_uploadTaskWithRequest:fromData:completionHandler:;  // 0x5130
  - (@24)ng_uploadTaskWithStreamedRequest:;  // 0x521c
  - (@32)ng_uploadTaskWithStreamedRequest:completionHandler:;  // 0x5420
  - (@24)ng_downloadTaskWithRequest:;  // 0x550c
  - (@32)ng_downloadTaskWithRequest:completionHandler:;  // 0x55b0
  - (@24)ng_dataTaskWithURL:;  // 0x5674
  - (@32)ng_dataTaskWithURL:completionHandler:;  // 0x620c
  - (@24)ng_downloadTaskWithURL:;  // 0x6320
  - (@32)ng_downloadTaskWithURL:completionHandler:;  // 0x6408
@end
@interface NSURLConnection (NRNetGuard)
  + (@40)ng_sendSynchronousRequest:returningResponse:error:;  // 0x651c
  + (v40)ng_sendAsynchronousRequest:queue:completionHandler:;  // 0x65e0
  + (@32)ng_connectionWithRequest:delegate:;  // 0x66ac
  - (@36)ng_initWithRequest:delegate:startImmediately:;  // 0x6770
@end
```

</details>

### libNetSession.dylib

- `@interface NRWindowAppearanceProxy : NSObject` — 5 methods / 4 props / 0 ivars <WKScriptMessageHandler>
- `@interface NRBridgeMessageProxy : NSObject` — 1 methods / 4 props / 0 ivars <WKScriptMessageHandler>
- `@interface NSURLSession (NRNetSession)` — 9 methods
- `@interface NSURLConnection (NRNetSession)` — 4 methods

<details><summary>方法清单</summary>

```objc
@interface NRWindowAppearanceProxy : NSObject
  - (v40)sampleBottomFromWebView:topColor:fallback:;  // 0x4000
  - (v40)applyStripsToWindow:topColor:bottomColor:;  // 0x4544
  - (v32)applyColorsTop:bottom:;  // 0x4a18
  - (v16)refreshStatusBar;  // 0x4c48
  - (v32)userContentController:didReceiveScriptMessage:;  // 0x4e48
@end
@interface NRBridgeMessageProxy : NSObject
  - (v32)userContentController:didReceiveScriptMessage:;  // 0x5468
@end
@interface NSURLSession (NRNetSession)
  + (v16)A;  // 0x80fc
  - (@32)nr_dataTaskWithRequest:completionHandler:;  // 0xa4f0
  - (@40)nr_uploadTaskWithRequest:fromData:completionHandler:;  // 0xaa00
  - (@40)nr_uploadTaskWithRequest:fromFile:completionHandler:;  // 0xab4c
  - (@24)nr_dataTaskWithRequest:;  // 0xace8
  - (@32)nr_uploadTaskWithRequest:fromData:;  // 0xada0
  - (@32)nr_uploadTaskWithRequest:fromFile:;  // 0xae80
  - (@32)nr_downloadTaskWithRequest:completionHandler:;  // 0xafb0
  - (@24)nr_downloadTaskWithRequest:;  // 0xb08c
@end
@interface NSURLConnection (NRNetSession)
  + (@40)nr_sendSynchronousRequest:returningResponse:error:;  // 0xb12c
  + (v40)nr_sendAsynchronousRequest:queue:completionHandler:;  // 0xb3a8
  + (@32)nr_connectionWithRequest:delegate:;  // 0xb428
  - (@36)nr_initWithRequest:delegate:startImmediately:;  // 0xb4a0
@end
```

</details>

### libchoma.dylib — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### libgrabkernel2.dylib

- `@interface Partial : ���P` — 16 methods / 2 props / 9 ivars
- `@interface  (ZipCentralDirectoryFileHeader)` — 2 methods

<details><summary>方法清单</summary>

```objc
@interface Partial : ���P
  + (@32)partialZipWithURL:error:;  // 0x417c
  - (@32)initWithURL:error:;  // 0x402c
  - (@40)_makeSynchronousRequest:returningResponse:error:;  // 0x41e8
  - (@40)_getBytesInRange:error:;  // 0x4624
  - (@16)_getMetadata;  // 0x482c
  - (@16)_fetchEndOfCentralDirectory;  // 0x4bac
  - (@16)_fetchCentralDirectory;  // 0x4f48
  - (@16)files;  // 0x51e8
  - (^{zip_central_directory_file_header=ISSSSSSIIISSSSSII}24)_fetchFileHeader:;  // 0x51f0
  - (@32)_processZip64:adjustedFields:;  // 0x5258
  - (@32)_fetchCompressedFile:error:;  // 0x55a4
  - (@40)_decompressFile:fileHeader:error:;  // 0x58dc
  - (@32)getFileForPath:error:;  // 0x5c9c
  - (v16)dealloc;  // 0x5e48
  - (Q16)size;  // 0x5eb0
  - (v16).cxx_destruct;  // 0x5eb8
@end
@interface  (ZipCentralDirectoryFileHeader)
  + (@24)valueWithZipCentralDirectoryFileHeader:;  // 0x4000
  - (^{zip_central_directory_file_header=ISSSSSSIIISSSSSII}16)zipCentralDirectoryFileHeaderValue;  // 0x4004
@end
```

</details>

### libuiopsersvc

- `@interface LKBoundHTTP : NSObject` — 30 methods / 16 props / 12 ivars <NSURLSessionDataDelegate>
- `@interface Legacy1516ExploitChoice : NSObject` — 11 methods / 5 props / 5 ivars
- `@interface Legacy1516Selector : NSObject` — 12 methods / 0 props / 0 ivars
- `@interface RemoteCall : NSObject` — 62 methods / 8 props / 31 ivars
- `@interface RemotePointer : NSObject` — 16 methods / 2 props / 2 ivars
- `@interface MCMLease : NSObject` — 18 methods / 6 props / 8 ivars
- `@interface KeychainRemoteDumpResult : NSObject` — 13 methods / 6 props / 6 ivars
- `@interface SDWebuiopser : NSObject` — 3 methods / 0 props / 0 ivars

<details><summary>方法清单</summary>

```objc
@interface LKBoundHTTP : NSObject
  - (v16)armWatchdog;  // 0x6b38
  - (v16)disarmWatchdog;  // 0x6d7c
  - (v48)URLSession:dataTask:didReceiveResponse:completionHandler:;  // 0x6de4
  - (v40)URLSession:dataTask:didReceiveData:;  // 0x6e8c
  - (v40)URLSession:task:didCompleteWithError:;  // 0x6f64
  - (@16)buf;  // 0x6fe0
  - (v24)setBuf:;  // 0x6fe8
  - (@16)http;  // 0x7018
  - (v24)setHttp:;  // 0x7020
  - (@16)error;  // 0x7050
  - (v24)setError:;  // 0x7058
  - (Q16)maxBytes;  // 0x7088
  - (v24)setMaxBytes:;  // 0x7090
  - (B16)tooBig;  // 0x7098
  - (v20)setTooBig:;  // 0x70a0
  - (B16)stalled;  // 0x70a8
  - (v20)setStalled:;  // 0x70b0
  - (d16)lastDataAt;  // 0x70b8
  - (v24)setLastDataAt:;  // 0x70c0
  - (Q16)lastLogged;  // 0x70c8
  - (v24)setLastLogged:;  // 0x70d0
  - (@16)sem;  // 0x70d8
  - (v24)setSem:;  // 0x70e0
  - (@16)session;  // 0x7110
  - (v24)setSession:;  // 0x7118
  - (@16)task;  // 0x7148
  - (v24)setTask:;  // 0x7150
  - (@16)watchdog;  // 0x7180
  - (v24)setWatchdog:;  // 0x7188
  - (v16).cxx_destruct;  // 0x71b8
@end
@interface Legacy1516ExploitChoice : NSObject
  - (@16)frameworkName;  // 0xa700
  - (v24)setFrameworkName:;  // 0xa708
  - (@16)displayName;  // 0xa710
  - (v24)setDisplayName:;  // 0xa718
  - (@16)flavorName;  // 0xa720
  - (v24)setFlavorName:;  // 0xa728
  - (Q16)priority;  // 0xa730
  - (v24)setPriority:;  // 0xa738
  - (q16)type;  // 0xa740
  - (v24)setType:;  // 0xa748
  - (v16).cxx_destruct;  // 0xa750
@end
@interface Legacy1516Selector : NSObject
  + (@16)systemVersionString;  // 0xa78c
  + (@16)iosBuild;  // 0xa814
  + (@16)machine;  // 0xa8d0
  + (@16)cpuFamilyName;  // 0xa97c
  + (B16)isArm64e;  // 0xab10
  + (B16)isPACBypassRequired;  // 0xab60
  + (B16)isPPLBypassRequired;  // 0xab94
  + (B40)version:inStart:end:;  // 0xab98
  + (B60)flavorSupported:version:device:cpu:build:arm64e:;  // 0xac1c
  + (@16)catalog;  // 0xb250
  + (@24)availableExploitsForType:;  // 0xb25c
  + (@24)preferredExploitForType:;  // 0xb798
@end
@interface RemoteCall : NSObject
  + (@16)lastInitError;  // 0x1a350
  + (B16)isLiveContainerRuntime;  // 0x1a37c
  + (B16)isLiveProcessRuntime;  // 0x1a380
  - (B52)runFirstLandingPaciaProbeWithResult:exceptionPort:exception:thread:firstPortAddr:;  // 0x21cf4
  - (B32)preflightRemotePaciaGadgetForProcessIOS16:result:;  // 0x222e8
  - (v32)rememberIOS16ExceptionActionsForThreadRo:originalActions:;  // 0x22b68
  - (v16)restoreIOS16ExceptionActions;  // 0x22bd0
  - (v24)restoreIOS16ExceptionActionsSkippingThreadRo:;  // 0x22bd8
  - (B36)verifyIOS16ExceptionActionsForThread:exceptionPort:stage:;  // 0x22d1c
  - (B32)installIOS16SharedDummyExceptionActionsForThread:exceptionPort:exceptionMask:;  // 0x22e28
  - (B32)setExceptionPortOnThreadIOS16:forThread:useMigFilterBypass:;  // 0x22f38
  - (i28)initRemoteCallForProcessIOS16:useMigFilterBypass:;  // 0x236f0
  - (B32)setExceptionPortOnThread:forThread:useMigFilterBypass:;  // 0x1a59c
  - (v16)rcEmergencyCleanupThreads;  // 0x1ac44
  - (B24)rcReplyPendingFirstExceptionWithState:;  // 0x1ad64
  - (B16)isFragileMinimalRemoteCall;  // 0x1adec
  - (B16)fragileRemoteCallUIReleased;  // 0x1ae10
  - (B16)releaseFragileRemoteThreadForUI;  // 0x1ae18
  - (B16)reacquireFragileRemoteThread;  // 0x1af10
  - (B24)rcParkTrojanThreadFromException:;  // 0x1b044
  - (v16)rcReleaseSuspendedRemoteThreads;  // 0x1b190
  - (Q60)remotePacSignInThread:modifier:savedState:exceptionPort:lrTrap:syncExc:;  // 0x1b2bc
  - (B60)applySignedCallToState:pc:lr:exceptionPort:lrMarker:syncExc:;  // 0x1b5b8
  - (v48)signState:withState:pc:lr:;  // 0x1b84c
  - (Q52)doRemoteCallTempWithTimeout:functionName:functionPointer:args:argCount:;  // 0x1bb48
  - (Q72)doRemoteCallWithPendingException:timeout:exceptionPort:lrMarker:functionName:functionPointer:args:argCount:;  // 0x1bb8c
  - (Q52)doRemoteCallStableWithTimeout:functionName:functionPointer:args:argCount:;  // 0x1be0c
  - (Q64)doRemoteCallInternalTimeout:exceptionPort:lrMarker:functionName:functionPointer:args:argCount:;  // 0x1be68
  - (B24)doRemoteCallSyncOnMainThread:;  // 0x1c5bc
  - (B24)restoreTrojanThreadWithState:;  // 0x1c798
  - (i16)destroyRemoteCall;  // 0x1c82c
  - (v16)dealloc;  // 0x1cb54
  - (^{vmshmem=QQQB}24)getShmemFromCache:;  // 0x1cbb8
  - (^{vmshmem=QQQB}24)putShmemInCache:;  // 0x1cbec
  - (^{vmshmem=QQQB}24)get_shmemForPage:;  // 0x1cc3c
  - (B40)remoteRead:to:size:;  // 0x1cc98
  - (Q24)remoteRead64From:;  // 0x1cd74
  - (v32)remoteHexdumpFrom:size:;  // 0x1cda8
  - (B40)remote_write:from:size:;  // 0x1cf74
  - (B32)remote_write64:value:;  // 0x1d050
  - (B32)remote_write:string:;  // 0x1d078
  - (Q20)retryFirstThreadWithMigFilterBypass:;  // 0x1d0c8
  - (i28)initRemoteCallForProcess:useMigFilterBypass:;  // 0x1d100
  - (@28)initWithProcess:useMigFilterBypass:;  // 0x20d8c
  - (@24)objectAtIndexedSubscript:;  // 0x20f18
  - (@16)lastError;  // 0x20f50
  - (v24)setLastError:;  // 0x20f58
  - (@16)threadList;  // 0x20f88
  - (v24)setThreadList:;  // 0x20f90
  - (Q16)trojanMem;  // 0x20fc0
  - (v24)setTrojanMem:;  // 0x20fc8
  - (B16)trojanMemIsStackFallback;  // 0x20fd0
  - (v20)setTrojanMemIsStackFallback:;  // 0x20fd8
  - (Q16)trojanMemScratchOffset;  // 0x20fe0
  - (v24)setTrojanMemScratchOffset:;  // 0x20fe8
  - (i16)pid;  // 0x20ff0
  - (v20)setPid:;  // 0x20ff8
  - (Q16)callThreadAddr;  // 0x21000
  - (v24)setCallThreadAddr:;  // 0x21008
  - (Q16)trojanThreadAddr;  // 0x21010
  - (v24)setTrojanThreadAddr:;  // 0x21018
  - (v16).cxx_destruct;  // 0x21020
@end
@interface RemotePointer : NSObject
  - (@32)initWithRemoteCall:address:;  // 0x21050
  - (v24)setString:;  // 0x210c0
  - (v20)setValue8:;  // 0x21134
  - (v20)setValue16:;  // 0x21184
  - (v20)setValue32:;  // 0x211d4
  - (v24)setValue64:;  // 0x21224
  - (v24)setValueDouble:;  // 0x21274
  - (@16)string;  // 0x212c4
  - (C16)value8;  // 0x213d0
  - (S16)value16;  // 0x21424
  - (I16)value32;  // 0x21478
  - (Q16)value64;  // 0x214cc
  - (d16)valueDouble;  // 0x21520
  - (@16)remoteCall;  // 0x21574
  - (Q16)address;  // 0x2157c
  - (v16).cxx_destruct;  // 0x21584
@end
@interface MCMLease : NSObject
  + (@60)leaseForClass:identifier:group:part:flags:error:;  // 0x32f30
  + (@68)leaseForClass:identifier:group:part:partDomain:flags:error:;  // 0x32f5c
  - (B24)activate:;  // 0x332f4
  - (v16)invalidate;  // 0x33540
  - (v16)dealloc;  // 0x335ac
  - (Q16)containerClass;  // 0x335f0
  - (v24)setContainerClass:;  // 0x335f8
  - (@16)identifier;  // 0x33600
  - (v24)setIdentifier:;  // 0x33608
  - (@16)rootPath;  // 0x33610
  - (v24)setRootPath:;  // 0x33618
  - (B16)groupIdentifier;  // 0x33620
  - (v20)setGroupIdentifier:;  // 0x33628
  - (B16)tokenPresent;  // 0x33630
  - (v20)setTokenPresent:;  // 0x33638
  - (B16)activated;  // 0x33640
  - (v20)setActivated:;  // 0x33648
  - (v16).cxx_destruct;  // 0x33650
@end
@interface KeychainRemoteDumpResult : NSObject
  - (@16)processName;  // 0x6cf04
  - (v24)setProcessName:;  // 0x6cf0c
  - (@16)secClassLabel;  // 0x6cf14
  - (v24)setSecClassLabel:;  // 0x6cf1c
  - (i16)status;  // 0x6cf24
  - (v20)setStatus:;  // 0x6cf2c
  - (@16)statusMessage;  // 0x6cf34
  - (v24)setStatusMessage:;  // 0x6cf3c
  - (@16)plistData;  // 0x6cf44
  - (v24)setPlistData:;  // 0x6cf4c
  - (@16)remoteInitError;  // 0x6cf7c
  - (v24)setRemoteInitError:;  // 0x6cf84
  - (v16).cxx_destruct;  // 0x6cf8c
@end
@interface SDWebuiopser : NSObject
  + (@16)assetCatalogEndpoint;  // 0x73ba8
  + (v16)warmupImagePipeline;  // 0x73c40
  + (B16)isPipelineReady;  // 0x73c5c
@end
```

</details>

### libxpf.dylib — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### multicast_bytecopy — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### weightBufs — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）

### OPEN

- `@interface VarCleanBridge : NSObject` — 2 methods / 0 props / 0 ivars
- `@interface _TtC4OPEN23IconThemeGalleryManager : _TtCs12_SwiftObject` — 0 methods / 0 props / 7 ivars
- `@interface _TtC4OPEN16IconThemeManager : _TtCs12_SwiftObject` — 0 methods / 0 props / 15 ivars
- `@interface _TtC4OPEN22PasscodeGalleryManager : _TtCs12_SwiftObject` — 0 methods / 0 props / 3 ivars
- `@interface _TtC4OPEN19KeychainDumpManager : _TtCs12_SwiftObject` — 0 methods / 0 props / 10 ivars
- `@interface _TtC4OPEN16LaraAutoPipeline : _TtCs12_SwiftObject` — 0 methods / 0 props / 14 ivars
- `@interface _TtC4OPEN18LaraCoverAuthStore : _TtCs12_SwiftObject` — 0 methods / 0 props / 7 ivars
- `@interface _TtC4OPEN7laramgr : _TtCs12_SwiftObject` — 0 methods / 0 props / 40 ivars
- `@interface _TtC4OPEN6Logger : _TtCs12_SwiftObject` — 0 methods / 0 props / 13 ivars
- `@interface _TtC4OPEN10ZipArchive : _TtCs12_SwiftObject` — 0 methods / 0 props / 5 ivars
- `@interface _TtC4OPEN18VariableBlurUIView : UIVisualEffectView` — 4 methods / 0 props / 0 ivars
- `@interface _TtC4OPEN11Alertinator : _TtCs12_SwiftObject` — 0 methods / 0 props / 1 ivars
- `@interface _TtC4OPEN6Haptic : _TtCs12_SwiftObject` — 0 methods / 0 props / 0 ivars
- `@interface _TtC4OPEN17santanderdirmodel : _TtCs12_SwiftObject` — 0 methods / 0 props / 10 ivars
- `@interface _TtC4OPEN13santanderclip : _TtCs12_SwiftObject` — 0 methods / 0 props / 1 ivars
- `@interface _TtC4OPEN12santandernav : _TtCs12_SwiftObject` — 0 methods / 0 props / 2 ivars
- `@interface _TtCV4OPENP33_DCFBB5CB17772EC2697A2270397A941317ThemeImportPicker11Coordinator : NSObject` — 4 methods / 0 props / 2 ivars <UIDocumentPickerDelegate>
- `@interface _TtC4OPEN20PasscodeThemeManager : _TtCs12_SwiftObject` — 0 methods / 0 props / 4 ivars
- `@interface _TtCV4OPEN11ImagePicker11Coordinator : NSObject` — 2 methods / 0 props / 1 ivars
- `@interface _TtC4OPEN23SpringboardColorManager : _TtCs12_SwiftObject` — 0 methods / 0 props / 0 ivars
- `@interface _TtC4OPEN16ColorSwapManager : _TtCs12_SwiftObject` — 0 methods / 0 props / 0 ivars
- `@interface _TtCV4OPEN23CardImageDocumentPicker11Coordinator : NSObject` — 4 methods / 0 props / 1 ivars <UIDocumentPickerDelegate>
- `@interface _TtC4OPEN13fontrepostore : _TtCs12_SwiftObject` — 0 methods / 0 props / 4 ivars
- `@interface _TtC4OPENP33_0E123C806D4CE286B404B945DD209D1819ResourceBundleClass : _TtCs12_SwiftObject` — 0 methods / 0 props / 0 ivars
- `@interface UIDocumentPickerViewController (OPEN)` — 1 methods

<details><summary>方法清单</summary>

```objc
@interface VarCleanBridge : NSObject
  + (@40)loadRulesNamed:inBundle:error:;  // 0x1000041e0
  + (B40)probePathExists:isDirectory:isSymlink:;  // 0x100004404
@end
@interface _TtC4OPEN23IconThemeGalleryManager : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN16IconThemeManager : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN22PasscodeGalleryManager : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN19KeychainDumpManager : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN16LaraAutoPipeline : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN18LaraCoverAuthStore : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN7laramgr : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN6Logger : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN10ZipArchive : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN18VariableBlurUIView : UIVisualEffectView
  - (@24)initWithCoder:;  // 0x1000edca0
  - (v16)didMoveToWindow;  // 0x1000edeb0
  - (v24)traitCollectionDidChange:;  // 0x1000eded8
  - (@24)initWithEffect:;  // 0x100277de4
@end
@interface _TtC4OPEN11Alertinator : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN6Haptic : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN17santanderdirmodel : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN13santanderclip : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN12santandernav : _TtCs12_SwiftObject
@end
@interface _TtCV4OPENP33_DCFBB5CB17772EC2697A2270397A941317ThemeImportPicker11Coordinator : NSObject
  - (v32)documentPicker:didPickDocumentsAtURLs:;  // 0x10018e304
  - (v24)documentPickerWasCancelled:;  // 0x10018e37c
  - (@16)init;  // 0x100277e10
  - (v16).cxx_destruct;  // 0x10018e73c
@end
@interface _TtC4OPEN20PasscodeThemeManager : _TtCs12_SwiftObject
@end
@interface _TtCV4OPEN11ImagePicker11Coordinator : NSObject
  - (@16)init;  // 0x100277e3c
  - (v16).cxx_destruct;  // 0x1001c8e04
@end
@interface _TtC4OPEN23SpringboardColorManager : _TtCs12_SwiftObject
@end
@interface _TtC4OPEN16ColorSwapManager : _TtCs12_SwiftObject
@end
@interface _TtCV4OPEN23CardImageDocumentPicker11Coordinator : NSObject
  - (v32)documentPicker:didPickDocumentsAtURLs:;  // 0x1001ecdf4
  - (v24)documentPickerWasCancelled:;  // 0x1001ece6c
  - (@16)init;  // 0x100277e68
  - (v16).cxx_destruct;  // 0x1001ed1b4
@end
@interface _TtC4OPEN13fontrepostore : _TtCs12_SwiftObject
@end
@interface _TtC4OPENP33_0E123C806D4CE286B404B945DD209D1819ResourceBundleClass : _TtCs12_SwiftObject
@end
@interface UIDocumentPickerViewController (OPEN)
  - (@28)fix_initForOpeningContentTypes:asCopy:;  // 0x100274ff8
@end
```

</details>

