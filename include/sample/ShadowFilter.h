// ShadowFilter.h - 样本 Frameworks/AppRuntime/ATHelper.dylib 内嵌的 Shadow 路径过滤库
// 来源: recovered/ATHelper.dylib.h:1251-1420
// 类: ShadowBackend(4) / Shadow(22) / ShadowRuleset(10) / ShadowSettings(5)
// 字符串证据: /Library/Shadow/Rulesets/dpkgInstalled.plist, /Library/Shadow/Rulesets,
//   kShadowRestrictionWorkingDir / kShadowRestrictionFileExtension / kShadowRestrictionEnableResolve
#pragma once
#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

extern NSString* const kShadowRestrictionWorkingDir;
extern NSString* const kShadowRestrictionFileExtension;
extern NSString* const kShadowRestrictionEnableResolve;

@interface ShadowRuleset : NSObject
@property (nonatomic, copy) NSDictionary* internalDictionary;
+ (instancetype)rulesetWithURL:(NSURL*)url;
+ (instancetype)rulesetWithPath:(NSString*)path;
- (instancetype)init;
- (void)_compile;
- (BOOL)isPathCompliant:(NSString*)path;
- (BOOL)isPathWhitelisted:(NSString*)path;
- (BOOL)isPathBlacklisted:(NSString*)path;
- (BOOL)isSchemeRestricted:(NSString*)scheme;
@end

@interface ShadowBackend : NSObject
+ (NSArray<ShadowRuleset*>*)_loadRulesets;
- (instancetype)init;
- (BOOL)isPathRestricted:(NSString*)path;
- (BOOL)isSchemeRestricted:(NSString*)scheme;
@end

@interface Shadow : NSObject
@property (nonatomic, copy, readonly) NSString* bundlePath;
@property (nonatomic, copy, readonly) NSString* homePath;
@property (nonatomic, copy, readonly) NSString* realHomePath;
@property (nonatomic, assign, readonly) BOOL hasAppSandbox;
@property (nonatomic, assign, readonly) BOOL rootless;
@property (nonatomic, copy, readonly) NSString* selfDylibPath;

+ (instancetype)sharedInstance;
- (instancetype)init;
- (BOOL)isAddrExternal:(const void*)addr;
- (BOOL)isAddrRestricted:(const void*)addr;
- (BOOL)isCPathRestricted:(const char*)path;
- (BOOL)isPathRestricted:(NSString*)path;
- (BOOL)isPathRestricted:(NSString*)path options:(NSDictionary*)options;
- (BOOL)_isPathRestrictedImpl:(NSString*)path options:(NSDictionary*)options;
- (BOOL)isURLRestricted:(NSURL*)url;
- (BOOL)isURLRestricted:(NSURL*)url options:(NSDictionary*)options;
- (BOOL)isSchemeRestricted:(NSString*)scheme;

// Shadow(Utilities)
+ (NSString*)getStandardizedPath:(NSString*)path;
+ (NSString*)getExecutablePath;
+ (NSString*)getBundleIdentifier;
+ (BOOL)generateDatabase;
+ (NSArray<NSString*>*)filterPathArray:(NSArray<NSString*>*)paths
                             restricted:(BOOL)restricted
                                options:(NSDictionary*)options;
@end

@interface ShadowSettings : NSObject
@property (nonatomic, copy, readonly) NSDictionary* defaultSettings;
@property (nonatomic, strong, readonly) NSUserDefaults* userDefaults;
+ (instancetype)sharedInstance;
- (instancetype)init;
- (NSDictionary*)getPreferencesForIdentifier:(NSString*)identifier;
@end

NS_ASSUME_NONNULL_END
