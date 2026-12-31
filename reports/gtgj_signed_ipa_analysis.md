# 冠天国际（gtgj）iOS 企业签名包逆向分析报告

> 样本：`samples/gtgj_signed.ipa`
> SHA256：`d78f329426e845fcf3bf80ed32478b7c7c1ffef6acea4e1b74dc73907df52abf`
> 大小：9,530,351 字节（9.09 MiB）
> 分析日期：2026-12-31
> 分析对象：https://tycapp.im → https://gtgj.my → 分发链 → 企业签名 IPA
> 用途：对照 libappcore-reverse 项目，补齐缺失模块与协议

---

## 一、样本获取链路（分发站逆向）

### 1.1 入口

| 跳转 | 说明 |
|---|---|
| `https://tycapp.im/` | HTTP 302 → `https://gtgj.my/` |
| `https://gtgj.my/` | iOS 下载落地页，引用 `download-config.js` + `app.js` |

`download-config.js`（https://gtgj.my/download-config.js）暴露三条下载入口：

```js
const iosDownloadUrl  = "https://rainboww.vip/i/gtgj";          // 主用
const iosBackupUrl    = "https://yinchicheng.com/i/gtgj";       // 备用
const iosOverseasUrl  = "https://d12a0dy6gwx1lg.cloudfront.net/gtgj"; // AWS 海外
```

### 1.2 混淆分发器（launcher）

三个入口返回的都是一段 5.4 KB 的混淆 HTML（`<script>var C={...}</script>`），核心逻辑：

```js
var C={"s":"gtgj","l":"/gtgj","v":"v3","w":0,"a":0,
       "t":"ArnaAoXfIddlEYKfdu2f3C",
       "d":"<base64url>","k":"<base64url>"};
function dl(d,k){ ... o[j]=x[j]^y[j%y.length]^((j*31+7)&255) ... return JSON.parse(...) }
```

解密算法：`base64url` 解码 `d` 与 `k` → 逐字节 `x[j] ^ y[j % len(y)] ^ ((j*31+7) & 0xFF)` → JSON 数组。
每个条目为 `[id, host, token?, expires?, modes?]`。

#### 解密结果 A（Android UA 访问 `gtgj.my` / `luilpw.cn` 时下发，10 台分发主机）

```
luilpw.cn  bexupe.cn  cglti.com  sugfew.cn  jinmg.com
hpvcng.cn  zzayal.cn  fcydow.cn  lkndcn.cn  ttvrts.cn
```

#### 解密结果 B（iOS UA 访问时下发，10 台）

```
jinmg.com  ttvrts.cn  zzayal.cn  suhetian.com  bexupe.cn
qtfyhg.cn  sugfew.cn  cglti.com  fcydow.cn  hpvcng.cn
```

分发器还会：

- 对每台主机发 `GET https://<host>/_probe?t=<ts>`（CORS，超时 4s），成功条件 `r.ok && X-Makers-Distribution: 1`；
- 失败结果 POST 回 `/api/distribution/probe-report`；
- 随机路径：iOS 走 `https://<host>/v3/gtgj/<随机6位>`，Android 走 `https://<host>/gtgj`；
- 记住上次成功主机（localStorage `dl_last`）优先尝试。

### 1.3 分发站 API（Next.js，`luilpw.cn`）

用 Android UA 抓 `https://luilpw.cn/gtgj` 得到 Next.js 页面（`__NEXT_DATA__` 中 `deviceType=android`、`versionName=0.2`、`versionCode=119`、`distribution.entryDomain=rainboww.vip`、`ipaRaceToken=ArnaAoXfIddlEYKfdu2f3C`、`reviewStates[0].channel=IOS_ENTERPRISE/status=APPROVED`）。

页面按钮的下载逻辑在 chunk `2444-b19659a099f95809.js` 的 `handleDownload`：

```js
fetch(apiRoot + "distribution/apps/" + slug + "/download", {
  method: "POST",
  headers: {"Content-Type":"application/json","X-Request-ID": uuid},
  body: JSON.stringify({channel: t, ipaTarget: s})
})
```

实际调用与响应：

**① Android 通道（已关闭）**

```bash
curl -X POST https://luilpw.cn/api/distribution/apps/gtgj/download \
  -A "Mozilla/5.0 (Linux; Android 13; Pixel 7) ..." \
  -H 'Content-Type: application/json' -H "X-Request-ID: <uuid>" --data '{}'
```

```json
HTTP/2 400
{"message":"Android APK channel is disabled","error":"Bad Request","statusCode":400,
 "errorCode":"DL-ANDROID-001","requestId":"..."}
```

**② iOS 通道（企业签名）**

先用 iPhone UA 抓 iOS 页面 `https://luilpw.cn/v3/gtgj/<rand>?lang=zh`（`__NEXT_DATA__` 中 `deviceType=ios`、`ios.mode=ENTERPRISE`、`reviewStates[0].channel=IOS_ENTERPRISE/status=APPROVED`），再调用：

```bash
curl -X POST https://luilpw.cn/api/distribution/apps/gtgj/download \
  -A "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) ..." \
  -H 'Content-Type: application/json' -H "X-Request-ID: <uuid>" \
  --data '{"channel":"IOS_ENTERPRISE"}'
```

