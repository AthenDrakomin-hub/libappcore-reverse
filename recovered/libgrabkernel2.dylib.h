// universal(fat) 二进制，本文件仅解析切片 cputype=0x100000c cpusubtype=0x80000002 off=0x24000 size=0x1fe10
// libgrabkernel2.dylib — Objective-C 源码结构还原（tools/objc_dump.py 自 __objc_classlist 解析）
// classes=1 categories=1

@interface Partial : ���P
{
    _url;   // @"NSURL" (8 bytes)
    _session;   // @"NSURLSession" (8 bytes)
    _isZip64;   // B (1 bytes)
    _endOfCentralDirectory;   // ^{zip_end_of_central_directory=ISSSSIIS} (8 bytes)
    _endOfCentralDirectory64;   // ^{zip64_end_of_central_directory=IQSSIIQQQQ} (8 bytes)
    _centralDirectory;   // ^{zip_central_directory_file_header=ISSSSSSIIISSSSSII} (8 bytes)
    _centralDirectoryCount;   // Q (8 bytes)
    _fileHeaders;   // @"NSMutableDictionary" (8 bytes)
    _size;   // Q (8 bytes)
}
@property TQ,R,V_size size;
@property T@"NSArray",R files;
+ (id)partialZipWithURL:error:;   // imp=0x417c types=@32@0:8@16^@24
- (id)initWithURL:error:;   // imp=0x402c types=@32@0:8@16^@24
- (id)_makeSynchronousRequest:returningResponse:error:;   // imp=0x41e8 types=@40@0:8@16^@24^@32
- (id)_getBytesInRange:error:;   // imp=0x4624 types=@40@0:8{_NSRange=QQ}16^@32
- (id)_getMetadata;   // imp=0x482c types=@16@0:8
- (id)_fetchEndOfCentralDirectory;   // imp=0x4bac types=@16@0:8
- (id)_fetchCentralDirectory;   // imp=0x4f48 types=@16@0:8
- (id)files;   // imp=0x51e8 types=@16@0:8
- (id)_fetchFileHeader:;   // imp=0x51f0 types=^{zip_central_directory_file_header=ISSSSSSIIISSSSSII}24@0:8@16
- (id)_processZip64:adjustedFields:;   // imp=0x5258 types=@32@0:8^{zip_central_directory_file_header=ISSSSSSIIISSSSSII}16^{zip64_adjusted_fields=QQQI}24
- (id)_fetchCompressedFile:error:;   // imp=0x55a4 types=@32@0:8^{zip_central_directory_file_header=ISSSSSSIIISSSSSII}16^@24
- (id)_decompressFile:fileHeader:error:;   // imp=0x58dc types=@40@0:8@16^{zip_central_directory_file_header=ISSSSSSIIISSSSSII}24^@32
- (id)getFileForPath:error:;   // imp=0x5c9c types=@32@0:8@16^@24
- (id)dealloc;   // imp=0x5e48 types=v16@0:8
- (id)size;   // imp=0x5eb0 types=Q16@0:8
- (id).cxx_destruct;   // imp=0x5eb8 types=v16@0:8
@end

@interface  (ZipCentralDirectoryFileHeader)
@property T^{zip_central_directory_file_header=ISSSSSSIIISSSSSII},R zipCentralDirectoryFileHeaderValue;
+ (id)valueWithZipCentralDirectoryFileHeader:;   // imp=0x4000
- (id)zipCentralDirectoryFileHeaderValue;   // imp=0x4004
@end

