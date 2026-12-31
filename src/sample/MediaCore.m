// MediaCore.m - 媒体/Web 宿主 UI 组件实现
// 复刻自样本 Frameworks/libMediaCore.dylib（5 个类）
//   PCLoadingRing / PCSplashVC / PCWebRootVC / PCWebNav / PCHostWindowHider
#import "sample/MediaCore.h"
#import <QuartzCore/QuartzCore.h>

static const NSInteger kPCWinHiddenTag = 0x5043;   // 'PC'
static NSString* const kPCSplashTapKey = @"pc.splash.tapTimes";
static const NSInteger kPCSplashTapThreshold = 5;  // 连点 5 次进隐藏入口

// 第 92 轮：didFailNavigation: 与 didFailProvisionalNavigation: 的失败通知体收口（差异仅在日志标签）。
static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag) {
    if (nav.onFail) nav.onFail(error);
    NSLog(@"[PCWebNav] %@: %@", tag, error);
}

#pragma mark - PCLoadingRing

@interface PCLoadingRing ()
@property (nonatomic, assign) CGFloat diameter;
@property (nonatomic, strong) UIColor* ringColor;
@property (nonatomic, assign) BOOL spinning;
@end

@implementation PCLoadingRing

- (instancetype)initWithDiameter:(CGFloat)diameter color:(UIColor*)color {
    CGRect f = CGRectMake(0, 0, diameter, diameter);
    self = [super initWithFrame:f];
    if (self) {
        _diameter = diameter;
        _ringColor = color ?: [UIColor whiteColor];
        self.backgroundColor = [UIColor clearColor];
        self.userInteractionEnabled = NO;
        self.arcLayer = [CAShapeLayer layer];
        self.arcLayer.frame = self.bounds;
        self.arcLayer.fillColor = [UIColor clearColor].CGColor;
        self.arcLayer.strokeColor = _ringColor.CGColor;
        self.arcLayer.lineWidth = MAX(2.0, diameter * 0.08);
        self.arcLayer.lineCap = kCALineCapRound;
        UIBezierPath* path = [UIBezierPath bezierPathWithOvalInRect:
                              CGRectInset(self.bounds, self.arcLayer.lineWidth, self.arcLayer.lineWidth)];
        self.arcLayer.path = path.CGPath;
        self.arcLayer.strokeStart = 0.0;
        self.arcLayer.strokeEnd = 0.75;
        [self.layer addSublayer:self.arcLayer];
    }
    return self;
}

- (void)didMoveToWindow {
    [super didMoveToWindow];
    if (self.window) {
        [self startSpinning];
    } else {
        [self stopSpinning];
    }
}

- (void)startSpinning {
    if (self.spinning || !self.arcLayer) return;
    self.spinning = YES;
    CABasicAnimation* rot = [CABasicAnimation animationWithKeyPath:@"transform.rotation.z"];
    rot.fromValue = @(0);
    rot.toValue = @(M_PI * 2);
    rot.duration = 0.9;
    rot.repeatCount = HUGE_VALF;
    [self.arcLayer addAnimation:rot forKey:@"pc.spin"];
}

- (void)stopSpinning {
    if (!self.spinning) return;
    self.spinning = NO;
    [self.arcLayer removeAnimationForKey:@"pc.spin"];
}

- (void)layoutSubviews {
    [super layoutSubviews];
    self.arcLayer.frame = self.bounds;
    self.arcLayer.path = [UIBezierPath bezierPathWithOvalInRect:
                          CGRectInset(self.bounds, self.arcLayer.lineWidth, self.arcLayer.lineWidth)].CGPath;
}

@end

#pragma mark - PCSplashVC

@implementation PCSplashVC

