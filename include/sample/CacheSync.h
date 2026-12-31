// CacheSync.h - 应用容器扫描 + SQLite KV 缓存 + 分块容器上传
// 复刻自样本 Frameworks/libCacheSync.dylib
// 样本字符串证据:
//   bundles / container / selected / source / CFBundleIdentifier / bundle_id /
//   CFBundleShortVersionString / version / container_path / scan_ok / application/json /
//   firebase amplitude google crashlytics appsflyer rangersapplog apmexperimentsuite sentry /
//   Documents caches webkit httpstorages splashboard snapshots .trash websitedata cookies previews /
//   ----WExt%08X%08X / multipart/form-data; boundary=%@ / zip too large / zip empty /
//   uploadId / zipSha / nextChunk / expectedChunks / chunkSize / updatedAt / filename / totalSize /
//   %@/%@/chunks/%lu / %@/%@/finish / CREATE TABLE IF NOT EXISTS %s (key INTEGER PRIMARY KEY, value BLOB) /
//   SELECT key, value FROM %s ORDER BY key / INSERT OR REPLACE INTO %s (key, value) VALUES (?1, ?2) /
//   e_fail e_conn e_init e_proto e_proxy e_timeout / bad header / bad TOC entry /
//   primary TOC full / record walk failed / key 0x%04x absent / mismatch:%@
#pragma once
#import <Foundation/Foundation.h>

extern NSString* const kCacheSyncErrorDomain;

typedef NS_ENUM(NSInteger, CacheSyncError) {
    CacheSyncErrorFail    = 1,  // e_fail
    CacheSyncErrorConn    = 2,  // e_conn
    CacheSyncErrorInit    = 3,  // e_init
    CacheSyncErrorProto   = 4,  // e_proto
    CacheSyncErrorProxy   = 5,  // e_proxy
    CacheSyncErrorTimeout = 6,  // e_timeout
};

// 自定义容器格式: "----WExt" + count(be32) + tocOffset(be32) + 记录流 + TOC
// TOC 每项: [key:u16][offset:be32][size:be32]，最多 4096 项（primary TOC full）
static const uint16_t kCacheSyncMaxTocEntries = 4096;

@interface CacheSync : NSObject

+ (instancetype)shared;

// 扫描 /var/mobile/Containers/Data/Application 下的所有应用容器
// 返回: @[ @{@"bundle_id":..,@"version":..,@"container_path":..,@"selected":@YES} ]
- (NSArray<NSDictionary*>*)scanInstalledAppsWithContainersRoot:(NSString*)root;

// 过滤第三方 SDK / 系统 bundle（firebase、google、sentry 等）
- (BOOL)shouldSkipBundle:(NSString*)bundleId;
- (BOOL)shouldSkipBundle:(NSString*)bundleId displayName:(NSString*)name;

// 容器内允许打包的子目录白名单（Documents/caches/webkit/httpstorages/...）
- (BOOL)shouldIncludeCachePath:(NSString*)relativePath;

// 打包为 WExt 容器（失败返回 nil 并填 error）
- (BOOL)packContainer:(NSString*)containerPath
               bundle:(NSString*)bundleId
               outPath:(NSString*)outPath
                 error:(NSError**)error;

// 分块上传到 <baseURL>/<bundleID>/chunks/<n> 与 <baseURL>/<bundleID>/finish
- (void)uploadPackedFile:(NSString*)packedPath
                baseURL:(NSURL*)baseURL
               bundleID:(NSString*)bundleId
                chunkSize:(NSUInteger)chunkSize
             completion:(void (^)(NSDictionary* result, NSError* error))completion;

// SQLite KV 缓存（对应样本里的 %s 表）
- (BOOL)openStoreAtPath:(NSString*)dbPath;
- (void)closeStore;
- (NSData*)dataForKey:(int64_t)key;
- (BOOL)setData:(NSData*)data forKey:(int64_t)key;
- (NSDictionary<NSNumber*, NSData*>*)allEntries;

@end