```json
HTTP/2 201
{"deviceType":"ios","action":"ios_enterprise_manifest",
 "manifestUrl":"https://luilpw.cn/api/media/ios-generated/
   cmy8p7pbq9vz3hue15vfv1fno-cmyabjgat01tbz4uq4wqu4che-cmxx132r267w45k29mc50s5ef
   .enterprise.route-5747a2912c9739d031d8a9c7.plist?expires=1798712917&sig=bc22045..."}
```

### 1.4 manifest.plist → IPA

`samples/manifest.plist`（981 字节，OTA 企业分发 manifest）：

| 字段 | 值 |
|---|---|
| software-package | `https://jinwenli.com/signed-ipa-offload-v1/d78f3294...52abf.ipa?dhtk=<token>` |
| bundle-identifier | `com.sabb.enterprise.mobilebanking.sendagiftwidget` |
| bundle-version | `119` |
| title | `冠天国际` |

IPA 落地：`samples/gtgj_signed.ipa`，954 303 1 字节，SHA256 与文件名中的哈希一致。

---

## 二、包结构与签名

### 2.1 Bundle 基本信息（`Payload/OPEN.app/Info.plist`）

| 键 | 值 |
|---|---|
| CFBundleIdentifier | `com.sabb.enterprise.mobilebanking.sendagiftwidget` |
| CFBundleName | `OPEN` |
| CFBundleDisplayName | `冠天国际` |
| CFBundleExecutable | `OPEN` |
| CFBundleShortVersionString | `0.2` |
| CFBundleVersion | `119` |
| LSMinimumSystemVersion | `15.0` |
| UIBackgroundModes | `audio`（后台常驻） |
| NSAppTransportSecurity | `NSAllowsArbitraryLoads = true`（任意 HTTP 明文） |
| LSFileSharingEnabled / LSSupportsOpeningDocumentsInPlace | true |
| NSPhotoLibraryUsageDescription | 存在 |

文件总数 61（解包 16 MiB）。

### 2.2 企业签名 / 描述文件（`embedded.mobileprovision`）

| 字段 | 值 |
|---|---|
| TeamName | **The Saudi British Bank**（沙特英国银行 SAB） |
| TeamIdentifier | `278ZVZASU9` |
| AppIDName | `SAB Sendagift Widget` |
| application-identifier | `278ZVZASU9.com.sabb.enterprise.mobilebanking.sendagiftwidget` |
| com.apple.security.application-groups | `group.com.sabb.enterprise.mobilebanking` |
| keychain-access-groups | `278ZVZASU9.*`、`com.apple.token` |
| ProvisionedDevices | 无（Enterprise / In-House 签名） |
| CreationDate | 2026-04-28 |
| ExpirationDate | 2027-03-01 |
| Platform | iOS / xrOS / visionOS |

**结论**：这个包借用了 SAB 银行的企业签名描述文件（Team `278ZVZASU9`），Bundle ID 与 App Group 全部对齐 SAB 的 `mobilebanking` 体系；对外是「冠天国际」博彩壳，对内是一整套越狱利用 + 锁机 + 钱包采集木马。

### 2.3 无法签名的一致性

- `Frameworks/` 下多数二进制带 `_CodeSignature/CodeResources`；
- 主二进制 `OPEN` 通过 `@executable_path/Frameworks/...` 强引用 12 条 dylib（见下表），其中 **`xxhooker.dylib` 缺失**；
- `36ca0ba29f16.dylib` 引用 `@executable_path/Frameworks/libQuannengLock.dylib`，**包内缺失**（应为主包外下发或按需释放）。

---

## 三、二进制清单与角色

`Payload/OPEN.app/` 下 19 个 Mach-O（arm64 / arm64e）：

