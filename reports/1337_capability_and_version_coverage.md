# 1337 端口能力覆盖 + 漏洞利用版本覆盖 + Linux 可运行模拟器

> 生成日期：2026-12-31
> 目标：把 `libappcore.dylib` 的 1337 端口全部能力在源码中补齐，并给出 Linux 上可直接运行的验证链路。

---

## 一、漏洞利用版本覆盖（回答"覆盖到哪个版本"）

`src/exploit/` 下 8 个原有策略 + 5 个本轮从样本 Frameworks 还原的 Dopamine 组件：

### 1.1 原有策略（src/exploit/*.cpp 的 `IsViable()` 为准）

| 策略 | 名称 | 版本覆盖 | 判据/来源 | 备注 |
|---|---|---|---|---|
| SockPortStrategy | sock_port | iOS 12.0 – 14.3 | CVE-2019-8605 | `sysctlbyname("kern.osversion")` 读版本 |
| TimeWasteStrategy | time_waste | iOS 14.0 – 15.1 | CVE-2021-30955 | `major >= 14 && major <= 15` |
| StreetRaceStrategy | street_race | iOS 13 – 15 | 内核竞态 | `major 13..15` |
| BusyScheduleStrategy | busy_schedule | iOS 14 – 15 | 调度器竞态 | `major 14..15` |
| CicutaVirosaStrategy | cicuta_virosa | iOS 14.0 – 14.3 | CVE-2021-1782 | `IsViable()` 返回 `major == 14`（**头文件写 15-15，与实现冲突，实现为准**） |
| DanglingJoinStrategy | dangling_join | iOS 14 – 16 | pthread_join UAF | `major 14..16` |
| MadVMStrategy | madvm | iOS 15 – 16 | Fugu15 (.iLeak + .oobPCI) | `major 15..16` |
| DarkSwordStrategy | darksword | iOS 16 | CVE-2025-43510 | AGX GPU 驱动，`major == 16` |
| MacDirtyCowPatcher | MacDirtyCow | iOS 14.2 – 16.6（按内核版本判定） | CVE-2022-46689 | 不走 IExploitStrategy，走 `IsSupported()` |

### 1.2 本轮新增（来自样本 `samples/unpacked/Payload/OPEN.app/Frameworks/` 的 Dopamine 组件）

| 策略 | dylib/框架 | 版本覆盖 | 入口符号 |
|---|---|---|---|
| KfdStrategy | `kfd.framework/kfd` | iOS 15 – 16 | `kfd_init` |
| WeightBufsStrategy | `weightBufs.framework/weightBufs` | iOS 16 | `weightBufs_run` |
| BadRecoveryStrategy | `badRecovery.framework/badRecovery` | iOS 15 | `bad_recovery_run` |
| MulticastBytecopyStrategy | `multicast_bytecopy.framework/multicast_bytecopy` | iOS 14 – 16 | `multicast_bytecopy_run` |
| DmaFailStrategy | `dmaFail.framework/dmaFail` | iOS 15 – 16 | `dmaFail_run` |
| CoreTrustBypass（独立） | `libxpf.dylib` / `libchoma.dylib` | iOS 15 – 16 | `update_load_commands_for_coretrust_bypass` |
| grabkernel | `libgrabkernel2.dylib` | 随上述策略 | `grabkernel::FetchKernelcache(path)` |

### 1.3 汇总：仓库已复刻策略净覆盖 iOS 12.0 – 16.x

> ⚠ 口径修正（2026-12-31）：这一区间是**本仓库 `src/exploit` 已复刻代码**的版本判定，
> **不是样本的能力边界**。样本 `libuiopsersvc` 的 offsets 声明为 `iOS 15.0 - 26.0.x`
> （`libuiopsersvc:1436`，含 17.3.1 / 26.0.1 的 build 白名单与 iOS 17/18/26 分支），
> 详见 `reports/ios_version_and_trc20_boundary.md` §1。合并口径：12.0 – 26.0.x
> （12–14 靠老策略，15–16 样本+仓库，17/18/26 仅样本、仓库未复刻）。

