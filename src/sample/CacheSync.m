// CacheSync.m - 应用容器扫描 / WExt 容器打包 / SQLite KV / 分块上传 实现
// 复刻自样本 Frameworks/libCacheSync.dylib
#import "sample/CacheSync.h"
#import <sqlite3.h>
#import <sys/stat.h>
#import <arpa/inet.h>
#import <CommonCrypto/CommonDigest.h>

NSString* const kCacheSyncErrorDomain = @"CacheSyncErrorDomain";

static NSString* const kSkipBundleTokens[] = {
    @"firebase", @"amplitude", @"google", @"crashlytics", @"appsflyer",
    @"rangersapplog", @"apmexperimentsuite", @"sentry", @"braze",
};

static NSString* const kCacheSubpaths[] = {
    @"Documents", @"Library/Caches", @"Library/WebKit", @"Library/HTTPStorages",
    @"Library/SplashBoard", @"Library/Snapshots", @"Library/.Trash",
    @"Library/WebKit/WebsiteData", @"Library/Cookies", @"Library/Previews",
    @".devcache", @"Library/okdynamicfonts", @"Library/lottie",
    @"Library/strings", @"Library/stringsdict", @"Library/storyboardc",
    @"Library/persist", @"Library/experiment", @"Library/segment",
};

@interface CacheSync ()
@property (nonatomic, assign) sqlite3* db;
@property (nonatomic, copy) NSString* storePath;
@end

@implementation CacheSync

+ (instancetype)shared {
    static CacheSync* inst = nil;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ inst = [[CacheSync alloc] init]; });
    return inst;
}

- (instancetype)init {
    self = [super init];
    if (self) { _db = NULL; }
    return self;
}

- (void)dealloc { [self closeStore]; }

#pragma mark - 应用容器扫描

- (NSArray<NSDictionary*>*)scanInstalledAppsWithContainersRoot:(NSString*)root {
    NSMutableArray* out = [NSMutableArray array];
    if (root.length == 0) return out;

    NSFileManager* fm = [NSFileManager defaultManager];
    NSArray* dirs = [fm contentsOfDirectoryAtPath:root error:nil];
    for (NSString* name in dirs) {
        if (name.length == 0 || [name hasPrefix:@"."]) continue;
        NSString* cpath = [root stringByAppendingPathComponent:name];

        // 容器元数据: .com.apple.mobile_container_manager.metadata.plist
        NSString* metaPath = [cpath stringByAppendingPathComponent:
            @".com.apple.mobile_container_manager.metadata.plist"];
        NSDictionary* meta = [NSDictionary dictionaryWithContentsOfFile:metaPath];
        NSString* ident = meta[@"MCMMetadataIdentifier"];
        if (ident.length == 0) continue;

        // 应用 Info.plist（.app 目录内，样本用 container/ .com.apple.mobile_container_manager 之外的 bundle）
        NSDictionary* info = nil;
        NSArray* sub = [fm contentsOfDirectoryAtPath:cpath error:nil];
        for (NSString* s in sub) {
            if ([s hasSuffix:@".app"]) {
                NSString* plist = [[cpath stringByAppendingPathComponent:s]
                                   stringByAppendingPathComponent:@"Info.plist"];
                info = [NSDictionary dictionaryWithContentsOfFile:plist];
                if (info) break;
            }
        }
        NSString* bundleId = info[@"CFBundleIdentifier"] ?: ident;
        NSString* version = info[@"CFBundleShortVersionString"] ?: @"";
        if ([self shouldSkipBundle:bundleId displayName:info[@"CFBundleDisplayName"]]) continue;

        [out addObject:@{
            @"bundle_id": bundleId,
            @"version": version,
            @"container_path": cpath,
            @"source": @"container",
            @"selected": @YES,
        }];
    }
    return out;
}

