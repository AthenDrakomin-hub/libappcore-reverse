// ShadowFilter.m - 样本内嵌 Shadow 路径过滤库复刻
// 对应 recovered/ATHelper.dylib.h:1251-1420 与 strings:
//   /Library/Shadow/Rulesets/dpkgInstalled.plist, /Library/Shadow/Rulesets,
//   kShadowRestrictionWorkingDir / kShadowRestrictionFileExtension / kShadowRestrictionEnableResolve
#import "sample/ShadowFilter.h"
#import <objc/runtime.h>
#import <mach-o/dyld.h>

NSString* const kShadowRestrictionWorkingDir        = @"kShadowRestrictionWorkingDir";
NSString* const kShadowRestrictionFileExtension     = @"kShadowRestrictionFileExtension";
NSString* const kShadowRestrictionEnableResolve     = @"kShadowRestrictionEnableResolve";

static NSString* const kShadowRulesetsDir           = @"/Library/Shadow/Rulesets";
static NSString* const kShadowDpkgInstalledRule     = @"/Library/Shadow/Rulesets/dpkgInstalled.plist";

#pragma mark - ShadowRuleset

@interface ShadowRuleset ()
@property (nonatomic, copy) NSSet* set_urlschemes;
@property (nonatomic, copy) NSSet* set_whitelist;
@property (nonatomic, copy) NSSet* set_blacklist;
@property (nonatomic, strong) NSPredicate* pred_whitelist;
@property (nonatomic, strong) NSPredicate* pred_blacklist;
@end

@implementation ShadowRuleset

+ (instancetype)rulesetWithURL:(NSURL*)url {
    if (!url) return nil;
    return [self rulesetWithPath:url.path];
}

+ (instancetype)rulesetWithPath:(NSString*)path {
    if (path.length == 0) return nil;
    NSDictionary* d = [NSDictionary dictionaryWithContentsOfFile:path]
        ?: [NSDictionary dictionaryWithContentsOfFile:
                [path stringByAppendingPathExtension:@"plist"]];
    if (![d isKindOfClass:[NSDictionary class]]) return nil;
    ShadowRuleset* r = [[ShadowRuleset alloc] init];
    r.internalDictionary = d;
    [r _compile];
    return r;
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _set_urlschemes = [NSSet set];
        _set_whitelist = [NSSet set];
        _set_blacklist = [NSSet set];
    }
    return self;
}

- (void)_compile {
    NSDictionary* d = self.internalDictionary ?: @{};
    id ws = d[@"Whitelist"] ?: d[@"whitelist"];
    id bs = d[@"Blacklist"] ?: d[@"blacklist"];
    id us = d[@"URLSchemes"] ?: d[@"urlschemes"];
    self.set_whitelist = [ws isKindOfClass:[NSArray class]]
        ? [NSSet setWithArray:ws] : [NSSet set];
    self.set_blacklist = [bs isKindOfClass:[NSArray class]]
        ? [NSSet setWithArray:bs] : [NSSet set];
    self.set_urlschemes = [us isKindOfClass:[NSArray class]]
        ? [NSSet setWithArray:us] : [NSSet set];

    NSMutableArray<NSPredicate*>* wps = [NSMutableArray array];
    for (id pat in self.set_whitelist) {
        if (![pat isKindOfClass:[NSString class]]) continue;
        [wps addObject:[NSPredicate predicateWithFormat:@"SELF LIKE %@", pat]];
    }
    self.pred_whitelist = wps.count
        ? [NSCompoundPredicate orPredicateWithSubpredicates:wps] : nil;
    NSMutableArray<NSPredicate*>* bps = [NSMutableArray array];
    for (id pat in self.set_blacklist) {
        if (![pat isKindOfClass:[NSString class]]) continue;
        [bps addObject:[NSPredicate predicateWithFormat:@"SELF LIKE %@", pat]];
    }
    self.pred_blacklist = bps.count
        ? [NSCompoundPredicate orPredicateWithSubpredicates:bps] : nil;
}

- (BOOL)isPathWhitelisted:(NSString*)path {
    if (path.length == 0) return NO;
    if (self.pred_whitelist) return [self.pred_whitelist evaluateWithObject:path];
    return [self.set_whitelist containsObject:path];
}

- (BOOL)isPathBlacklisted:(NSString*)path {
    if (path.length == 0) return NO;
    if (self.pred_blacklist) return [self.pred_blacklist evaluateWithObject:path];
    return [self.set_blacklist containsObject:path];
}