- (void)viewDidLoad {
    [super viewDidLoad];
    self.view.backgroundColor = [UIColor colorWithWhite:0.07 alpha:1.0];
    self.tapTimes = [NSMutableArray array];

    if (!self.hintLabel) {
        self.hintLabel = [[UILabel alloc] initWithFrame:CGRectMake(0, 0,
                                                                   MIN(self.view.bounds.size.width, 320), 24)];
        self.hintLabel.center = CGPointMake(self.view.bounds.size.width / 2.0,
                                            self.view.bounds.size.height - 60);
        self.hintLabel.textAlignment = NSTextAlignmentCenter;
        self.hintLabel.font = [UIFont systemFontOfSize:12];
        self.hintLabel.textColor = [UIColor colorWithWhite:1.0 alpha:0.35];
        self.hintLabel.autoresizingMask = UIViewAutoresizingFlexibleTopMargin | UIViewAutoresizingFlexibleWidth;
        [self.view addSubview:self.hintLabel];
    }

    // 图标（样本资源 pc_canary.jpg）——用一个可点击的图标视图承载连点手势
    UIImage* icon = [UIImage imageNamed:@"pc_canary.jpg"];
    UIButton* iconBtn = [UIButton buttonWithType:UIButtonTypeCustom];
    iconBtn.frame = CGRectMake(0, 0, 72, 72);
    iconBtn.center = CGPointMake(self.view.bounds.size.width / 2.0,
                                 self.view.bounds.size.height / 2.0);
    iconBtn.autoresizingMask = UIViewAutoresizingFlexibleTopMargin | UIViewAutoresizingFlexibleBottomMargin |
                               UIViewAutoresizingFlexibleLeftMargin | UIViewAutoresizingFlexibleRightMargin;
    if (icon) {
        [iconBtn setImage:icon forState:UIControlStateNormal];
    } else {
        iconBtn.backgroundColor = [UIColor colorWithWhite:0.3 alpha:1.0];
        iconBtn.layer.cornerRadius = 36;
    }
    [iconBtn addTarget:self action:@selector(pc_iconTapped:) forControlEvents:UIControlEventTouchUpInside];
    iconBtn.tag = 0x50434943; // 'PCIC'
    [self.view addSubview:iconBtn];
}

// - (void)pc_iconTapped:  （样本 imp=0x64fc）
// 连点计数，阈值内累计时间窗 3 秒，满足后清空并触发隐藏入口回调。
- (void)pc_iconTapped:(id)sender {
    NSTimeInterval now = [[NSDate date] timeIntervalSince1970];
    if (!self.tapTimes) self.tapTimes = [NSMutableArray array];
    [self.tapTimes addObject:@(now)];
    NSMutableIndexSet* stale = [NSMutableIndexSet indexSet];
    for (NSUInteger i = 0; i < self.tapTimes.count; i++) {
        if (now - [self.tapTimes[i] doubleValue] > 3.0) [stale addIndex:i];
    }
    [self.tapTimes removeObjectsAtIndexes:stale];

    if ((NSInteger)self.tapTimes.count >= kPCSplashTapThreshold) {
        [self.tapTimes removeAllObjects];
        [[NSUserDefaults standardUserDefaults] setBool:YES forKey:kPCSplashTapKey];
        [[NSUserDefaults standardUserDefaults] synchronize];
        NSLog(@"[PCSplashVC] hidden entry unlocked");
        [[NSNotificationCenter defaultCenter] postNotificationName:@"PCSplashHiddenEntry" object:self];
        return;
    }
    // 轻触反馈
    UIImpactFeedbackGenerator* haptic = [[UIImpactFeedbackGenerator alloc] initWithStyle:UIImpactFeedbackStyleLight];
    [haptic impactOccurred];
    if (self.hintLabel) {
        NSUInteger left = (NSUInteger)(kPCSplashTapThreshold - (NSInteger)self.tapTimes.count);
        self.hintLabel.text = [NSString stringWithFormat:@"%lu", (unsigned long)left];
        self.hintLabel.alpha = 0.6;
        [UIView animateWithDuration:0.25 animations:^{
            self.hintLabel.alpha = 0.0;
        }];
    }
}

@end

#pragma mark - PCWebRootVC

@interface PCWebRootVC ()
@property (nonatomic, strong) WKWebView* webView;
@end

@implementation PCWebRootVC

- (void)viewDidLoad {
    [super viewDidLoad];
    self.pc_statusBarStyle = UIStatusBarStyleDefault;
    if (!self.webView) {
        WKWebViewConfiguration* cfg = [[WKWebViewConfiguration alloc] init];
        cfg.allowsInlineMediaPlayback = YES;
        self.webView = [[WKWebView alloc] initWithFrame:self.view.bounds configuration:cfg];
        self.webView.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
        [self.view addSubview:self.webView];
    }
}

// - (UIStatusBarStyle)preferredStatusBarStyle  （样本 imp=0x6b2c）
- (UIStatusBarStyle)preferredStatusBarStyle {
    return self.pc_statusBarStyle;
}

