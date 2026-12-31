# iOS 版本覆盖口径修正 + 「转 U」能力边界

> 生成日期：2026-12-31
> 对应提问：「对方截获手机冷钱包的覆盖只在 iOS 12.0 ~ 16.x 吗？」「对于转 U 的技术能力是什么，边界在哪里」
> 证据基础：`samples/unpacked/Payload/OPEN.app/Frameworks/` 19 个 Mach-O 的 `strings` dump
> （`.slb-scratch/strings/*.txt`，行号可直接回查）、`src/exploit/*.cpp` 的 `IsViable()` / `IsSupported()`。

---

## 一、版本覆盖：12.0~16.x 是「我们仓库已复刻的策略」，不是「样本的能力」

两层要分开说，之前给的口径只说了第一层，容易误解成样本只打 12–16。

### 1.1 仓库 `src/exploit` 已复刻的版本判定（代码级证据）

| 策略 | 源文件:行 | 判定式 | 覆盖 |
|---|---|---|---|
| SockPortStrategy | `src/exploit/SockPortStrategy.cpp:228` | 注释「sock_port 影响 iOS 12.0 - 14.3 (CVE-2019-8605)」，`kern.osversion` 解析 major/minor | 12.0 – 14.3 |
| TimeWasteStrategy | `src/exploit/OtherExploitStrategies.cpp:166-168` | `major >= 14 && major <= 15` | 14 – 15 |
| StreetRaceStrategy | `OtherExploitStrategies.cpp:226-228` | `major >= 13 && major <= 15` | 13 – 15 |
| BusyScheduleStrategy | `OtherExploitStrategies.cpp:338-340` | `major >= 14 && major <= 15` | 14 – 15 |
| CicutaVirosaStrategy | `OtherExploitStrategies.cpp:477-479` | `major == 14` | 14.0 – 14.3 |
| DanglingJoinStrategy | `OtherExploitStrategies.cpp:616-618` | `major >= 14 && major <= 16` | 14 – 16 |
| MadVMStrategy | `OtherExploitStrategies.cpp:797-799` | `major >= 15 && major <= 16` | 15 – 16 |
| DarkSwordStrategy | `OtherExploitStrategies.cpp:936-938` | `major == 16` | 16 |
| KfdStrategy | `DopamineStrategies.cpp:137-143` | `15 <= major <= 16` + `kfd.framework` 文件存在 | 15 – 16 |
| WeightBufsStrategy | `DopamineStrategies.cpp:161-164` | `major == 16` + `weightBufs.framework` | 16 |
| BadRecoveryStrategy | `DopamineStrategies.cpp:183-187` | `major == 15` + `badRecovery.framework` | 15 |
| MulticastBytecopyStrategy | `DopamineStrategies.cpp:205-209` | `14 <= major <= 16` + framework | 14 – 16 |
| DmaFailStrategy | `DopamineStrategies.cpp:229-233` | `15 <= major <= 16` + framework | 15 – 16 |
| CoreTrustBypass | `CoreTrustBypass.cpp:54-57` | `15 <= major <= 16` | 15 – 16 |
| MacDirtyCowPatcher | `src/permissions/MacDirtyCowPatcher.cpp:104-121` | `major==15 && minor<=7` / `major==16 && minor<=1` | 15.0–15.7.1、16.0–16.1.2 |

**合并**：仓库可判定的区间是 **iOS 12.0 – 16.x**（16.x 中只有 MacDirtyCow 到 16.1、DarkSword/WeightBufs 到 16）。这就是上一轮口径的来源——它是**我们复刻出来的代码**的边界。

### 1.2 样本 `libuiopsersvc` 自己的版本表（字符串级证据）

样本的越狱/提权模块（Dopamine 派生，`libuiopsersvc`）自带一张 **offset + build 白名单表**，覆盖范围明确写到了 iOS 26：

```
Frameworks_libuiopsersvc.framework_libuiopsersvc.txt:1435  (offs) iOS 15: deferring hardcoded offsets (legacy1516 / XPF)
Frameworks_libuiopsersvc.framework_libuiopsersvc.txt:1436  (offs) only supported offset for iOS 15.0 - 26.0.x
Frameworks_libuiopsersvc.framework_libuiopsersvc.txt:124   no supported kernel exploit for this device/build
Frameworks_libuiopsersvc.framework_libuiopsersvc.txt:132   no catalog PPL for this build (dmaFail<=16.5.1)
Frameworks_libuiopsersvc.framework_libuiopsersvc.txt:279   DPSupportedRanges
Frameworks_libuiopsersvc.framework_libuiopsersvc.txt:280   DPSupportedDevices
Frameworks_libuiopsersvc.framework_libuiopsersvc.txt:3233  flavorSupported:version:device:cpu:build:arm64e:
```

