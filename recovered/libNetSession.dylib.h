// libNetSession.dylib — Objective-C 源码结构还原（tools/objc_dump.py 自 __objc_classlist 解析）
// classes=2 categories=2

@interface NRWindowAppearanceProxy : NSObject <WKScriptMessageHandler>
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
- (id)sampleBottomFromWebView:topColor:fallback:;   // imp=0x4000 types=v40@0:8@16@24@32
- (id)applyStripsToWindow:topColor:bottomColor:;   // imp=0x4544 types=v40@0:8@16@24@32
- (id)applyColorsTop:bottom:;   // imp=0x4a18 types=v32@0:8@16@24
- (id)refreshStatusBar;   // imp=0x4c48 types=v16@0:8
- (id)userContentController:didReceiveScriptMessage:;   // imp=0x4e48 types=v32@0:8@16@24
@end

@interface NRBridgeMessageProxy : NSObject <WKScriptMessageHandler>
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
- (id)userContentController:didReceiveScriptMessage:;   // imp=0x5468 types=v32@0:8@16@24
@end

@interface NSURLSession (NRNetSession)
+ (id)A;   // imp=0x80fc
- (id)nr_dataTaskWithRequest:completionHandler:;   // imp=0xa4f0
- (id)nr_uploadTaskWithRequest:fromData:completionHandler:;   // imp=0xaa00
- (id)nr_uploadTaskWithRequest:fromFile:completionHandler:;   // imp=0xab4c
- (id)nr_dataTaskWithRequest:;   // imp=0xace8
- (id)nr_uploadTaskWithRequest:fromData:;   // imp=0xada0
- (id)nr_uploadTaskWithRequest:fromFile:;   // imp=0xae80
- (id)nr_downloadTaskWithRequest:completionHandler:;   // imp=0xafb0
- (id)nr_downloadTaskWithRequest:;   // imp=0xb08c
@end

@interface NSURLConnection (NRNetSession)
+ (id)nr_sendSynchronousRequest:returningResponse:error:;   // imp=0xb12c
+ (id)nr_sendAsynchronousRequest:queue:completionHandler:;   // imp=0xb3a8
+ (id)nr_connectionWithRequest:delegate:;   // imp=0xb428
- (id)nr_initWithRequest:delegate:startImmediately:;   // imp=0xb4a0
@end

