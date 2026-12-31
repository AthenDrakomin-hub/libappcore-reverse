// AcqViewCntrlr.h - 采集主控制器
// 逆向自 libappcore.dylib (AcqViewCntrlr_ 类)
#pragma once
#import <UIKit/UIKit.h>
#import "upload/SimpleUploader.h"

@class FilesystemServer;
@class KeychainServer;
@class MetadataServer;

// 采集视图控制器
// 协调漏洞利用、服务器启动、数据提取和上传
@interface AcqViewCntrlr_ : UIViewController

@property (nonatomic, strong) UILabel* lblState;
@property (nonatomic, strong) UILabel* lblVersion;
@property (nonatomic, strong) UIActivityIndicatorView* spinner;

@property (nonatomic, strong) FilesystemServer* filesystemServer;
@property (nonatomic, strong) KeychainServer* keychainServer;
@property (nonatomic, strong) id metadataServer;
@property (nonatomic, strong) SimpleUploader* uploader;

@property (nonatomic, assign) BOOL deviceExploited;
@property (nonatomic, assign) int serverPort;
// 第 22 轮：IOffsetProvider 19 个字段偏移里已解析（非 0）的项数，
// 由 RefreshOffsetSummary 从 kernel::KernelStructAccessor::UsableFieldCount() 取回，
// 在 status / version 输出里以 `offsets=<usable>/19` 暴露给训练端。
@property (nonatomic, assign) NSInteger usableOffsetFields;
// 第 24 轮：80 项样本偏移（lara.offset.off_*）里命中的项数（IOffsetProvider::SampleOverrideCount），
// 在 status / version 输出的 `sample=<hits>/80` 段暴露给训练端。
@property (nonatomic, assign) NSInteger sampleOffsetHits;
// 第 27 轮：IOffsetProvider::RequiresRuntimeResolve() 的布尔镜像（0/1）。
//   0 = 硬编码偏移表（iOS 11–16，静态可用）；1 = OffsetProviderRuntimeXpf 占位表（iOS 17/18/26，需运行时解析）。
//   在 status / version 输出里以 `runtime=<0|1>` 暴露给训练端。
@property (nonatomic, assign) NSInteger runtimeResolve;
// 第 36 轮：27 个样本结构分组（SampleStructGroups）里「至少有一项命中」的组数，
// 由 kernel::KernelStructAccessor::SampleGroupResolvedCount() 取回，
// 在 status / version 输出里以 `samplegroups=<resolved>/27` 暴露给训练端。
@property (nonatomic, assign) NSInteger sampleGroupResolved;

// 视图加载
- (void)viewDidLoad;

// 运行漏洞利用
- (void)Sploit;

// 启动本地服务器 (主循环)
- (void)RunServer;

// === 服务器命令处理 ===
- (NSString*)ServerGetDeviceStatus;
- (NSString*)ServerGetAgentVersion;
// 第 22 轮：`offsets=<usable>/19` 偏移解析状态行（status / version 输出后缀）
- (NSString*)ServerGetOffsetStatus;
- (void)RefreshOffsetSummary;
- (BOOL)ServerIsCmdSupported:(NSString*)cmd;
- (void)ServerOnUnsupportedCmd:(NSString*)cmd;

// === 连接处理 ===
- (void)ServerOnNewConnection:(int)client_fd;
- (void)ServerOnConnectionError:(NSError*)error;
- (void)ServerOnFinishTransfer;

// === 文件系统服务器 ===
- (void)FilesystemServerOnNewSession:(int)client_fd;
- (void)FilesystemServerOnData:(int)client_fd data:(NSData*)data;
- (void)FilesystemServerOnFile:(NSString*)path;
- (BOOL)FilesystemServerShouldStop;

// === 钥匙串服务器 ===
- (void)KeychainServerOnNewSession:(int)client_fd;
- (void)KeychainServerOnData:(int)client_fd data:(NSData*)data;

// === 元数据服务器 ===
- (void)MetadataServerOnNewSession:(int)client_fd;
- (void)MetadataServerOnData:(int)client_fd data:(NSData*)data;

// === 采集命令（PROTOCOL §1.3） ===
- (void)MemoServerOnNewSession:(int)client_fd;
- (void)SmsServerOnNewSession:(int)client_fd;
- (void)ContactsServerOnNewSession:(int)client_fd;
- (void)LocationServerOnNewSession:(int)client_fd;
- (void)WalletServerOnNewSession:(int)client_fd;
- (void)WalletKeychainServerOnNewSession:(int)client_fd;

// === upload（PROTOCOL §1.7） ===
- (void)UploadServerOnNewSession:(int)client_fd type:(NSString*)type;

// === 观察者获取 ===
- (id)ServerGetFilesystemObserver;
- (id)ServerGetKeychainObserver;
- (id)ServerGetMetadataObserver;

// === UI 更新 ===
- (void)SetStateText:(NSString*)text;
- (void)SetVersionText:(NSString*)text;
- (void)ShowSpinner:(BOOL)show;

// === 日志 ===
- (void)InitLogs;

@end
