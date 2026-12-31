// PartialZip.h — 样本 libgrabkernel2.dylib 内嵌的 HTTP 分段 ZIP 读取器（libpartial）
// 逆向自 recovered/libgrabkernel2.dylib.h（@interface Partial，15 个方法）
// 原始来源字符串：partial.m / libpartial / bytes=%lu-%lu / 1.2.12 (zlib)
#pragma once
#import <Foundation/Foundation.h>
#include <stdint.h>

NS_ASSUME_NONNULL_BEGIN

// zip 结构体（与样本 types 编码逐字节一致）
typedef struct __attribute__((packed)) _zip_end_of_central_directory {
    uint32_t signature;          // 0x06054b50
    uint16_t diskNumber;
    uint16_t diskWithCentralDirectory;
    uint16_t entriesInDisk;
    uint16_t entriesInCentralDirectory;
    uint32_t centralDirectorySize;
    uint32_t centralDirectoryOffset;
    uint16_t commentLength;
} zip_end_of_central_directory;   // 22 bytes  "ISSSSIIS"

typedef struct __attribute__((packed)) _zip64_end_of_central_directory {
    uint32_t signature;          // 0x06064b50
    uint64_t size;
    uint16_t versionMadeBy;
    uint16_t versionNeeded;
    uint32_t diskNumber;
    uint32_t diskWithCentralDirectory;
    uint64_t entriesInDisk;
    uint64_t entriesInCentralDirectory;
    uint64_t centralDirectorySize;
    uint64_t centralDirectoryOffset;
} zip64_end_of_central_directory; // 56 bytes  "IQSSIIQQQQ"

typedef struct __attribute__((packed)) _zip_central_directory_file_header {
    uint32_t signature;          // 0x02014b50
    uint16_t versionMadeBy;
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
    uint16_t commentLength;
    uint16_t diskNumberStart;
    uint16_t internalAttributes;
    uint32_t externalAttributes;
    uint32_t localHeaderOffset;
} zip_central_directory_file_header; // 46 bytes  "ISSSSSSIIISSSSSII"

typedef struct __attribute__((packed)) _zip64_adjusted_fields {
    uint64_t compressedSize;
    uint64_t uncompressedSize;
    uint64_t localHeaderOffset;
    uint32_t diskNumberStart;
} zip64_adjusted_fields;          // "QQQI"

@interface Partial : NSObject

@property (nonatomic, readonly) uint64_t size;        // TQ,R,V_size
@property (nonatomic, readonly) NSArray* files;       // T@"NSArray",R

+ (nullable instancetype)partialZipWithURL:(NSURL*)url error:(NSError**)error;
- (nullable instancetype)initWithURL:(NSURL*)url error:(NSError**)error;

@end

// NSValue 打包结构体的分类（样本 @interface NSValue (ZipCentralDirectoryFileHeader)）
@interface NSValue (ZipCentralDirectoryFileHeader)
@property (nonatomic, readonly) const zip_central_directory_file_header* zipCentralDirectoryFileHeaderValue;
+ (NSValue*)valueWithZipCentralDirectoryFileHeader:(const zip_central_directory_file_header*)value;
@end

NS_ASSUME_NONNULL_END