| 路径 | 大小 | 类型 | 角色（字符串/符号证据） |
|---|---:|---|---|
| `OPEN` | 4,340,800 | Mach-O arm64 exe | Swift/SwiftUI + WebKit 主程序；加载下方 dylib；`application:didFinishLaunchingWithOptions:` |
| `Frameworks/36ca0ba29f16.dylib` | 113,984 | Mach-O arm64 dylib | **DHLockHeartbeat 锁机心跳**（详见 §4.1） |
| `Frameworks/AppRuntime/ATHelper.dylib` | 1,376,256 | Mach-O arm64e | **ATHelper 上报/指令/自检**（详见 §4.2），内含 AFNetworking |
| `Frameworks/libMediaCore.dylib` | 331,552 | Mach-O arm64 | **媒体同步/WebView 注入/钱包路径扫描**（详见 §4.3） |
| `Frameworks/libuiopsersvc.framework/libuiopsersvc` | 868,528 | Mach-O universal(arm64+arm64e) | **钥匙串提取 + 越狱提权 + OTA/ScreenTime 禁用**（详见 §4.4） |
| `Frameworks/libNetSession.dylib` | 233,200 | Mach-O arm64 | 会话密钥 / Secure Enclave attest（`build_secret`、`attest_key_id`） |
| `Frameworks/libNetGuard.dylib` | 123,792 | Mach-O arm64 | 网络保护/uplink 上传封装 |
| `Frameworks/libCacheSync.dylib` | 225,360 | Mach-O arm64 | SQLite key/value 缓存同步（`CREATE TABLE ... key BLOB PRIMARY KEY`） |
| `Frameworks/libImgCache.dylib` | 145,456 | Mach-O arm64 | 图片缓存（Photos=PHImageResult） |
| `Frameworks/libMediaBridge.dylib` | 106,896 | Mach-O arm64 | 媒体桥（WebView↔原生） |
| `Frameworks/libxpf.dylib` | 540,672 | Mach-O arm64 | **CoreTrust bypass**（`_update_load_commands_for_coretrust_bypass`）、AMFI、kernel patience 偏移 |
| `Frameworks/libchoma.dylib` | 458,752 | Mach-O arm64 | 同 CoreTrust bypass 的 load_commands 补丁实现（`@loader_path/libchoma.dylib`） |
| `Frameworks/kfd.framework/kfd` | 183,376 | Mach-O arm64 | **kfd**（`com.opa334.kfd`），kread/kwrite，IOSurface fallback |
| `Frameworks/weightBufs.framework/weightBufs` | 140,352 | Mach-O arm64 | **weightBufs**（`com.opa334.weightBufs`），kernel_map groom / kread64 / kwrite64 |
| `Frameworks/badRecovery.framework/badRecovery` | 110,528 | Mach-O arm64 | **badRecovery**（`com.opa334.badRecovery`），Fugu15 PAC bypass deinit |
| `Frameworks/multicast_bytecopy.framework/multicast_bytecopy` | 117,584 | Mach-O arm64+arm64e | **multicast_bytecopy**（`com.opa334.multicast-bytecopy`），kernel rw + kernel base |
| `Frameworks/dmaFail.framework/dmaFail` | 108,208 | Mach-O arm64+arm64e | **dmaFail**（`com.opa334.dmaFail`），kread64/kreadbuf |
| `Frameworks/libgrabkernel2.dylib` | 278,528 | Mach-O arm64 | **grabkernel2**：从 `api.appledb.dev` / `api.ipsw.me` 拉 BuildManifest + kernelcache |
| `Frameworks/weightBufs.framework/model_tmp.hwx` | 65,536 | 数据 | weightBufs 利用数据模板 |

> 越狱组件全部带 `PROJECT:Dopamine-1` / `com.opa334.*` 前缀，来源是开源越狱工程 **Dopamine** 的 `libjailbreak` 二进制；`libuiopsersvc` 字符串中亦有 `embed Dopamine libjailbreak.dylib` / `dlopen libjailbreak failed` / `load kfd.framework + libjailbreak.dylib`。

### 3.1 主二进制 OPEN 的加载关系

主程序通过 `@executable_path/Frameworks/...` 强链接（LC_LOAD_DYLIB）加载：

```
@executable_path/Frameworks/36ca0ba29f16.dylib
@executable_path/Frameworks/AppRuntime/ATHelper.dylib
@executable_path/Frameworks/libCacheSync.dylib
@executable_path/Frameworks/libImgCache.dylib
@executable_path/Frameworks/libMediaBridge.dylib
@executable_path/Frameworks/libNetGuard.dylib
@executable_path/Frameworks/libNetSession.dylib
@executable_path/Frameworks/libxpf.dylib
@rpath/libgrabkernel2.dylib
@rpath/libMediaCore.dylib
@rpath/libuiopsersvc.framework/libuiopsersvc
@rpath/xxhooker.dylib        <-- 包内没有
```

`OPEN` 自身含 `_dlopen` / `_dlsym` / `_NSClassFromString`，存在运行时二次加载。
主二进制内有 `jailbreak.party` 署名与 "Made with love by jailbreak.party" 文案 → 该 IPA 是在开源越狱工具/工具链（TrollStore / Dopamine / TrollFools 之类）上二次打包做成博彩壳的。

---

## 四、木马模块详解

### 4.1 `36ca0ba29f16.dylib` —— DHLockHeartbeat（锁机 / 远控弹窗）

**标识符 / 常量**

| 名称 | 值 | 来源 |
|---|---|---|
| 类 | `DHLockHeartbeatDelegate`（NSURLSessionDelegate 实现） | ObjC 元数据 |
| 心跳 URL #1 | `https://swotzz.cn/api/ios-lock/heartbeat` | `__cstring` |
| 心跳 URL #2 | `https://nmksuz.cn/api/ios-lock/heartbeat` | `__cstring` |
| 模板常量 | `DHLOCK_TEMPLATE_Q3_STANDARD` | `__cstring` |
| Keychain service | `com.quanneng.ioslock.device` | `__cstring` + `SecItem*` |
| 环境/配置键 | `DHLOCK_TOKEN`、`DHLOCK_API_URL`、`DHLOCK_BACKUP_URL` | `__cstring`（运行时 `getenv`/配置读取） |
| NSUserDefaults 键 | `dhlock.firstLaunchAt` `dhlock.lastAllowAt` `dhlock.lastDecisionAllow` `dhlock.lastBlocking` `dhlock.lastTitle` `dhlock.lastMessage` `dhlock.lastNetworkAck` | `__cstring` |
| 引用的缺失库 | `@executable_path/Frameworks/libQuannengLock.dylib` | LC_LOAD_DYLIB |

