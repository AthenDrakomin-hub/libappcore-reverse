# libappcore-reverse 架构说明（简明版）

> 依据：仓库内 `README.md`、`CMakeLists.txt`、`PROTOCOL.md`、`REVERSE_ENGINEERING_REPORT.md` 与源码结构核对（118 commits，第 104 轮）。

## 1. 项目定位

`libappcore.dylib`（iOS arm64 Mach-O，1.6MB / 2940 符号 / 1779 函数）的**逆向记录 + 复刻工程**：
一个注入第三方 App 运行的 iOS 数据提取代理端，配套复刻了它的电脑端控制端、多租户接收服务端和 Linux 可运行模拟器。

产出四类东西：

| 类别 | 位置 |
|---|---|
| 逆向记录 | `REVERSE_ENGINEERING_REPORT.md`、`PROTOCOL.md`（977 行）、`reports/`（101 份轮次报告） |
| 设备端复刻源码 | `src/`（44 文件 / 18,271 行）+ `include/`（46 头文件 / 3,803 行），C++17 / Objective-C++ |
| 可运行侧 | `sim/`（Linux 模拟器）、`server/`（Flask 服务端）、`controller/`（控制端） |
| 验证材料 | `tests/`（69 脚本 / Linux 基线 6,027 checks + 本轮新增 78）、`tools/`、`recovered/`（xnu 头溯源） |

## 2. 目录结构

```
libappcore-reverse/
├── src/            # 设备端复刻（C++17 / ObjC++）
│   ├── autorun.mm          入口（constructor 自动启动）
│   ├── server/             AcqViewCntrlr.mm —— TCP 1337 控制服务器 + 策略注册
│   ├── exploit/            15 种内核漏洞利用策略（6 个 .cpp）
│   ├── kernel/             版本矩阵 / 偏移 provider / 结构布局 / XpfPatchfinder
│   ├── permissions/        ucred 提权 / MacDirtyCow / securityd-first 阶段机
│   ├── acquisition/        文件系统 tar.gz / 钥匙串 / 元数据
│   ├── keychain/           AKS 钥匙串解密（IOKit + RFC3394 + AES-256-GCM）
│   ├── upload/ alert/ mcm/ 上传 / 弹窗 / MCM 租约
│   ├── sample/             样本复刻的 10 个辅助模块
│   └── telemetry/ lock/ common/  样本恶意模块（上报 / 锁机 / IOC）
├── include/        # 与 src/ 对应的 46 个头文件
├── server/         # Python/Flask 多租户接收服务端（146 端点，9 张表）
│   └── mirage/     # 管理面 API 重建（spec/registry/special，146 端点规格）
├── controller/     # 电脑端 TCP 控制端（标准库单文件）
├── sim/            # Linux 纯 Python 模拟器（12 命令 + AES-GCM + simenv）
├── tools/          # xnu 布局展开、gcc 偏移探针、objc 索引/lint
├── tests/          # 69 个测试脚本 + 若干 C++ 探针
├── recovered/      # xnu-12377 原始头（55 件，含 SHA256）+ dylib class-dump 头
├── recon/          # 后台 JS chunk 与 API 端点抽取
├── samples/        # 样本 gtgj_signed.ipa 及解包产物
├── scripts/        # inject_dylib.py（IPA 注入）等
├── reports/        # 101 份轮次报告
└── PROTOCOL.md / REVERSE_ENGINEERING_REPORT.md / BUILD.md / OPEN_SOURCE_REFERENCES.md / CMakeLists.txt / entitlements.plist
```

## 3. 技术栈

- **设备端**：C++17、Objective-C++、iOS SDK（Foundation / UIKit / Security / IOKit / CoreFoundation）、CommonCrypto、libarchive、SQLite3；构建用 CMake + Xcode（`CMakeLists.txt` 非 Apple 平台直接 FATAL_ERROR），目标 iOS 14 起。
- **服务端**：Python 3 + Flask + SQLite + JWT；前端 `admin-web/`（Vue3 + Element Plus）。
- **控制端 / 模拟器 / 测试**：纯 Python 3 标准库（无 pytest 依赖，逐个 `python3 tests/test_*.py`）。
- **Linux 侧验证**：gcc 13 + `tools/xnu_ipc_port_layout_probe.c` 做 offsetof 交叉验证。
- **开源参考**：sock_port（MIT）、Apple XNU 头（布局依据）、iphone-dataprotection（MIT）、Dopamine/libjailbreak、cicuta_virosa（GPL-3.0）。

## 4. 核心模块

### 4.1 设备端复刻（src/ + include/）

**启动链**：`__attribute__((constructor)) libappcore_autorun()` → `_ac_schedule_acquisition()` → `libappcore_do_acquisition()` → 检查 `IOSDeviceInfo IsSupported` → `AcqViewCntrlr_ Sploit()` 跑利用 → `RunServer()` 起 1337 端口。三处「只执行一次」由 `ac_claim_once()` 收口。

**主控 `AcqViewCntrlr_`**：1337 端口的行协议服务器（逐字节读行 `AcqReadLine`），`Sploit()` 里按顺序 `strategies.push_back` 注册 15 个策略。

**15 种漏洞策略**（`src/exploit/`，状态为代码事实）：

| 分组 | 策略 | 形态 |
|---|---|---|
| 移植完整链 | `sock_port`(CVE-2019-8605)、`time_waste`(CVE-2021-30955) | 各 400+ 行实现 |
| 统一骨架 | street_race / busy_schedule / cicuta_virosa / dangling_join / madvm / darksword | 6 个 = `generic_kernel_leak` + `generic_port_spray` + `run_post_exploit` |
| DynLib 子类 | kfd / weightBufs / badRecovery / multicast_bytecopy / dmaFail / xpf / momentarius | 7 个 = `dlopen` → `ensureSymbols` → `dlsym` 调入口 |

