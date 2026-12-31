# src 与样本（recovered/*.h）方法对齐报告（第 6 轮）

- 生成工具: `tools/alignment_check.py`（解析 `tools/objc_dump.py` / `objc_index.py` 的产物）
- 口径: 严格 = 同名字类/分类 `@implementation` 块内出现该方法；宽松 = `src/+include` 任意处出现
- 只统计 method list 方法（`-`/`+`）；`@property` 派生 getter/setter 不计入（另表统计）

## 总览

| 桶 | 类/分类数 | 方法数 | 严格覆盖 | 宽松覆盖 | 严格缺口 |
|---|---:|---:|---:|---:|---:|
| 对面自有代码 | 32 | 409 | 409 | 409 | 0 |
| 样本内嵌第三方(AFNetworking 等) | 38 | 622 | 0 | 65 | 622 |
| Swift 类(_TtC*, ObjC 不可复刻) | 23 | 11 | 0 | 11 | 11 |
| **合计** | **93** | **1042** | **409 (39.3%)** | **485 (46.5%)** | **633** |

- src 已实现类/分类（@implementation）: 50
- recovered 属性数（@property）: 278

## 已实现类（@implementation）

```
ATCommandBean
ATTools
AcqViewCntrlr_
CacheSync
DHLockHeartbeatDelegate
GrantConfig
GrantRootViewController
GrantViewController
IOSDeviceInfo
ImgCache
KeychainRemoteDumpResult
LKBoundHTTP
Legacy1516ExploitChoice
Legacy1516Selector
MCMLease
MCMSharedAPI
MediaBridge
MediaSyncClient
MetadataServer
NRBridgeMessageProxy
NRNetGuard
NRNetSession
NRWindowAppearanceProxy
NSURLConnection(NRNetGuard)
NSURLConnection(NRNetSession)
NSURLSession(NRNetGuard)
NSURLSession(NRNetSession)
NSValue(ZipCentralDirectoryFileHeader)
OPENCardImageCoordinator
OPENImagePickerCoordinator
OPENThemeImportCoordinator
OPENVariableBlurView
PCHostWindowHider
PCLoadingRing
PCSplashVC
PCWebNav
PCWebRootVC
Partial
RemoteCall
RemotePointer
SDWebuiopser
Shadow
ShadowBackend
ShadowRuleset
ShadowSettings
SimpleUploader
ThumbCollector
UIDocumentPickerViewController(OPEN)
VarCleanBridge
_LibappcoreAutoInit
```

## 逐类覆盖（recovered → src）