版本 / build 号表（`libuiopsersvc` 字符串区 291–324 行，节选）：

```
291 15.7.3   292 16.3.1   293 15.8.6   294 16.6.1   295 15.7.6
296 20G5026e
299 15.1.1   304 19C5026i
306 15.4.1   307 19F5047e  308 19F5057e  309 19F5062g
311 16.5.1   312 20G5037d  313 20G5047d  314 20G5058d
315 17.3.1   316 21E5184i  317 21E5184k  318 21E5195e  319 21E5200d
321 26.0.1   322 23B5044l  323 23B5059e  324 23B5064e
```

对应 flavor（漏洞模块）表：`physpuppet` / `multicast_bytecopy` / `weightBufs` / `dmaFail` / `momentarius`（`libuiopsersvc` 279–324 行区段）。

**iOS 17 / 18 / 26 分支在样本里是真实存在的**（不是编译 SDK 噪声）：

| 版本分支 | 证据（libuiopsersvc 行号） |
|---|---|
| iOS 17 | `:945 v176 iOS17 soft-wake rotate only`、`:2772 iOS17 SB suspend then secd attach`、`:2793 v208 iOS17 short-probe plain then MIG`、`:2794-2797 plain/MIG probe 20s iOS17`、`:2204 Phase-2: securityd fopen copy FIRST (iOS 17+ securityd-first, skip RO2/setuid)`、`:2186 Cred snapshot (no setuid on iOS 17+)` |
| iOS 18 | `:928 (iOS18+)`、`:2184 Note: iOS 18 ucred zone may be RO`、`:2206 Phase-2: iOS18 minimal helper-only (no in-process CopyKeychain)`、`:2526 iOS 18 V4: fresh securityd attach for SecItem only`、`:2616 AKS iOS18: blob ... skipped heavy decrypt`、`:2640 AKS iOS18: skip LARA AppleKeyStore open`、`:2750 SpringBoard RC: blocked on iOS 18 until IdnWeb helper fails`、`:2763 securityd attach: iOS 18 XPC poke before attach`、`:2774 securityd attach: iOS 18 MIG-first v1.14 fast cap`、`:2800 iOS18 configured to skip plain retry after MIG failure` |
| iOS 26 | `OPEN.txt:1781 iOS26`、`OPEN.txt:1792 iOS26`（`vnode redirect` / `anchor pad 0x41` / `kernelcache fetch success` 同段）、`OPEN.txt:2049 iOS 17/18 Xcode Run` |

主程序（OPEN 二进制）里也有版本分支与拒绝语：

```
OPEN.txt:699   iOS17+
OPEN.txt:741   sbx elevate: skipped (Scheme C / iOS 17+
OPEN.txt:776   iOS17 pause VFS before secd attach
OPEN.txt:1006  iOS 18
OPEN.txt:1514  iOS16 ; 1516 iOS16 sandbox only (no RC, no prepare, no keychain)
OPEN.txt:4299  Acquisition is not viable: device model or iOS version is not supported. Sorry for this.
OPEN.txt:4308  Currently, %@ extraction is not supported on this device model or iOS version.
```

### 1.3 样本没有 iOS 12–14 的痕迹

```
$ grep -noE ".{0,60}(iOS ?(12|13|14)|iOS1[234]).{0,60}" .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt
(无输出)
```

`libuiopsersvc` 的 offset 声明从 **15.0** 开始（`:1436`）。所以：

