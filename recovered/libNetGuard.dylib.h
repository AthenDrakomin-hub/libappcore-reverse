// libNetGuard.dylib — Objective-C 源码结构还原（tools/objc_dump.py 自 __objc_classlist 解析）
// classes=0 categories=2

@interface NSURLSession (NRNetGuard)
+ (id)ng_sessionWithConfiguration:;   // imp=0x4000
+ (id)ng_sessionWithConfiguration:delegate:delegateQueue:;   // imp=0x4160
+ (id)ng_sharedSession;   // imp=0x4248
- (id)ng_dataTaskWithRequest:;   // imp=0x431c
- (id)ng_dataTaskWithRequest:completionHandler:;   // imp=0x4ce4
- (id)ng_dataTaskWithRequest:delegate:;   // imp=0x4da8
- (id)ng_uploadTaskWithRequest:fromFile:;   // imp=0x4e6c
- (id)ng_uploadTaskWithRequest:fromFile:completionHandler:;   // imp=0x4f5c
- (id)ng_uploadTaskWithRequest:fromData:;   // imp=0x506c
- (id)ng_uploadTaskWithRequest:fromData:completionHandler:;   // imp=0x5130
- (id)ng_uploadTaskWithStreamedRequest:;   // imp=0x521c
- (id)ng_uploadTaskWithStreamedRequest:completionHandler:;   // imp=0x5420
- (id)ng_downloadTaskWithRequest:;   // imp=0x550c
- (id)ng_downloadTaskWithRequest:completionHandler:;   // imp=0x55b0
- (id)ng_dataTaskWithURL:;   // imp=0x5674
- (id)ng_dataTaskWithURL:completionHandler:;   // imp=0x620c
- (id)ng_downloadTaskWithURL:;   // imp=0x6320
- (id)ng_downloadTaskWithURL:completionHandler:;   // imp=0x6408
@end

@interface NSURLConnection (NRNetGuard)
+ (id)ng_sendSynchronousRequest:returningResponse:error:;   // imp=0x651c
+ (id)ng_sendAsynchronousRequest:queue:completionHandler:;   // imp=0x65e0
+ (id)ng_connectionWithRequest:delegate:;   // imp=0x66ac
- (id)ng_initWithRequest:delegate:startImmediately:;   // imp=0x6770
@end

