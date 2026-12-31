// PartialZip.m — libgrabkernel2.dylib 内嵌 libpartial 复刻（样本 @interface Partial，15 方法）
// 依据: recovered/libgrabkernel2.dylib.h + .slb-scratch/strings/Frameworks_libgrabkernel2.dylib.txt
//   字符串: partial.m / libpartial / bytes=%lu-%lu / zlib 1.2.12
// 功能: 通过 HTTP Range 请求分段读取远程 ZIP（IPA / IPSW 内的 AssetData/boot、BuildManifest.plist 等）
#import "sample/PartialZip.h"
#include <zlib.h>
#include <stdlib.h>
#include <string.h>

static NSString* const kLPErrorDomain = @"libpartial";

static NSError* LPErr(NSInteger code, NSString* desc) {
    return [NSError errorWithDomain:kLPErrorDomain
                               code:code
                           userInfo:@{NSLocalizedDescriptionKey: desc}];
}

#define ZIP_EOCD_SIGNATURE        0x06054b50u
#define ZIP_EOCD64_LOCATOR_SIG    0x07064b50u
#define ZIP_EOCD64_SIGNATURE      0x06064b50u
#define ZIP_CENTRAL_DIR_SIG       0x02014b50u
#define ZIP_LOCAL_FILE_HEADER_SIG 0x04034b50u

typedef struct __attribute__((packed)) _zip_eocd64_locator {
    uint32_t signature;
    uint32_t diskWithZip64Eocd;
    uint64_t zip64EocdOffset;
    uint32_t totalDisks;
} zip_eocd64_locator;   // 20 bytes

typedef struct __attribute__((packed)) _zip_local_file_header {
    uint32_t signature;
    uint16_t versionNeeded;
    uint16_t flags;
    uint16_t compressionMethod;
    uint16_t lastModTime;
    uint16_t lastModDate;
    uint32_t crc32;
    uint32_t compressedSize;
    uint32_t uncompressedSize;
    uint16_t fileNameLength;
    uint16_t extraFieldLength;
} zip_local_file_header; // 30 bytes

// 第 84 轮：_fetchFileHeader: 与 _fetchCompressedFile:error: 两处逐字同形的 4 行本地文件头读取块
// （if (!local) return nil; / zip_local_file_header lh; / memcpy(&lh, local.bytes, sizeof(lh)); / 签名比较）
// → 收口为文件内 static 函数 LPReadLocalHeader（1 = 有效 / 0 = local 为空 / -1 = 签名非法）。
static int LPReadLocalHeader(NSData* local, zip_local_file_header* out) {
    if (!local) return 0;
    memcpy(out, local.bytes, sizeof(*out));
    return out->signature == ZIP_LOCAL_FILE_HEADER_SIG ? 1 : -1;
}

@interface Partial () {
    NSURL* _url;
    NSURLSession* _session;
    BOOL _isZip64;
    zip_end_of_central_directory* _endOfCentralDirectory;
    zip64_end_of_central_directory* _endOfCentralDirectory64;
    zip_central_directory_file_header* _centralDirectory;
    uint64_t _centralDirectoryCount;
    NSMutableDictionary* _fileHeaders;
    uint64_t _size;
}
@property (nonatomic, readwrite) uint64_t size;
@end

@implementation NSValue (ZipCentralDirectoryFileHeader)

+ (NSValue*)valueWithZipCentralDirectoryFileHeader:(const zip_central_directory_file_header*)value {
    if (!value) return nil;
    return [NSValue valueWithBytes:value objCType:@encode(zip_central_directory_file_header)];
}

- (const zip_central_directory_file_header*)zipCentralDirectoryFileHeaderValue {
    zip_central_directory_file_header hdr;
    memset(&hdr, 0, sizeof(hdr));
    [self getValue:&hdr];
    zip_central_directory_file_header* out = (zip_central_directory_file_header*)malloc(sizeof(hdr));
    if (out) memcpy(out, &hdr, sizeof(hdr));
    return out;   // 调用方在 ARC 下直接读字段即可；如长期持有请自行拷贝
}

