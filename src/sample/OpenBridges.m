// OpenBridges.m - OPEN 主程序内嵌类实现（样本 OPEN Mach-O）
// 复刻: VarCleanBridge / _TtC4OPEN18VariableBlurUIView / 3 个 DocumentPicker Coordinator /
//       UIDocumentPickerViewController (OPEN) category
#import "sample/OpenBridges.h"
#import <sys/stat.h>
#import <dlfcn.h>

#pragma mark - VarCleanBridge

@implementation VarCleanBridge

// + (id)loadRulesNamed:inBundle:error:   （样本 imp=0x1000041e0，types=@40@0:8@16@24^@32）
// 依次找 <name>.plist → <name>.json（bundle.path 下），解析成 @[NSDictionary] 返回。
+ (NSArray<NSDictionary*>*)loadRulesNamed:(NSString*)name
                                 inBundle:(NSBundle*)bundle
                                    error:(NSError**)error {
    if (name.length == 0) {
        if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:1
                                            userInfo:@{NSLocalizedDescriptionKey: @"empty rule name"}];
        return nil;
    }
    NSBundle* b = bundle ?: [NSBundle mainBundle];
    NSString* path = nil;
    for (NSString* ext in @[@"plist", @"json"]) {
        NSString* p = [b pathForResource:name ofType:ext];
        if (p.length > 0) { path = p; break; }
    }
    if (!path) {
        NSString* dir = [b resourcePath];
        if (dir) {
            for (NSString* ext in @[@"plist", @"json"]) {
                NSString* cand = [dir stringByAppendingPathComponent:
                                  [NSString stringWithFormat:@"%@.%@", name, ext]];
                if ([[NSFileManager defaultManager] fileExistsAtPath:cand]) { path = cand; break; }
            }
        }
    }
    if (!path) {
        if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:2
                                            userInfo:@{NSLocalizedDescriptionKey:
                                                       [NSString stringWithFormat:@"rules not found: %@", name]}];
        return nil;
    }
    NSData* data = [NSData dataWithContentsOfFile:path];
    if (!data) {
        if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:3
                                            userInfo:@{NSLocalizedDescriptionKey: @"rules unreadable"}];
        return nil;
    }
    NSError* perr = nil;
    id obj = [NSPropertyListSerialization propertyListWithData:data options:0 format:NULL error:&perr];
    if (!obj) {
        obj = [NSJSONSerialization JSONObjectWithData:data options:0 error:&perr];
    }
    if (!obj) {
        if (error) *error = perr;
        return nil;
    }
    if ([obj isKindOfClass:[NSDictionary class]]) {
        NSDictionary* d = (NSDictionary*)obj;
        id rules = d[@"rules"] ?: d[@"items"];
        if ([rules isKindOfClass:[NSArray class]]) return rules;
        return @[d];
    }
    if ([obj isKindOfClass:[NSArray class]]) return obj;
    if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:4
                                        userInfo:@{NSLocalizedDescriptionKey: @"unexpected rule format"}];
    return nil;
}

// + (BOOL)probePathExists:isDirectory:isSymlink:  （样本 imp=0x100004404）
// 用 lstat（不跟随符号链接）探测路径。
+ (BOOL)probePathExists:(NSString*)path
            isDirectory:(BOOL*)isDirectory
              isSymlink:(BOOL*)isSymlink {
    if (isDirectory) *isDirectory = NO;
    if (isSymlink) *isSymlink = NO;
    if (path.length == 0) return NO;
    struct stat st;
    if (lstat([path fileSystemRepresentation], &st) != 0) return NO;
    if (isSymlink) *isSymlink = S_ISLNK(st.st_mode);
    if (isDirectory) *isDirectory = S_ISDIR(st.st_mode);
    return YES;
}

@end

#pragma mark - OPENVariableBlurView  (_TtC4OPEN18VariableBlurUIView)

@interface OPENVariableBlurView ()
@property (nonatomic, strong) CAGradientLayer* pc_gradient;
@end

@implementation OPENVariableBlurView

- (instancetype)initWithCoder:(NSCoder*)coder {
    self = [super initWithCoder:coder];
    if (self) [self pc_setup];
    return self;
}

- (id)initWithEffect:(UIVisualEffect*)effect {
    self = [super initWithEffect:effect];
    if (self) [self pc_setup];
    return self;
}

- (void)pc_setup {
    if (self.pc_gradient) return;
    self.pc_gradient = [CAGradientLayer layer];
    self.pc_gradient.colors = @[(id)[UIColor blackColor].CGColor, (id)[UIColor clearColor].CGColor];
    self.pc_gradient.startPoint = CGPointMake(0.5, 0.0);
    self.pc_gradient.endPoint   = CGPointMake(0.5, 1.0);
    self.layer.mask = self.pc_gradient;
}

- (void)didMoveToWindow {
    [super didMoveToWindow];
    [self pc_setup];
    self.pc_gradient.frame = self.bounds;
}

