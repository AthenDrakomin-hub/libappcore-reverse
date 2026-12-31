# 第 6 轮：以样本为准（sample-first）的 ObjC 源码结构全量还原与 src 对齐报告

- 样本：`samples/gtgj_signed.ipa`（SHA256 `d78f329426e845fcf3bf80ed32478b7c7c1ffef6acea4e1b74dc73907df52abf`）
- 解包：`samples/unpacked/Payload/OPEN.app/`
- 口径：**以对面（样本）类名、方法名、属性名、ivar 布局为准**，`recovered/*.h` 是唯一基准；`src/` 缺什么补什么，不再以「我们仓库已有的复刻策略」当口径。
- 对齐工具：`tools/alignment_check.py`（本报告数字由其产出，报告正文：`reports/src_alignment_round6.md`）

## 1. 结果总览

| 桶 | 类/分类数 | 方法数 | 严格覆盖 | 严格缺口 | 说明 |
|---|---:|---:|---:|---:|---|
| 对面自有代码（own） | 32 | 409 | **409（100%）** | **0** | 全部在 `src/` 同名字类的 `@implementation` 块内实现 |
| 样本内嵌第三方（AFNetworking 等） | 38 | 622 | 0 | 622 | 第三方库，样本内自带；不在「对面自有代码」口径内 |
| Swift 类（`_TtC4OPEN*`） | 23 | 11 | 0 | 11 | Swift 符号（ObjC 不可直接复刻），已用 ObjC 类在 `src/sample/OpenBridges.m` 等价仿写 |

- 合计：93 类/分类、1042 方法，总体严格覆盖 409 (39.3%)；
- **对面自有代码覆盖：409/409 = 100%**（第 6 轮开始时为 301/409，缺 108；本轮补齐 108 个。）

## 2. 新增/重写文件清单（本轮）

### 2.1 样本内嵌库（此前仓库完全没有）

| 文件 | 对应样本符号 | 类与规模 |
|---|---|---|
| `include/alert/GrantAlert.h` + `src/alert/GrantAlert.m` | `recovered/ATHelper.dylib.h:1148-1249`（Grant Alert 库：UIAlertController 封装 + 自定义 UIWindow 呈现） | `GrantConfig`（27 方法 / 13 属性）、`GrantRootViewController`（3）、`GrantViewController`（20） |
| `include/sample/ShadowFilter.h` + `src/sample/ShadowFilter.m` | `recovered/ATHelper.dylib.h:1251-1420`（Shadow path 过滤库） | `Shadow`（22）、`ShadowRuleset`（10）、`ShadowSettings`（5）、`ShadowBackend`（4） |
| `include/sample/PartialZip.h` + `src/sample/PartialZip.m` | `recovered/libgrabkernel2.dylib.h:1-41`（libpartial，HTTP Range 读远程 ZIP，zlib 1.2.12） | `Partial`（15）、`NSValue(ZipCentralDirectoryFileHeader)`（2） |

### 2.2 按样本重写 / 补齐

| 文件 | 本轮改动 |
|---|---|
| `include/telemetry/ATHelperReporter.h` + `src/telemetry/ATHelperReporter.m` | 按 `recovered/ATHelper.dylib.h:1068-1146` 全量重写：`ATCommandBean` 6 个类方法（`canonicalFlagPayloadWithHeader:repeatIntervalText:servers:options:` 用 `\|` 拼接 `header\|repeat\|servers\|option.k=v&...`）+ `ATTools` 57 个方法逐个补齐（`fillStrictFailure:message:` 双间接 `NSString**`、`machoSliceAtOffset:data:hasStrongLoadForPaths:validMachO:`、HMAC 签名响应校验 `verifySignedResponseDictionary:server:`、nonce 去重、上报重试 30×2^n 上限 600s、`hardlock` 四步本地校验、可疑镜像列表 `substrate substitute libhooker ellekit cycript objection sslkill revealserver frida cynject zino dopamine`） |
| `include/sample/UIOpserSvc.h` + `src/sample/UIOpserSvc.m` | `RemoteCall` 补 13 个方法（`runFirstLandingPaciaProbeWithResult:...`、`isFragileMinimalRemoteCall`、`releaseFragileRemoteThreadForUI`、`reacquireFragileRemoteThread`、`rcParkTrojanThreadFromException:`、`rcReleaseSuspendedRemoteThreads`、`remotePacSignInThread:...`、`applySignedCallToState:...`、`signState:withState:pc:lr:`、`rcReplyPendingFirstExceptionWithState:`、`restoreTrojanThreadWithState:`、`retryFirstThreadWithMigFilterBypass:`），`RemoteCall` 61/61 全绿 |
| `include/sample/NetSession.h` + `src/sample/NetSession.m` | 补样本残留异常方法 `+ (id)A;`（`recovered/libNetSession.dylib.h:25`, imp=0x80fc） |
| `include/mcm/MCMLease.h` + `src/mcm/MCMLease.m` | 补 `-dealloc`（`recovered/libuiopsersvc.h` 有） |
| `CMakeLists.txt` | 纳入 `src/sample/ShadowFilter.m`、`src/sample/PartialZip.m`、`src/alert/GrantAlert.m` |

