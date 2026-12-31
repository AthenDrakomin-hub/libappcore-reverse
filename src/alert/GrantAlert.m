// GrantAlert.m - 样本内嵌 Grant Alert 库复刻
// 对应 recovered/ATHelper.dylib.h:1148-1249
//   GrantConfig(13 属性) / GrantRootViewController(3 方法) / GrantViewController(20 方法)
#import "alert/GrantAlert.h"

@implementation GrantConfig
- (instancetype)init {
    self = [super init];
    if (self) {
        _preferredStyle = 1;         // UIAlertControllerStyleAlert
        _presentAnimated = YES;
        _supportOrientations = 0;
    }
    return self;
}
@end

@implementation GrantRootViewController
- (NSUInteger)supportedInterfaceOrientations {
    return self.orientations ?: UIInterfaceOrientationMaskAll;
}
@end

@interface GrantViewController ()
@property (nonatomic, strong) UIWindow* alertWindow;
@property (nonatomic, strong) GrantRootViewController* alertRootVC;
@end

// 第 83 轮：showAlertInViewController: / showActionSheetInViewController: 两处逐字同形的
// 9 行 [self showInViewController:...] 调起块（仅 preferredStyle 常量不同）
// → 收口为文件内 static 函数 GrantShowStyled（cls 传 self，保持类方法多态语义）。
static GrantViewController* GrantShowStyled(Class cls, UIViewController* vc, NSString* title,
                                            NSString* message, UIAlertControllerStyle style,
                                            NSString* cancelButtonTitle, NSString* destructiveButtonTitle,
                                            NSArray* otherButtonTitles,
                                            void (^tapBlock)(UIAlertAction*, NSInteger)) {
    return [cls showInViewController:vc
                           withTitle:title
                             message:message
                      preferredStyle:style
                   cancelButtonTitle:cancelButtonTitle
              destructiveButtonTitle:destructiveButtonTitle
                   otherButtonTitles:otherButtonTitles
   popoverPresentationControllerBlock:nil
                            tapBlock:tapBlock];
}

@implementation GrantViewController

- (void)dealloc {
    [[NSNotificationCenter defaultCenter] removeObserver:self];
}

+ (instancetype)controllerWithTitle:(NSString*)title
                            message:(NSString*)message
                     preferredStyle:(UIAlertControllerStyle)preferredStyle
                  cancelButtonTitle:(NSString*)cancelButtonTitle
             destructiveButtonTitle:(NSString*)destructiveButtonTitle
                  otherButtonTitles:(NSArray*)otherButtonTitles
  popoverPresentationControllerBlock:(void (^)(UIPopoverPresentationController*))popoverBlock
                           tapBlock:(void (^)(UIAlertAction*, NSInteger))tapBlock {
    GrantConfig* cfg = [[GrantConfig alloc] init];
    cfg.title = title;
    cfg.message = message;
    cfg.preferredStyle = preferredStyle;
    cfg.cancelButtonTitle = cancelButtonTitle;
    cfg.destructiveButtonTitle = destructiveButtonTitle;
    cfg.otherButtonTitles = otherButtonTitles ?: @[];
    cfg.popoverPresentationControllerBlock = popoverBlock;
    cfg.tapBlock = tapBlock;
    return [self controllerWithConfig:cfg];
}

+ (instancetype)controllerWithConfig:(GrantConfig*)config {
    if (!config) return nil;
    UIAlertControllerStyle st = config.preferredStyle == 0
        ? UIAlertControllerStyleActionSheet : UIAlertControllerStyleAlert;
    GrantViewController* vc = (GrantViewController*)[super alertControllerWithTitle:config.title
                                                                             message:config.message
                                                                      preferredStyle:st];
    vc.alertConfig = config;
    if (config.cancelButtonTitle.length) {
        UIAlertAction* cancel = [UIAlertAction actionWithTitle:config.cancelButtonTitle
                                                         style:UIAlertActionStyleCancel
                                                       handler:^(UIAlertAction* a) {
            if (config.tapBlock) config.tapBlock(a, vc.cancelButtonIndex);
        }];
        [vc addAction:cancel];
    }
    if (config.destructiveButtonTitle.length) {
        UIAlertAction* d = [UIAlertAction actionWithTitle:config.destructiveButtonTitle
                                                    style:UIAlertActionStyleDestructive
                                                  handler:^(UIAlertAction* a) {
            if (config.tapBlock) config.tapBlock(a, vc.destructiveButtonIndex);
        }];
        [vc addAction:d];
    }
    NSInteger idx = 0;
    for (NSString* t in config.otherButtonTitles) {
        if (![t isKindOfClass:[NSString class]]) continue;
        NSInteger myIdx = idx++;
        UIAlertAction* a = [UIAlertAction actionWithTitle:t
                                                    style:UIAlertActionStyleDefault
                                                  handler:^(UIAlertAction* act) {
            if (config.tapBlock) config.tapBlock(act, myIdx);
        }];
        [vc addAction:a];
    }
    return vc;
}