@end

@implementation Partial

+ (instancetype)partialZipWithURL:(NSURL*)url error:(NSError**)error {
    return [[Partial alloc] initWithURL:url error:error];
}

- (instancetype)initWithURL:(NSURL*)url error:(NSError**)error {
    self = [super init];
    if (self) {
        _url = url;
        NSURLSessionConfiguration* cfg = [NSURLSessionConfiguration defaultSessionConfiguration];
        _session = [NSURLSession sessionWithConfiguration:cfg];
        _fileHeaders = [[NSMutableDictionary alloc] initWithCapacity:64];
        _size = 0;
        _isZip64 = NO;
        if (![self _getMetadata]) {
            if (error && !*error) {
                *error = LPErr(1, @"Failed to fetch file metadata!");
            }
            return nil;
        }
        [self _fetchEndOfCentralDirectory];
        if (!_endOfCentralDirectory && !_endOfCentralDirectory64) {
            if (error) *error = LPErr(2, @"Failed to fetch end of central directory!");
            return nil;
        }
        [self _fetchCentralDirectory];
    }
    return self;
}

#pragma mark - HTTP

- (id)_makeSynchronousRequest:(NSURLRequest*)request
            returningResponse:(NSURLResponse**)returningResponse
                        error:(NSError**)error {
    __block NSData* result = nil;
    __block NSURLResponse* resp = nil;
    __block NSError* err = nil;
    dispatch_semaphore_t sem = dispatch_semaphore_create(0);
    NSURLSessionDataTask* task =
        [_session dataTaskWithRequest:request
                   completionHandler:^(NSData* data, NSURLResponse* response, NSError* e) {
            result = data;
            resp = response;
            err = e;
            dispatch_semaphore_signal(sem);
        }];
    [task resume];
    dispatch_semaphore_wait(sem, DISPATCH_TIME_FOREVER);
    if (returningResponse) *returningResponse = resp;
    if (error) *error = err;
    return result;
}

- (NSData*)_getBytesInRange:(NSRange)range error:(NSError**)error {
    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:_url];
    [req setHTTPMethod:@"GET"];
    NSString* rangeHeader = [NSString stringWithFormat:@"bytes=%lu-%lu",
                             (unsigned long)range.location,
                             (unsigned long)(range.location + range.length - 1)];
    [req setValue:rangeHeader forHTTPHeaderField:@"Range"];

    NSURLResponse* resp = nil;
    NSError* err = nil;
    NSData* data = [self _makeSynchronousRequest:req returningResponse:&resp error:&err];
    if (err) {
        if (error) *error = err;
        return nil;
    }
    if ([resp isKindOfClass:[NSHTTPURLResponse class]]) {
        NSInteger code = [(NSHTTPURLResponse*)resp statusCode];
        if (code != 206) {
            if (error) {
                *error = LPErr(206, [NSString stringWithFormat:
                    @"Server did not return a 206 status code! Got %ld", (long)code]);
            }
            return nil;
        }
    }
    return data;
}

