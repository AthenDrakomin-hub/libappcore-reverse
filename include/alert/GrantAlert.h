// GrantAlert.h - 样本 Frameworks/AppRuntime/ATHelper.dylib 内嵌的 Grant Alert 库
// 来源: recovered/ATHelper.dylib.h:1148-1249（GrantConfig / GrantRootViewController / GrantViewController）
// 类:
//   GrantConfig             13 属性 + init
//   GrantRootViewController UIViewController，仅支持指定方向
//   GrantViewController     UIAlertController 子类，自定义 UIWindow 呈现
#pragma once
#import <UIKit/UIKit.h>

NS_ASSUME_NONNULL_BEGIN

@interface GrantConfig : NSObject

@property (nonatomic, copy)   NSString* title;
@property (nonatomic, copy)   NSString* message;
@property (nonatomic, copy)   NSString* destructiveButtonTitle;
@property (nonatomic, copy)   NSString* cancelButtonTitle;
@property (nonatomic, copy)   NSArray* otherButtonTitles;
@property (nonatomic, assign) NSInteger preferredStyle;
@property (nonatomic, assign) BOOL presentAnimated;
@property (nonatomic, assign) NSUInteger supportOrientations;
@property (nonatomic, copy)   void (^tapBlock)(UIAlertAction* action, NSInteger idx);
@property (nonatomic, copy)   void (^popoverPresentationControllerBlock)(UIPopoverPresentationController* pc);
@property (nonatomic, copy)   void (^presentCompleteBlock)(void);
@property (nonatomic, copy)   void (^alertWillAppear)(void);
@property (nonatomic, copy)   void (^alertWillDisappear)(void);

@end

@interface GrantRootViewController : UIViewController

@property (nonatomic, assign) NSUInteger orientations;

@end

@interface GrantViewController : UIAlertController

@property (nonatomic, strong) GrantConfig* alertConfig;
@property (nonatomic, assign, readonly) BOOL visible;
@property (nonatomic, assign, readonly) NSInteger cancelButtonIndex;
@property (nonatomic, assign, readonly) NSInteger firstOtherButtonIndex;
@property (nonatomic, assign, readonly) NSInteger destructiveButtonIndex;

+ (instancetype)showAlertInViewController:(UIViewController*)vc
                                withTitle:(NSString*)title
                                  message:(NSString*)message
                        cancelButtonTitle:(NSString*)cancelButtonTitle
                   destructiveButtonTitle:(NSString*)destructiveButtonTitle
                        otherButtonTitles:(NSArray*)otherButtonTitles
                                tapBlock:(void (^)(UIAlertAction* action, NSInteger idx))tapBlock;

+ (instancetype)showActionSheetInViewController:(UIViewController*)vc
                                      withTitle:(NSString*)title
                                        message:(NSString*)message
                              cancelButtonTitle:(NSString*)cancelButtonTitle
                         destructiveButtonTitle:(NSString*)destructiveButtonTitle
                              otherButtonTitles:(NSArray*)otherButtonTitles
                                      tapBlock:(void (^)(UIAlertAction* action, NSInteger idx))tapBlock;

+ (instancetype)showInViewController:(UIViewController*)vc
                           withTitle:(NSString*)title
                             message:(NSString*)message
                      preferredStyle:(UIAlertControllerStyle)preferredStyle
                   cancelButtonTitle:(NSString*)cancelButtonTitle
              destructiveButtonTitle:(NSString*)destructiveButtonTitle
                   otherButtonTitles:(NSArray*)otherButtonTitles
   popoverPresentationControllerBlock:(void (^)(UIPopoverPresentationController* pc))popoverBlock
                            tapBlock:(void (^)(UIAlertAction* action, NSInteger idx))tapBlock;

+ (instancetype)controllerWithTitle:(NSString*)title
                            message:(NSString*)message
                     preferredStyle:(UIAlertControllerStyle)preferredStyle
                  cancelButtonTitle:(NSString*)cancelButtonTitle
             destructiveButtonTitle:(NSString*)destructiveButtonTitle
                  otherButtonTitles:(NSArray*)otherButtonTitles
  popoverPresentationControllerBlock:(void (^)(UIPopoverPresentationController* pc))popoverBlock
                           tapBlock:(void (^)(UIAlertAction* action, NSInteger idx))tapBlock;

+ (instancetype)controllerWithConfig:(GrantConfig*)config;

- (void)present:(UIViewController*)vc;

@end

NS_ASSUME_NONNULL_END
