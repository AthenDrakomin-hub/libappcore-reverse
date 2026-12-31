// OpenBridges.h - OPEN 主程序内嵌类（复刻自样本 OPEN Mach-O 的 ObjC/Swift 元数据）
// 来源: recovered/OPEN.h（classes=24 categories=1）
//
// Swift 类在样本中 mangled 为 _TtC4OPEN<n>Name，ObjC 侧看不到方法（除少数 @objc）：
//   _TtC4OPEN23IconThemeGalleryManager   _themes/_isLoading/_loadError/_downloadingThemeNames
//                                        session/decoder/serverBaseURL
//   _TtC4OPEN16IconThemeManager          _themes/_selectedThemeNames/_installedApps/_isApplying/
//                                        _applyProgress/_applyMessage/_isFixingUp/_fixupProgress/
//                                        _fixupMessage/_showFixupSheet/mgr/fm/selectedThemesKey/
//                                        iconOverridesKey/pendingFixupKey
//   _TtC4OPEN22PasscodeGalleryManager    _repos/_downloading/repoURLs
//   _TtC4OPEN19KeychainDumpManager       cachedProvGroups/cachedProvGroupsAt/secClasses/
//                                        lastSecItemProbeCount/lastAksDecryptItems/
//                                        lastAksPipelineNotes/lastDbSnapshotPath/lastReadMethod/
//                                        lastQueryStatus/sqliteTableMap
//   _TtC4OPEN16LaraAutoPipeline          _isRunning/_finished/_failed/_statusText/_progressPercent/
//                                        _progressHint/_showStatusStrip/_showCover/reloadCoverToken/
//                                        _waitingForNetwork/_allowCoverSiteLoad/started/
//                                        networkGateStarted/networkDenied
//   _TtC4OPEN18LaraCoverAuthStore        _isLoggedIn/_isRegistered/_account/_nickname1/2/3/
//                                        _isUploadingAccount
//   _TtC4OPEN7laramgr                    _hasOffsets/_ds*/_mcm*/_kernbase/_kernslide/_kaccess*/
//                                        _fileopinprogress/_testresult/_rc*/_eligibilitystate/
//                                        _eu1*/_eu2*/_vfs*/_sbx*/_showrespring/_showLogs/sbProc/ytProc
//   _TtC4OPEN6Logger                     _logs/lastmessage/repeatCount/pendingdivider/
//                                        stdoutpipe/ogstdout/ogstderr/logfileurl/logfilehandle/
//                                        ignoredlogsubstrings
//   _TtC4OPEN10ZipArchive                data/entries/entryMap/mgr/error
//   _TtC4OPEN18VariableBlurUIView        -initWithCoder: / -didMoveToWindow /
//                                        -traitCollectionDidChange: / -initWithEffect:
//   _TtC4OPEN11Alertinator               alertController
//   _TtC4OPEN6Haptic
//   _TtC4OPEN17santanderdirmodel         _allitems/_shownitems/_emptymsg/_loading/item/
//                                        readsbx/writevfs/sort/showhidden/recsearch
//   _TtC4OPEN13santanderclip             _item
//   _TtC4OPEN12santandernav              _root/_stack
//   _TtCV4OPENP33_...17ThemeImportPicker11Coordinator  -documentPicker:didPickDocumentsAtURLs: /
//                                        -documentPickerWasCancelled: / -init
//   _TtC4OPEN20PasscodeThemeManager      _isApplying/_progress/_message/fm
//   _TtCV4OPEN11ImagePicker11Coordinator  parent / -init
//   _TtC4OPEN23SpringboardColorManager
//   _TtC4OPEN16ColorSwapManager
//   _TtCV4OPEN23CardImageDocumentPicker11Coordinator  parent(32B) / -documentPicker:... / -init
//   _TtC4OPEN13fontrepostore            _repos/_downloading/repourls/pendingdownload
//   _TtC4OPENP33_...19ResourceBundleClass
// ObjC 类：
//   VarCleanBridge  +loadRulesNamed:inBundle:error: / +probePathExists:isDirectory:isSymlink:
//   UIDocumentPickerViewController (OPEN)  -fix_initForOpeningContentTypes:asCopy:
#pragma once
#import <UIKit/UIKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

// 变量清理规则桥（样本 VarCleanBridge）
//   loadRulesNamed:inBundle:error: 从 bundle 加载 <name>.plist / <name>.json 规则
//   probePathExists:isDirectory:isSymlink: 用 lstat 探测路径（不跟随符号链接）
@interface VarCleanBridge : NSObject
+ (NSArray<NSDictionary*>*)loadRulesNamed:(NSString*)name
                                 inBundle:(NSBundle*)bundle
                                    error:(NSError**)error;
+ (BOOL)probePathExists:(NSString*)path
            isDirectory:(BOOL*)isDirectory
              isSymlink:(BOOL*)isSymlink;
@end

// 可变模糊视图（样本 _TtC4OPEN18VariableBlurUIView，Swift 子类，基类 UIVisualEffectView）
@interface OPENVariableBlurView : UIVisualEffectView
- (instancetype)initWithCoder:(NSCoder*)coder;
- (id)initWithEffect:(UIVisualEffect*)effect;
- (void)didMoveToWindow;
- (void)traitCollectionDidChange:(UITraitCollection*)previousTraitCollection;
@end

// 文档选择器 Coordinator（样本 ThemeImportPicker.Coordinator）
@interface OPENThemeImportCoordinator : NSObject <UIDocumentPickerDelegate>
@property (nonatomic, strong) NSURL* selectedURL;
@property (nonatomic, copy) void (^dismissAction)(NSURL* url);
@end

// 图片选择器 Coordinator（样本 ImagePicker.Coordinator）
@interface OPENImagePickerCoordinator : NSObject <UIImagePickerControllerDelegate, UINavigationControllerDelegate>
@property (nonatomic, weak) id parent;
@property (nonatomic, copy) void (^onPickImage)(UIImage* image);
@end

// 卡片图片选择器 Coordinator（样本 CardImageDocumentPicker.Coordinator）
@interface OPENCardImageCoordinator : NSObject <UIDocumentPickerDelegate>
@property (nonatomic, strong) id parent;
@property (nonatomic, assign) NSUInteger slot;      // 0=card 1=back
@property (nonatomic, copy) void (^onPickURL)(NSURL* url, NSUInteger slot);
@end

// 样本 category：UIDocumentPickerViewController (OPEN)  -fix_initForOpeningContentTypes:asCopy:
@interface UIDocumentPickerViewController (OPEN)
- (instancetype)fix_initForOpeningContentTypes:(NSArray<UTType*>*)types asCopy:(BOOL)asCopy;
@end