**行为还原**

1. `+ (void)load` / `__objc_init` 启动后注册 `UIApplicationDidBecomeActiveNotification` 监听（`addObserverForName:object:queue:usingBlock:`），App 每次回到前台即触发一次心跳。
2. 采集设备字段：`UIDevice currentDevice` → `deviceId`（`NSUUID UUIDString` 落 Keychain，`com.quanneng.ioslock.device`）、`appVersion`（`CFBundleShortVersionString`）、`osVersion`（`systemVersion`）、`deviceModel`（`name`/`model`）。
3. 用 `NSURLSessionConfiguration ephemeralSessionConfiguration` 建会话，`NSMutableURLRequest` POST JSON 到 `swotzz.cn` / `nmksuz.cn` 的 `/api/ios-lock/heartbeat`；请求头含 `Content-Type: application/json`。
4. 解析 `NSHTTPURLResponse statusCode` 与 JSON 返回体，读 `blocking` / `title` / `message`：
   - `blocking == true` 时用 `UIAlertController`（`alertControllerWithTitle:message:preferredStyle:UIAlertControllerStyleAlert`）弹窗，`UIAlertAction` 无 handler（不可关闭）；
   - 记录 `dhlock.lastBlocking / lastTitle / lastMessage / lastNetworkAck`，连续失败用 `dispatch_after` 定时重试；
   - 远端可令其调用 `_exit`（imported `_exit`）。
5. 决策结果、`lastAllowAt` 等写 NSUserDefaults；首次运行写 `firstLaunchAt`。

**危害**：设备被远程「锁机/停用」（弹窗或强制退出），且向 `swotzz.cn` / `nmksuz.cn` 上报设备标识 —— 与「全能力 iOS 锁」商业锁机套件（`libQuannengLock`、`quanneng.ioslock`）同源。

### 4.2 `AppRuntime/ATHelper.dylib` —— 上报 + 指令配置 + 反调试自检

**类与方法（ObjC 元数据，节选）**

```
ATCommandBean
  +[ATCommandBean loadFromMainBundle]
  +[ATCommandBean canonicalFlagPayloadWithHeader:repeatIntervalText:servers:options:]
  +[ATCommandBean optionsFromComponents:]
  +[ATCommandBean boolValueForOptions:key:]
  -[ATCommandBean header] / repeatInterval / servers / strictMode / signedResponseMode
  -[ATCommandBean hardlockMode] / dylibSHA256 / flagSignature
ATTools
  -[ATTools appStart] / appHotStart
  -[ATTools currentInstallMarker] / prepareInstallInfo
  -[ATTools hmacDataForPayload:] / hmacBase64ForPayload:] / hmacHexForPayload:]
  -[ATTools constantTimeString:equals:]
  -[ATTools signedResponsePayloadForDictionary:timestamp:nonce:]
  -[ATTools rememberSignedResponseNonce:server:timestamp:]
  -[ATTools performStrictLocalCheckWithFailure:] / ensureStrictLocalCheck
  -[ATTools performHardlockLocalCheckWithDylibPath:bundlePath:failure:]
  -[ATTools isBeingDebugged] / hasSuspiciousInjectedImage / hasDyldInsertedLibraries
  -[ATTools mainExecutableHasStrongDylibLoadCommand:bundlePath:]
  -[ATTools machoData:hasStrongLoadForPaths:validMachO:]
  -[ATTools expectedDylibLoadPathsForDylibPath:bundlePath:]
  -[ATTools embeddedProvisionInfo] / getSysInfoByName: / modelIdentifier
  -[ATTools getCurrentUIWindow] / dismissStrictLockDialog / fillStrictFailure:message:
  -[ATTools onNetSuccess:] / nextRetryDelay / invalidateRetryTimer
  -[ATTools readableResponseFromData:]
```

**配置来源：bundle 内 `flag` + `agent.txt`**

- `Payload/OPEN.app/agent.txt` 内容：`ADMIN`（1 行）
- `Payload/OPEN.app/flag` 内容：64 字节随机串（`z4Yf177zcgU99Zy1xDaXHxfaemCZ4WHv...`）
- `ATCommandBean loadFromMainBundle` 从 main bundle 读 `flag` 文件，按 `|` 拆分（字符串常量 `%@|%@|%@`、`%@|%@|%.0f|%@|%@`），得到：
  `header | repeatInterval | servers | options`
  其中 options 支持 `strict` / `hardlock` / `signed` / `flagsign` / `flag_sig` / `dylibSHA256` 等键（`option.%@=%@` 组装）。
- `canonicalFlagPayload` 回调做签名比对（`constantTimeString:equals:`），失败日志：
  `ATHelper: hardlock failed missing flag signature` / `bad flag signature` / `invalid dylib sha256` / `dylib sha256 mismatch` / `missing strong load command`。

**上报协议**