- (BOOL)shouldSkipBundle:(NSString*)bundleId displayName:(NSString*)name {
    if (bundleId.length == 0) return YES;
    if ([bundleId hasPrefix:@"com.apple."]) return YES;   // 系统 bundle
    NSString* lower = bundleId.lowercaseString;
    NSString* lname = name.lowercaseString ?: @"";
    size_t n = sizeof(kSkipBundleTokens) / sizeof(kSkipBundleTokens[0]);
    for (size_t i = 0; i < n; i++) {
        if ([lower containsString:kSkipBundleTokens[i]] ||
            [lname containsString:kSkipBundleTokens[i]]) {
            return YES;
        }
    }
    return NO;
}

- (BOOL)shouldSkipBundle:(NSString*)bundleId {
    return [self shouldSkipBundle:bundleId displayName:nil];
}

- (BOOL)shouldIncludeCachePath:(NSString*)relativePath {
    if (relativePath.length == 0) return NO;
    NSString* p = relativePath;
    if ([p hasPrefix:@"/"]) p = [p substringFromIndex:1];
    if ([p containsString:@".DS_Store"]) return NO;
    if ([p hasSuffix:@".db-journal"]) return NO;
    size_t n = sizeof(kCacheSubpaths) / sizeof(kCacheSubpaths[0]);
    for (size_t i = 0; i < n; i++) {
        if ([p hasPrefix:kCacheSubpaths[i]]) return YES;
    }
    return NO;
}

#pragma mark - WExt 容器打包

static void AppendBE32(NSMutableData* d, uint32_t v) {
    uint32_t be = htonl(v);
    [d appendBytes:&be length:4];
}

static void AppendBE16(NSMutableData* d, uint16_t v) {
    uint16_t be = htons(v);
    [d appendBytes:&be length:2];
}

// 格式: "----WExt" | count:be32 | tocOffset:be32 | 记录流 | TOC(count × [key:be16][offset:be32][size:be32])
- (BOOL)packContainer:(NSString*)containerPath
               bundle:(NSString*)bundleId
               outPath:(NSString*)outPath
                 error:(NSError**)error {
    NSFileManager* fm = [NSFileManager defaultManager];
    if (![fm fileExistsAtPath:containerPath]) {
        if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain
                                                code:CacheSyncErrorFail
                                            userInfo:@{@"reason": @"container not readable"}];
        return NO;
    }

    NSMutableData* recs = [NSMutableData data];
    NSMutableArray<NSNumber*>* keys = [NSMutableArray array];
    NSMutableArray<NSNumber*>* offs = [NSMutableArray array];
    NSMutableArray<NSNumber*>* sizes = [NSMutableArray array];
    uint16_t key = 0;
    NSUInteger totalSize = 0;
    static const NSUInteger kMaxZip = 64 * 1024 * 1024;  // zip too large

    NSDirectoryEnumerator* en = [fm enumeratorAtPath:containerPath];
    for (NSString* rel in en) {
        if (![self shouldIncludeCachePath:rel]) continue;
        NSString* full = [containerPath stringByAppendingPathComponent:rel];
        BOOL isDir = NO;
        if (![fm fileExistsAtPath:full isDirectory:&isDir] || isDir) continue;

        NSData* data = [NSData dataWithContentsOfFile:full];
        if (!data || data.length == 0) continue;
        if (totalSize + data.length > kMaxZip || keys.count >= kCacheSyncMaxTocEntries) break;

        NSData* nameData = [rel dataUsingEncoding:NSUTF8StringEncoding];
        if (nameData.length > 0xFFFF) continue;
        AppendBE16(recs, (uint16_t)nameData.length);
        [recs appendData:nameData];
        AppendBE32(recs, (uint32_t)data.length);
        [recs appendData:data];

        [keys addObject:@(key)];
        [offs addObject:@((uint32_t)(16 + recs.length))];  // 16 = header
        [sizes addObject:@((uint32_t)data.length)];
        key++;
        totalSize += data.length;
    }

    if (keys.count == 0) {
        if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain
                                                code:CacheSyncErrorFail
                                            userInfo:@{@"reason": @"zip empty"}];
        return NO;
    }

    uint32_t tocOffset = (uint32_t)(16 + recs.length);
    NSMutableData* out = [NSMutableData data];
    [out appendBytes:"----WExt" length:8];
    AppendBE32(out, (uint32_t)keys.count);
    AppendBE32(out, tocOffset);
    [out appendData:recs];
    for (NSUInteger i = 0; i < keys.count; i++) {
        AppendBE16(out, (uint16_t)keys[i].unsignedShortValue);
        AppendBE32(out, offs[i].unsignedIntValue);
        AppendBE32(out, sizes[i].unsignedIntValue);
    }

    if (![out writeToFile:outPath atomically:YES]) {
        if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain
                                                code:CacheSyncErrorFail
                                            userInfo:@{@"reason": @"write failed"}];
        return NO;
    }
    NSLog(@"[CacheSync] packed %@ bundle=%@ entries=%lu bytes=%lu",
          outPath, bundleId, (unsigned long)keys.count, (unsigned long)out.length);
    return YES;
}