- (void)traitCollectionDidChange:(UITraitCollection*)previousTraitCollection {
    [super traitCollectionDidChange:previousTraitCollection];
    [self pc_setup];
    if (previousTraitCollection.userInterfaceStyle != self.traitCollection.userInterfaceStyle) {
        self.pc_gradient.frame = self.bounds;
        [self setNeedsLayout];
    }
}

- (void)layoutSubviews {
    [super layoutSubviews];
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    self.pc_gradient.frame = self.bounds;
    [CATransaction commit];
}

@end

#pragma mark - OPENThemeImportCoordinator  (ThemeImportPicker.Coordinator)

@implementation OPENThemeImportCoordinator

- (instancetype)init {
    self = [super init];
    if (self) { _selectedURL = nil; }
    return self;
}

// - (void)documentPicker:didPickDocumentsAtURLs:  （样本 imp=0x10018e304）
- (void)documentPicker:(UIDocumentPickerViewController*)controller
didPickDocumentsAtURLs:(NSArray<NSURL*>*)urls {
    NSURL* u = urls.firstObject;
    self.selectedURL = u;
    NSData* bookmark = nil;
    if (u) {
        bookmark = [u bookmarkDataWithOptions:0
               includingResourceValuesForKeys:nil
                                relativeToURL:nil
                                        error:nil];
    }
    if (u) {
        NSDictionary* info = @{ @"url": u.absoluteString ?: @"",
                                @"bookmark": bookmark ?: [NSData data] };
        [[NSNotificationCenter defaultCenter] postNotificationName:@"OPENThemeImportPicked"
                                                            object:self
                                                          userInfo:info];
    }
    if (self.dismissAction) self.dismissAction(u);
}

// - (void)documentPickerWasCancelled:  （样本 imp=0x10018e37c）
- (void)documentPickerWasCancelled:(UIDocumentPickerViewController*)controller {
    self.selectedURL = nil;
    if (self.dismissAction) self.dismissAction(nil);
}

@end

#pragma mark - OPENImagePickerCoordinator

@implementation OPENImagePickerCoordinator

- (instancetype)init {
    self = [super init];
    if (self) { _parent = nil; }
    return self;
}

- (void)imagePickerController:(UIImagePickerController*)picker
didFinishPickingMediaWithInfo:(NSDictionary<UIImagePickerControllerInfoKey, id>*)info {
    UIImage* img = info[UIImagePickerControllerOriginalImage];
    if (self.onPickImage) self.onPickImage(img);
    [picker dismissViewControllerAnimated:YES completion:nil];
}

- (void)imagePickerControllerDidCancel:(UIImagePickerController*)picker {
    [picker dismissViewControllerAnimated:YES completion:nil];
}

@end

#pragma mark - OPENCardImageCoordinator  (CardImageDocumentPicker.Coordinator)

@implementation OPENCardImageCoordinator

- (instancetype)init {
    self = [super init];
    if (self) { _slot = 0; }
    return self;
}

// - (void)documentPicker:didPickDocumentsAtURLs:  （样本 imp=0x1001ecdf4）
- (void)documentPicker:(UIDocumentPickerViewController*)controller
didPickDocumentsAtURLs:(NSArray<NSURL*>*)urls {
    NSURL* u = urls.firstObject;
    if (!u) return;
    // 复制到沙箱 tmp（避免 security-scoped 访问过期）
    NSString* dst = [NSTemporaryDirectory() stringByAppendingPathComponent:u.lastPathComponent ?: @"card.img"];
    NSFileManager* fm = [NSFileManager defaultManager];
    [fm removeItemAtPath:dst error:nil];
    NSError* cpErr = nil;
    if ([fm copyItemAtPath:u.path toPath:dst error:&cpErr]) {
        if (self.onPickURL) self.onPickURL([NSURL fileURLWithPath:dst], self.slot);
    } else {
        NSLog(@"[CardImageCoordinator] copy failed: %@", cpErr);
        if (self.onPickURL) self.onPickURL(u, self.slot);
    }
}

// - (void)documentPickerWasCancelled:  （样本 imp=0x1001ece6c）
- (void)documentPickerWasCancelled:(UIDocumentPickerViewController*)controller {
    NSLog(@"[CardImageCoordinator] cancelled (slot=%lu)", (unsigned long)self.slot);
}

@end

#pragma mark - UIDocumentPickerViewController (OPEN)

@implementation UIDocumentPickerViewController (OPEN)

// - (instancetype)fix_initForOpeningContentTypes:asCopy:  （样本 imp=0x100274ff8）
// 修正 iOS 14+ 文档选择器初始化：asCopy=YES 时强制副本模式（防止容器外读权限丢失）。
- (instancetype)fix_initForOpeningContentTypes:(NSArray<UTType*>*)types asCopy:(BOOL)asCopy {
    UIDocumentPickerViewController* vc =
        [[UIDocumentPickerViewController alloc] initForOpeningContentTypes:types ?: @[UTTypeData]
                                                                    asCopy:YES];
    (void)asCopy;
    vc.allowsMultipleSelection = NO;
    return vc;
}

@end