| iOS | 样本自身（libuiopsersvc / OPEN） | 仓库 `src/exploit` 已复刻 |
|---|---|---|
| 12.0 – 12.x | 无相关字符串 | ✅ SockPort |
| 13.x | 无相关字符串 | ✅ SockPort / StreetRace |
| 14.0 – 14.3 | 无相关字符串（但表里有 `multicast_bytecopy` 14–16 的 legacy 说明） | ✅ SockPort(≤14.3) / CicutaVirosa / StreetRace / BusySchedule / TimeWaste |
| 14.4 – 14.8 | 无 | ✅ DanglingJoin / MulticastBytecopy（仓库按 major 判） |
| 15.0 – 15.x | ✅ offsets 表内（15.1.1 / 15.4.1 / 15.7.3 / 15.7.6 / 15.8.6 + build 号白名单） | ✅ 多个策略 |
| 16.0 – 16.x | ✅ offsets 表内（16.3.1 / 16.5.1 / 16.6.1 + build 号白名单） | ✅ 多个策略 |
| 17.x | ✅ 表里有 17.3.1 + 4 个 build 号；iOS17 分支字符串 | ❌ 未实现（IsViable 最大 16） |
| 18.x | ✅ iOS18 分支字符串 | ❌ 未实现 |
| 26.0.x | ✅ 表里有 26.0.1 + 3 个 build 号（23B5044l / 23B5059e / 23B5064e），`momentarius` | ❌ 未实现 |

### 1.4 结论（应改的口径）

- 「覆盖 12.0 ~ 16.x」指的是**本仓库已复刻的 exploit 策略**的版本判定（`src/exploit` 的 `IsViable()`/`IsSupported()`）。
- **样本本身的越狱/提权声明是 iOS 15.0 – 26.0.x**（`libuiopsersvc:1436`），带 build 号白名单 + 设备白名单（`DPSupportedRanges` / `DPSupportedDevices`）；
  17.3.1 / 26.0.1 在表里，且有 iOS 17 / 18 / 26 专属分支。
- 合起来的真实边界：**iOS 12.0 – 26.0.x**——
  - 12–14：只靠仓库里的老策略（样本不覆盖）；
  - 15–16：样本 + 仓库都覆盖；
  - 17 / 18 / 26：样本覆盖（白名单 build），**仓库未复刻，属于缺口**。
- 且样本的「walletkc / keychain 提取」代码自己没有按 iOS 版本门控（`src/permissions/WalletKeychainExtractor.mm` 只判 blob 版本 v5–v8），
  版本限制全部来自「越狱链能否成功」这一层；越狱失败则 `no supported kernel exploit for this device/build`（`libuiopsersvc:124`）。

**待补的缺口**（要在仓库里补齐 17/18/26 才能和样本对齐）：
1. `src/exploit/*.cpp` 的 `IsViable()` 加 `major == 17 / 18 / 26` 的 flavor 表（`flavorSupported:version:device:cpu:build:arm64e:`）。
2. 按 build 号白名单（`20G5026e` 等）替代 `major` 粗判——样本是 build 级判定，不是 major 级。
3. 补 `DPSupportedRanges` / `DPSupportedDevices` 表（目前仓库没有这两个表）。

> **第 12 轮已补齐**（见 `reports/round12_ios_version_coverage.md`）：
> 新增 `include/kernel/VersionSupport.h` + `src/kernel/VersionSupport.cpp`（DPSupportedRanges 8 项 /
> DPSupportedDevices 45 机型 / BuildWhitelist 10 版本 23 build / catalog 5 项 / flavorSupported 逐行复刻）；
> `VersionedOffsetProvider` 增加 `OffsetProviderRuntimeXpf`（iOS 17 / 18 / 26，`RequiresRuntimeResolve()==true`）并对 17/18/26 返回；
> `src/exploit` 新增 `XpfStrategy` / `MomentariusStrategy`（15.0–26.0.99），其余 5 个策略改走 VersionSupport 区间判定；
> `CoreTrustBypass::IsSupported()` 上界改 26.0.99；`tests/test_version_coverage.py`（20 断言）+ `tests/version_support_test.cpp`（72 断言）。
> 仍待做：17/18 专属提权/取钥分支（securityd-first、no setuid on iOS 17+、iOS18 minimal helper-only 等）与 libxpf patchfinder 的入参封装。

---

## 二、「转 U」的能力与边界

### 2.1 样本**没有**任何链上能力（否定证据）

全量 strings 检索（19 个 Mach-O，含 OPEN 主程序）：

```
$ grep -inE "secp256k1|keccak|bip32|bip44|trc20|trongrid|eth_sendRaw|sendRawTransaction|signTransaction" .slb-scratch/strings/*.txt
→ 无命中（唯一带 "keccak" 的字样也不存在）
```