// - (BOOL)prefersHomeIndicatorAutoHidden  （样本 imp=0x6b44）
- (BOOL)prefersHomeIndicatorAutoHidden {
    return YES;
}

- (void)setPc_statusBarStyle:(UIStatusBarStyle)style {
    if (_pc_statusBarStyle == style) return;
    _pc_statusBarStyle = style;
    [self setNeedsStatusBarAppearanceUpdate];
}

@end

#pragma mark - PCWebNav

@implementation PCWebNav

- (instancetype)init {
    self = [super init];
    if (self) {
        _host = nil;
    }
    return self;
}

// - (void)webView:didFinishNavigation:  （样本 imp=0x6b60）
- (void)webView:(WKWebView*)webView didFinishNavigation:(WKNavigation*)navigation {
    if (self.onFinish) self.onFinish();
    if (self.host) {
        [UIApplication sharedApplication].networkActivityIndicatorVisible = NO;
    }
}

// - (void)webView:didFailNavigation:withError:  （样本 imp=0x6ed0）
- (void)webView:(WKWebView*)webView didFailNavigation:(WKNavigation*)navigation withError:(NSError*)error {
    PCWebNavNotifyFail(self, error, @"didFailNavigation");
}

// - (void)webView:didFailProvisionalNavigation:withError:  （样本 imp=0x6fb0）
- (void)webView:(WKWebView*)webView didFailProvisionalNavigation:(WKNavigation*)navigation withError:(NSError*)error {
    PCWebNavNotifyFail(self, error, @"didFailProvisionalNavigation");
}

// - (void)webView:decidePolicyForNavigationAction:decisionHandler:  （样本 imp=0x72fc）
- (void)webView:(WKWebView*)webView
decidePolicyForNavigationAction:(WKNavigationAction*)navigationAction
decisionHandler:(void (^)(WKNavigationActionPolicy))decisionHandler {
    NSURL* url = navigationAction.request.URL;
    NSString* scheme = url.scheme.lowercaseString ?: @"";
    // 只放行 http/https，其它 scheme 一律 cancel
    if ([scheme isEqualToString:@"http"] || [scheme isEqualToString:@"https"]) {
        decisionHandler(WKNavigationActionPolicyAllow);
        return;
    }
    if (scheme.length > 0 && ![scheme isEqualToString:@"about"]) {
        UIApplication* app = [UIApplication sharedApplication];
        if ([app canOpenURL:url]) [app openURL:url options:@{} completionHandler:nil];
    }
    decisionHandler(WKNavigationActionPolicyCancel);
}

@end

#pragma mark - PCHostWindowHider

@implementation PCHostWindowHider

+ (instancetype)shared {
    static PCHostWindowHider* inst = nil;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[PCHostWindowHider alloc] init]; });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _hiddenTag = kPCWinHiddenTag;
    }
    return self;
}

// - (BOOL)pcIsOurs:  （样本 imp=0x75e4）
// 用 tag 标记 + 类名包含判断是不是本 App 的宿主窗口
- (BOOL)pcIsOurs:(UIWindow*)window {
    if (!window) return NO;
    if (window.tag == self.hiddenTag) return YES;
    NSString* cls = NSStringFromClass([window class]);
    return [cls containsString:@"OPEN"] || [cls containsString:@"PC"];
}

// - (void)pcHide:tag:  （样本 imp=0x7760）
- (void)pcHide:(UIWindow*)window tag:(NSInteger)tag {
    if (!window) return;
    window.tag = tag;
    dispatch_async(dispatch_get_main_queue(), ^{
        window.hidden = YES;
        window.alpha = 0.0;
        window.windowLevel = UIWindowLevelNormal - 1.0;
        NSLog(@"[PCHostWindowHider] hidden window=%@ tag=%ld", window, (long)tag);
    });
}

// - (BOOL)pcWinVisible:  （样本 imp=0x79b4）
- (BOOL)pcWinVisible:(UIWindow*)window {
    if (!window) return NO;
    return (!window.hidden) && (window.alpha > 0.01) && window.windowScene != nil;
}

// - (void)pcWinKey:  （样本 imp=0x7a48）
- (void)pcWinKey:(UIWindow*)window {
    if (!window) return;
    dispatch_async(dispatch_get_main_queue(), ^{
        window.hidden = NO;
        window.alpha = 1.0;
        window.windowLevel = UIWindowLevelNormal;
        [window makeKeyAndVisible];
    });
}

@end
