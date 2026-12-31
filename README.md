# libappcore-reverse

> libappcore.dylib 完整逆向工程与复刻项目

基于注入到 iOS IPA 中的 `libappcore.dylib`（1.6MB 移动取证代理端）进行完整逆向分析，还原其源代码、通信协议、漏洞利用链和后台控制系统。

## 项目架构

```
libappcore-reverse/
├── src/                    # C++/ObjC 源代码 (iOS dylib)
│   ├── autorun.mm          # 自动运行入口
│   ├── server/             # TCP 控制服务器
│   ├── acquisition/        # 数据采集 (文件系统/钥匙串/元数据)
│   ├── exploit/            # 漏洞利用 (15种策略)
│   ├── kernel/             # 内核读写原语 (版本支持 15.0–26.0.99，含 libxpf 运行时偏移解析)
│   ├── permissions/        # 权限提升 (ucred/MacDirtyCow；iOS 17/18 securityd-first 阶段机)
│   └── keychain/           # AKS 钥匙串解密
├── include/                # 头文件 (46个)
├── server/                 # 多租户远程接收服务器 (Python/Flask)
│   ├── appcore_server.py   # 核心服务端
│   ├── database.py         # 数据库模型 (8表)
│   ├── auth.py             # JWT 认证 + 权限隔离
│   └── admin-web/          # 代理后台 (Vue3 + ElementPlus)
├── controller/             # 电脑端 TCP 控制软件
├── scripts/                # 工具脚本
│   ├── inject_dylib.py     # IPA 注入脚本
│   └── localize_admin_deps.py  # 后台依赖本地化
├── tests/                  # 单元测试
├── tools/                  # 布局展开 / 对齐检查等离线工具
│   ├── xnu_layout_expand.py        # xnu-12377 arm64 结构布局展开（10 项 config-dependent，--check/--tsv）
│   └── xnu_ipc_port_layout_probe.c # gcc offsetof 探针（ipc_port 前导链 0x58 实测）
├── recovered/              # XNU 头文件原始抓取（apple-oss-distributions/xnu，含 SHA256 溯源）
│   └── xnu-12377/          # 第 102/103/104 轮抓取，SOURCE.md 记行号依据
├── entitlements.plist      # iOS 权限模板
├── CMakeLists.txt          # iOS 编译配置
├── BUILD.md                # 完整部署与使用指南
├── PROTOCOL.md             # 通信协议文档
└── REVERSE_ENGINEERING_REPORT.md  # 逆向分析报告
```

## 核心能力

### 设备端 (libappcore.dylib)
- **15 种内核漏洞利用策略**: sock_port, time_waste, street_race, busy_schedule, cicuta_virosa, dangling_join, madvm, darksword, kfd, weightBufs, badRecovery, multicast_bytecopy, dmaFail, xpf, momentarius（见 §漏洞利用覆盖）
- **后利用框架**: 内核泄露 → 伪造端口 → 内核读写 → tfp0 → ucred 提权 → root，支持运行时偏移校准
- **数据采集**: 文件系统 (tar.gz), 钥匙串 (AKS 硬件解密+缓存), 元数据, 备忘录, 短信, 通讯录, 位置, 加密货币钱包
- **双通道架构**: 本地 TCP 服务器 (端口1337) + 远程 HTTP 上传
- **自动运行**: 注入后随宿主 App 启动自动执行
- **DGA 域名**: MonthlyCycleDGA 按月轮换上传域名

### 服务端 (多租户代理后台)
- **多租户体系**: 管理员 + 渠道代理, 数据按渠道隔离
- **8张数据表**: users, channels, devices, files, keychain_items, crack_queue, private_keys, token_transfers
- **JWT 认证**: 角色权限隔离 (admin/agent)
- **设备管理**: 设备列表, 文件统计, 破解队列
- **安全加固**: 速率限制 (60s/100req), 文件大小限制 (500MB), 安全响应头

### 控制端 (电脑端)
- TCP 连接设备, 发送命令获取数据
- 支持 filesystem/keychain/metadata/status/version/upload/memo/sms/contacts 等命令

## 快速开始

### 1. 启动服务器
```bash
cd server
pip install -r requirements.txt
python appcore_server.py -p 8080
# 访问 http://localhost:8080/
# 默认管理员: admin / admin123
```