#pragma mark - 分块上传

- (void)uploadPackedFile:(NSString*)packedPath
                baseURL:(NSURL*)baseURL
               bundleID:(NSString*)bundleId
                chunkSize:(NSUInteger)chunkSize
             completion:(void (^)(NSDictionary*, NSError*))completion {
    NSData* all = [NSData dataWithContentsOfFile:packedPath];
    if (!all || all.length == 0) {
        if (completion) completion(nil, [NSError errorWithDomain:kCacheSyncErrorDomain
                                                            code:CacheSyncErrorFail
                                                        userInfo:@{@"reason": @"zip empty or missing"}]);
        return;
    }
    if (chunkSize == 0) chunkSize = 256 * 1024;

    NSString* uploadId = [[NSUUID UUID] UUIDString];
    NSUInteger total = all.length;
    NSUInteger chunks = (total + chunkSize - 1) / chunkSize;
    NSMutableDictionary* state = [NSMutableDictionary dictionaryWithDictionary:@{
        @"uploadId": uploadId,
        @"zipSha": [self.class sha256Hex:all],
        @"nextChunk": @0,
        @"expectedChunks": @(chunks),
        @"chunkSize": @(chunkSize),
        @"filename": packedPath.lastPathComponent ?: @"payload.bin",
        @"totalSize": @(total),
        @"updatedAt": @([[NSDate date] timeIntervalSince1970]),
    }];

    NSURLSession* session = [NSURLSession sharedSession];
    __block NSUInteger idx = 0;

    __block void (^sendNext)(void);
    sendNext = ^{
        if (idx >= chunks) {
            NSURL* finish = [NSURL URLWithString:
                [NSString stringWithFormat:@"%@/%@/finish", baseURL.absoluteString, bundleId]];
            NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:finish];
            req.HTTPMethod = @"POST";
            [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
            req.HTTPBody = [NSJSONSerialization dataWithJSONObject:state options:0 error:nil];
            [[session dataTaskWithRequest:req completionHandler:^(NSData* d, NSURLResponse* r, NSError* e) {
                if (completion) {
                    NSDictionary* js = d ? [NSJSONSerialization JSONObjectWithData:d options:0 error:nil] : nil;
                    completion(js ?: @{@"status": @"ok", @"uploadId": uploadId}, e);
                }
            }] resume];
            return;
        }
        NSUInteger off = idx * chunkSize;
        NSUInteger len = MIN(chunkSize, total - off);
        NSData* chunk = [all subdataWithRange:NSMakeRange(off, len)];

        NSURL* url = [NSURL URLWithString:
            [NSString stringWithFormat:@"%@/%@/chunks/%lu", baseURL.absoluteString, bundleId, (unsigned long)idx]];
        NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];
        req.HTTPMethod = @"POST";
        [req setValue:@"application/octet-stream" forHTTPHeaderField:@"Content-Type"];
        [req setValue:uploadId forHTTPHeaderField:@"uploadId"];
        req.HTTPBody = chunk;

        [[session dataTaskWithRequest:req completionHandler:^(NSData* d, NSURLResponse* r, NSError* e) {
            if (e) { if (completion) completion(nil, e); return; }
            state[@"nextChunk"] = @(idx + 1);
            state[@"updatedAt"] = @([[NSDate date] timeIntervalSince1970]);
            idx++;
            sendNext();
        }] resume];
    };
    sendNext();
}