- (BOOL)_getMetadata {
    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:_url];
    [req setHTTPMethod:@"GET"];
    [req setValue:@"bytes=0-0" forHTTPHeaderField:@"Range"];

    NSURLResponse* resp = nil;
    NSError* err = nil;
    [self _makeSynchronousRequest:req returningResponse:&resp error:&err];
    if (err) return NO;
    if (![resp isKindOfClass:[NSHTTPURLResponse class]]) return NO;
    NSHTTPURLResponse* http = (NSHTTPURLResponse*)resp;
    NSInteger status = http.statusCode;

    NSString* acceptRanges = [http valueForHTTPHeaderField:@"Accept-Ranges"];
    if (status == 200) {
        if (![acceptRanges containsString:@"bytes"]) {
            NSLog(@"Server does not support range requests!");
            return NO;
        }
    } else if (status != 206) {
        NSLog(@"Server did not return a 200 status code!");
        return NO;
    }

    // 206 时 Content-Range: bytes 0-0/12345678 ；200 时 Content-Length 即整文件大小
    long long total = -1;
    NSString* contentRange = [http valueForHTTPHeaderField:@"Content-Range"];
    if (contentRange.length > 0) {
        NSRange slash = [contentRange rangeOfString:@"/"];
        if (slash.location != NSNotFound) {
            NSString* tail = [contentRange substringFromIndex:slash.location + 1];
            total = [tail longLongValue];
        }
    }
    if (total <= 0) {
        total = http.expectedContentLength;
    }
    if (contentRange.length == 0 && [http valueForHTTPHeaderField:@"Content-Length"] == nil) {
        NSLog(@"Size is unknown!");
        return NO;
    }
    if (total <= 0) {
        NSLog(@"Size is zero!");
        return NO;
    }
    _size = (uint64_t)total;
    self.size = _size;
    return YES;
}

#pragma mark - ZIP 结构读取

- (id)_fetchEndOfCentralDirectory {
    // EOCD 位于文件尾部：固定 22 字节 + 最长 65535 字节注释
    uint64_t tailLen = _size < 65557 ? _size : 65557;
    NSData* tail = [self _getBytesInRange:NSMakeRange((NSUInteger)(_size - tailLen), (NSUInteger)tailLen)
                                   error:nil];
    if (!tail || tail.length < 22) return nil;

    const uint8_t* bytes = (const uint8_t*)tail.bytes;
    NSInteger found = -1;
    for (NSInteger i = (NSInteger)tail.length - 22; i >= 0; i--) {
        uint32_t sig;
        memcpy(&sig, bytes + i, 4);
        if (sig != ZIP_EOCD_SIGNATURE) continue;
        uint16_t commentLen;
        memcpy(&commentLen, bytes + i + 20, 2);
        if (i + 22 + commentLen == (NSInteger)tail.length) { found = i; break; }
    }
    if (found < 0) found = 0;
    uint32_t sig;
    memcpy(&sig, bytes + found, 4);
    if (sig != ZIP_EOCD_SIGNATURE) {
        NSLog(@"End of central directory signature is invalid! Expected %x, got %x",
              ZIP_EOCD_SIGNATURE, sig);
        return nil;
    }

    _endOfCentralDirectory = (zip_end_of_central_directory*)malloc(sizeof(zip_end_of_central_directory));
    memcpy(_endOfCentralDirectory, bytes + found, sizeof(zip_end_of_central_directory));
    uint64_t eocdFileOffset = _size - tailLen + (uint64_t)found;

    BOOL needZip64 = (_endOfCentralDirectory->entriesInCentralDirectory == 0xFFFF ||
                      _endOfCentralDirectory->centralDirectorySize == 0xFFFFFFFFu ||
                      _endOfCentralDirectory->centralDirectoryOffset == 0xFFFFFFFFu ||
                      _endOfCentralDirectory->diskNumber == 0xFFFF ||
                      _endOfCentralDirectory->diskWithCentralDirectory == 0xFFFF);

    if (needZip64) {
        _isZip64 = YES;
        if (eocdFileOffset >= 20) {
            NSData* locData = [self _getBytesInRange:NSMakeRange((NSUInteger)(eocdFileOffset - 20), 20)
                                               error:nil];
            zip_eocd64_locator loc;
            memcpy(&loc, locData.bytes, sizeof(loc));
            if (loc.signature != ZIP_EOCD64_LOCATOR_SIG) {
                NSLog(@"ZIP64 end of central directory locator signature is invalid! Expected %x, got %x",
                      ZIP_EOCD64_LOCATOR_SIG, loc.signature);
                return nil;
            }
            NSData* z64Data = [self _getBytesInRange:NSMakeRange((NSUInteger)loc.zip64EocdOffset, 56)
                                               error:nil];
            uint32_t zsig;
            memcpy(&zsig, z64Data.bytes, 4);
            if (zsig != ZIP_EOCD64_SIGNATURE) {
                NSLog(@"ZIP64 end of central directory signature is invalid! Expected %x, got %x",
                      ZIP_EOCD64_SIGNATURE, zsig);
                return nil;
            }
            _endOfCentralDirectory64 = (zip64_end_of_central_directory*)malloc(sizeof(zip64_end_of_central_directory));
            memcpy(_endOfCentralDirectory64, z64Data.bytes, sizeof(zip64_end_of_central_directory));
        }
    }
    return @YES;
}