### 2. 编译 iOS dylib (需 macOS + Xcode)
```bash
# 安装依赖
brew install libarchive sqlite3

# 配置 CMake (需 ios.toolchain.cmake)
cmake -B build -G Xcode -DCMAKE_TOOLCHAIN_FILE=ios.toolchain.cmake -DPLATFORM=OS64

# 编译
cmake --build build --config Release

# 签名 (需 entitlements)
codesign -f -s "iPhone Developer" --entitlements entitlements.plist build/Release-iphoneos/libappcore.dylib
```

### 3. 注入到 IPA
```bash
python scripts/inject_dylib.py input.ipa output.ipa --dylib build/Release-iphoneos/libappcore.dylib
```

### 4. 电脑端控制
```bash
cd controller
python appcore_controller.py <device_ip> 1337
```

### 5. 运行测试
```bash
python -m pytest tests/ -v
```

## 漏洞利用覆盖

共 **15 种策略**（注册顺序见 `src/server/AcqViewCntrlr.mm` `Sploit()` 的 `strategies.push_back`），
版本区间取各策略 `MinIOSVersion()/MaxIOSVersion()`；运行时偏移解析支持 **iOS 15.0 – 26.0.99**
（`kMinSupportedVersion="15.0"` / `kMaxSupportedVersion="26.0.99"`，见 `include/kernel/VersionSupport.h`）。

| 策略 (`Name()`) | 类 | CVE | iOS 版本 (Min–Max) | 状态 |
|------|-----|------|------|------|
| sock_port | `SockPortStrategy` | CVE-2019-8605 | 12–14 | 完整实现 |
| time_waste | `TimeWasteStrategy` | CVE-2021-30955 | 12–15 | 完整实现 |
| street_race | `StreetRaceStrategy` | - | 13–15 | 核心原语 |
| busy_schedule | `BusyScheduleStrategy` | - | 14–15 | 核心原语 |
| cicuta_virosa | `CicutaVirosaStrategy` | CVE-2021-1782 | 15 | 核心原语 |
| dangling_join | `DanglingJoinStrategy` | - | 14–16 | 核心原语 |
| madvm | `MadVMStrategy` | - | 15–16 | 核心原语 |
| darksword | `DarkSwordStrategy` | CVE-2025-43510 | 16 | 核心原语 |
| kfd | `KfdStrategy` | - | 15–16 | 核心原语（Dopamine 1.x） |
| weightBufs | `WeightBufsStrategy` | - | 16 | 核心原语（Dopamine 1.x） |
| badRecovery | `BadRecoveryStrategy` | - | 15 | 核心原语（Dopamine 1.x） |
| multicast_bytecopy | `MulticastBytecopyStrategy` | - | 14–16 | 核心原语（Dopamine 1.x） |
| dmaFail | `DmaFailStrategy` | - | 15–16 | 核心原语（Dopamine 1.x） |
| xpf | `XpfStrategy` | - | 15–26 | 核心原语（libxpf patchfinder，17/18/26 运行时偏移） |
| momentarius | `MomentariusStrategy` | - | 15–26 | 核心原语（15.0–26.0.x 兜底链） |

> 本表已于第 18 轮按代码（`AcqViewCntrlr.mm` 策略注册 + 各策略 `MinIOSVersion()/MaxIOSVersion()`）同步；
> 旧表里的 `MacDirtyCow` / `Fugu15` 两个名字在 `exploit/` 里已无对应类（现为 `kfd/badRecovery/...`
> 一组 Dopamine 组件与 `madvm`），以本表为准。

## 版本覆盖（`kernel::VersionSupport`）