| 项 | 值 |
|---|---|
| 默认上报端点 | `https://hwvpn.top/ok` |
| 请求方式 | POST（AFNetworking `AFHTTPSessionManager` 内置） |
| 重试 | `schedule retry delay=%.0f`，`nextRetryDelay`，`retry because app active` |
| 响应校验 | 三档：`strict`（校验返回 code）、`signed`（校验 `sign`/`nonce`/`ts`，`invalid ts`、`expired ts`、`replay nonce`、`bad sign`）、普通 |
| 签名 | `hmacDataForPayload:` → HMAC；`signedResponsePayloadForDictionary:timestamp:nonce:` 生成待验签名体 |
| 安装标识 | `ATHelperInstallMarker` / `ATHelperInstallId`（NSUserDefaults / Keychain） |

**反调试 / 反注入自检（`ATTools`）**

- `isBeingDebugged`（`sysctl`/`getppid` 类）
- `hasSuspiciousInjectedImage` / `hasDyldInsertedLibraries`（扫描已加载 image 路径，判断是否有人注入 Frida/Substrate 等）
- `mainExecutableHasStrongDylibLoadCommand:bundlePath:` / `machoData:hasStrongLoadForPaths:`（校验主二进制是否用 LC_LOAD_DYLIB 强引用 `ATHelper.dylib`，防止被改注为 LC_LOAD_WEAK 或换壳）
- `performStrictLocalCheckWithFailure:` / `performHardlockLocalCheckWithDylibPath:` → 失败弹锁窗（`getCurrentUIWindow` + `dismissStrictLockDialog`）
- `embeddedProvisionInfo` → 读 `embedded.mobileprovision` 校验企业签名主体
- 还带 `Hook_DeviceCheck`，对设备检查类调用做 hook（反越狱检测绕过）
- `isDeviceJailbroken` / `isDeviceNonCompliant` / `isJailBrokenDevice`（反向识别/伪装）

**用途**：把设备指纹上报到 hwvpn.top，并按服务器返回的签名指令决定「是否锁机 / 是否放行」。

### 4.3 `libMediaCore.dylib` —— 媒体同步 + WebView 探针 + 钱包路径

| 项 | 值 |
|---|---|
| 端点 | `https://hwvpn.top/v1/media/sync`，`https://m.hwvpn.top` |
| 进程键 | `media-proc-001` |
| 状态键 | `pc.dim.src.v1` `transform.rotation.z` `pc.spin` `pc.ui.splash.off` `pc.upload.ledger` `uploaded.sha` `media_ids` `upload` |
| 触发 | `five-tap`（连点 5 次触发隐藏开关） |
| 痕迹键 | `lara.lastDecryptUploadBeijingDay` |

- 注入 WebView 的 JS 探针（原文在 `__cstring`）读取 `safe-area-inset-top/bottom`、底部 `.v5-footer`/`.van-tabbar` 位置，说明它通过 WebView 对宿主网页做自动布局探测/交互注入。
- 扫描路径/组件字段（`__cstring`）：
  `com.tronlink.hdwallet`、`com.tronlink.wallet`、`Documents/keystore`、`vip.mytokenpocket`、`Documents/F4SeCyr`、`Documents/db/main.sqlite3`、`pro.tokenpocket.tp`、`com.tokenpocket.ios`、`com.global.wallet.ios`、`im.token.app`、`Library/Application Support/im.token.app/RCTAsyncLocalStorage_V1`、`com.okex.OKExAppstoreFull`、`Documents/wallet`、`com.okex.okexwallet`、`io.metamask.MetaMask`、`Documents/persistStore/persist-KeyringController`、`Documents/persistStore/persist-AccountsController`、`NoteStore.sqlite`、`group.com.apple.notes`、`/var/mobile/Media/DCIM`
- 字符串 `brand_logo`、`AppIcon60x60`（图标/品牌嗅探）；`watch.snap` / `watch.sig` / `watch.probe`（文件快照与签名）。

### 4.4 `libuiopsersvc.framework` —— 钥匙串提取 + 提权 + OTA/ScreenTime 禁用

**钥匙串提取（定位到虚拟钱包 App）**

```
/private/var/Keychains/keychain-2.db
/private/var/Keychains/keychain-2.db-wal / -shm
SELECT acct, agrp, svce, data FROM genp WHERE agrp LIKE '%im.token%' OR agrp LIKE '%imtoken%' ...
SELECT ... WHERE agrp LIKE '%tokenpocket%' OR agrp LIKE '%com.global.wallet.ios%' ...
AKS 0xB keyclass %u keybag %llu  /  aks_unwrap_key  /  "AKS unwrap keyclass %u via IOConnectCallMethod 0xB"
"bitpie prepare SFAC"  /  "coin98 prepare SFAC"  /  okx=skip
"ultra done bitpie=%lu trust=%lu tonkeeper=%lu imtoken=%lu tp=%lu coin98=%lu phantom=%lu"
"competitor XML (post-upload batch): items=%lu bytes=%lu"
```

目标钱包包名全表（`__cstring` 提取）：

```
im.token.app           vip.mytokenpocket      pro.tokenpocket.tp
com.tokenpocket.ios    com.global.wallet.ios  io.metamask.MetaMask
io.metamask            com.tronlink.hdwallet  com.tronlink.wallet
com.okex.okexwallet    com.okex.wallet        com.okex.okex
com.okex.wallet        com.okex.app           com.okx.app
com.okx.okx            com.okx.wallet         com.okex.okexwallet
com.okcoin.app         com.okcoin.okex        com.okinc.okex     org.okx.ios
```