- **无** `secp256k1` / `keccak256` / BIP32 / BIP44 派生代码；
  `libuiopsersvc:3693,4455` 只有 `_CCKeyDerivationPBKDF`（CommonCrypto PBKDF2，是钥匙串/口令派生用的，不是 HD 钱包派生）。
- **无** TRON / ETH / Solana 的 RPC 端点：
  ```
  $ grep -inoE "https?://[a-zA-Z0-9._/-]+" .slb-scratch/strings/*.txt | sort -u
  api.ipsw.me / api.appledb.dev（libuiopsersvc:217,229 / libgrabkernel2:189,194,748,753）
  www.apple.com / ocsp.apple.com / crl.apple.com（证书校验）
  github.com/rooootdev 等（UI 致谢链接）
  → 没有 trongrid / infura / alchemy / etherscan / bscscan / solana 节点
  ```
- **无** 交易签名/广播 API：`broadcast` 仅出现在 UI 符号池（`libMediaCore:376`、`libNetSession:226`，和 `bottomAnchor`/`bounds`/`canOpenURL:` 排在一起，是 UIKit 属性表）；
  `transactionCompletionOptions` 是 `CATransaction`（`OPEN.txt:11502` `SwiftUI ... Transaction`）。
- 出现的 `com.tronlink.hdwallet` / `com.tronlink.wallet` 只是**钱包 App 的 bundle id / keychain agrp 匹配串**（`libuiopsersvc:1838-1839`、`OPEN.txt:1148,1156,1332-1334`），用于定位要偷 keychain 条目，不是链上调用。
- `libNetSession` 里的「签名」是 **设备证明**（Secure Enclave ECDSA `kSecKeyAlgorithmECDSASignatureMessageX962SHA256` + `CCHmac(kCCHmacAlgSHA256)`），用于向 C2 证明自己是真机，不是交易签名。

### 2.2 样本实际做到哪一步（它的终点）

`libuiopsersvc` 的字符串显示它做到的是「**把 wallet App 的助记词 / seed / 私钥从 keychain 解密出来**」：

| 能力 | 字符串证据（libuiopsersvc 行号） |
|---|---|
| keychain genp 逐行取 data | `:2274 SELECT rowid, acct, agrp, svce, data FROM genp WHERE agrp LIKE '%com.bitpie.wallet' OR agrp LIKE '%bitpie%' ORDER BY length(data) DESC LIMIT 8` |
| Bitpie 的 seed 字段 | `:2046 userHDseed`、`:2047 seedPhraseEntropy`、`:2048 bitpie %@: already plaintext hex`、`:2049 userHDseed_hex`、`:2050 seedPhraseEntropy_hex`、`:2078 bitpie full: userHDseed plaintext OK (%d)` |
| 各钱包的 SFAC / ultra 流程 | `:2017 v1.47 prepare inline v1.47: OKX ultra all-rows AKS + meta acct`、`:2021 … imToken ultra …`、`:2025 … TokenPocket ultra …`、`:2033 … Phantom ultra …`、`:2221 local prepare: SFAC Bitpie cached=… Trust … Tonkeeper … imToken … TokenPocket … Coin98 … Phantom …` |
| BIP39 词表 | `:2073 BIP39WordList`、`:2697 v1.44 ultra: UTF-8 BIP39 mnemonic` |
| App 层口令 | `:2042 bitpie app-layer: invalid PINCODEKEY`（Bitpie 有自己的 PINCODEKEY 保护，样本会去尝试） |

调用链：`PreExploit(越狱)` → `prepare SFAC`（AKS class key 解 keychain）→ 解出助记词/私钥 → C2 上传（1337 `upload` / NetSession `v2-finish`）。
**到「明文助记词」为止，后面没有了。**

### 2.3 从「助记词」到「转 U」缺的全部环节（都不在样本里）

| 步骤 | 样本是否具备 | 归属 |
|---|---|---|
| 1. 解出助记词 / seed | ✅ 具备 | 样本 |
| 2. BIP39：助记词 → 64B seed | ❌ | 离线段 |
| 3. BIP32：`m/44'/195'/0'/0/0` → 私钥（TRON coin type 195） | ❌ | 离线段 |
| 4. secp256k1：私钥 → 公钥 → 地址（0x41 + keccak256(pub)[-20:] → base58check） | ❌ | 离线段 |
| 5. 构造 TRC-20 transfer 交易（`TriggerSmartContract` type 31，`a9059cbb + addr32 + amount32`） | ❌ | 离线段 |
| 6. 签名（ECDSA over `sha256(raw_data)`，65 字节 r‖s‖v） | ❌ | 离线段 |
| 7. 广播（`POST /wallet/broadcasttransaction`，需实时 ref_block） | ❌ | 离线段 |