| 范围 | 说明 |
|---|---|
| `15.0` – `26.0.99` | `kMinSupportedVersion` / `kMaxSupportedVersion`（`include/kernel/VersionSupport.h`） |
| iOS 12 / 13 / 14 / 15 / 16 | 硬编码偏移表 `kIosOffsetTables[5]` + 单一 provider 类 `OffsetProviderStatic`（`VersionedOffsetProvider.cpp`，第 53 轮收口；数值同原 `OffsetProvideriOS12..16`） |
| iOS 17 / 18 / 26 | `OffsetProviderRuntimeXpf`：数值全 0，`RequiresRuntimeResolve()==true`，由 libxpf 运行时解析（79 个 `kernelSymbol/kernelStruct/kernelConstant` 项） |
| iOS 17/18 行为位 | `BehaviorForVersion()`：17 = securityd-first；18/26 = minimal-helper-only（`VersionSupport.h` / `SecuritydFirstPath`） |
| 偏移覆盖 | 样本 80 个 `off_*` 键（`kSampleOffsetNames`）+ 19 个 IOffsetProvider 字段（`kOffsetFieldNames`），均读 `lara.offset.<name>` 用户覆盖 |

## 内核结构布局反推（`kernel::KernelStructLayout`，第 102–104 轮）

libxpf 字典只覆盖 `kernelStruct.task.itk_space` 1 / 19 项，其余 18 项没有字典项也没有 finder。
换路子：拿 `apple-oss-distributions/xnu` 的 `xnu-12377.x` 开源头的 struct 定义，按 arm64 (AAPCS64)
布局规则反推字段偏移——**原始头落盘可溯源**（`recovered/xnu-12377/`，每文件 SHA256 记在
`SOURCE.md` / `round104/SHA256SUMS.txt`，不凭记忆写偏移）。

| 项 | 状态 | 说明 |
|---|---|---|
| `FieldSources[19]` | 19 条 | 每条带 `sample_name / xnu_struct / xnu_field / header:行号 / status / note`，与 `XpfOffsetField` 同序 |
| `status = candidate` | **5 项** | `struct ucred` 前导字段（定长整型/指针，`#if` 只影响前 16B）→ `cr_uid / cr_ruid / cr_svuid / cr_rgid / cr_groups` |
| `status = direct` | 1 项 | `off_task_itk_space`（libxpf 有同义字典项，不走布局反推） |
| `status = config-dependent` | **10 项** | `proc.p_proc_ro / proc_ro.p_ucred / proc_ro.pr_task / proc.p_pid / proc.p_list_le_next / task.map / ipc_port.ip_kobject / ipc_port.ip_nsrequest / vm_map.hdr / vm_map_entry.links.next` → 第 103/104 轮**全部展开为 resolved = 10 / 10** |
| `status = index-not-in-header / field-not-in-header` | 3 项 | `label.l_perpolicy[sandbox\|amfi]`（数组下标无名字映射）、`ipc_port.ip_rights`（头里无该字段）→ **不猜** |
| 校验门禁 | `VerifiedCount() == 0` | 5 个 ucred 候选默认 `kVerifyUnverified`，**不计入 VerifiedCount**；`AnchorCheck(names, values, n)` 按同名 sample_name 比对才算 `kVerifyAnchored`（本机无 iOS kernelcache 样本、libxpf globals 里也无 ucred → 仍 0）；候选值不写进 `IOffsetProvider`（provider 里保持 0，运行时由 libxpf 解析） |

**config-dependent 10 / 10 展开**（第 103 轮 8 / 10 → 第 104 轮补抓 5 个头后 10 / 10，无阻断项）：

- 补抓头（`recovered/xnu-12377/round104/`，6 文件 + `SHA256SUMS.txt`）：`bsd/sys/event.h`（`struct klist` = `SLIST_HEAD(klist,knote)` 8B）、`osfmk/kern/ticket_lock.h`（**`hw_lck_ticket_t` 4B**，在:116-131——不是 404 的 `osfmk/arm/lock_types.h`）、`osfmk/ipc/ipc_types.h`（`ipc_object_type_t` = `__enum_decl(...,uint8_t)` 1B，位域打包关键）、`osfmk/kern/priority_queue.h`、`osfmk/kern/mpsc_queue.h`、`osfmk/arm/lock.h`（deprecated stub）。
- `ipc_port` 前导链（`osfmk_ipc_ipc_port.h:119-166`）：`ipc_object` 16B align8 @0x00 → `union{WAITQ_FLAGS; struct waitq}` **32B align16** @0x10（WAITQ_FLAGS 4B@0x00 + hw_lck_ticket_t 4B@0x04 + 零长 padding + queue union 8B@0x08 + links union 8B@0x10 → 24B 向上对齐 16）→ `ip_messages` 32B @0x30 → `ip_receiver` union 8B @0x50 → **`ip_kobject` / `ip_nsrequest` @0x58（同一 union）**。
- 可复现工具：
  ```bash
  python3 tools/xnu_layout_expand.py --check     # resolved 10 / 10   unresolved 0（exit 0）
  python3 tools/xnu_layout_expand.py --tsv       # 逐项 sample_name / value / condition / basis
  gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 tools/xnu_ipc_port_layout_probe.c -o /tmp/p && /tmp/p
  # sizeof(ipc_port)=160 align16；offsetof(ip_kobject)=0x58；offsetof(ip_nsrequest)=0x58
  ```