```
iOS 12 ── sock_port
iOS 13 ── sock_port / street_race
iOS 14 ── sock_port(≤14.3) / cicuta_virosa(14.0-14.3) / time_waste / street_race / busy_schedule / dangling_join / multicast_bytecopy
iOS 15 ── time_waste(≤15.1) / street_race / busy_schedule / dangling_join / madvm / kfd / bad_recovery / dmaFail / multicast_bytecopy / CoreTrustBypass
iOS 16 ── dangling_join / madvm / darksword / kfd / weightBufs / dmaFail / multicast_bytecopy / CoreTrustBypass / MacDirtyCow(≤16.6)
```

判定入口：`src/exploit/OtherExploitStrategies.h` 的 Min/MaxIOSVersion + 各 `IsViable()`；
`src/exploit/DopamineStrategies.cpp` 的 `DynLibStrategy::IsViable()` 额外要求 `@executable_path/Frameworks/<x>.framework/<x>` 存在。

---

## 二、1337 端口命令覆盖（PROTOCOL.md §1.3 全量 + 扩展）

服务端：`src/server/AcqViewCntrlr.mm`（`RunServer`），监听 `0.0.0.0:1337`，`listen(5)`；
每连接读一行命令（`AcqReadLine` 逐字节 recv 到 `\n`，超时 5s），未知命令静默关闭连接。

| # | 命令 | 参数行 | 实现函数 | 输出格式 | 状态 |
|---|---|---|---|---|---|
| 1 | `filesystem` | 目标路径 | `FilesystemServerOnNewSession:` → `FilesystemServer::WriteFilesToArchive`（libarchive tar.gz 写 fd） | tar.gz 二进制 | ✅ |
| 2 | `keychain` | 无 | `KeychainServerOnNewSession:` → `KeychainServer::ExportKeychainToXML` | XML | ✅ |
| 3 | `metadata` | 无 | `MetadataServerOnNewSession:` → `MetadataServer::CollectMetadata` | JSON | ✅ |
| 4 | `status` | 无 | `ServerGetDeviceStatus` | `exploited` / `not_exploited` | ✅ |
| 5 | `version` | 无 | `ServerGetAgentVersion` | `2.6.1` | ✅ |
| 6 | `upload` | `<type>`（可空=全部） | `UploadServerOnNewSession:type:` → `SimpleUploader` | `{"status":"ok","uploaded":[...]}` | ✅（本轮修正 type 语义） |
| 7 | `memo` | 无 | `DataCollector::CollectMemo`（ZNOTE → ZNOTEBODY 回退） | XML | ✅ 本轮新增 |
| 8 | `sms` | 无 | `DataCollector::CollectSMS`（message → handle JOIN 回退） | XML | ✅ 本轮新增 |
| 9 | `contacts` | 无 | `DataCollector::CollectContacts`（ABPerson/ABMultiValue → VCF） | VCF | ✅ 本轮新增 |
| 10 | `location` | 无 | `DataCollector::CollectLocation`（locationd 目录 + clients.plist） | JSON | ✅ 本轮新增 |
| 11 | `wallet` | 无 | `DataCollector::CollectWallet`（容器 UUID 目录 + metadata.plist → bundle） | JSON | ✅ 本轮新增 |
| 12 | `walletkc` | 无 | `WalletKeychainExtractor::Extract`（genp `agrp LIKE` 18 模式 + 3 层解密） | XML `<wallet_keychain total= wallet= decrypted=>` | ✅ 本轮扩展 |

`ServerIsCmdSupported:` 的 NSSet 与上表 12 项一致。

`upload` 支持的 type（`kCollectors` + 额外分支）：
`memo / sms / contacts / location / wallet / metadata / keychain / filesystem`（`filesystem` 需再给一行路径）。

---

## 三、样本模块逆向覆盖（17 个 Frameworks 文件）