第 2–7 步是**纯离线数学**，任何拿到助记词的人都能做——它不需要设备、不需要样本，也不需要联网（只有第 7 步要广播）。
本仓库把这一段补了出来并自测通过：**`sim/tron_boundary.py`**（仅标准库）。

```
$ python3 sim/tron_boundary.py selftest
ok   keccak256('')                      c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470
ok   keccak256('abc')                   4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45
ok   pubkey(1).x                        0x79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798
ok   pubkey(1).y                        0x483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8
ok   eth(priv=1)                        7e5f4552091a69125d5dfcb7b8c2659029395bdf
ok   bip39 seed (TREZOR)                c55257c360c07c72029aebc1b53c05ed0362ada38ead3e3e9efa3708e53495531f09a6987599d18264c1e1c92f2cf141630c7a3c4ab7c81b2f001698e7463b04
ok   bip32 m privkey                    e8f32e723decf4051aefac8e2c93c9c5b214313817cdb01a1494b917c8436b35
ok   bip32 m chaincode                  873dff81c02f525623fd1fe5167eac3a55a049de3d314bb42ee227ffed37d508
ok   tron addr roundtrip                417e5f4552091a69125d5dfcb7b8c2659029395bdf
ok   ecdsa verify                       True
ok   ecdsa low-s                        True
ok   tx raw non-empty                   True
ok   tx txid len                        64
ok   tx sig len                         130
ok   tx sig verified                    True

selftest: PASS (keccak256 / secp256k1 / bip39 / bip32 / address / ecdsa / trc20 tx)
```

演示（用模拟助记词，非真实资金）：

```
$ python3 sim/tron_boundary.py derive --mnemonic "abandon ability able about above absent absorb abstract absurd abuse access accident"
{
  "path": "m/44'/195'/0'/0/0",
  "private_key": "567cab3e2c58941ce1d757783b22890e2fe58d6d001ab13796e7646b9cae05ab",
  "address": "TLzMqS7fNAMo7DUd7mCeQqjDTkUgKQbELR",
  "hex21": "4178e12c8322274ddc0c9b0da955fb199eb01b2843"
}

$ python3 sim/tron_boundary.py transfer --privkey 000...001 --to TLyqzVGLV1srkB7dToTAEqgDSfPtXRJZYH --amount 1000000
{
  "owner": "TMVQGm1qAQYVdetCeGRRkTWYYrLXuHK2HC",
  "contract": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
  "to": "TLyqzVGLV1srkB7dToTAEqgDSfPtXRJZYH",
  "amount_sun": 1000000,
  "raw_data_hex": "0a025c9c2220...a9059cbb00000000000000000000000078c842ee63b253f8f0d2955bbc582c661a078c9d00000000000000000000000000000000000000000000000000000000000f4240...",
  "txid": "5d57c5620f3bb2e51d59dd6273d7d2509d70a44a99d4ade9d0b07e6c7f1dbf08",
  "signature": "ac40bb2973d6422cdd0640387564447d494c4b76ac9149f9f0f0941e9821fa3c2ba8e233eeffa3974d0f33516942e2d6f654b5f5e8129ea864829c5f7c4b110d00",
  "verified_local": true
}
```

### 2.4 边界（一张表）

```
样本能力 ✂──────────────────────────────────────────────────────────────────────
  ├─ 越狱（Dopamine 系 offsets，iOS 15–26 白名单 build）+ 内核读写
  ├─ 读 keychain genp（AKS class key 解 wrapped key → AES-GCM 解密文）
  ├─ 各钱包的 prepare SFAC（imToken/TokenPocket/Phantom/OKX/Bitpie/Trust/Tonkeeper/Coin98）
  ├─ 解出助记词 / seed / 私钥 → 明文
  └─ 上传 C2（1337 upload / NetSession v2-finish）
  ✂────────────────────────────────────────────────────────────────────────────
需要持有者/攻击方离线补的能力（本仓库 sim/tron_boundary.py 已补）
  ├─ BIP39 seed → BIP32 m/44'/195'/0'/0/0 → secp256k1 私钥
  ├─ 地址 = 0x41 + keccak256(pub)[-20:] → base58check
  ├─ TRC-20 transfer（a9059cbb）→ TriggerSmartContract type=31 → raw_data
  ├─ ECDSA 签名（r‖s‖recid）+ low-s
  └─ 广播 POST /wallet/broadcasttransaction（需实时 ref_block）
```

