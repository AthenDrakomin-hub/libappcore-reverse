// libMediaCore.dylib — Objective-C 源码结构还原（tools/objc_dump.py 自 __objc_classlist 解析）
// classes=5 categories=0

@interface PCLoadingRing : UIView
{
    _arcLayer;   // @"CAShapeLayer" (8 bytes)
}
@property T@"CAShapeLayer",&,N,V_arcLayer arcLayer;
- (id)initWithDiameter:color:;   // imp=0x4000 types=@32@0:8d16@24
- (id)didMoveToWindow;   // imp=0x47e0 types=v16@0:8
- (id)arcLayer;   // imp=0x4a1c types=@16@0:8
- (id)setArcLayer:;   // imp=0x4a40 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x4a7c types=v16@0:8
@end

@interface PCSplashVC : UIViewController
{
    _tapTimes;   // @"NSMutableArray" (8 bytes)
    _hintLabel;   // @"UILabel" (8 bytes)
}
@property T@"NSMutableArray",&,N,V_tapTimes tapTimes;
@property T@"UILabel",&,N,V_hintLabel hintLabel;
- (id)viewDidLoad;   // imp=0x4ab4 types=v16@0:8
- (id)pc_iconTapped:;   // imp=0x64fc types=v24@0:8@16
- (id)tapTimes;   // imp=0x6a14 types=@16@0:8
- (id)setTapTimes:;   // imp=0x6a38 types=v24@0:8@16
- (id)hintLabel;   // imp=0x6a74 types=@16@0:8
- (id)setHintLabel:;   // imp=0x6a98 types=v24@0:8@16
- (id).cxx_destruct;   // imp=0x6ad4 types=v16@0:8
@end

@interface PCWebRootVC : UIViewController
- (id)preferredStatusBarStyle;   // imp=0x6b2c types=q16@0:8
- (id)prefersHomeIndicatorAutoHidden;   // imp=0x6b44 types=B16@0:8
@end

@interface PCWebNav : NSObject <WKNavigationDelegate>
@property TQ,R hash;
@property T#,R superclass;
@property T@"NSString",R,C description;
@property T@"NSString",?,R,C debugDescription;
- (id)webView:didFinishNavigation:;   // imp=0x6b60 types=v32@0:8@16@24
- (id)webView:didFailNavigation:withError:;   // imp=0x6ed0 types=v40@0:8@16@24@32
- (id)webView:didFailProvisionalNavigation:withError:;   // imp=0x6fb0 types=v40@0:8@16@24@32
- (id)webView:decidePolicyForNavigationAction:decisionHandler:;   // imp=0x72fc types=v40@0:8@16@24@?32
@end

@interface PCHostWindowHider : NSObject
- (id)pcIsOurs:;   // imp=0x75e4 types=B24@0:8@16
- (id)pcHide:tag:;   // imp=0x7760 types=v32@0:8@16@24
- (id)pcWinVisible:;   // imp=0x79b4 types=v24@0:8@16
- (id)pcWinKey:;   // imp=0x7a48 types=v24@0:8@16
@end

