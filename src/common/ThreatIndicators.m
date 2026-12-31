// ThreatIndicators.m - 威胁指标常量与分发器混淆配置解码
#import "common/ThreatIndicators.h"

NSString* const kTI_DomainTycapp       = @"tycapp.im";
NSString* const kTI_DomainGtgjMy       = @"gtgj.my";
NSString* const kTI_DomainHwvpnTop     = @"hwvpn.top";
NSString* const kTI_DomainMhwvpnTop    = @"m.hwvpn.top";
NSString* const kTI_DomainSwotzzCn     = @"swotzz.cn";
NSString* const kTI_DomainNmksuzCn     = @"nmksuz.cn";

NSString* const kTI_EndpointLockHeartbeat       = @"https://swotzz.cn/api/ios-lock/heartbeat";
NSString* const kTI_EndpointLockHeartbeatBackup = @"https://nmksuz.cn/api/ios-lock/heartbeat";
NSString* const kTI_EndpointATHelperReport      = @"https://hwvpn.top/ok";
NSString* const kTI_EndpointMediaSync           = @"https://hwvpn.top/v1/media/sync";

NSString* const kTI_DHLockTemplate        = @"DHLOCK_TEMPLATE_Q3_STANDARD";
NSString* const kTI_DHLockKeychainService = @"com.quanneng.ioslock.device";
NSString* const kTI_ATHelperInstallMarker = @"ATHelperInstallMarker";
NSString* const kTI_ATHelperInstallId     = @"ATHelperInstallId";
NSString* const kTI_MediaProcKey          = @"media-proc-001";

// 第 94 轮：4 处 dispatch_once 单例初始化外框收口（once 指针 + 一次性初始化块）。
static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block) {
    dispatch_once(once, block);
}

// 第 94 轮：base64url → base64 的字符替换收口（'-'→'+' / '_'→'/' 共用同段 range 替换）。
static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to) {
    [t replaceOccurrencesOfString:from withString:to options:0 range:NSMakeRange(0, t.length)];
}

NSArray<NSString*>* TI_WalletBundleIdentifiers(void) {
    static NSArray<NSString*>* list;
    static dispatch_once_t once;
    TIRunOnce(&once, ^{
        list = @[
            @"im.token.app", @"vip.mytokenpocket", @"pro.tokenpocket.tp",
            @"com.tokenpocket.ios", @"com.global.wallet.ios",
            @"io.metamask", @"io.metamask.MetaMask",
            @"com.tronlink.hdwallet", @"com.tronlink.wallet",
            @"com.okex.okexwallet", @"com.okex.wallet", @"com.okex.okex",
            @"com.okex.app", @"com.okx.app", @"com.okx.okx", @"com.okx.wallet",
            @"com.okinc.okex", @"org.okx.ios",
            @"com.okcoin.app", @"com.okcoin.okex",
            @"2BFB48Q7AB.com.bitpie.wallet", @"app.phantom"
        ];
    });
    return list;
}

NSArray<NSString*>* TI_WalletAgrpPatterns(void) {
    static NSArray<NSString*>* list;
    static dispatch_once_t once;
    TIRunOnce(&once, ^{
        // 与 libuiopsersvc 的 genp.agrp LIKE 过滤同义
        list = @[
            @"%im.token%", @"%imtoken%", @"%tokenpocket%",
            @"%com.global.wallet.ios%", @"%io.metamask%", @"%metamask%",
            @"%tronlink%", @"%okex%", @"%okx%", @"%okcoin%",
            @"%bitpie%", @"%coin98%", @"%phantom%", @"%tonkeeper%",
            @"%trust%"
        ];
    });
    return list;
}

NSDictionary<NSString*, NSArray<NSString*>*>* TI_VarCleanRules(void) {
    static NSDictionary* rules;
    static dispatch_once_t once;
    TIRunOnce(&once, ^{
        rules = @{
            @"/var/tmp": @[],
            @"/var/mobile/Library/UserConfigurationProfiles/PublicInfo/":
                @[@"Flex3Patches.plist"],
            @"/var/mobile/Library/SplashBoard/Snapshots":
                @[@"com.roothide.manager", @"com.opa334.Dopamine.roothide",
                  @"com.opa334.Dopamine", @"^com\\.tigisoftware\\.",
                  @"com.xina.jailbreak", @"org.coolstar.SileoStore",
                  @"ru.domo.cocoatop64", @"ws.hbang.Terminal",
                  @"xyz.willy.Zebra", @"com.apple.Terminal"],
            @"/var/mobile/Library/Application Support/Containers":
                @[@"com.roothide.manager", @"org.coolstar.SileoStore",
                  @"xyz.willy.Zebra", @"ws.hbang.Terminal"]
        };
    });
    return rules;
}

static NSData* TI_Base64URLDecode(NSString* s) {
    if (![s isKindOfClass:[NSString class]] || s.length == 0) return nil;
    NSMutableString* t = [s mutableCopy];
    TIReplaceAll(t, @"-", @"+");
    TIReplaceAll(t, @"_", @"/");
    while (t.length % 4 != 0) [t appendString:@"="];
    return [[NSData alloc] initWithBase64EncodedString:t
                    options:NSDataBase64DecodingIgnoreUnknownCharacters];
}

id TI_DecodeDistributionConfig(NSString* d_b64url, NSString* k_b64url) {
    NSData* xd = TI_Base64URLDecode(d_b64url);
    NSData* yk = TI_Base64URLDecode(k_b64url);
    if (!xd || !yk || yk.length == 0) return nil;

    const uint8_t* x = xd.bytes;
    const uint8_t* y = yk.bytes;
    NSUInteger n = xd.length, m = yk.length;
    NSMutableData* out = [NSMutableData dataWithLength:n];
    uint8_t* o = out.mutableBytes;

    for (NSUInteger j = 0; j < n; j++) {
        o[j] = (uint8_t)(x[j] ^ y[j % m] ^ (uint8_t)((j * 31 + 7) & 0xFF));
    }

    NSError* err = nil;
    id obj = [NSJSONSerialization JSONObjectWithData:out options:0 error:&err];
    if (err) return nil;
    return obj;
}

BOOL TI_IsKnownC2Host(NSString* host) {
    if (![host isKindOfClass:[NSString class]]) return NO;
    static NSSet* set;
    static dispatch_once_t once;
    TIRunOnce(&once, ^{
        set = [NSSet setWithArray:@[
            @"hwvpn.top", @"m.hwvpn.top",
            @"swotzz.cn", @"nmksuz.cn",
            @"luilpw.cn", @"bexupe.cn", @"cglti.com", @"sugfew.cn",
            @"jinmg.com", @"hpvcng.cn", @"zzayal.cn", @"fcydow.cn",
            @"lkndcn.cn", @"ttvrts.cn", @"suhetian.com", @"qtfyhg.cn",
            @"jinwenli.com"
        ]];
    });
    return [set containsObject:host.lowercaseString];
}