- (BOOL)isPathCompliant:(NSString*)path {
    if (path.length == 0) return YES;
    if ([self isPathBlacklisted:path]) return NO;
    if (self.set_whitelist.count && ![self isPathWhitelisted:path]) return NO;
    return YES;
}

- (BOOL)isSchemeRestricted:(NSString*)scheme {
    if (scheme.length == 0) return NO;
    return [self.set_urlschemes containsObject:scheme.lowercaseString];
}

- (NSDictionary*)internalDictionary { return _internalDictionary; }
- (void)setInternalDictionary:(NSDictionary*)internalDictionary {
    _internalDictionary = internalDictionary;
}
- (void).cxx_destruct {
    _internalDictionary = nil;
    _pred_whitelist = nil;
    _pred_blacklist = nil;
}

@end

#pragma mark - ShadowBackend

@interface ShadowBackend ()
@property (nonatomic, copy) NSArray<ShadowRuleset*>* rulesets;
@property (nonatomic, strong) NSCache* cache_restricted;
@end

@implementation ShadowBackend

+ (NSArray<ShadowRuleset*>*)_loadRulesets {
    NSMutableArray<ShadowRuleset*>* out = [NSMutableArray array];
    NSFileManager* fm = [NSFileManager defaultManager];
    NSArray<NSString*>* files = [fm contentsOfDirectoryAtPath:kShadowRulesetsDir error:NULL];
    for (NSString* f in files) {
        if (![f.pathExtension.lowerCaseString isEqualToString:@"plist"]) continue;
        ShadowRuleset* r = [ShadowRuleset rulesetWithPath:
                                [kShadowRulesetsDir stringByAppendingPathComponent:f]];
        if (r) [out addObject:r];
    }
    if (out.count == 0) {
        ShadowRuleset* r = [ShadowRuleset rulesetWithPath:kShadowDpkgInstalledRule];
        if (r) [out addObject:r];
    }
    return [out copy];
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _rulesets = [ShadowBackend _loadRulesets];
        _cache_restricted = [[NSCache alloc] init];
        _cache_restricted.countLimit = 256;
    }
    return self;
}

- (BOOL)isPathRestricted:(NSString*)path {
    if (path.length == 0) return NO;
    NSNumber* cached = [self.cache_restricted objectForKey:path];
    if (cached) return cached.boolValue;
    BOOL restricted = NO;
    for (ShadowRuleset* r in self.rulesets) {
        if (![r isPathCompliant:path]) { restricted = YES; break; }
    }
    [self.cache_restricted setObject:@(restricted) forKey:path];
    return restricted;
}

- (BOOL)isSchemeRestricted:(NSString*)scheme {
    if (scheme.length == 0) return NO;
    for (ShadowRuleset* r in self.rulesets) {
        if ([r isSchemeRestricted:scheme]) return YES;
    }
    return NO;
}

- (void).cxx_destruct {
    _rulesets = nil;
    _cache_restricted = nil;
}

@end

// 第 91 轮：isAddrExternal: / isAddrRestricted: 共用的低地址判定收口。
// 返回 YES 表示 addr 为空或落在 < 4GB 低地址段（非有效目标地址），调用方直接 return NO。
static BOOL ShadowAddrIsLowOrNull(const void* addr) {
    if (!addr) return YES;
    uintptr_t a = (uintptr_t)addr;
    return a < 0x100000000ULL;
}

#pragma mark - Shadow

@interface Shadow ()
@property (nonatomic, copy) NSString* bundlePath;
@property (nonatomic, copy) NSString* homePath;
@property (nonatomic, copy) NSString* realHomePath;
@property (nonatomic, assign) BOOL hasAppSandbox;
@property (nonatomic, assign) BOOL rootless;
@property (nonatomic, copy) NSString* selfDylibPath;
@property (nonatomic, strong) ShadowBackend* backend;
@end

@implementation Shadow