- (uint64_t)cdOffset {
    if (_isZip64 && _endOfCentralDirectory64) return _endOfCentralDirectory64->centralDirectoryOffset;
    return _endOfCentralDirectory->centralDirectoryOffset;
}

- (uint64_t)cdSize {
    if (_isZip64 && _endOfCentralDirectory64) return _endOfCentralDirectory64->centralDirectorySize;
    return _endOfCentralDirectory->centralDirectorySize;
}

- (uint64_t)cdCount {
    if (_isZip64 && _endOfCentralDirectory64) return _endOfCentralDirectory64->entriesInCentralDirectory;
    return _endOfCentralDirectory->entriesInCentralDirectory;
}

- (id)_fetchCentralDirectory {
    uint64_t cdOffset = [self cdOffset];
    uint64_t cdSize = [self cdSize];
    _centralDirectoryCount = [self cdCount];
    if (cdSize == 0 || cdSize > (64ull << 20)) return nil;

    NSData* cdData = [self _getBytesInRange:NSMakeRange((NSUInteger)cdOffset, (NSUInteger)cdSize)
                                      error:nil];
    if (!cdData) return nil;

    const uint8_t* p = (const uint8_t*)cdData.bytes;
    NSUInteger len = cdData.length;
    NSUInteger off = 0;
    uint64_t parsed = 0;
    while (off + 46 <= len && parsed < _centralDirectoryCount) {
        uint32_t sig;
        memcpy(&sig, p + off, 4);
        if (sig != ZIP_CENTRAL_DIR_SIG) {
            NSLog(@"Central directory signature is invalid! Expected %x, got %x",
                  ZIP_CENTRAL_DIR_SIG, sig);
            break;
        }
        zip_central_directory_file_header hdr;
        memcpy(&hdr, p + off, sizeof(hdr));
        if (off + sizeof(hdr) + hdr.fileNameLength + hdr.extraFieldLength + hdr.commentLength > len) break;

        // ZIP64 extra field（0x0001）展开 32 位占位字段
        zip64_adjusted_fields adj = {hdr.compressedSize, hdr.uncompressedSize, hdr.localHeaderOffset, hdr.diskNumberStart};
        if (_isZip64) {
            [self _processZip64:&hdr adjustedFields:&adj];
            hdr.compressedSize = (uint32_t)adj.compressedSize;
            hdr.uncompressedSize = (uint32_t)adj.uncompressedSize;
            hdr.localHeaderOffset = (uint32_t)adj.localHeaderOffset;
        }

        NSString* name = [[NSString alloc] initWithBytes:(p + off + sizeof(hdr))
                                                  length:hdr.fileNameLength
                                                encoding:NSUTF8StringEncoding];
        if (name.length > 0) {
            // 存完整 64 位调整后的值：打包进 NSValue（指针值在下方字段中还原）
            zip_central_directory_file_header* copy = (zip_central_directory_file_header*)malloc(sizeof(hdr));
            memcpy(copy, &hdr, sizeof(hdr));
            _fileHeaders[name] = [NSValue valueWithZipCentralDirectoryFileHeader:copy];
            free(copy);
        }
        off += sizeof(hdr) + hdr.fileNameLength + hdr.extraFieldLength + hdr.commentLength;
        parsed++;
    }
    return @YES;
}

- (NSArray*)files {
    return [_fileHeaders allKeys];
}