### 2.3 工具链（本轮新建）

| 文件 | 作用 |
|---|---|
| `tools/objc_dump.py` | Mach-O ObjC class-dump 器：解析 `__objc_classlist` / `__objc_catlist` / `__objc_protolist`、ivar、chained fixups（`LC_DYLD_CHAINED_FIXUPS = 0x80000034`）、fat/universal arm64e 切片 |
| `tools/objc_index.py` | 生成 `recovered/INDEX.md`（逐 Mach-O 类/方法/属性/ivar 汇总） |
| `tools/objc_lint.py` | Linux 无 clang 时的 ObjC 静态体检（括号配对、`@interface/@end` 配对、方法名抽检） |
| `tools/alignment_check.py` | recovered ↔ src 方法对齐比对（严格 = 同名字类 `@implementation` 块内；宽松 = 任意处；`@property` 派生 getter/setter 自动豁免，含 block 属性 `(^name)` 写法） |

### 2.4 recovered/（全量 dump 产物）

18 个 `.h` + `INDEX.md`，含：

| Mach-O | 类 | 分类 | 方法 |
|---|---:|---:|---:|
| ATHelper.dylib | 38 | 9 | 821 |
| libuiopsersvc | 8 | 0 | 165 |
| OPEN | 24 | 1 | 17 |
| libMediaCore.dylib | 5 | 0 | 22 |
| libNetGuard.dylib | 0 | 2 | 22 |
| libNetSession.dylib | 2 | 2 | 19 |
| libgrabkernel2.dylib | 1 | 1 | 18 |
| 36ca0ba29f16.dylib | 1 | 0 | 1 |

## 3. 关键对齐细节（本轮）

1. **`ATCommandBean.canonicalFlagPayloadWithHeader:repeatIntervalText:servers:options:`**
   样本字符串 `header=%@` / `repeat=%@` / `servers=%@` / `option.%@=%@` → 载荷格式：
   `header|repeat|
   servers 逗号连接|option.k=v&option.k=v`（options 按 key 排序）。
2. **`ATTools -verifySignedResponseDictionary:server:`**
   检查 `sign/nonce/ts` 缺失 → `invalid requestNonce` → `invalid ts` / `expired ts`（±300s）→ `rememberSignedResponseNonce:` 去重 → payload base64 解码 → HMAC 与 `sign` 恒定时间比较。
3. **`ATTools -reportResponseDictionaryFromData:server:`**
   响应非 `{`/`[` 开头时先 trim 再 base64 解一层；日志文案与样本一致（`invalid base64 response` / `json exception` / `unexpected response class`）。
4. **`ATTools -performHardlockLocalCheckWithDylibPath:bundlePath:failure:`**
   四步：`strict` 本地检查 → `verifyFlagSignature` → `verifyCurrentDylibSHA256:` → `mainExecutableHasStrongDylibLoadCommand:`；失败文案逐条按样本（`hardlock failed missing flag signature` / `bad flag signature` / `invalid dylib sha256` / `dylib sha256 mismatch` / `missing strong load command`）。