| 样本文件 | 已落源码 | 覆盖状态 |
|---|---|---|
| `36ca0ba29f16.dylib`（DHLock） | `src/lock/DHLockHeartbeat.m` | ✅ |
| `AppRuntime/ATHelper.dylib` | `src/telemetry/ATHelperReporter.m` | ✅ |
| `libMediaCore.dylib` | `src/telemetry/MediaSyncClient.m` | ✅ |
| `libuiopsersvc.framework` | `src/permissions/WalletKeychainExtractor.mm` | ✅（本轮补全 3 层解密） |
| `libNetSession.dylib` | `src/sample/NetSession.m`（386 行） | ✅ 本轮新增 |
| `libNetGuard.dylib` | `src/sample/NetGuard.m`（228 行） | ✅ 本轮新增 |
| `libCacheSync.dylib` | `src/sample/CacheSync.m`（361 行） | ✅ 本轮新增 |
| `libImgCache.dylib` | `src/sample/ImgCache.m`（173 行） | ✅ 本轮新增 |
| `libMediaBridge.dylib` | `src/sample/MediaBridge.m`（204 行） | ✅ 本轮新增 |
| `libgrabkernel2.dylib` | `src/exploit/DopamineStrategies.cpp`（C 侧调用） | ✅ 接口层 |
| `libxpf.dylib` / `libchoma.dylib` | `src/exploit/CoreTrustBypass.cpp` | ✅ |
| `kfd / weightBufs / badRecovery / multicast_bytecopy / dmaFail.framework` | `src/exploit/DopamineStrategies.cpp` | ✅ 接口层 |

样本 5 个 dylib 的类/方法/常量对照要点：

- **NetGuard**：`NRNetGuard` 单例，swizzle `NSURLSession` 的 `dataTaskWithRequest:`/`uploadTaskWithRequest:fromData:`/`downloadTaskWithRequest:`（含 completionHandler 变体），转发 `ng_*`；绕过 `127.0.0.1/localhost/::1/app.local`；UA `%@(%@)`（systemVersion + hw.machine）；`connectionProxyDictionary` 注入。
- **CacheSync**：`----WExt` 自定义容器（8 字节魔数 + count + tocOffset + 记录流 + TOC），上限 4096 项 / 64MB；分块上传 `<base>/<bundleID>/chunks/<n>` + `<base>/<bundleID>/finish`（JSON：`uploadId/zipSha/nextChunk/expectedChunks/chunkSize/filename/totalSize/updatedAt`）；SQLite KV 表 `kv(key INTEGER PRIMARY KEY, value BLOB)`。
- **ImgCache**：Photos `fetchAssetsWithMediaType:PHAssetMediaTypeImage`、`requestImageDataAndOrientationForAsset:options:resultHandler:`、`CGImageSourceCreateThumbnailAtIndex`（`kCGImageSourceCreateThumbnailFromImageAlways/WithTransform/ThumbnailMaxPixelSize`）、沙盒扩展 `sandbox_extension_issue_file/consume/release`、后台任务 `beginBackgroundTaskWithName:expirationHandler:`。
- **MediaBridge**：`.appex` 判断、`UIApplicationDidBecomeActiveNotification`、`dispatch_group` 并发缩略图、`mprotect`/`dlsym`/`getuid`/`opendir` 环境探针。
- **NetSession**：三条构建密钥常量 `NR_CAP_V1_S1:3b8e9a1f4c7d2065` / `NR_CAP_V1_S2:7c3f8a2e1d9b4056` / `NR_CAP_V1_AT:9a4f2c7e18d53b01`；错误码 `ATTEST_INVALID/ATTEST_REPLAYED/CHALLENGE_INVALID/ATTEST_REQUIRED/DEVICE_UNKNOWN/INVALID_CLIENT_ID/BUILD_REVOKED`；Secure Enclave 证明（`kSecAttrTokenIDSecureEnclave` + `kSecKeyAlgorithmECDSASignatureMessageX962SHA256`）+ DeviceCheck `DCAppAttestService`；`buildSignatureForPayload:buildID:` 用 `CCHmac(kCCHmacAlgSHA256,...)`；上传走 `manifest` → multipart `upload/<filename>` → `v2-finish`。

---

## 四、Linux 可运行验证链路

