# 第 84 轮：PartialZip.m 本地文件头读取块收口（LPReadLocalHeader）

- 日期：2026-12-31
- 目标文件：`src/sample/PartialZip.m`（533 → 542 行；`git diff --stat`：15 insertions / 6 deletions）
- 新增测试：`tests/test_partialzip_local_header.py`（89 断言，全绿）
- 基线 commit：`1b3aab0`（第 83 轮）
- 依赖：无新增（Objective-C / Foundation / zlib；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static int LPReadLocalHeader(NSData* local, zip_local_file_header* out)`（置于 `zip_local_file_header` typedef 之后、`@interface Partial ()` 之前；返回值 1 = 签名有效 / 0 = local 为空 / -1 = 签名非法） |
| `- (id)_fetchFileHeader:`（原行 347-353） | 4 行读取块 + NSLog 错误分支 | 4 行（lh 声明 + 调 helper + `lhr == 0` 早退 + `lhr < 0` 分支） |
| `- (id)_fetchCompressedFile:error:`（原行 416-429） | 同形 4 行读取块 + msg/LPErr 错误分支 | 同形 4 行 + 原错误分支保留 |

收口后剥注释全文件 `if (!local) return nil;` **2 → 0**、`memcpy(&lh, local.bytes, sizeof(lh));` **2 → 0**、`if (lh.signature != ZIP_LOCAL_FILE_HEADER_SIG) {` **2 → 0**；新增 `LPReadLocalHeader(` **3**（1 定义 + 2 调用）。

---

## 二、改动明细

### 2.1 新增 helper（行 46-54，`zip_local_file_header` typedef 之后、`@interface Partial ()` 之前）

```objc
// 第 84 轮：_fetchFileHeader: 与 _fetchCompressedFile:error: 两处逐字同形的 4 行本地文件头读取块
// （if (!local) return nil; / zip_local_file_header lh; / memcpy(&lh, local.bytes, sizeof(lh)); / 签名比较）
// → 收口为文件内 static 函数 LPReadLocalHeader（1 = 有效 / 0 = local 为空 / -1 = 签名非法）。
static int LPReadLocalHeader(NSData* local, zip_local_file_header* out) {
    if (!local) return 0;
    memcpy(out, local.bytes, sizeof(*out));
    return out->signature == ZIP_LOCAL_FILE_HEADER_SIG ? 1 : -1;
}
```

### 2.2 调用点 1（`- (id)_fetchFileHeader:`，行 354-360）

```objc
    NSData* local = [self _getBytesInRange:NSMakeRange(header->localHeaderOffset, 30) error:nil];
    zip_local_file_header lh;
    int lhr = LPReadLocalHeader(local, &lh);
    if (lhr == 0) return nil;
    if (lhr < 0) {
        NSLog(@"Local file header signature is invalid! Expected %x, got %x",
              ZIP_LOCAL_FILE_HEADER_SIG, lh.signature);
        return nil;
    }
```

### 2.3 调用点 2（`- (id)_fetchCompressedFile:error:`，行 429-438）

```objc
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
```

### 2.4 计数对照（剥注释后）

| 计数键 | 基线 `1b3aab0` | 当前 |
|---|---|---|
| `if (!local) return nil;` | 2 | 0 |
| `zip_local_file_header lh;` | 2 | 2（两处调用点保留） |
| `memcpy(&lh, local.bytes, sizeof(lh));` | 2 | 0 |
| `if (lh.signature != ZIP_LOCAL_FILE_HEADER_SIG) {` | 2 | 0 |
| `LPReadLocalHeader(` | 0 | 3（1 定义 + 2 调用） |
| `int lhr = LPReadLocalHeader(local, &lh);` | 0 | 2 |
| `if (lhr == 0) return nil;` | 0 | 2 |
| `if (lhr < 0) {` | 0 | 2 |
| `memcpy(out, local.bytes, sizeof(*out));` | 0 | 1 |
| `out->signature == ZIP_LOCAL_FILE_HEADER_SIG ? 1 : -1` | 0 | 1 |
| `if (!local) return 0;` | 0 | 1 |
| `local.bytes` | 2 | 1 |
| `Local file header signature is invalid!` | 2 | 2 |
| `ZIP_LOCAL_FILE_HEADER_SIG` | 5 | 4 |
| `_getBytesInRange:NSMakeRange(header->localHeaderOffset, 30)` | 2 | 2 |
| `lh.signature` | 4 | 2 |
| `valueWithBytes:&lh objCType:@encode(zip_local_file_header)` | 1 | 1 |
| `LPErr(13, msg)` | 1 | 1 |
| 文件行数 | 533 | 542 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉 helper 段（3 行注释 + 函数 + 尾空行），再把两处 4 行新块换回基线旧 4 行后，**与基线 `1b3aab0` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与两处调用点外零改动。
2. **三种输入路径逐项一致**：
   - `local == nil`：旧行为在 memcpy 前 `return nil`；新行为 helper 先判空返回 0 → 调用点 `if (lhr == 0) return nil;`（helper 内不 memcpy，`lh` 仍是未初值但不会被读）。
   - 签名非法：旧行为进 `if (lh.signature != ...)` 错误分支；新行为 `lhr < 0` → 同一错误分支体逐字保留，`lh` 已由 memcpy 填充，`lh.signature` 可读。
   - 签名一致：旧行为继续后续（`NSValue valueWithBytes:` 返回 / `dataOff` 计算）；新行为 `lhr == 1` 直接落到后续，逐字不变。
3. **字节数一致**：`sizeof(*out)` 与 `sizeof(lh)` 同为 `zip_local_file_header`（30 字节 packed）。
4. **错误码/错误对象一致**：`LPErr(13, msg)` 未动。

---

## 四、测试覆盖（`tests/test_partialzip_local_header.py`，89 断言）

1. helper 形态：定义唯一；签名 `static int LPReadLocalHeader(NSData* local, zip_local_file_header* out)`；体内 3 行逐行 == 期望；恰 2 个 return（`if` 内 `return 0;` + 末尾三目）；恰 1 处 `if (`；无 `return nil`；含 `ZIP_LOCAL_FILE_HEADER_SIG` 宏；末尾三目表达式逐字一致。
2. 位置序：`} zip_local_file_header; // 30 bytes` < helper < `@interface Partial ()` < `@implementation Partial` < `- (id)_fetchFileHeader:` < `- (id)_fetchCompressedFile:`。
3. 两调用点：4 行新块恰 2 处（`src.count(NEW_BLOCK) == 2`）；各方法体内 `int lhr = LPReadLocalHeader(local, &lh);` 1、`if (lhr == 0) return nil;` 1、`if (lhr < 0) {` 1；旧 3 行（`if (!local) return nil;` / `memcpy(&lh...` / `if (lh.signature != ...`）清零；4 行顺序 lh 声明 < 调用 < `lhr == 0` < `lhr < 0`；两处错误处理体逐字保留（`NSLog` 格式串 + `NSValue valueWithBytes:objCType:` +`header` 早退 + 取字节行；另一处 `msg` 格式串 + `LPErr(13, msg)` + `dataOff` 计算 + 三个早退）。
4. 18 项计数：基线与当前双对拍（见 2.4 表）。
5. 文本重建等价：删 helper 段 + 两处新 4 行块换回旧 4 行 → `rebuilt == base`。
6. git 基线对拍 + 行数：固定 `BASE_COMMIT = "1b3aab0"`（不用 HEAD）；基线无 `LPReadLocalHeader`、行数 533 / 当前 542。
7. Linux g++ 探针：抽 helper 原文映射成 C++（`NSData*` → `Data*`，`local.bytes` → `local->bytes`）+ `zip_local_file_header`（packed 30 字节）+ `ZIP_LOCAL_FILE_HEADER_SIG` 定义，`g++ -std=c++11 -O0` 真编译真跑，覆盖：`local == nullptr` 返回 0 且 `out` 不被写（哨兵 memcmp 校验）；有效签名返回 1 且 30 字节逐字段拷贝（versionNeeded / flags / compressionMethod / lastModTime / lastModDate / crc32 / compressedSize / uncompressedSize / fileNameLength / extraFieldLength 全查）；签名错返回 -1 且 `out` 已拷贝（`out.signature == 0x12345678`，错误分支可读）；三次调用覆盖 `out`（先错后对再校验字段）；探针以 `partialzip_local_header_probe OK` 收尾。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_partialzip_local_header.py
# → [test_partialzip_local_header] checks=89 fails=0

git diff 1b3aab0 -- src/sample/PartialZip.m
# → 15 insertions(+), 6 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（46 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout 1b3aab0 -- src/sample/PartialZip.m PROTOCOL.md
rm -f tests/test_partialzip_local_header.py reports/round84_partialzip_local_header.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `- (NSData*)_getBytesInRange:error:` 与 `_getRange:` 系列（HTTP Range 请求实现）。
- `- (id)_fetchFileHeader:` 的 `if (!header) return nil;`、`_getBytesInRange:NSMakeRange(header->localHeaderOffset, 30) error:nil`、`return [NSValue valueWithBytes:&lh objCType:@encode(zip_local_file_header)];`。
- `- (id)_fetchCompressedFile:error:` 的 nil header（`LPErr(10, ...)`）/ `flags & 0x0001` 加密（`LPErr(11, ...)`）/ `flags & 0x0008` data descriptor（`LPErr(12, ...)`）三个早退、`dataOff` + `compSize` 计算、`compSize == 0` 返回空 NSData、`return [self _getBytesInRange:...]`。
- `- (id)_processZip64:adjustedFields:`（ZIP64 extra field 解析全部逻辑）、`- (id)_decompressFile:fileHeader:error:`（compressionMethod 分支 / zlib inflate）。
- `+ (NSValue*)valueWithZipCentralDirectoryFileHeader:` / `- zipCentralDirectoryFileHeaderValue`、`parse` / `files` / `partialZipWithURL:error:` 等其余 Partial 方法。
- 头文件 `include/sample/PartialZip.h` 未改。

**风险**：无协议层改动；本地文件头解析（空数据 → nil、签名比对 → 报错/继续）逐项不变，远程 ZIP 分段读取行为不变。
