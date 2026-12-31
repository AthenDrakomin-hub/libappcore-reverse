// DHLockHeartbeat.h - 远程锁机心跳模块（复刻自 36ca0ba29f16.dylib）
// 来源样本: samples/gtgj_signed.ipa → Payload/OPEN.app/Frameworks/36ca0ba29f16.dylib
// 端点: https://swotzz.cn/api/ios-lock/heartbeat / https://nmksuz.cn/api/ios-lock/heartbeat
#pragma once
#import <Foundation/Foundation.h>

// 远程锁机决策结果
typedef NS_ENUM(NSInteger, DHLockDecision) {
    DHLockDecisionUnknown = 0,
    DHLockDecisionAllow   = 1,
    DHLockDecisionBlock   = 2,
};

@interface DHLockHeartbeatDelegate : NSObject

@property (nonatomic, copy, readonly) NSString* deviceId;
@property (nonatomic, copy) NSString* appVersion;
@property (nonatomic, copy) NSString* osVersion;
@property (nonatomic, copy) NSString* deviceModel;
@property (nonatomic, copy) NSString* token;
@property (nonatomic, copy) NSURL* apiURL;        // DHLOCK_API_URL / 默认 swotzz.cn
@property (nonatomic, copy) NSURL* backupURL;     // DHLOCK_BACKUP_URL / 默认 nmksuz.cn
@property (nonatomic, assign) BOOL blocking;      // 远端下发 blocking 标记
@property (nonatomic, copy) NSString* lastTitle;
@property (nonatomic, copy) NSString* lastMessage;

+ (instancetype)shared;

// 启动：注册 UIApplicationDidBecomeActiveNotification，App 回前台即发一次心跳
- (void)start;

// 立即发送一次心跳（返回决策）
- (void)sendHeartbeatWithCompletion:(void (^)(DHLockDecision decision,
                                               NSDictionary* response,
                                               NSError* error))completion;

// 远端返回 blocking=true 时调用：不可关闭弹窗（无 handler 的 UIAlertAction）
- (void)presentBlockingAlertWithTitle:(NSString*)title message:(NSString*)message;

// 远端可令其退出（对应 imported _exit）
- (void)terminateProcess;

@end