| 类/分类 | 桶 | 来源 .h | 方法数 | 严格覆盖 | 严格缺口 |
|---|---|---|---:|---:|---:|
| `RemoteCall` | own | libuiopsersvc.h | 61 | 61 | 0 |
| `ATTools` | own | ATHelper.dylib.h | 55 | 55 | 0 |
| `LKBoundHTTP` | own | libuiopsersvc.h | 29 | 29 | 0 |
| `GrantConfig` | own | ATHelper.dylib.h | 27 | 27 | 0 |
| `ATCommandBean` | own | ATHelper.dylib.h | 24 | 24 | 0 |
| `Shadow` | own | ATHelper.dylib.h | 22 | 22 | 0 |
| `GrantViewController` | own | ATHelper.dylib.h | 20 | 20 | 0 |
| `NSURLSession(NRNetGuard)` | own | libNetGuard.dylib.h | 18 | 18 | 0 |
| `MCMLease` | own | libuiopsersvc.h | 17 | 17 | 0 |
| `Partial` | own | libgrabkernel2.dylib.h | 15 | 15 | 0 |
| `RemotePointer` | own | libuiopsersvc.h | 15 | 15 | 0 |
| `KeychainRemoteDumpResult` | own | libuiopsersvc.h | 12 | 12 | 0 |
| `Legacy1516Selector` | own | libuiopsersvc.h | 12 | 12 | 0 |
| `Legacy1516ExploitChoice` | own | libuiopsersvc.h | 10 | 10 | 0 |
| `ShadowRuleset` | own | ATHelper.dylib.h | 10 | 10 | 0 |
| `NSURLSession(NRNetSession)` | own | libNetSession.dylib.h | 9 | 9 | 0 |
| `PCSplashVC` | own | libMediaCore.dylib.h | 6 | 6 | 0 |
| `NRWindowAppearanceProxy` | own | libNetSession.dylib.h | 5 | 5 | 0 |
| `ShadowSettings` | own | ATHelper.dylib.h | 5 | 5 | 0 |
| `NSURLConnection(NRNetGuard)` | own | libNetGuard.dylib.h | 4 | 4 | 0 |
| `NSURLConnection(NRNetSession)` | own | libNetSession.dylib.h | 4 | 4 | 0 |
| `PCHostWindowHider` | own | libMediaCore.dylib.h | 4 | 4 | 0 |
| `PCLoadingRing` | own | libMediaCore.dylib.h | 4 | 4 | 0 |
| `PCWebNav` | own | libMediaCore.dylib.h | 4 | 4 | 0 |
| `ShadowBackend` | own | ATHelper.dylib.h | 4 | 4 | 0 |
| `GrantRootViewController` | own | ATHelper.dylib.h | 3 | 3 | 0 |
| `SDWebuiopser` | own | libuiopsersvc.h | 3 | 3 | 0 |
| `PCWebRootVC` | own | libMediaCore.dylib.h | 2 | 2 | 0 |
| `VarCleanBridge` | own | OPEN.h | 2 | 2 | 0 |
| `DHLockHeartbeatDelegate` | own | 36ca0ba29f16.dylib.h | 1 | 1 | 0 |
| `NRBridgeMessageProxy` | own | libNetSession.dylib.h | 1 | 1 | 0 |
| `UIDocumentPickerViewController(OPEN)` | own | OPEN.h | 1 | 1 | 0 |
| `_TtC4OPEN18VariableBlurUIView` | swift | OPEN.h | 4 | 0 | 4 |
| `_TtCV4OPEN23CardImageDocumentPicker11Coordinator` | swift | OPEN.h | 3 | 0 | 3 |
| `_TtCV4OPENP33_DCFBB5CB17772EC2697A2270397A941317ThemeImportPicker11Coordinator` | swift | OPEN.h | 3 | 0 | 3 |
| `_TtCV4OPEN11ImagePicker11Coordinator` | swift | OPEN.h | 1 | 0 | 1 |
| `_TtC4OPEN10ZipArchive` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN11Alertinator` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN12santandernav` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN13fontrepostore` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN13santanderclip` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN16ColorSwapManager` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN16IconThemeManager` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN16LaraAutoPipeline` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN17santanderdirmodel` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN18LaraCoverAuthStore` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN19KeychainDumpManager` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN20PasscodeThemeManager` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN22PasscodeGalleryManager` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN23IconThemeGalleryManager` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN23SpringboardColorManager` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN6Haptic` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN6Logger` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPEN7laramgr` | swift | OPEN.h | 0 | 0 | 0 |
| `_TtC4OPENP33_0E123C806D4CE286B404B945DD209D1819ResourceBundleClass` | swift | OPEN.h | 0 | 0 | 0 |
| `AFURLSessionManager` | third_party | ATHelper.dylib.h | 118 | 0 | 118 |
| `AFHTTPRequestSerializer` | third_party | ATHelper.dylib.h | 46 | 0 | 46 |
| `AFMultipartBodyStream` | third_party | ATHelper.dylib.h | 42 | 0 | 42 |
| `AFImageDownloader` | third_party | ATHelper.dylib.h | 36 | 0 | 36 |
| `AFNetworkActivityIndicatorManager` | third_party | ATHelper.dylib.h | 34 | 0 | 34 |
| `AFURLSessionManagerTaskDelegate` | third_party | ATHelper.dylib.h | 30 | 0 | 30 |
| `AFHTTPBodyPart` | third_party | ATHelper.dylib.h | 25 | 0 | 25 |
| `AFHTTPSessionManager` | third_party | ATHelper.dylib.h | 24 | 0 | 24 |
| `AFAutoPurgingImageCache` | third_party | ATHelper.dylib.h | 23 | 0 | 23 |
| `AFSecurityPolicy` | third_party | ATHelper.dylib.h | 21 | 0 | 21 |
| `AFNetworkReachabilityManager` | third_party | ATHelper.dylib.h | 20 | 0 | 20 |
| `AFStreamingMultipartFormData` | third_party | ATHelper.dylib.h | 17 | 0 | 17 |
| `UIButton(_AFNetworking)` | third_party | ATHelper.dylib.h | 16 | 0 | 16 |
| `AFCachedImage` | third_party | ATHelper.dylib.h | 13 | 0 | 13 |
| `AFHTTPResponseSerializer` | third_party | ATHelper.dylib.h | 12 | 0 | 12 |
| `AFJSONResponseSerializer` | third_party | ATHelper.dylib.h | 12 | 0 | 12 |
| `AFPropertyListResponseSerializer` | third_party | ATHelper.dylib.h | 12 | 0 | 12 |
| `AFImageDownloaderMergedTask` | third_party | ATHelper.dylib.h | 11 | 0 | 11 |
| `AFImageResponseSerializer` | third_party | ATHelper.dylib.h | 10 | 0 | 10 |
| `AFPropertyListRequestSerializer` | third_party | ATHelper.dylib.h | 10 | 0 | 10 |
| `UIImageView(_AFNetworking)` | third_party | ATHelper.dylib.h | 10 | 0 | 10 |
| `AFCompoundResponseSerializer` | third_party | ATHelper.dylib.h | 8 | 0 | 8 |
| `AFImageDownloaderResponseHandler` | third_party | ATHelper.dylib.h | 8 | 0 | 8 |
| `AFJSONRequestSerializer` | third_party | ATHelper.dylib.h | 8 | 0 | 8 |
| `WKWebView(_AFNetworking)` | third_party | ATHelper.dylib.h | 8 | 0 | 8 |
| `UIProgressView(AFNetworking)` | third_party | ATHelper.dylib.h | 7 | 0 | 7 |
| `AFActivityIndicatorViewNotificationObserver` | third_party | ATHelper.dylib.h | 6 | 0 | 6 |
| `AFQueryStringPair` | third_party | ATHelper.dylib.h | 6 | 0 | 6 |
| `AFRefreshControlNotificationObserver` | third_party | ATHelper.dylib.h | 6 | 0 | 6 |
| `AFImageDownloadReceipt` | third_party | ATHelper.dylib.h | 5 | 0 | 5 |
| `_AFURLSessionTaskSwizzling` | third_party | ATHelper.dylib.h | 5 | 0 | 5 |
| `AFXMLParserResponseSerializer` | third_party | ATHelper.dylib.h | 3 | 0 | 3 |
| `UIDevice(UniqueDeviceID)` | third_party | ATHelper.dylib.h | 3 | 0 | 3 |
| `NSData(Encryption)` | third_party | ATHelper.dylib.h | 2 | 0 | 2 |
| `UIActivityIndicatorView(AFNetworking)` | third_party | ATHelper.dylib.h | 2 | 0 | 2 |
| `UIRefreshControl(AFNetworking)` | third_party | ATHelper.dylib.h | 2 | 0 | 2 |
| `UIImage(AFNetworkingSafeImageLoading)` | third_party | ATHelper.dylib.h | 1 | 0 | 1 |
| `PodsDummy_ATHelper` | third_party | ATHelper.dylib.h | 0 | 0 | 0 |

## 缺口（recovered 有、同名字类 src 无）

### 桶：Swift 类(_TtC*, ObjC 不可复刻)

#### _TtC4OPEN18VariableBlurUIView  (4)

- `didMoveToWindow`
- `initWithCoder:`
- `initWithEffect:`
- `traitCollectionDidChange:`

#### _TtCV4OPEN23CardImageDocumentPicker11Coordinator  (3)

- `documentPicker:didPickDocumentsAtURLs:`
- `documentPickerWasCancelled:`
- `init`

#### _TtCV4OPENP33_DCFBB5CB17772EC2697A2270397A941317ThemeImportPicker11Coordinator  (3)

- `documentPicker:didPickDocumentsAtURLs:`
- `documentPickerWasCancelled:`
- `init`

#### _TtCV4OPEN11ImagePicker11Coordinator  (1)

- `init`

### 桶：样本内嵌第三方(AFNetworking 等)

#### AFURLSessionManager  (118)

- `URLSession:dataTask:didBecomeDownloadTask:`
- `URLSession:dataTask:didReceiveData:`
- `URLSession:dataTask:didReceiveResponse:completionHandler:`
- `URLSession:dataTask:willCacheResponse:completionHandler:`
- `URLSession:didBecomeInvalidWithError:`
- `URLSession:didReceiveChallenge:completionHandler:`
- `URLSession:downloadTask:didFinishDownloadingToURL:`
- `URLSession:downloadTask:didResumeAtOffset:expectedTotalBytes:`
- `URLSession:downloadTask:didWriteData:totalBytesWritten:totalBytesExpectedToWrite:`
- `URLSession:task:didCompleteWithError:`
- `URLSession:task:didFinishCollectingMetrics:`
- `URLSession:task:didReceiveChallenge:completionHandler:`
- `URLSession:task:didSendBodyData:totalBytesSent:totalBytesExpectedToSend:`
- `URLSession:task:needNewBodyStream:`
- `URLSession:task:willPerformHTTPRedirection:newRequest:completionHandler:`
- `URLSessionDidFinishEventsForBackgroundURLSession:`
- `addDelegateForDataTask:uploadProgress:downloadProgress:completionHandler:`
- `addDelegateForDownloadTask:progress:destination:completionHandler:`
- `addDelegateForUploadTask:progress:completionHandler:`
- `addNotificationObserverForTask:`
- `authenticationChallengeHandler`
- `completionGroup`
- `completionQueue`
- `copyWithZone:`
- `dataTaskDidBecomeDownloadTask`
- `dataTaskDidReceiveData`
- `dataTaskDidReceiveResponse`
- `dataTaskWillCacheResponse`
- `dataTaskWithRequest:uploadProgress:downloadProgress:completionHandler:`
- `dataTasks`
- `dealloc`
- `delegateForTask:`
- `description`
- `didFinishEventsForBackgroundURLSession`
- `downloadProgressForTask:`
- `downloadTaskDidFinishDownloading`
- `downloadTaskDidResume`
- `downloadTaskDidWriteData`
- `downloadTaskWithRequest:progress:destination:completionHandler:`
- `downloadTaskWithResumeData:progress:destination:completionHandler:`
- `downloadTasks`
- `encodeWithCoder:`
- `init`
- `initWithCoder:`
- `initWithSessionConfiguration:`
- `invalidateSessionCancelingTasks:resetSession:`
- `lock`
- `mutableTaskDelegatesKeyedByTaskIdentifier`
- `operationQueue`
- `reachabilityManager`
- `removeDelegateForTask:`
- `removeNotificationObserverForTask:`
- `respondsToSelector:`
- `responseSerializer`
- `securityPolicy`
- `serverTrustErrorForServerTrust:url:`
- `session`
- `sessionConfiguration`
- `sessionDidBecomeInvalid`
- `sessionDidReceiveAuthenticationChallenge`
- `setAuthenticationChallengeHandler:`
- `setCompletionGroup:`
- `setCompletionQueue:`
- `setDataTaskDidBecomeDownloadTask:`
- `setDataTaskDidBecomeDownloadTaskBlock:`
- `setDataTaskDidReceiveData:`
- `setDataTaskDidReceiveDataBlock:`
- `setDataTaskDidReceiveResponse:`
- `setDataTaskDidReceiveResponseBlock:`
- `setDataTaskWillCacheResponse:`
- `setDataTaskWillCacheResponseBlock:`
- `setDelegate:forTask:`
- `setDidFinishEventsForBackgroundURLSession:`
- `setDidFinishEventsForBackgroundURLSessionBlock:`
- `setDownloadTaskDidFinishDownloading:`
- `setDownloadTaskDidFinishDownloadingBlock:`
- `setDownloadTaskDidResume:`
- `setDownloadTaskDidResumeBlock:`
- `setDownloadTaskDidWriteData:`
- `setDownloadTaskDidWriteDataBlock:`
- `setLock:`
- `setMutableTaskDelegatesKeyedByTaskIdentifier:`
- `setOperationQueue:`
- `setReachabilityManager:`
- `setResponseSerializer:`
- `setSecurityPolicy:`
- `setSession:`
- `setSessionConfiguration:`
- `setSessionDidBecomeInvalid:`
- `setSessionDidBecomeInvalidBlock:`
- `setSessionDidReceiveAuthenticationChallenge:`
- `setSessionDidReceiveAuthenticationChallengeBlock:`
- `setTaskDidComplete:`
- `setTaskDidCompleteBlock:`
- `setTaskDidFinishCollectingMetrics:`
- `setTaskDidFinishCollectingMetricsBlock:`
- `setTaskDidSendBodyData:`
- `setTaskDidSendBodyDataBlock:`
- `setTaskNeedNewBodyStream:`
- `setTaskNeedNewBodyStreamBlock:`
- `setTaskWillPerformHTTPRedirection:`
- `setTaskWillPerformHTTPRedirectionBlock:`
- `supportsSecureCoding`
- `taskDescriptionForSessionTasks`
- `taskDidComplete`
- `taskDidFinishCollectingMetrics`
- `taskDidResume:`
- `taskDidSendBodyData`
- `taskDidSuspend:`
- `taskNeedNewBodyStream`
- `taskWillPerformHTTPRedirection`
- `tasks`
- `tasksForKeyPath:`
- `uploadProgressForTask:`
- `uploadTaskWithRequest:fromData:progress:completionHandler:`
- `uploadTaskWithRequest:fromFile:progress:completionHandler:`
- `uploadTaskWithStreamedRequest:progress:completionHandler:`
- `uploadTasks`

#### AFHTTPRequestSerializer  (46)

- `HTTPMethodsEncodingParametersInURI`
- `HTTPRequestHeaders`
- `HTTPShouldHandleCookies`
- `HTTPShouldUsePipelining`
- `allowsCellularAccess`
- `automaticallyNotifiesObserversForKey:`
- `clearAuthorizationHeader`
- `copyWithZone:`
- `dealloc`
- `encodeWithCoder:`
- `f`
- `init`
- `initWithCoder:`
- `multipartFormRequestWithMethod:URLString:parameters:constructingBodyWithBlock:error:`
- `mutableHTTPRequestHeaders`
- `mutableObservedChangedKeyPaths`
- `networkServiceType`
- `observeValueForKeyPath:ofObject:change:context:`
- `queryStringSerialization`
- `queryStringSerializationStyle`
- `requestBySerializingRequest:withParameters:error:`
- `requestHeaderModificationQueue`
- `requestWithMethod:URLString:parameters:error:`
- `requestWithMultipartFormRequest:writingStreamContentsToFile:completionHandler:`
- `serializer`
- `setAllowsCellularAccess:`
- `setAuthorizationHeaderFieldWithUsername:password:`
- `setCachePolicy:`
- `setHTTPMethodsEncodingParametersInURI:`
- `setHTTPShouldHandleCookies:`
- `setHTTPShouldUsePipelining:`
- `setMutableHTTPRequestHeaders:`
- `setMutableObservedChangedKeyPaths:`
- `setNetworkServiceType:`
- `setQueryStringSerialization:`
- `setQueryStringSerializationStyle:`
- `setQueryStringSerializationWithBlock:`
- `setQueryStringSerializationWithStyle:`
- `setRequestHeaderModificationQueue:`
- `setStringEncoding:`
- `setTimeoutInterval:`
- `setValue:forHTTPHeaderField:`
- `stringEncoding`
- `supportsSecureCoding`
- `timeoutInterval`
- `valueForHTTPHeaderField:`

#### AFMultipartBodyStream  (42)

- `HTTPBodyPartEnumerator`
- `HTTPBodyParts`
- `_scheduleInCFRunLoop:forMode:`
- `_setCFClientFlags:callback:context:`
- `_unscheduleFromCFRunLoop:forMode:`
- `appendHTTPBodyPart:`
- `buffer`
- `close`
- `contentLength`
- `copyWithZone:`
- `currentHTTPBodyPart`
- `delay`
- `delegate`
- `getBuffer:length:`
- `hasBytesAvailable`
- `initWithStringEncoding:`
- `inputStream`
- `isEmpty`
- `numberOfBytesInPacket`
- `open`
- `outputStream`
- `propertyForKey:`
- `read:maxLength:`
- `removeFromRunLoop:forMode:`
- `scheduleInRunLoop:forMode:`
- `setBuffer:`
- `setCurrentHTTPBodyPart:`
- `setDelay:`
- `setDelegate:`
- `setHTTPBodyPartEnumerator:`
- `setHTTPBodyParts:`
- `setInitialAndFinalBoundaries`
- `setInputStream:`
- `setNumberOfBytesInPacket:`
- `setOutputStream:`
- `setProperty:forKey:`
- `setStreamError:`
- `setStreamStatus:`
- `setStringEncoding:`
- `streamError`
- `streamStatus`
- `stringEncoding`

#### AFImageDownloader  (36)

- `activeRequestCount`
- `cancelTaskForImageDownloadReceipt:`
- `defaultInstance`
- `defaultURLCache`
- `defaultURLSessionConfiguration`
- `dequeueMergedTask`
- `downloadImageForURLRequest:success:failure:`
- `downloadImageForURLRequest:withReceiptID:success:failure:`
- `downloadPrioritization`
- `enqueueMergedTask:`
- `imageCache`
- `init`
- `initWithSessionConfiguration:`
- `initWithSessionManager:downloadPrioritization:maximumActiveDownloads:imageCache:`
- `isActiveRequestCountBelowMaximumLimit`
- `maximumActiveDownloads`
- `mergedTasks`
- `queuedMergedTasks`
- `removeMergedTaskWithURLIdentifier:`
- `responseQueue`
- `safelyDecrementActiveTaskCount`
- `safelyGetMergedTask:`
- `safelyRemoveMergedTaskWithURLIdentifier:`
- `safelyStartNextTaskIfNecessary`
- `sessionManager`
- `setActiveRequestCount:`
- `setDownloadPrioritization:`
- `setImageCache:`
- `setMaximumActiveDownloads:`
- `setMergedTasks:`
- `setQueuedMergedTasks:`
- `setResponseQueue:`
- `setSessionManager:`
- `setSynchronizationQueue:`
- `startMergedTask:`
- `synchronizationQueue`

#### AFNetworkActivityIndicatorManager  (34)

- `activationDelay`
- `activationDelayTimer`
- `activationDelayTimerFired`
- `activityCount`
- `cancelActivationDelayTimer`
- `cancelCompletionDelayTimer`
- `completionDelay`
- `completionDelayTimer`
- `completionDelayTimerFired`
- `currentState`
- `dealloc`
- `decrementActivityCount`
- `incrementActivityCount`
- `init`
- `isEnabled`
- `isNetworkActivityIndicatorVisible`
- `isNetworkActivityOccurring`
- `networkActivityActionBlock`
- `networkRequestDidFinish:`
- `networkRequestDidStart:`
- `setActivationDelay:`
- `setActivationDelayTimer:`
- `setActivityCount:`
- `setCompletionDelay:`
- `setCompletionDelayTimer:`
- `setCurrentState:`
- `setEnabled:`
- `setNetworkActivityActionBlock:`
- `setNetworkActivityIndicatorVisible:`
- `setNetworkingActivityActionWithBlock:`
- `sharedManager`
- `startActivationDelayTimer`
- `startCompletionDelayTimer`
- `updateCurrentStateForNetworkActivityChange`

#### AFURLSessionManagerTaskDelegate  (30)

- `URLSession:dataTask:didReceiveData:`
- `URLSession:downloadTask:didFinishDownloadingToURL:`
- `URLSession:downloadTask:didResumeAtOffset:expectedTotalBytes:`
- `URLSession:downloadTask:didWriteData:totalBytesWritten:totalBytesExpectedToWrite:`
- `URLSession:task:didCompleteWithError:`
- `URLSession:task:didFinishCollectingMetrics:`
- `URLSession:task:didSendBodyData:totalBytesSent:totalBytesExpectedToSend:`
- `completionHandler`
- `dealloc`
- `downloadFileURL`
- `downloadProgress`
- `downloadProgressBlock`
- `downloadTaskDidFinishDownloading`
- `initWithTask:`
- `manager`
- `mutableData`
- `observeValueForKeyPath:ofObject:change:context:`
- `sessionTaskMetrics`
- `setCompletionHandler:`
- `setDownloadFileURL:`
- `setDownloadProgress:`
- `setDownloadProgressBlock:`
- `setDownloadTaskDidFinishDownloading:`
- `setManager:`
- `setMutableData:`
- `setSessionTaskMetrics:`
- `setUploadProgress:`
- `setUploadProgressBlock:`
- `uploadProgress`
- `uploadProgressBlock`

#### AFHTTPBodyPart  (25)

- `body`
- `bodyContentLength`
- `boundary`
- `contentLength`
- `copyWithZone:`
- `dealloc`
- `hasBytesAvailable`
- `hasFinalBoundary`
- `hasInitialBoundary`
- `headers`
- `init`
- `inputStream`
- `read:maxLength:`
- `readData:intoBuffer:maxLength:`
- `setBody:`
- `setBodyContentLength:`
- `setBoundary:`
- `setHasFinalBoundary:`
- `setHasInitialBoundary:`
- `setHeaders:`
- `setInputStream:`
- `setStringEncoding:`
- `stringEncoding`
- `stringForHeaders`
- `transitionToNextPhase`

#### AFHTTPSessionManager  (24)

- `DELETE:parameters:headers:success:failure:`
- `GET:parameters:headers:progress:success:failure:`
- `HEAD:parameters:headers:success:failure:`
- `PATCH:parameters:headers:success:failure:`
- `POST:parameters:headers:constructingBodyWithBlock:progress:success:failure:`
- `POST:parameters:headers:progress:success:failure:`
- `PUT:parameters:headers:success:failure:`
- `baseURL`
- `copyWithZone:`
- `dataTaskWithHTTPMethod:URLString:parameters:headers:uploadProgress:downloadProgress:success:failure:`
- `description`
- `encodeWithCoder:`
- `init`
- `initWithBaseURL:`
- `initWithBaseURL:sessionConfiguration:`
- `initWithCoder:`
- `initWithSessionConfiguration:`
- `manager`
- `requestSerializer`
- `setBaseURL:`
- `setRequestSerializer:`
- `setResponseSerializer:`
- `setSecurityPolicy:`
- `supportsSecureCoding`

#### AFAutoPurgingImageCache  (23)

- `addImage:forRequest:withAdditionalIdentifier:`
- `addImage:withIdentifier:`
- `cachedImages`
- `currentMemoryUsage`
- `dealloc`
- `imageCacheKeyFromURLRequest:withAdditionalIdentifier:`
- `imageWithIdentifier:`
- `imageforRequest:withAdditionalIdentifier:`
- `init`
- `initWithMemoryCapacity:preferredMemoryCapacity:`
- `memoryCapacity`
- `memoryUsage`
- `preferredMemoryUsageAfterPurge`
- `removeAllImages`
- `removeImageWithIdentifier:`
- `removeImageforRequest:withAdditionalIdentifier:`
- `setCachedImages:`
- `setCurrentMemoryUsage:`
- `setMemoryCapacity:`
- `setPreferredMemoryUsageAfterPurge:`
- `setSynchronizationQueue:`
- `shouldCacheImage:forRequest:withAdditionalIdentifier:`
- `synchronizationQueue`

#### AFSecurityPolicy  (21)

- `SSLPinningMode`
- `allowInvalidCertificates`
- `certificatesInBundle:`
- `copyWithZone:`
- `defaultPolicy`
- `encodeWithCoder:`
- `evaluateServerTrust:forDomain:`
- `init`
- `initWithCoder:`
- `keyPathsForValuesAffectingPinnedPublicKeys`
- `pinnedCertificates`
- `pinnedPublicKeys`
- `policyWithPinningMode:`
- `policyWithPinningMode:withPinnedCertificates:`
- `setAllowInvalidCertificates:`
- `setPinnedCertificates:`
- `setPinnedPublicKeys:`
- `setSSLPinningMode:`
- `setValidatesDomainName:`
- `supportsSecureCoding`
- `validatesDomainName`

#### AFNetworkReachabilityManager  (20)

- `dealloc`
- `init`
- `initWithReachability:`
- `isReachable`
- `isReachableViaWWAN`
- `isReachableViaWiFi`
- `keyPathsForValuesAffectingValueForKey:`
- `localizedNetworkReachabilityStatusString`
- `manager`
- `managerForAddress:`
- `managerForDomain:`
- `networkReachability`
- `networkReachabilityStatus`
- `networkReachabilityStatusBlock`
- `setNetworkReachabilityStatus:`
- `setNetworkReachabilityStatusBlock:`
- `setReachabilityStatusChangeBlock:`
- `sharedManager`
- `startMonitoring`
- `stopMonitoring`

#### AFStreamingMultipartFormData  (17)

- `appendPartWithFileData:name:fileName:mimeType:`
- `appendPartWithFileURL:name:error:`
- `appendPartWithFileURL:name:fileName:mimeType:error:`
- `appendPartWithFormData:name:`
- `appendPartWithHeaders:body:`
- `appendPartWithInputStream:name:fileName:length:mimeType:`
- `bodyStream`
- `boundary`
- `initWithURLRequest:stringEncoding:`
- `request`
- `requestByFinalizingMultipartFormData`
- `setBodyStream:`
- `setBoundary:`
- `setRequest:`
- `setStringEncoding:`
- `stringEncoding`
- `throttleBandwidthWithPacketSize:delay:`

#### UIButton(_AFNetworking)  (16)

- `af_backgroundImageDownloadReceiptForState:`
- `af_imageDownloadReceiptForState:`
- `af_setBackgroundImageDownloadReceipt:forState:`
- `af_setImageDownloadReceipt:forState:`
- `cancelBackgroundImageDownloadTaskForState:`
- `cancelImageDownloadTaskForState:`
- `isActiveBackgroundTaskURLEqualToURLRequest:forState:`
- `isActiveTaskURLEqualToURLRequest:forState:`
- `setBackgroundImageForState:withURL:`
- `setBackgroundImageForState:withURL:placeholderImage:`
- `setBackgroundImageForState:withURLRequest:placeholderImage:success:failure:`
- `setImageForState:withURL:`
- `setImageForState:withURL:placeholderImage:`
- `setImageForState:withURLRequest:placeholderImage:success:failure:`
- `setSharedImageDownloader:`
- `sharedImageDownloader`

#### AFCachedImage  (13)

- `accessImage`
- `currentMemoryUsage`
- `description`
- `identifier`
- `image`
- `initWithImage:identifier:`
- `lastAccessDate`
- `setCurrentMemoryUsage:`
- `setIdentifier:`
- `setImage:`
- `setLastAccessDate:`
- `setTotalBytes:`
- `totalBytes`

#### AFHTTPResponseSerializer  (12)

- `acceptableContentTypes`
- `acceptableStatusCodes`
- `copyWithZone:`
- `encodeWithCoder:`
- `init`
- `initWithCoder:`
- `responseObjectForResponse:data:error:`
- `serializer`
- `setAcceptableContentTypes:`
- `setAcceptableStatusCodes:`
- `supportsSecureCoding`
- `validateResponse:data:error:`

#### AFJSONResponseSerializer  (12)

- `copyWithZone:`
- `encodeWithCoder:`
- `init`
- `initWithCoder:`
- `readingOptions`
- `removesKeysWithNullValues`
- `responseObjectForResponse:data:error:`
- `serializer`
- `serializerWithReadingOptions:`
- `setReadingOptions:`
- `setRemovesKeysWithNullValues:`
- `supportsSecureCoding`

#### AFPropertyListResponseSerializer  (12)

- `copyWithZone:`
- `encodeWithCoder:`
- `format`
- `init`
- `initWithCoder:`
- `readOptions`
- `responseObjectForResponse:data:error:`
- `serializer`
- `serializerWithFormat:readOptions:`
- `setFormat:`
- `setReadOptions:`
- `supportsSecureCoding`

#### AFImageDownloaderMergedTask  (11)

- `URLIdentifier`
- `addResponseHandler:`
- `identifier`
- `initWithURLIdentifier:identifier:task:`
- `removeResponseHandler:`
- `responseHandlers`
- `setIdentifier:`
- `setResponseHandlers:`
- `setTask:`
- `setURLIdentifier:`
- `task`

#### AFImageResponseSerializer  (10)

- `automaticallyInflatesResponseImage`
- `copyWithZone:`
- `encodeWithCoder:`
- `imageScale`
- `init`
- `initWithCoder:`
- `responseObjectForResponse:data:error:`
- `setAutomaticallyInflatesResponseImage:`
- `setImageScale:`
- `supportsSecureCoding`

#### AFPropertyListRequestSerializer  (10)

- `copyWithZone:`
- `encodeWithCoder:`
- `format`
- `initWithCoder:`
- `requestBySerializingRequest:withParameters:error:`
- `serializer`
- `serializerWithFormat:writeOptions:`
- `setFormat:`
- `setWriteOptions:`
- `writeOptions`

#### UIImageView(_AFNetworking)  (10)

- `af_activeImageDownloadReceipt`
- `af_setActiveImageDownloadReceipt:`
- `cancelImageDownloadTask`
- `clearActiveDownloadInformation`
- `isActiveTaskURLEqualToURLRequest:`
- `setImageWithURL:`
- `setImageWithURL:placeholderImage:`
- `setImageWithURLRequest:placeholderImage:success:failure:`
- `setSharedImageDownloader:`
- `sharedImageDownloader`

#### AFCompoundResponseSerializer  (8)

- `compoundSerializerWithResponseSerializers:`
- `copyWithZone:`
- `encodeWithCoder:`
- `initWithCoder:`
- `responseObjectForResponse:data:error:`
- `responseSerializers`
- `setResponseSerializers:`
- `supportsSecureCoding`

#### AFImageDownloaderResponseHandler  (8)

- `description`
- `failureBlock`
- `initWithUUID:success:failure:`
- `setFailureBlock:`
- `setSuccessBlock:`
- `setUuid:`
- `successBlock`
- `uuid`

#### AFJSONRequestSerializer  (8)

- `copyWithZone:`
- `encodeWithCoder:`
- `initWithCoder:`
- `requestBySerializingRequest:withParameters:error:`
- `serializer`
- `serializerWithWritingOptions:`
- `setWritingOptions:`
- `writingOptions`

#### WKWebView(_AFNetworking)  (8)

- `af_URLSessionTask`
- `af_setURLSessionTask:`
- `loadRequest:navigation:MIMEType:textEncodingName:progress:success:failure:`
- `loadRequest:navigation:progress:success:failure:`
- `responseSerializer`
- `sessionManager`
- `setResponseSerializer:`
- `setSessionManager:`

#### UIProgressView(AFNetworking)  (7)

- `af_downloadProgressAnimated`
- `af_setDownloadProgressAnimated:`
- `af_setUploadProgressAnimated:`
- `af_uploadProgressAnimated`
- `observeValueForKeyPath:ofObject:change:context:`
- `setProgressWithDownloadProgressOfTask:animated:`
- `setProgressWithUploadProgressOfTask:animated:`

#### AFActivityIndicatorViewNotificationObserver  (6)

- `activityIndicatorView`
- `af_startAnimating`
- `af_stopAnimating`
- `dealloc`
- `initWithActivityIndicatorView:`
- `setAnimatingWithStateOfTask:`

#### AFQueryStringPair  (6)

- `URLEncodedStringValue`
- `field`
- `initWithField:value:`
- `setField:`
- `setValue:`
- `value`

#### AFRefreshControlNotificationObserver  (6)

- `af_beginRefreshing`
- `af_endRefreshing`
- `dealloc`
- `initWithActivityRefreshControl:`
- `refreshControl`
- `setRefreshingWithStateOfTask:`

#### AFImageDownloadReceipt  (5)

- `initWithReceiptID:task:`
- `receiptID`
- `setReceiptID:`
- `setTask:`
- `task`

#### _AFURLSessionTaskSwizzling  (5)

- `af_resume_tmp`
- `af_suspend_tmp`
- `load`
- `state`
- `swizzleResumeAndSuspendMethodForClass:`

#### AFXMLParserResponseSerializer  (3)

- `init`
- `responseObjectForResponse:data:error:`
- `serializer`

#### UIDevice(UniqueDeviceID)  (3)

- `fetchUUIDFromKeychainWithKey:`
- `saveUUIDToKeychain:forKey:`
- `uniqueDeviceIdentifier`

#### NSData(Encryption)  (2)

- `AES128DecryptWithKey:`
- `AES128EncryptWithKey:`

#### UIActivityIndicatorView(AFNetworking)  (2)

- `af_notificationObserver`
- `setAnimatingWithStateOfTask:`

#### UIRefreshControl(AFNetworking)  (2)

- `af_notificationObserver`
- `setRefreshingWithStateOfTask:`

#### UIImage(AFNetworkingSafeImageLoading)  (1)

- `af_safeImageWithData:`