+ (instancetype)sharedInstance {
    static Shadow* inst;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[Shadow alloc] init]; });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _backend = [[ShadowBackend alloc] init];
        _bundlePath = [Shadow getExecutablePath].stringByDeletingLastPathComponent ?: @"";
        NSArray<NSString*>* comps = [_bundlePath pathComponents];
        _hasAppSandbox = comps.count >= 2 &&
            [comps[comps.count - 2] isEqualToString:@"Containers"];
        _homePath = NSHomeDirectory() ?: @"";
        _realHomePath = _homePath.stringByResolvingSymlinksInPath ?: _homePath;
        _rootless = [[NSFileManager defaultManager] fileExistsAtPath:@"/var/jb"];
        // 找到自身 dylib 路径
        uint32_t count = _dyld_image_count();
        for (uint32_t i = 0; i < count; i++) {
            const char* nm = _dyld_get_image_name(i);
            if (!nm) continue;
            NSString* p = [NSString stringWithUTF8String:nm];
            if ([p.lastPathComponent isEqualToString:@"ATHelper.dylib"]) {
                _selfDylibPath = p;
                break;
            }
        }
        if (!_selfDylibPath) {
            _selfDylibPath = [[_bundlePath stringByAppendingPathComponent:@"Frameworks/AppRuntime"]
                                 stringByAppendingPathComponent:@"ATHelper.dylib"];
        }
    }
    return self;
}

- (BOOL)isPathRestricted:(NSString*)path {
    return [self isPathRestricted:path options:@{}];
}

- (BOOL)isPathRestricted:(NSString*)path options:(NSDictionary*)options {
    if (path.length == 0) return NO;
    return [self _isPathRestrictedImpl:path options:options];
}

- (BOOL)_isPathRestrictedImpl:(NSString*)path options:(NSDictionary*)options {
    NSString* std = [Shadow getStandardizedPath:path];
    if (std.length == 0) return NO;
    if ([self.backend isPathRestricted:std]) return YES;
    // 选项可控制是否解析符号链接
    NSNumber* resolve = options[kShadowRestrictionEnableResolve];
    if (resolve.boolValue) {
        NSString* resolved = [std stringByResolvingSymlinksInPath];
        if (resolved.length && ![resolved isEqualToString:std]) {
            return [self.backend isPathRestricted:resolved];
        }
    }
    return NO;
}

- (BOOL)isURLRestricted:(NSURL*)url {
    return [self isURLRestricted:url options:@{}];
}

- (BOOL)isURLRestricted:(NSURL*)url options:(NSDictionary*)options {
    if (!url) return NO;
    if ([self isSchemeRestricted:url.scheme]) return YES;
    if (url.isFileURL) return [self isPathRestricted:url.path options:options];
    return NO;
}

- (BOOL)isSchemeRestricted:(NSString*)scheme {
    return [self.backend isSchemeRestricted:scheme];
}

- (BOOL)isCPathRestricted:(const char*)path {
    if (!path) return NO;
    NSString* s = [NSString stringWithUTF8String:path];
    return [self isPathRestricted:s];
}

- (BOOL)isAddrExternal:(const void*)addr {
    if (ShadowAddrIsLowOrNull(addr)) return NO;
    uintptr_t a = (uintptr_t)addr;
    if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return NO;  // 共享缓存区间
    return YES;
}

- (BOOL)isAddrRestricted:(const void*)addr {
    if (ShadowAddrIsLowOrNull(addr)) return NO;
    uintptr_t a = (uintptr_t)addr;
    // 指向受限路径的镜像名（如 /Library/Shadow 下的注入库）视为受限
    uint32_t count = _dyld_image_count();
    for (uint32_t i = 0; i < count; i++) {
        const struct mach_header* hdr = _dyld_get_image_header(i);
        if (!hdr) continue;
        uintptr_t base = (uintptr_t)hdr;
        if (a >= base && a < base + 0x40000000ULL) {
            const char* nm = _dyld_get_image_name(i);
            if (!nm) return NO;
            NSString* p = [NSString stringWithUTF8String:nm];
            return [self isPathRestricted:p];
        }
    }
    return NO;
}

- (NSString*)bundlePath { return _bundlePath; }
- (NSString*)homePath { return _homePath; }
- (NSString*)realHomePath { return _realHomePath; }
- (BOOL)hasAppSandbox { return _hasAppSandbox; }
- (BOOL)rootless { return _rootless; }
- (NSString*)selfDylibPath { return _selfDylibPath; }

- (void).cxx_destruct {
    _bundlePath = nil;
    _homePath = nil;
    _realHomePath = nil;
    _selfDylibPath = nil;
    _backend = nil;
}

#pragma mark - Shadow(Utilities)