由于 Linux 上没有 Foundation / CommonCrypto / Security / UIKit，ObjC 源码只能在 Apple 平台编译；
为此新增 `sim/` 目录，用纯 Python 复刻 1337 协议服务端与全部 12 个命令，外加缓存容器与 3 层解密验证。

| 文件 | 作用 |
|---|---|
| `sim/aesgcm.py` | 纯 Python AES-256 / AES-ECB / AES-GCM / RFC 3394 wrap+unwrap（自检向量：FIPS-197 / RFC3394 §4.2 / NIST GCM） |
| `sim/simenv.py` | 构造仿 iOS 沙盒数据：notes.sqlite / sms.db / AddressBook.sqlitedb / locationd / 容器 metadata.plist / keychain-2.db（genp + metadatakeys + v7 blob） |
| `sim/linux_simulator.py` | 1337 服务端（12 命令）+ upload 转发 + WExt pack/unpack + selftest |
| `tests/test_1337_simulator.py` | 端到端测试：起服务子进程 + 本地 HTTP 接收端，原始 socket 打 12 命令 + upload + 未知命令 |

### 直接运行

```bash
# 1) 初始化模拟 iOS 数据（simdata/ios）
python3 sim/linux_simulator.py init --root simdata/ios

# 2) 不起 socket 的自检（12 个命令一次性跑完）
python3 sim/linux_simulator.py selftest --root simdata/ios

# 3) 起 1337 端口服务（可指定上传接收端）
python3 sim/linux_simulator.py serve --root simdata/ios --port 1337 --upload-base http://127.0.0.1:8080

# 4) 端到端测试（自带 upload 接收端）
python3 tests/test_1337_simulator.py

# 5) WExt 容器打包/解包（libCacheSync 格式）
python3 sim/linux_simulator.py wext pack   simdata/ios/var/mobile/Library/Caches .slb-scratch/out.wext
python3 sim/linux_simulator.py wext unpack .slb-scratch/out.wext .slb-scratch/unpacked
```

### 一键客户端（验证 1337 协议，与 `AcqViewCntrlr` 同格式）

```bash
python3 - <<'PY'
import socket
for cmd in ["status","version","metadata","memo","sms","contacts","location","wallet","walletkc","keychain"]:
    s=socket.create_connection(("127.0.0.1",1337),timeout=5); s.sendall((cmd+"\n").encode())
    data=b""
    while True:
        c=s.recv(65536)
        if not c: break
        data+=c
    s.close()
    print(cmd, len(data), data[:120])
PY
```

### 本轮实测结果（Linux）

```
selftest: PASS (12/12)
tests/test_1337_simulator.py: RESULT: PASS
  status/version/metadata/memo/sms/contacts/location/wallet/walletkc/keychain/
  filesystem/upload/upload.http/unsupported/upload.memo 全部 OK
```

其中 `walletkc` 验证明文：`<wallet_keychain total="4" wallet="3" decrypted="3">`，
含 `abandon ability able ...`（Phantom 助记词）出现在 `<decrypted>` 中。

---

## 五、局限（如实说明）

1. Linux 侧无法编译 Objective-C++（缺 Foundation/CommonCrypto/Security），`src/sample/*.m`、`src/server/AcqViewCntrlr.mm`、`src/permissions/WalletKeychainExtractor.mm` 只做了括号平衡与接口一致性检查；Apple 平台需 Xcode/CMake 构建。
2. `sim/` 是行为等价模拟器，不是 sample 的真实 dylib 运行环境；dylib 内的硬件调用（AKS、Secure Enclave、Photos、DeviceCheck）在 Linux 无法执行，只能验证协议格式与算法。
3. 第 1 层 AKS class_key 在 `simenv` 中直接放在 `classkeys.json`（模拟已解锁状态），真实设备由 `AgentKeyUnwrapper` 通过 AppleKeyStore selector 0xB 取得。
4. `DopamineStrategies.cpp` 的 `IsViable()` 依赖 `@executable_path/Frameworks/...` 存在性，iOS 上注入后路径需与实际注入位置一致。