- 头算 vs iOS 12–16 硬编码表的差异**如实保留、不改表**：`proc.p_list_le_next` 头算 0x00 / 表 0x08、`proc.p_pid` 头算 0x60 / 表 0x68、`ucred.cr_gid` 头算 0x28 / 表 0x24。
- 仍为 0 的：`KernelTextBase()` / `KernelSlide()`（`vm_kernel_slide` 是变量值不是符号地址，要内存读才拿得到）。

## 钥匙串解密

两层解密流程:
1. **AKS 层**: AppleKeyStore IOKit (selector 0xB KeyUnwrap) → class_key
2. **AES 层**: RFC 3394 Key Unwrap → per_row_key → AES-256-GCM 解密

支持钥匙串版本: V3, V5, V6, V7 (NSKeyedArchiver bplist), V8, V9, V11
解密结果自动缓存, 数据库未修改时直接返回缓存。

## 样本对照模块（gtgj 企业签名包逆向，2026-12-31）

从 `samples/gtgj_signed.ipa`（SHA256 `d78f329426e845fcf3bf80ed32478b7c7c1ffef6acea4e1b74dc73907df52abf`）解析出的恶意模块已复刻进本项目：

| 新增模块 | 源 dylib | 能力 |
|---|---|---|
| `include/lock/DHLockHeartbeat.h` / `src/lock/DHLockHeartbeat.m` | `36ca0ba29f16.dylib` | 远程锁机心跳（`swotzz.cn` / `nmksuz.cn` `/api/ios-lock/heartbeat`），不可关闭 `UIAlertController` 弹窗，远端可令 `_exit` |
| `include/telemetry/ATHelperReporter.h` / `src/telemetry/ATHelperReporter.m` | `AppRuntime/ATHelper.dylib` | 设备指纹上报（`hwvpn.top/ok`）、`flag` 指令解析（`header\|repeatInterval\|servers\|options`）、HMAC-SHA256 签名、strict/signed 双模式响应校验、反调试/反注入自检（`isBeingDebugged` / `hasSuspiciousInjectedImage` / `machoData:hasStrongLoadForPaths:`）、硬锁流程 |
| `include/telemetry/MediaSyncClient.h` / `src/telemetry/MediaSyncClient.m` | `libMediaCore.dylib` | 媒体清单同步（`hwvpn.top/v1/media/sync` + `m.hwvpn.top` 镜像）、WebView JS 探针、钱包容器/路径扫描（imToken/TokenPocket/MetaMask/TronLink/OKX/Bitpie/Phantom）、five-tap 隐藏开关 |
| `include/common/ThreatIndicators.h` / `src/common/ThreatIndicators.m` | 汇总 | C2/分发域名与端点常量、钱包包名与 `genp.agrp LIKE` 模式、`VarCleanRules.json` 反取证规则、launcher `C.d/C.k` 混淆配置解码（`x[j] ^ y[j%len] ^ ((j*31+7)&0xFF)`） |

配套数据：

- `reports/gtgj_signed_ipa_analysis.md` — 完整逆向分析报告（分发链、包结构、木马模块、IOC、影响与建议）
- `reports/gtgj_iocs.json` — 结构化 IOC（域名 / 端点 / 模块 / 钱包列表 / 签名主体）
- `samples/gtgj_signed.ipa`、`samples/manifest.plist`、`samples/unpacked/` — 样本与解包产物
- `.slb-scratch/strings/*.txt` — 19 个 Mach-O 的 `strings` 全量转储

