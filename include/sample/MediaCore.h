// MediaCore.h - 媒体/Web 宿主 UI 组件（复刻自样本 Frameworks/libMediaCore.dylib）
// 样本 recovered/libMediaCore.dylib.h（5 个类）:
//   PCLoadingRing        -initWithDiameter:color: / -didMoveToWindow        ivar: arcLayer
//   PCSplashVC           -viewDidLoad / -pc_iconTapped:                     ivar: tapTimes, hintLabel
//   PCWebRootVC          -preferredStatusBarStyle / -prefersHomeIndicatorAutoHidden
//   PCWebNav <WKNavigationDelegate>  4 个 webView 回调
//   PCHostWindowHider    -pcIsOurs: / -pcHide:tag: / -pcWinVisible: / -pcWinKey:
// 样本字符串证据: pc_canary.jpg / pc_iconTapped: / _tapTimes / _hintLabel / PCLoadingRing /
//   PCSplashVC / PCWebRootVC / PCWebNav / PCHostWindowHider / LoadingRing / SplashVC /
//   jLoadingRing / pSplashVC
// 说明：class-dump 的 superclass 字段对这几个类解析为 NSObject（样本用了 Swift 混编/元数据变体），
//   但方法集里含 didMoveToWindow / viewDidLoad / preferredStatusBarStyle，实际继承链分别是
//   UIView / UIViewController / UIViewController，本实现按真实 UIKit 基类声明。
#pragma once
#import <UIKit/UIKit.h>
#import <WebKit/WebKit.h>

// 加载环（样本 PCLoadingRing）
@interface PCLoadingRing : UIView
@property (nonatomic, strong) CAShapeLayer* arcLayer;
- (instancetype)initWithDiameter:(CGFloat)diameter color:(UIColor*)color;
- (void)startSpinning;
- (void)stopSpinning;
@end

// 启动闪屏（样本 PCSplashVC：连点图标 N 次进入隐藏入口）
@interface PCSplashVC : UIViewController
@property (nonatomic, strong) NSMutableArray* tapTimes;
@property (nonatomic, strong) UILabel* hintLabel;
- (void)pc_iconTapped:(UITapGestureRecognizer*)gr;
@end

// Web 根视图控制器（样本 PCWebRootVC）
@interface PCWebRootVC : UIViewController
@property (nonatomic, assign) UIStatusBarStyle pc_statusBarStyle;
@end

// WebView 导航代理（样本 PCWebNav）
@interface PCWebNav : NSObject <WKNavigationDelegate>
@property (nonatomic, weak) UIViewController* host;
@property (nonatomic, copy) void (^onFinish)(void);
@property (nonatomic, copy) void (^onFail)(NSError* error);
@end

// 宿主窗口隐藏器（样本 PCHostWindowHider：把自己的 UIWindow 藏掉/标记）
@interface PCHostWindowHider : NSObject
@property (nonatomic, assign) NSInteger hiddenTag;
+ (instancetype)shared;
- (BOOL)pcIsOurs:(UIWindow*)window;
- (void)pcHide:(UIWindow*)window tag:(NSInteger)tag;
- (BOOL)pcWinVisible:(UIWindow*)window;
- (void)pcWinKey:(UIWindow*)window;
@end