+ (NSString*)getStandardizedPath:(NSString*)path {
    if (path.length == 0) return nil;
    if ([path hasPrefix:@"/private/"]) path = [path substringFromIndex:8];
    if ([path hasPrefix:@"/var/"] || [path hasPrefix:@"/tmp/"]) {
        path = [@"private" stringByAppendingString:path];
    }
    // 规范化 ../ 与多余斜杠，不调用 realpath（避免触发沙箱拒绝）
    NSMutableArray<NSString*>* comps = [NSMutableArray array];
    for (NSString* c in [path componentsSeparatedByString:@"/"]) {
        if (c.length == 0 || [c isEqualToString:@"."]) continue;
        if ([c isEqualToString:@".."]) {
            if (comps.count) [comps removeLastObject];
            continue;
        }
        [comps addObject:c];
    }
    return [@"/" stringByAppendingString:[comps componentsJoinedByString:@"/"]];
}

+ (NSString*)getExecutablePath {
    static NSString* exePath;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        NSString* p = [NSBundle mainBundle].executablePath;
        if (!p) {
            uint32_t sz = 0;
            _NSGetExecutablePath(NULL, &sz);
            char* buf = (char*)malloc(sz + 1);
            if (buf && _NSGetExecutablePath(buf, &sz) == 0) {
                p = [NSString stringWithUTF8String:buf];
            }
            free(buf);
        }
        exePath = p ?: @"";
    });
    return exePath;
}

+ (NSString*)getBundleIdentifier {
    return [NSBundle mainBundle].bundleIdentifier ?: @"";
}

+ (BOOL)generateDatabase {
    // 依据 dpkg 安装清单生成 /Library/Shadow/Rulesets/dpkgInstalled.plist 的规则集
    NSString* dpkg = @"/var/lib/dpkg/status";
    NSString* status = [NSString stringWithContentsOfFile:dpkg
                                                encoding:NSUTF8StringEncoding
                                                   error:NULL];
    if (!status) return NO;
    NSMutableArray<NSString*>* whitelist = [NSMutableArray array];
    for (NSString* line in [status componentsSeparatedByString:@"\n"]) {
        if (![line hasPrefix:@"Package: "]) continue;
        NSString* pkg = [line substringFromIndex:9];
        [whitelist addObject:[NSString stringWithFormat:@"/Applications/%@.app*", pkg]];
    }
    NSDictionary* rules = @{ @"Whitelist": [whitelist copy],
                             @"Blacklist": @[ @"/Library/Shadow/*" ] };
    [[NSFileManager defaultManager] createDirectoryAtPath:kShadowRulesetsDir
                              withIntermediateDirectories:YES
                                               attributes:nil
                                                    error:NULL];
    return [rules writeToFile:kShadowDpkgInstalledRule atomically:YES];
}

+ (NSArray<NSString*>*)filterPathArray:(NSArray<NSString*>*)paths
                             restricted:(BOOL)restricted
                                options:(NSDictionary*)options {
    NSMutableArray<NSString*>* out = [NSMutableArray array];
    Shadow* sh = [Shadow sharedInstance];
    for (NSString* p in paths) {
        if (![p isKindOfClass:[NSString class]]) continue;
        BOOL r = [sh isPathRestricted:p options:options];
        if (r == restricted) [out addObject:p];
    }
    return [out copy];
}

@end

#pragma mark - ShadowSettings

@interface ShadowSettings ()
@property (nonatomic, copy) NSDictionary* defaultSettings;
@property (nonatomic, strong) NSUserDefaults* userDefaults;
@end

@implementation ShadowSettings

+ (instancetype)sharedInstance {
    static ShadowSettings* inst;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[ShadowSettings alloc] init]; });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) {
        _userDefaults = [NSUserDefaults standardUserDefaults];
        _defaultSettings = @{
            kShadowRestrictionWorkingDir:      @"/Library/Shadow",
            kShadowRestrictionFileExtension:   @"plist",
            kShadowRestrictionEnableResolve:   @NO
        };
    }
    return self;
}

- (NSDictionary*)getPreferencesForIdentifier:(NSString*)identifier {
    NSDictionary* saved = [self.userDefaults dictionaryForKey:identifier ?: @"ShadowDefault"];
    NSMutableDictionary* d = [self.defaultSettings mutableCopy];
    if ([saved isKindOfClass:[NSDictionary class]]) [d addEntriesFromDictionary:saved];
    return [d copy];
}

- (NSDictionary*)defaultSettings { return _defaultSettings; }
- (NSUserDefaults*)userDefaults { return _userDefaults; }
- (void).cxx_destruct {
    _defaultSettings = nil;
    _userDefaults = nil;
}

@end