+ (instancetype)showInViewController:(UIViewController*)vc
                           withTitle:(NSString*)title
                             message:(NSString*)message
                      preferredStyle:(UIAlertControllerStyle)preferredStyle
                   cancelButtonTitle:(NSString*)cancelButtonTitle
              destructiveButtonTitle:(NSString*)destructiveButtonTitle
                   otherButtonTitles:(NSArray*)otherButtonTitles
   popoverPresentationControllerBlock:(void (^)(UIPopoverPresentationController*))popoverBlock
                            tapBlock:(void (^)(UIAlertAction*, NSInteger))tapBlock {
    GrantViewController* c = [self controllerWithTitle:title
                                               message:message
                                        preferredStyle:preferredStyle
                                     cancelButtonTitle:cancelButtonTitle
                                destructiveButtonTitle:destructiveButtonTitle
                                     otherButtonTitles:otherButtonTitles
                     popoverPresentationControllerBlock:popoverBlock
                                              tapBlock:tapBlock];
    c.alertRootVC = [[GrantRootViewController alloc] init];
    c.alertRootVC.orientations = c.alertConfig.supportOrientations;
    UIWindow* w = [[UIWindow alloc] initWithFrame:[UIScreen mainScreen].bounds];
    w.rootViewController = c.alertRootVC;
    w.windowLevel = UIWindowLevelAlert + 1;
    c.alertWindow = w;
    [w makeKeyAndVisible];
    [c.alertRootVC presentViewController:c animated:c.alertConfig.presentAnimated completion:^{
        if (c.alertConfig.presentCompleteBlock) c.alertConfig.presentCompleteBlock();
    }];
    return c;
}

+ (instancetype)showAlertInViewController:(UIViewController*)vc
                                withTitle:(NSString*)title
                                  message:(NSString*)message
                        cancelButtonTitle:(NSString*)cancelButtonTitle
                   destructiveButtonTitle:(NSString*)destructiveButtonTitle
                        otherButtonTitles:(NSArray*)otherButtonTitles
                                tapBlock:(void (^)(UIAlertAction*, NSInteger))tapBlock {
    return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleAlert,
                           cancelButtonTitle, destructiveButtonTitle, otherButtonTitles, tapBlock);
}

+ (instancetype)showActionSheetInViewController:(UIViewController*)vc
                                      withTitle:(NSString*)title
                                        message:(NSString*)message
                              cancelButtonTitle:(NSString*)cancelButtonTitle
                         destructiveButtonTitle:(NSString*)destructiveButtonTitle
                              otherButtonTitles:(NSArray*)otherButtonTitles
                                      tapBlock:(void (^)(UIAlertAction*, NSInteger))tapBlock {
    return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleActionSheet,
                           cancelButtonTitle, destructiveButtonTitle, otherButtonTitles, tapBlock);
}

- (UIWindow*)alertWindow {
    return _alertWindow;
}

- (GrantRootViewController*)alertRootVC {
    return _alertRootVC;
}

- (void)present:(UIViewController*)vc {
    if (!vc) return;
    [vc presentViewController:self animated:self.alertConfig.presentAnimated completion:^{
        if (self.alertConfig.presentCompleteBlock) self.alertConfig.presentCompleteBlock();
    }];
}

- (void)viewDidLoad {
    [super viewDidLoad];
}

- (void)viewWillAppear:(BOOL)animated {
    [super viewWillAppear:animated];
    if (self.alertConfig.alertWillAppear) self.alertConfig.alertWillAppear();
}

- (void)viewWillDisappear:(BOOL)animated {
    [super viewWillDisappear:animated];
    if (self.alertConfig.alertWillDisappear) self.alertConfig.alertWillDisappear();
}

- (void)viewDidDisappear:(BOOL)animated {
    [super viewDidDisappear:animated];
    self.alertWindow.hidden = YES;
    self.alertWindow = nil;
    self.alertRootVC = nil;
}

- (void)dismissViewControllerAnimated:(BOOL)flag completion:(void (^)(void))completion {
    [super dismissViewControllerAnimated:flag completion:completion];
}

- (BOOL)visible {
    return self.viewIfLoaded.window != nil;
}

- (NSInteger)cancelButtonIndex { return 0; }

- (NSInteger)firstOtherButtonIndex {
    return (self.alertConfig.cancelButtonTitle.length ? 1 : 0) +
           (self.alertConfig.destructiveButtonTitle.length ? 1 : 0);
}

- (NSInteger)destructiveButtonIndex {
    return self.alertConfig.cancelButtonTitle.length ? 1 : 0;
}

- (GrantConfig*)alertConfig {
    return _alertConfig;
}

- (void)setAlertConfig:(GrantConfig*)alertConfig {
    _alertConfig = alertConfig;
}

@end