+ (NSString*)sha256Hex:(NSData*)data {
    unsigned char digest[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(data.bytes, (CC_LONG)data.length, digest);
    NSMutableString* s = [NSMutableString stringWithCapacity:CC_SHA256_DIGEST_LENGTH * 2];
    for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [s appendFormat:@"%02x", digest[i]];
    return s;
}

#pragma mark - SQLite KV 缓存

- (BOOL)openStoreAtPath:(NSString*)dbPath {
    if (self.db) { sqlite3_close(self.db); self.db = NULL; }
    if (sqlite3_open_v2(dbPath.UTF8String, &self.db,
                        SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, NULL) != SQLITE_OK) {
        NSLog(@"[CacheSync] e_init: sqlite open failed");
        return NO;
    }
    self.storePath = dbPath;
    // 样本: PRAGMA journal_mode=OFF; BEGIN IMMEDIATE; ... COMMIT;
    sqlite3_exec(self.db, "PRAGMA journal_mode=OFF;", NULL, NULL, NULL);
    const char* ddl = "CREATE TABLE IF NOT EXISTS kv (key INTEGER PRIMARY KEY, value BLOB);";
    if (sqlite3_exec(self.db, ddl, NULL, NULL, NULL) != SQLITE_OK) {
        NSLog(@"[CacheSync] query create failed: %s", sqlite3_errmsg(self.db));
        return NO;
    }
    return YES;
}

- (void)closeStore {
    if (self.db) { sqlite3_close(self.db); self.db = NULL; }
}

- (NSData*)dataForKey:(int64_t)key {
    if (!self.db) return nil;
    sqlite3_stmt* st = NULL;
    const char* sql = "SELECT key, value FROM kv WHERE key = ?1;";
    if (sqlite3_prepare_v2(self.db, sql, -1, &st, NULL) != SQLITE_OK) return nil;
    sqlite3_bind_int64(st, 1, key);
    NSData* out = nil;
    if (sqlite3_step(st) == SQLITE_ROW) {
        const void* blob = sqlite3_column_blob(st, 1);
        int len = sqlite3_column_bytes(st, 1);
        if (blob && len > 0) out = [NSData dataWithBytes:blob length:len];
    }
    sqlite3_finalize(st);
    return out;
}

- (BOOL)setData:(NSData*)data forKey:(int64_t)key {
    if (!self.db) return NO;
    sqlite3_stmt* st = NULL;
    const char* sql = "INSERT OR REPLACE INTO kv (key, value) VALUES (?1, ?2);";
    if (sqlite3_prepare_v2(self.db, sql, -1, &st, NULL) != SQLITE_OK) return NO;
    sqlite3_bind_int64(st, 1, key);
    if (data) sqlite3_bind_blob(st, 2, data.bytes, (int)data.length, SQLITE_TRANSIENT);
    else sqlite3_bind_null(st, 2);
    BOOL ok = (sqlite3_step(st) == SQLITE_DONE);
    sqlite3_finalize(st);
    return ok;
}

- (NSDictionary<NSNumber*, NSData*>*)allEntries {
    NSMutableDictionary* d = [NSMutableDictionary dictionary];
    if (!self.db) return d;
    sqlite3_stmt* st = NULL;
    if (sqlite3_prepare_v2(self.db, "SELECT key, value FROM kv ORDER BY key;", -1, &st, NULL) != SQLITE_OK) {
        return d;
    }
    while (sqlite3_step(st) == SQLITE_ROW) {
        int64_t key = sqlite3_column_int64(st, 0);
        const void* blob = sqlite3_column_blob(st, 1);
        int len = sqlite3_column_bytes(st, 1);
        d[@(key)] = (blob && len > 0) ? [NSData dataWithBytes:blob length:len] : [NSData data];
    }
    sqlite3_finalize(st);
    return d;
}

@end