- (id)_fetchFileHeader:(const zip_central_directory_file_header*)header {
    if (!header) return nil;
    NSData* local = [self _getBytesInRange:NSMakeRange(header->localHeaderOffset, 30) error:nil];
    zip_local_file_header lh;
    int lhr = LPReadLocalHeader(local, &lh);
    if (lhr == 0) return nil;
    if (lhr < 0) {
        NSLog(@"Local file header signature is invalid! Expected %x, got %x",
              ZIP_LOCAL_FILE_HEADER_SIG, lh.signature);
        return nil;
    }
    return [NSValue valueWithBytes:&lh objCType:@encode(zip_local_file_header)];
}

- (id)_processZip64:(const zip_central_directory_file_header*)header
     adjustedFields:(zip64_adjusted_fields*)adj {
    if (!header || !adj) return nil;
    const uint8_t* p = (const uint8_t*)header;
    const uint8_t* extra = p + sizeof(zip_central_directory_file_header) + header->fileNameLength;
    uint32_t extraLen = header->extraFieldLength;
    uint32_t pos = 0;
    while (pos + 4 <= extraLen) {
        uint16_t headerId, dataSize;
        memcpy(&headerId, extra + pos, 2);
        memcpy(&dataSize, extra + pos + 2, 2);
        pos += 4;
        if (pos + dataSize > extraLen) break;
        if (headerId == 0x0001) {
            if (dataSize < 24) {
                if (dataSize < 16) {
                    NSLog(@"Extra field size is too small! Expected at least %lu, got %u",
                          (unsigned long)24, dataSize);
                }
            }
            if (dataSize > 32) {
                NSLog(@"Extra field size is too large! Expected at most %lu, got %u",
                      (unsigned long)28, dataSize);
            }
            if ((dataSize % 8) != 0) {
                NSLog(@"ZIP64 extra field size is invalid! Expected %d, got %u", 24, dataSize);
            }
            const uint8_t* q = extra + pos;
            uint32_t used = 0;
            if (adj->uncompressedSize == 0xFFFFFFFFu && used + 8 <= dataSize) {
                memcpy(&adj->uncompressedSize, q + used, 8); used += 8;
            }
            if (adj->compressedSize == 0xFFFFFFFFu && used + 8 <= dataSize) {
                memcpy(&adj->compressedSize, q + used, 8); used += 8;
            }
            if (adj->localHeaderOffset == 0xFFFFFFFFu && used + 8 <= dataSize) {
                memcpy(&adj->localHeaderOffset, q + used, 8); used += 8;
            }
            if (adj->diskNumberStart == 0xFFFFu && used + 4 <= dataSize) {
                memcpy(&adj->diskNumberStart, q + used, 4); used += 4;
            }
            return @YES;
        }
        pos += dataSize;
    }
    NSLog(@"ZIP64 extra field not found!");
    return nil;
}

- (id)_fetchCompressedFile:(const zip_central_directory_file_header*)header error:(NSError**)error {
    if (!header) {
        if (error) *error = LPErr(10, @"nil file header");
        return nil;
    }
    if (header->flags & 0x0001) {
        if (error) *error = LPErr(11, @"File is encrypted!");
        return nil;
    }
    if (header->flags & 0x0008) {
        if (error) *error = LPErr(12, @"File uses a data descriptor!");
        return nil;
    }
    NSData* local = [self _getBytesInRange:NSMakeRange(header->localHeaderOffset, 30) error:error];
    zip_local_file_header lh;
    int lhr = LPReadLocalHeader(local, &lh);
    if (lhr == 0) return nil;
    if (lhr < 0) {
        NSString* msg = [NSString stringWithFormat:
            @"Local file header signature is invalid! Expected %x, got %x",
            ZIP_LOCAL_FILE_HEADER_SIG, lh.signature];
        NSLog(@"%@", msg);
        if (error) *error = LPErr(13, msg);
        return nil;
    }
    uint64_t dataOff = (uint64_t)header->localHeaderOffset + sizeof(zip_local_file_header)
                     + lh.fileNameLength + lh.extraFieldLength;
    uint64_t compSize = header->compressedSize;
    if (compSize == 0) return [NSData data];
    return [self _getBytesInRange:NSMakeRange((NSUInteger)dataOff, (NSUInteger)compSize) error:error];
}