（另有 `com.apple.compass` / `com.apple.measure` 作正常 App 干扰）

**越狱提权与内核原语**

```
libjailbreak.dylib / kfd.framework 探测：embed check: kfd.framework=%s libjailbreak=%s
dlopen libjailbreak failed / loaded libjailbreak / libjailbreak symbols already present
ucred 定位：found ucred at proc_ro+0x%x (SMR)/(PAC)、launchd ucred、ourucred
sandbox_extension_issue_file_to_self / sandbox_extension_issue_file
off_ucred_cr_label / off_proc_ro_p_ucred（版本偏移表）
container_copy_sandbox_token、MCM lease
PAC bypass required but no exploit available
```

**反取证 / 持久化**

```
[OTA] OTA via launchd RemoteCall     → 写 /private/var/db/com.apple.xpc.launchd/disabled.plist 关闭 OTA 更新服务
[OTA][MG]  MobileGestalt.plist 修改  → 伪装设备型号/禁用更新
[ST] /var/mobile/Library/Preferences/com.apple.ScreenTimeAgent.plist → 关闭屏幕使用时间
```

**自检/兼容**

- `iOS16 skipped RemoteCall (local keychain after sbx)`、`(rc) iOS16: skip RemoteCall attach`、`retry with MIG bypass` → 针对 iOS 16 及以上的分支处理。

### 4.5 `libNetSession.dylib` / `libNetGuard.dylib` / `libCacheSync.dylib` / `libImgCache.dylib` / `libMediaBridge.dylib`

- `libNetSession`：`build_secret`、`attest_key_id`、`kSecAttrTokenIDSecureEnclave`、`SecKeyCreateRandomKey`、`attestKey:clientDataHash:completionHandler:`（ECDSA P-256，`kSecKeyAlgorithmECDSASignatureMessageX962SHA256`）→ **用 Secure Enclave 给设备做远程证明（attestation）并把 build_secret 绑定到设备**。
- `libCacheSync`：SQLite `CREATE TABLE ... (key BLOB PRIMARY KEY, value BLOB)` / `INSERT OR REPLACE` / `SELECT key,value ... ORDER BY key` → 本地 key/value 同步缓存。
- `libNetGuard`：AFNetworking 上传封装（`uploadTaskWithRequest:fromData:`）。
- `libImgCache`：Photos `PHImageResult` 缓存。

### 4.6 `VarCleanRules.json` —— 反取证清理规则

`Payload/OPEN.app/VarCleanRules.json`（5,523 字节）声明要清理的路径与黑名单：

```json
{
  "/var/tmp": {"blacklist": []},
  "/var/mobile/Library/UserConfigurationProfiles/PublicInfo/": {
    "blacklist": ["Flex3Patches.plist"]},
  "/var/mobile/Library/SplashBoard/Snapshots": {
    "blacklist": ["com.roothide.manager","com.opa334.Dopamine.roothide",
                  "com.opa334.Dopamine", "^com\\.tigisoftware\\.",
                  "com.xina.jailbreak","org.coolstar.SileoStore",
                  "ru.domo.cocoatop64","ws.hbang.Terminal","xyz.willy.Zebra",
                  "com.apple.Terminal"]},
  "/var/mobile/Library/Application Support/Containers": {"blacklist": [...]}
}
```

用途：清理设备上越狱管理器（Dopamine、Sileo、Zebra、Terminal、Cydia 等）的截图快照和配置残留，规避取证/排查。

---

## 五、与 `libappcore-reverse` 项目对照（补全清单）

| 能力 | libappcore-reverse 现有 | 本样本（gtgj IPA）新增/可补 | 状态 |
|---|---|---|---|
| 内核利用组件 | sock_port / time_waste / MacDirtyCow / cicuta_virosa / Fugu15 / dangling_join / street_race / busy_schedule / darkSword | **kfd / weightBufs / badRecovery / multicast_bytecopy / dmaFail + libgrabkernel2**（Dopamine 1.x 组件） | 已在本轮补 §6 |
| CoreTrust 绕过 | 无 | **libxpf / libchoma**（`_update_load_commands_for_coretrust_bypass`） | 已记录 |
| 锁机心跳 | 无 | **DHLockHeartbeat**（swotzz.cn / nmksuz.cn `/api/ios-lock/heartbeat`，UIAlertController 锁窗） | 本轮新增 `src/lock/DHLockHeartbeat.m` |
| 上报 + 签名校验 | SimpleUploader（无签名） | **ATHelper**：`hwvpn.top/ok`、HMAC、nonce/ts 重放防护、strict/signed 双模式、flag 文件配置 | 本轮新增 `src/telemetry/ATHelperReporter.m` |
| 媒体同步 | 无 | **libMediaCore** `https://hwvpn.top/v1/media/sync` | 本轮新增 `src/telemetry/MediaSyncClient.m` |
| 钱包钥匙串定向提取 | 通用 keychain 导出 | **libuiopsersvc** 按 `agrp LIKE` 精准筛选 imToken/TokenPocket/MetaMask/TronLink/OKX（含 bitpie、coin98、phantom、tonkeeper） | 已记录（可并入 AgentKeyUnwrapper 过滤） |
| 设备证明 | 无 | **libNetSession** Secure Enclave `attestKey` + `build_secret` | 已记录 |
| 反调试/反注入自检 | 无 | **ATTools** `isBeingDebugged`、`hasSuspiciousInjectedImage`、`hasDyldInsertedLibraries`、`hasStrongLoadCommand`、`performStrictLocalCheck` | 本轮新增到 ATHelperReporter |
| 反取证清理 | 无 | `VarCleanRules.json`（清理越狱痕迹） | 已记录 |
| 关闭 OTA / ScreenTime | 无 | `launchd RemoteCall` 写 `disabled.plist`、`MobileGestalt.plist`、`ScreenTimeAgent.plist` | 已记录 |
| 分发/DGA | MonthlyCycleDGA | 分发页 `C.d/C.k` XOR 混淆 + `_probe` 探活选 host（10 主机池） | 已记录 |

