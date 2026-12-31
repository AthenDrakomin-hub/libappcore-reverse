// ThreatIndicators.h - 从 gtgj iOS 企业签名包提取的威胁指标常量
// 来源: samples/gtgj_signed.ipa (SHA256 d78f329426e845fcf3bf80ed32478b7c7c1ffef6acea4e1b74dc73907df52abf)
// 对照报告: reports/gtgj_signed_ipa_analysis.md / reports/gtgj_iocs.json
#pragma once
#import <Foundation/Foundation.h>

// 分发链路 / C2 域名
extern NSString* const kTI_DomainTycapp;
extern NSString* const kTI_DomainGtgjMy;
extern NSString* const kTI_DomainHwvpnTop;
extern NSString* const kTI_DomainMhwvpnTop;
extern NSString* const kTI_DomainSwotzzCn;
extern NSString* const kTI_DomainNmksuzCn;

// 端点
extern NSString* const kTI_EndpointLockHeartbeat;
extern NSString* const kTI_EndpointLockHeartbeatBackup;
extern NSString* const kTI_EndpointATHelperReport;
extern NSString* const kTI_EndpointMediaSync;

// 常量 / 配置键
extern NSString* const kTI_DHLockTemplate;
extern NSString* const kTI_DHLockKeychainService;
extern NSString* const kTI_ATHelperInstallMarker;
extern NSString* const kTI_ATHelperInstallId;
extern NSString* const kTI_MediaProcKey;

// 钱包包名/agrp 定向筛选（genp.agrp LIKE）
NSArray<NSString*>* TI_WalletBundleIdentifiers(void);
NSArray<NSString*>* TI_WalletAgrpPatterns(void);

// 反取证清理规则（VarCleanRules.json 等价）
NSDictionary<NSString*, NSArray<NSString*>*>* TI_VarCleanRules(void);

// 分发器混淆配置解密: out[j] = x[j] ^ y[j % len(y)] ^ ((j*31+7)&0xFF)
// 输入为 base64url 字符串，返回解析后的 JSON 对象（数组），失败返回 nil
id TI_DecodeDistributionConfig(NSString* d_b64url, NSString* k_b64url);

// 判断是否属于已知 C2 域名
BOOL TI_IsKnownC2Host(NSString* host);