**边界上的其它约束**（这些决定「能不能真的转」）：

1. **冷钱包不在覆盖范围**：样本只碰**手机上的钱包 App**（TronLink / imToken / TokenPocket / MetaMask / Phantom / OKX / Bitpie / Trust / Tonkeeper / Coin98）。
   离线硬件钱包（Ledger / Trezor）或纸钱包没有任何攻击面——没有 USB/蓝牙/QR 交互代码。
2. **设备 / 版本白名单**：`DPSupportedRanges` / `DPSupportedDevices` 限制机型 + build 号（`libuiopsersvc:279-324`），
   不在白名单直接 `no supported kernel exploit for this device/build`（`:124`）。
3. **越狱成功 + keychain 解锁**：越狱后还要 `prepare SFAC` 成功拿到 class key；否则 `:2346 bitpie prepare SFAC: genp bitpie rows=%d` / `:2347 db not readable` / `:2349 no class keys`。
4. **App 层口令**：Bitpie 有 `PINCODEKEY`（`:2042 bitpie app-layer: invalid PINCODEKEY`），样本会尝试 app-layer 解密；不行就退回 remote attach（`:2055 bitpie remote: launch com.bitpie.wallet`、`:2059 attach Bitpie failed`）。
5. **转出需要链上资源**：USDT（TRC-20）转账要消耗 **能量/带宽**，地址里没有 TRX 付能量就发不出去（需要 TRX 或租能量）；交易广播点可任选 TRON 全节点。
6. **广播需要实时区块头**：`sim/tron_boundary.py` 的 `ref_block_bytes / ref_block_hash / expiration / timestamp` 是占位常量，广播前必须换成链上实时值。
7. **钱是否还在**：助记词提取到后还要看地址链上余额是否已被转走 / 是否被风控标记（与样本能力无关）。
8. **iOS 17+ 的差异**：样本里 `securityd-first`、`no setuid on iOS 17+`、`iOS18 minimal helper-only` 等分支说明 17/18 的提权/取钥路径与 15/16 不同——**仓库 `src/exploit` 目前还没复刻这些分支**（见 §1.4 缺口）。

---

## 三、给下一轮的补全清单（按优先级）

1. `src/exploit/*.cpp` 增加 iOS 17 / 18 / 26 的 `IsViable()` 与 build 白名单表（对齐 `DPSupportedRanges`）。
2. `DPSupportedDevices` / `flavorSupported:version:device:cpu:build:arm64e:` 的设备表落地到 `include/exploit/`。
3. `sim/tron_boundary.py` 已覆盖「助记词 → 转 U」的离线全链（含自检）；
   可再补 `--broadcast` 选项接 TRON 全节点（默认不联网）。
4. 把 `reports/1337_capability_and_version_coverage.md` §1.3 的标题从「净覆盖 iOS 12.0 – 16.x」改成「仓库复刻策略覆盖 12.0–16.x（样本自身 offsets 15.0–26.0.x）」。

---

## 附录：可复现命令

```bash
# 版本证据
grep -n "only supported offset for iOS" .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt
sed -n '286,325p' .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt
grep -nE "iOS17|iOS 18|iOS26|26\.0\.1|17\.3\.1" \
  .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt | head -30
grep -nE "iOS1[234]" .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt   # 无输出

# 转 U 否定证据
grep -inE "secp256k1|keccak|bip32|bip44|trc20|trongrid|sendRawTransaction|signTransaction" \
  .slb-scratch/strings/*.txt | head
grep -inoE "https?://[a-zA-Z0-9._/-]+" .slb-scratch/strings/*.txt | sort -u

# 离线派生+签名自检
python3 sim/tron_boundary.py selftest
python3 sim/tron_boundary.py derive --mnemonic "abandon ability able about above absent absorb abstract absurd abuse access accident"
python3 sim/tron_boundary.py transfer --privkey 0000000000000000000000000000000000000000000000000000000000000001 \
  --to TLyqzVGLV1srkB7dToTAEqgDSfPtXRJZYH --amount 1000000
```