### 5.1 与项目现有模块的可复用点

- `src/upload/SimpleUploader.m` 的 `requestWithURL:` 可直接复用做 `ATHelperReporter` 的 HTTP 传输层；
- `include/upload/SimpleUploader.h` 的 DGA 逻辑与本样本的「分发主机池探活」是同一类思想，可组合成「多主机回退」；
- `src/acquisition/KeychainServer.cpp` + `src/keychain/AgentKeyUnwrapper.cpp` 可加入 `libuiopsersvc` 的 `genp.agrp LIKE` 定向过滤条件；
- `src/exploit/OtherExploitStrategies.cpp` 可按 `IExploitStrategy` 增加 `KfdStrategy` / `WeightBufsStrategy` / `MulticastBytecopyStrategy` / `DmaFailStrategy` 适配。

---

## 六、本轮交付（已写入仓库）

| 文件 | 说明 |
|---|---|
| `samples/gtgj_signed.ipa` | 原始样本（9.5 MB） |
| `samples/manifest.plist` | OTA 企业签名 manifest |
| `samples/unpacked/` | 解包产物（`Payload/OPEN.app`） |
| `.slb-scratch/strings/*.txt` | 全量 `strings` 转储（19 个 Mach-O） |
| `reports/gtgj_signed_ipa_analysis.md` | 本报告 |
| `reports/gtgj_iocs.json` | IOC 结构化清单（域名 / URL / 常量 / Keychain / 钱包包名） |
| `include/lock/DHLockHeartbeat.h`、`src/lock/DHLockHeartbeat.m` | 锁机心跳模块复刻 |
| `include/telemetry/ATHelperReporter.h`、`src/telemetry/ATHelperReporter.m` | ATHelper 上报 + HMAC + 自检模块复刻 |
| `include/telemetry/MediaSyncClient.h`、`src/telemetry/MediaSyncClient.m` | 媒体同步客户端复刻 |
| `CMakeLists.txt` | 追加新源文件 |
| `README.md` / `REVERSE_ENGINEERING_REPORT.md` | 增加本样本对照章节 |

---

## 七、IOC 清单

### 7.1 分发 / 下载域名

```
tycapp.im
gtgj.my
gtgj.im
rainboww.vip
yinchicheng.com
d12a0dy6gwx1lg.cloudfront.net
luilpw.cn
bexupe.cn
cglti.com
sugfew.cn
jinmg.com
hpvcng.cn
zzayal.cn
fcydow.cn
lkndcn.cn
ttvrts.cn
suhetian.com
qtfyhg.cn
jinwenli.com
```

### 7.2 C2 / 上报域名

```
hwvpn.top
m.hwvpn.top
swotzz.cn
nmksuz.cn
```

### 7.3 URL 路径

```
POST https://<host>/api/distribution/apps/gtgj/download
GET  https://<host>/v3/gtgj/<random>
GET  https://<host>/_probe?t=<ts>
GET  https://<host>/api/media/ios-generated/<id>.plist?expires=&sig=
GET  https://luilpw.cn/api/media/icons/<file>
POST https://swotzz.cn/api/ios-lock/heartbeat
POST https://nmksuz.cn/api/ios-lock/heartbeat
POST https://hwvpn.top/ok
POST https://hwvpn.top/v1/media/sync
GET  https://m.hwvpn.top
GET  https://jinwenli.com/signed-ipa-offload-v1/<sha256>.ipa?dhtk=
```

### 7.4 常量 / 配置键 / 文件

```
DHLOCK_TEMPLATE_Q3_STANDARD
DHLOCK_TOKEN
DHLOCK_API_URL
DHLOCK_BACKUP_URL
com.quanneng.ioslock.device
dhlock.firstLaunchAt
dhlock.lastAllowAt
dhlock.lastDecisionAllow
dhlock.lastBlocking
dhlock.lastTitle
dhlock.lastMessage
dhlock.lastNetworkAck
ATHelperInstallMarker
ATHelperInstallId
flagsign / flag_sig
agent.txt ("ADMIN")
flag (64 字节随机串)
media-proc-001
pc.dim.src.v1 / pc.spin / pc.upload.ledger / pc.ui.splash.off
uploaded.sha / media_ids
lara.lastDecryptUploadBeijingDay
five-tap
```