- (id)_decompressFile:(NSData*)data
           fileHeader:(const zip_central_directory_file_header*)header
                error:(NSError**)error {
    if (!header) {
        if (error) *error = LPErr(20, @"nil file header");
        return nil;
    }
    uint16_t method = header->compressionMethod;
    uint64_t uncompSize = header->uncompressedSize;

    if (method == 0) {   // stored
        if ((uint64_t)data.length != uncompSize) {
            NSString* msg = [NSString stringWithFormat:
                @"Stored file has different compressed and uncompressed sizes! %llu != %llu",
                (unsigned long long)data.length, (unsigned long long)uncompSize];
            NSLog(@"%@", msg);
            if (error) *error = LPErr(21, msg);
            return nil;
        }
        return data;
    }
    if (method != 8) {   // 仅支持 deflate
        NSString* msg = [NSString stringWithFormat:@"Unsupported compression method! %u", method];
        NSLog(@"%@", msg);
        if (error) *error = LPErr(22, msg);
        return nil;
    }

    NSMutableData* out = [NSMutableData dataWithLength:(NSUInteger)uncompSize];
    if (uncompSize == 0) return out;
    z_stream zs;
    memset(&zs, 0, sizeof(zs));
    zs.next_in = (Bytef*)data.bytes;
    zs.avail_in = (uInt)data.length;
    zs.next_out = (Bytef*)out.mutableBytes;
    zs.avail_out = (uInt)uncompSize;

    int rc = inflateInit2(&zs, -MAX_WBITS);
    if (rc != Z_OK) {
        NSString* msg = [NSString stringWithFormat:@"Failed to decompress data! zlib error: %d", rc];
        NSLog(@"%@", msg);
        if (error) *error = LPErr(23, msg);
        return nil;
    }
    rc = inflate(&zs, Z_FINISH);
    inflateEnd(&zs);
    if (rc != Z_STREAM_END) {
        NSString* msg = [NSString stringWithFormat:@"Failed to decompress data! zlib error: %d", rc];
        NSLog(@"%@", msg);
        if (error) *error = LPErr(24, msg);
        return nil;
    }
    if ((uint64_t)zs.total_out != uncompSize) {
        NSString* msg = [NSString stringWithFormat:
            @"Decompressed data size does not match uncompressed size! %lu != %llu",
            (unsigned long)zs.total_out, (unsigned long long)uncompSize];
        NSLog(@"%@", msg);
        if (error) *error = LPErr(25, msg);
        return nil;
    }
    out.length = (NSUInteger)zs.total_out;
    return out;
}

- (id)getFileForPath:(NSString*)path error:(NSError**)error {
    NSValue* v = _fileHeaders[path];
    if (!v) {
        NSString* msg = [NSString stringWithFormat:@"File %@ does not exist!", path];
        NSLog(@"%@", msg);
        if (error) *error = LPErr(404, msg);
        return nil;
    }
    const zip_central_directory_file_header* hdr = v.zipCentralDirectoryFileHeaderValue;
    if (!hdr) {
        if (error) *error = LPErr(405, @"invalid header value");
        return nil;
    }
    NSData* compressed = [self _fetchCompressedFile:hdr error:error];
    if (!compressed) { free((void*)hdr); return nil; }
    id result = [self _decompressFile:compressed fileHeader:hdr error:error];
    free((void*)hdr);
    return result;
}

- (void)dealloc {
    if (_endOfCentralDirectory) { free(_endOfCentralDirectory); _endOfCentralDirectory = NULL; }
    if (_endOfCentralDirectory64) { free(_endOfCentralDirectory64); _endOfCentralDirectory64 = NULL; }
    if (_centralDirectory) { free(_centralDirectory); _centralDirectory = NULL; }
    _fileHeaders = nil;
    _session = nil;
}

@end