`IsViable()` 只做版本范围 + framework 存在性判断。

**内核层（kernel/）**：
- `VersionSupport`：支持区间 iOS 15.0–26.0.99（另有 12–16 硬编码偏移表）。
- `VersionedOffsetProvider`：iOS 12–16 走 `OffsetProviderStatic`（`kIosOffsetTables[5]`）；17/18/26 走 `OffsetProviderRuntimeXpf`（数值全 0，`RequiresRuntimeResolve()==true`，靠 libxpf 运行时解析）。
- `KernelStructLayout`：用 xnu-12377 开源 struct 头按 AAPCS64 反推 19 项偏移依据（5 candidate / 1 direct / 10 config-dependent 已展开 10/10 / 3 不猜）；`VerifyState` 四态 + `AnchorCheck` 门禁，**`VerifiedCount() == 0`**。
- `KernelStructAccessor` / `SampleStructGroups` / `UserOffsetStore`：19 个 provider 字段 + 80 项样本 `off_*` 偏移的统一消费入口，支持 `lara.offset.<name>` 用户覆盖。
- `IKernelMemory` 抽象 → `RealDeviceKernelMemory` / `CustomRWRealDeviceKernelMemory`。

**提权层（permissions/）**：`KernelUcredStealer`（改写 ucred）、`MacDirtyCowPatcher`、`SecuritydFirstPath`（iOS 17/18 阶段机）、`WalletKeychainExtractor`。

**采集层（acquisition/ + keychain/）**：`FilesystemServer`（tar.gz）、`KeychainServer` + `AgentKeyUnwrapper`（AKS IOKit → RFC3394 unwrap → AES-256-GCM）、`MetadataServer`、`DataCollector`（定向收集编排）。

### 4.2 两条数据通道

```
设备端
 ├─ 本地模式：TCP 1337 行协议 ←→ controller/appcore_controller.py
 │     命令：filesystem / keychain / metadata / status / version / upload
 │             + memo / sms / contacts / location / wallet / walletkc（模拟器侧 12 个）
 └─ 远程模式：HTTP POST /upload/<type>（SimpleUploader）
       → server/appcore_server.py（Flask，多租户，JWT，SQLite 8 表，146 端点）
       → admin-web 后台（管理员全量 / 代理按渠道隔离）
```

协议细节见 `PROTOCOL.md`（§1 本地 TCP、§2 HTTP 上传、§3 DataCollector、§4 设备标识）。

### 4.3 服务端 / 控制端 / 模拟器

- **server/**：`appcore_server.py`（709 行核心 API，20 条路由含 `/api/health`）、`database.py`（9 张表）、`auth.py`（JWT）、`crack_worker.py`（破解队列执行器：消费 `crack_queue` → 抽助记词/私钥 → 写 `private_keys`）、`mirage/`（管理面 146 端点规格重建，registry 统一注册 + role 鉴权）。
- **controller/**：单文件标准库客户端，13 个子命令覆盖设备端 12 条命令 + `full`，发命令、收并落盘 tar.gz / XML / JSON / vCard。
- **sim/**：Linux 上复刻 1337 服务端行为，`selftest` 12/12；`aesgcm.py` 纯标准库实现 AES-256/GCM/RFC3394；`simenv.py` 造 notes/sms/AddressBook/keychain 数据；`tron_boundary.py` 只演示到助记词→地址→离线签名边界（样本无链上能力）。
- **sample 模块**：从 `samples/gtgj_signed.ipa` 复刻的 `DHLockHeartbeat`（远程锁机）、`ATHelperReporter`（指纹上报）、`MediaSyncClient`（媒体同步 + 钱包扫描）、`ThreatIndicators`（IOC 常量）。

## 5. 当前完成度与边界（事实）

| 能做且已实测 | 不能做（本机无 Xcode / iOS SDK / 设备 / kernelcache） |
|---|---|
| sim selftest 12/12、69 脚本（Linux 基线 6,027 checks 0 fails + 本轮 78 checks） | 设备端 18k 行源码**从未编译或运行过** |
| 服务端 146/146 端点对拍 | `KernelStructLayout::VerifiedCount() == 0`，无真机锚点 |
| `xnu_layout_expand.py --check` 10/10 resolved | iOS 17/18/26 偏移全 0，libxpf 字典只覆盖 19 项中 1 项 |
| gcc offsetof 探针（`ipc_port` =160，`ip_kobject`=0x58） | 13/15 策略只是「框架 + 集成点」 |
| — | 3 处头算 vs 硬编码表冲突未裁决（`proc.p_list_le_next`、`proc.p_pid`、`ucred.cr_gid`） |
| — | `KernelTextBase()` / `KernelSlide()` 恒 0（需内存读） |

## 6. 一句话总结

一个「逆向产物 + 复刻源码 + 可运行验证面」三层齐全的 iOS 数据提取代理端项目：设备端是 18k 行的 ObjC++/C++ 复刻（只做过静态对拍），真正跑得起来的验证面在 Linux 侧（Python 模拟器 + 69 个测试 + Flask 服务端 146 端点对拍）；服务端侧的控制端 13 子命令 / 破解执行器 `crack_worker.py` / `/api/health` 已在第 105 轮补齐，缺口清单见 `docs/COMPLETENESS.md`。