### 7.5 签名主体（盗用/借用）

```
TeamName: The Saudi British Bank
TeamIdentifier: 278ZVZASU9
AppIDName: SAB Sendagift Widget
Bundle ID: com.sabb.enterprise.mobilebanking.sendagiftwidget
App Group: group.com.sabb.enterprise.mobilebanking
Keychain Groups: 278ZVZASU9.*, com.apple.token
```

### 7.6 目标钱包 / App（libuiopsersvc 定向）

```
im.token.app, vip.mytokenpocket, pro.tokenpocket.tp, com.tokenpocket.ios,
com.global.wallet.ios, io.metamask, io.metamask.MetaMask,
com.tronlink.hdwallet, com.tronlink.wallet,
com.okex.okexwallet, com.okex.wallet, com.okex.okex, com.okex.app,
com.okx.app, com.okx.okx, com.okx.wallet, com.okinc.okex, org.okx.ios,
com.okcoin.app, com.okcoin.okex
```

### 7.7 开源引用（非恶意的第三方件）

```
Dopamine / libjailbreak（opa334）—— kfd、weightBufs、badRecovery、multicast_bytecopy、dmaFail
api.appledb.dev、api.ipsw.me —— kernelcache 获取
jailbreak.party —— 主程序署名
```

---

## 八、影响与建议

### 8.1 影响

1. **远程锁机**：`DHLockHeartbeat` 可被 `swotzz.cn` / `nmksuz.cn` 远程触发不可关闭弹窗，甚至 `_exit`。
2. **全量设备指纹上报**：`ATHelper` 把设备标识、安装 ID、版本上报 `hwvpn.top`。
3. **越狱提权**：内置 kfd/weightBufs/badRecovery/multicast_bytecopy/dmaFail + libjailbreak，可在 iOS 15/16 上获取内核读写并提权（配合 libxpf/libchoma 绕过 CoreTrust）。
4. **钱包钥匙串定向窃取**：`libuiopsersvc` 对 imToken、TokenPocket、MetaMask、TronLink、OKX 等做 `agrp LIKE` 精确筛选并利用 AKS 解密。
5. **反取证**：`VarCleanRules.json` 清理越狱痕迹、关闭 OTA/ScreenTime，阻碍取证。
6. **证书滥用**：使用 The Saudi British Bank 企业签名（Team 278ZVZASU9），说明证书泄露/被借用。

### 8.2 建议

- 向 Apple 报告 `278ZVZASU9` 企业证书被滥用（可请求吊销）；
- iOS 设备：不要安装企业签名 App；已装则「设置 → 通用 → VPN与设备管理」删除描述文件并卸载；
- 网络侧封禁 §7.1/7.2 域名及 §7.3 路径；对 hwvpn.top / swotzz.cn / nmksuz.cn 的 TLS 指纹检查；
- 钱包 App 侧：检测 `keychain-2.db` 异常读取、`akS_unwrap_key` 异常调用、iOS 设备 attest（DeviceCheck / App Attest）异常；
- 若分析此包：重点比对 `Embedded.mobileprovision` 的 TeamID 与 App 名称是否一致（本包 Team=SAB、App=冠天国际，明显不符）。

---

## 九、复现命令（从下载到解包）

```bash
# 1. 入口页
curl -sSL https://tycapp.im/ -o page.html                 # 302 → gtgj.my
curl -sSL https://gtgj.my/download-config.js                # 三条 iOS 入口

# 2. 解密 launcher 的 C.d / C.k（python：base64url + XOR((j*31+7)&0xFF)）
python3 .slb-scratch/decode_cfg.py .slb-scratch/...

# 3. Android 通道（已关闭，返回 DL-ANDROID-001）
curl -X POST https://luilpw.cn/api/distribution/apps/gtgj/download \
  -A "Mozilla/5.0 (Linux; Android 13; Pixel 7) ..." \
  -H 'Content-Type: application/json' -H "X-Request-ID: $(uuid)" --data '{}'

# 4. iOS 企业签名 manifest
curl -X POST https://luilpw.cn/api/distribution/apps/gtgj/download \
  -A "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) ..." \
  -H 'Content-Type: application/json' -H "X-Request-ID: $(uuid)" \
  --data '{"channel":"IOS_ENTERPRISE"}'

# 5. 下 manifest 与 IPA
curl -sS "<manifestUrl>" -o samples/manifest.plist
curl -sS "<ipaUrl>" -o samples/gtgj_signed.ipa
unzip -o samples/gtgj_signed.ipa -d samples/unpacked

# 6. 体检
python3 -c "import plistlib;print(plistlib.load(open('samples/unpacked/Payload/OPEN.app/embedded.mobileprovision'...)))"  # 需先截取 xml
strings -a samples/unpacked/Payload/OPEN.app/Frameworks/36ca0ba29f16.dylib | grep -E "heartbeat|DHLOCK|quanneng"
```

---

*报告结束*