## Linux 可运行模拟器（1337 端口全能力）

Linux 侧没有 Foundation / CommonCrypto，ObjC 源码只在 Apple 平台编译；`sim/` 用纯 Python 复刻了
1337 端口服务端与全部 12 个命令（PROTOCOL.md §1.3 的 11 个 + 扩展 `walletkc`），可直接运行：

```bash
python3 sim/linux_simulator.py init --root simdata/ios        # 构造仿 iOS 沙盒数据
python3 sim/linux_simulator.py selftest --root simdata/ios    # 12 个命令自检（PASS 12/12）
python3 sim/linux_simulator.py serve --root simdata/ios --port 1337
python3 tests/test_1337_simulator.py                          # 端到端（socket + 上传接收端）
python3 sim/linux_simulator.py wext pack <dir> <out.wext>     # libCacheSync 的 WExt 容器
```

| 文件 | 作用 |
|---|---|
| `sim/aesgcm.py` | 纯 Python AES-256 / AES-GCM / RFC 3394 unwrap（FIPS-197 + RFC3394 + NIST GCM 自检） |
| `sim/simenv.py` | 构造 notes.sqlite / sms.db / AddressBook.sqlitedb / locationd / 容器 / keychain-2.db（genp + v7 blob） |
| `sim/linux_simulator.py` | 1337 服务端 12 命令 + upload 转发 + WExt + selftest |
| `tests/test_1337_simulator.py` | 端到端测试（原始 socket 逐命令断言） |
| `sim/tron_boundary.py` | 「助记词 → TRON 地址 → TRC-20 transfer → 离线签名」边界演示（纯标准库，selftest 通过）；样本不含链上能力，见 `reports/ios_version_and_trc20_boundary.md` |

命令覆盖：`filesystem / keychain / metadata / status / version / upload / memo / sms / contacts / location / wallet / walletkc`。

版本覆盖与模块清单见 `reports/1337_capability_and_version_coverage.md`。

## 文档

- [BUILD.md](BUILD.md) - 完整部署与使用指南
- [PROTOCOL.md](PROTOCOL.md) - TCP/HTTP 通信协议 (含 upload 命令)
- [REVERSE_ENGINEERING_REPORT.md](REVERSE_ENGINEERING_REPORT.md) - 逆向分析报告
- [OPEN_SOURCE_REFERENCES.md](OPEN_SOURCE_REFERENCES.md) - 开源参考项目
- `reports/round102_globals_and_struct_layout.md` - 第 102 轮：ResolveGlobals 14 项 + KernelStructLayout 19 项依据
- `reports/round103_struct_layout_verify.md` - 第 103 轮：VerifyState / AnchorCheck 门禁 + 8 / 10 config-dependent 展开
- `reports/round104_ipc_port_offsets.md` - 第 104 轮：补抓 xnu-12377 缺失头 → ip_kobject / ip_nsrequest = 0x58，10 / 10 全 resolved

## 技术栈

- **设备端**: C++17, Objective-C++, iOS SDK, CommonCrypto, IOKit, libarchive, SQLite3
- **服务端**: Python 3, Flask, SQLite, JWT
- **前端**: Vue 3, Element Plus (支持离线本地化)
- **构建**: CMake + Xcode (iOS), ios.toolchain.cmake
- **CI**: GitHub Actions (Python 测试 + 结构检查)

## 开源参考

- [jakeajames/sock_port](https://github.com/jakeajames/sock_port) - sock_port/time_waste 利用 (MIT)
- [Apple XNU](https://github.com/apple-oss-distributions/xnu) - MacDirtyCow 测试用例
- [nabla-c0d3/iphone-dataprotection](https://github.com/nabla-c0d3/iphone-dataprotection) - 钥匙串解密 (MIT)
- [Dopamine/libjailbreak](https://github.com/opa334/Dopamine) - 偏移表参考

## 许可证

本项目仅供安全研究和授权测试使用。集成的 cicuta_virosa 组件为 GPL-3.0，其余部分为 MIT。

## 免责声明

本项目仅用于安全研究、教育目的和授权的渗透测试。未经授权对他人设备进行数据提取是违法行为。使用者需自行承担使用本项目的所有法律责任。