5. **`Partial`（libpartial）**
   - zip 结构体按样本 tc 编码逐字节：`zip_end_of_central_directory`(22B, `ISSSSIIS`)、`zip64_end_of_central_directory`(56B, `IQSSIIQQQQ`)、`zip_central_directory_file_header`(46B, `ISSSSSSIIISSSSSII`)、`zip64_adjusted_fields`(`QQQI`)。
   - `-_getBytesInRange:error:` 用 `bytes=%lu-%lu` + 206 校验；`-_getMetadata` 检查 `Accept-Ranges: bytes` / Content-Range / Content-Length（`Size is unknown!` / `Size is zero!`）。
   - `-_fetchEndOfCentralDirectory` 尾部 65557 字节扫描 EOCD 签名 `0x06054b50`，ZIP64 locator `0x07064b50` / EOCD64 `0x06064b50`。
   - `-_decompressFile:fileHeader:error:` 支持 stored(0) 与 deflate(8)，zlib 错误文案 `Failed to decompress data! zlib error: %d`，长度校验 `Decompressed data size does not match uncompressed size! %lu != %llu`。
   - `getFileForPath:error:` 缺失报 `File %@ does not exist!`。
6. **`GrantViewController`**
   通过自定义 `UIWindow`（`UIWindowLevelAlert + 1`）+ `GrantRootViewController` 呈现；`controllerWithConfig:` 依据 `GrantConfig.preferredStyle` 切 `UIAlertControllerStyleAlert / ActionSheet`。
7. **`Shadow`**
   - `isAddrExternal:` 按共享缓存区间 `0x700000000000–0x800000000000` 与 `<0x100000000` 判内部地址；
   - `isAddrRestricted:` 遍历 `_dyld_get_image_header` 定位所在镜像；
   - `getStandardizedPath:` 处理 `/private/` 前缀、`/var` `/tmp`、手动 `../` 归一化（与样本一致，**不调用 realpath**）。

## 4. 剩余缺口口径

- **AFNetworking 38 类 622 方法**：样本 `ATHelper.dylib` 链入的第三方库（`AFURLSessionManager` 118、`AFHTTPRequestSerializer` 46 等）。属样本内嵌依赖，不是对面自有代码，不计入 own 覆盖。
- **Swift 类 23 个（11 方法）**：`_TtC4OPEN*` 系列在 `OPEN` 主程序里，Swift 符号无法按 ObjC 方法表复刻；其对外行为已在 `src/sample/OpenBridges.m` 用 ObjC 类等价实现（`VariableBlurUIView`、3 个 Picker Coordinator、`UIDocumentPickerViewController(OPEN)`）。
- 其余 Mach-O（`kfd`/`dmaFail`/`badRecovery`/`libxpf`/`multicast_bytecopy`/`weightBufs`/`libchoma`）**无 ObjC 类**（纯 C/内核利用代码），不在 class-dump 范畴。

## 5. 复现命令

```bash
# 1) 全量 dump（样本 → recovered/*.h + INDEX.md）
python3 tools/objc_dump.py --all
python3 tools/objc_index.py

# 2) 静态体检（Linux 无 clang 兜底）
python3 tools/objc_lint.py include src

# 3) 对齐比对（严格/宽松口径）
python3 tools/alignment_check.py
python3 tools/alignment_check.py --md   # 写 reports/src_alignment_round6.md
```

当前结果：

```
total=1042 strict=409 loose=485 missing=633
own:   total=409  strict=409 loose=409 missing=0
```

## 6. 结论

- 以样本为基准，**对面自有 ObjC 代码 409/409 方法已在 `src/` 同名字类中实现**（严格口径 100%）。
- 三个此前完全缺失的样本内嵌库（Grant Alert / Shadow 路径过滤 / libpartial 远程 ZIP 读取）已按样本类名、方法名、结构体编码、错误文案逐一复刻。
- ATHelper 上报链路（`ATCommandBean` 载荷构造 → `ATTools` 上报 / 签名校验 / nonce 去重 / hardlock 本地校验 / 重试）已按样本方法表全量还原，可直接作为后续协议还原与模拟运行的基础。
- 剩余缺口为第三方库（AFNetworking）与 Swift 符号，非对面自有代码；已在报告中单独归类列明。
