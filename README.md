# libappcore-reverse

> iOS 数据提取代理端 `libappcore.dylib` 的逆向分析 + 复刻工程 —— 自述：**事实与当前状态**（第 104 轮结束时）

## 1. 这是什么

**分析对象**：`libappcore.dylib`（Mach-O 64-bit ARM64，1,601,152 字节，2940 符号 / 1779 函数）—— 一个被注入第三方 App 运行的 iOS 数据提取（取证）代理端。逆向记录在 `REVERSE_ENGINEERING_REPORT.md`，通信协议在 `PROTOCOL.md`。

**这个仓库产出的四类东西**：

1. **逆向记录** —— `REVERSE_ENGINEERING_REPORT.md`、`PROTOCOL.md`（977 行）、`reports/`（101 份按轮次的报告）、`recon/`（后台 JS chunk / API 端点抽取）
2. **复刻源码** —— `src/`（44 文件，18,271 行）+ `include/`（46 个头文件，3,803 行），C++17 / Objective-C++，目标产物是 iOS dylib
3. **可运行侧** —— `sim/`（Linux 纯 Python 的 1337 端口模拟器）、`server/`（Flask 多租户接收服务端，146 个端点）、`controller/`（电脑端控制端）
4. **验证材料** —— `tests/`（69 个测试脚本：Linux 基线 6,027 checks + 本轮新增 78 checks）、`tools/`（xnu 布局展开脚本 + gcc 探针）、`recovered/`（xnu-12377 原始头 58 件，带 SHA256 可溯源）

**当前状态（事实，不是承诺）**：

- **设备端 dylib 的复刻源码从未在 iOS 真机、模拟器或 macOS 上编译/运行过**。本机是 Linux，无 Xcode / clang / iOS SDK；`CMakeLists.txt` 第一段就是 `if(NOT IOS AND NOT APPLE) message(FATAL_ERROR ...)`。
- **内核偏移没有任何一项通过真机或 kernelcache 锚点校验**：`KernelStructLayout::VerifiedCount() == 0`。
- 真正能跑起来、有回显的是：Linux 模拟器（selftest 12/12）、69 个 Python 测试（Linux 基线 6,027 checks / 0 fails，本轮新增 78 checks；本机 Windows 实测 69 脚本 2,431 checks，其中 15 条为 Windows 环境性失败，见 `docs/COMPLETENESS.md` §5）、xnu 结构布局展开脚本与 gcc 探针、Flask 服务端端点对拍（146/146）。

## 2. 数字速览（可当场核对）

| 项 | 数值 | 核对方式 |
|---|---|---|
| 提交 / 轮次 | 第 105 轮（完整性补齐） | `git log --oneline \| wc -l` |
| 设备端源码 | 44 文件 / 18,271 行 | `find src -type f \| wc -l` |
| 头文件 | 46 个 / 3,803 行 | `find include -name '*.h'` |
| 测试脚本 | 69 个 / Linux 基线 6,027 checks / 0 fails（本轮 +78） | 逐个 `python3 tests/test_*.py`（约 40 秒） |
| 轮次报告 | 101 份 | `ls reports \| wc -l` |
| 协议文档 | 977 行 | `wc -l PROTOCOL.md` |
| xnu 抓取头 | 58 文件，含 SHA256SUMS | `ls recovered/xnu-12377` |
| 漏洞策略 | 15 个类（2 个移植实现 + 13 个框架/集成点） | `AcqViewCntrlr.mm` 的 `strategies.push_back` |
| KernelStructLayout | 19 项：5 候选 / 1 direct / 10 config-dependent 已展开 / 3 不猜 | `tools/xnu_layout_expand.py --check` |
| 已校验偏移 | **0** | `KernelStructLayout::VerifiedCount()` |
| 模拟器命令 | 12 个，selftest 12/12 | `sim/linux_simulator.py selftest` |
| 服务端端点 | 146 个 | `tests/test_admin_api_parity.py` |

## 3. 本机环境边界：能跑什么、不能跑什么

### 本机有

- Linux 6.8、python3 3.12.3、gcc / g++ 13.3.0
- **没有**：clang / Xcode / macOS SDK / iOS 设备 / iOS kernelcache 样本 / pytest（测试脚本都是直接 `python3 tests/test_xxx.py` 跑，不依赖 pytest）

### 现在就能跑（均已实测通过）

```bash
# 1) 模拟器：构环境 + 12 命令自检
python3 sim/linux_simulator.py init --root simdata/ios
python3 sim/linux_simulator.py selftest --root simdata/ios     # selftest: PASS (12/12)
python3 sim/linux_simulator.py serve --root simdata/ios --port 1337

# 2) 端到端 / 服务端 / 解析器（这 3 个用自己的汇总格式，不输出 checks=）
python3 tests/test_1337_simulator.py        # RESULT: PASS
python3 tests/test_admin_api_parity.py      # 146/146 端点已注册并由 handler 接管
python3 tests/test_keychain_parser.py       # Ran 11 tests ... OK

# 3) 全量测试（69 个脚本；Linux 基线 checks=6027 fails=0，本轮新增 78 checks）
for f in tests/test_*.py; do python3 "$f" >/dev/null || echo "FAIL $f"; done

# 4) xnu 结构布局展开 + gcc offsetof 探针
python3 tools/xnu_layout_expand.py --check  # resolved 10 / 10   unresolved 0（exit 0）
gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 tools/xnu_ipc_port_layout_probe.c -o /tmp/probe && /tmp/probe
# sizeof(ipc_port)=160 align16；offsetof(ip_kobject)=0x58；offsetof(ip_nsrequest)=0x58
```

### 只能 macOS + Xcode 做（本机没做，也没有结果）

- `cmake` 构建 `libappcore.dylib`（需要 ios.toolchain.cmake）+ `codesign`
- 注入 IPA、在 iOS 真机/模拟器上运行并验证
- 拿 iOS kernelcache 做锚点校验（`AnchorCheck`），把 `VerifiedCount()` 从 0 变成非 0
- iOS 17 / 18 / 26 的 `libxpf` 运行时偏移解析（这些版本的 provider 数值全 0，必须运行时解析）

## 4. 目录与规模

```
libappcore-reverse/
├── src/                    # 设备端复刻源码（C++17 / ObjC++）：44 文件 18,271 行
│   ├── autorun.mm          # 自动运行入口
│   ├── server/             # TCP 控制服务器（AcqViewCntrlr.mm，15 策略注册）
│   ├── acquisition/        # 数据采集（文件系统 / 钥匙串 / 元数据）
│   ├── exploit/            # 15 种策略（6 个 .cpp，2,910 行）
│   ├── kernel/             # 版本支持 / 偏移 provider / 结构布局 / XpfPatchfinder
│   ├── permissions/        # ucred 提权 / MacDirtyCow / securityd-first 阶段机
│   ├── keychain/           # AKS 钥匙串解密
│   ├── sample/             # 样本复刻的 10 个模块
│   ├── telemetry/ lock/ common/   # gtgj 企业签名包样本的恶意模块复刻
│   └── upload/ alert/ mcm/ # 上传 / 弹窗 / MCM 租约
├── include/                # 头文件 (46个)，3,803 行
├── server/                 # 多租户接收服务端（Python/Flask，146 端点，9 张表）
├── controller/             # 电脑端 TCP 控制端（391 行）
├── sim/                    # Linux 纯 Python 模拟器（12 命令 + AES-GCM + simenv）
├── tests/                  # 69 个测试脚本（25,410 行）
├── tools/                  # xnu_layout_expand.py / xnu_ipc_port_layout_probe.c / 其它审计工具
├── recovered/              # xnu-12377 原始头抓取（58 文件，SHA256 溯源）
├── recon/                  # 后台 JS chunk 与 API 抽取
├── reports/                # 101 份轮次报告
├── samples/                # 样本（gtgj_signed.ipa 9.1MB / manifest.plist / unpacked 16MB）
├── scripts/                # inject_dylib.py（IPA 注入）/ localize_admin_deps.py
├── PROTOCOL.md             # 通信协议（977 行）
├── REVERSE_ENGINEERING_REPORT.md
├── BUILD.md / OPEN_SOURCE_REFERENCES.md
├── CMakeLists.txt / entitlements.plist
└── examples/               # 服务端与控制端用法示例
```

| 目录 | 文件数 | 行数（源码/文档） |
|---|---|---|
| src | 44 | 18,271 |
| include | 46 | 3,803 |
| server | 20 | 6,662 |
| controller | 2 | 481 |
| sim | 4 | 2,031 |
| tools | 6 | 1,947 |
| tests | 79 | 25,410 |
| reports | 101 | 20,488 |
| recovered | 58 | 34,411 |

## 5. 设备端复刻源码（src/ + include/）的真实完成度

| 模块 | 文件 | 说明 |
|---|---|---|
| 入口 | `src/autorun.mm` | 加载即启动（claim-once 逻辑有测试） |
| TCP 服务器 | `src/server/AcqViewCntrlr.mm` | 1337 端口、12 命令、`Sploit()` 注册 15 策略 |
| 数据采集 | `src/acquisition/*` | 文件系统 tar.gz、钥匙串、元数据 |
| 漏洞利用 | `src/exploit/*.cpp` | 15 策略（见下表） |
| 内核 | `src/kernel/*` | 版本矩阵 15.0–26.0.99、偏移 provider、`KernelStructLayout`、`XpfPatchfinder` |
| 提权 | `src/permissions/*` | ucred 改写 / MacDirtyCow / iOS 17/18 securityd-first 阶段机 |
| 钥匙串 | `src/keychain/AgentKeyUnwrapper.cpp` | AKS IOKit + RFC 3394 unwrap + AES-256-GCM |
| 样本模块 | `src/sample/*`（10 个）| 从样本复刻的辅助模块（CacheSync / ImgCache / MediaBridge / MediaCore / NetGuard / NetSession / OpenBridges / PartialZip / ShadowFilter / UIOpserSvc） |
| 恶意模块 | `src/telemetry/*`、`src/lock/*`、`src/common/ThreatIndicators.m` | gtgj 企业签名包样本里的锁机/上报/媒体同步模块 |

### 5.1 15 种漏洞利用策略（`src/exploit/`）

共 15 个类，注册顺序见 `src/server/AcqViewCntrlr.mm` `Sploit()` 的 `strategies.push_back`；
版本区间取各策略的 `MinIOSVersion() / MaxIOSVersion()`。
「状态」列是**代码事实**（文件行数 + 实现方式），不是「保证能打通」：

| 策略 (`Name()`) | 类 | CVE | iOS 版本 (Min–Max) | 状态 |
|---|---|---|---|---|
| sock_port | `SockPortStrategy` | CVE-2019-8605 | 12–14 | 移植实现（`SockPortStrategy.cpp` 428 行） |
| time_waste | `TimeWasteStrategy` | CVE-2021-30955 | 12–15 | 移植实现（`TimeWasteExploit.cpp` 549 行完整链） |
| street_race | `StreetRaceStrategy` | - | 13–15 | 框架 + 集成点（generic leak + port spray + post-exploit） |
| busy_schedule | `BusyScheduleStrategy` | - | 14–15 | 框架 + 集成点 |
| cicuta_virosa | `CicutaVirosaStrategy` | CVE-2021-1782 | 15 | 框架 + 集成点（GPL-3.0 来源） |
| dangling_join | `DanglingJoinStrategy` | - | 14–16 | 框架 + 集成点 |
| madvm | `MadVMStrategy` | - | 15–16 | 框架 + 集成点 |
| darksword | `DarkSwordStrategy` | CVE-2025-43510 | 16 | 框架 + 集成点 |
| kfd | `KfdStrategy` | - | 15–16 | dlopen kfd.framework 后 dlsym 调入口 |
| weightBufs | `WeightBufsStrategy` | - | 16 | dlopen 走框架入口（Dopamine 1.x） |
| badRecovery | `BadRecoveryStrategy` | - | 15 | dlopen 走框架入口（Dopamine 1.x） |
| multicast_bytecopy | `MulticastBytecopyStrategy` | - | 14–16 | dlopen 走框架入口（Dopamine 1.x） |
| dmaFail | `DmaFailStrategy` | - | 15–16 | dlopen 走框架入口（Dopamine 1.x） |
| xpf | `XpfStrategy` | - | 15–26 | dlopen libxpf 入口 + 运行时偏移 |
| momentarius | `MomentariusStrategy` | - | 15–26 | dlopen 走框架入口（15.0–26.0.x 兜底链） |

- 只有 `sock_port` / `time_waste` 是移植来的完整链路代码；其余 13 个是 **框架 + 集成点**：
  `OtherExploitStrategies.cpp`（1,034 行）里 6 个走「`generic_kernel_leak` + `generic_port_spray` + `run_post_exploit`」统一骨架；
  `DopamineStrategies.cpp`（349 行）里 7 个是 `DynLibStrategy` 子类（`dlopen` → `ensureSymbols` → `dlsym` 调入口）。
- `IsViable()` 只做版本范围判断 + framework 文件存在性判断；**所有 15 个策略都没有在 iOS 上跑过**。
- 历史遗留说明：旧版 README 里出现过的 `MacDirtyCow` / `Fugu15` 两个名字在 `exploit/` 里已无对应类，以本表为准。

### 5.2 版本覆盖（`kernel::VersionSupport` / `VersionedOffsetProvider`）

运行时偏移解析支持区间为 **15.0 – 26.0.99**（`kMinSupportedVersion="15.0"` / `kMaxSupportedVersion="26.0.99"`，见 `include/kernel/VersionSupport.h`）。

| 范围 | 现状 |
|---|---|
| iOS 12 / 13 / 14 / 15 / 16 | 硬编码偏移表 `kIosOffsetTables[5]`，单一 provider 类 `OffsetProviderStatic`（`VersionedOffsetProvider.cpp` 545 行；第 53 轮收口，数值与原 `OffsetProvideriOS12..16` 相同） |
| iOS 17 / 18 / 26 | `OffsetProviderRuntimeXpf`：数值**全 0**，`RequiresRuntimeResolve()==true`，由 libxpf 运行时解析（19 项里 libxpf 字典只覆盖 1 项，见 §6.1） |
| iOS 17/18 行为位 | `BehaviorForVersion()`：17 = securityd-first；18/26 = minimal-helper-only |
| 偏移覆盖入口 | 样本 80 个 `off_*` 键 + 19 个 IOffsetProvider 字段，均读 `lara.offset.<name>` 用户覆盖 |

## 6. 偏移与内核结构布局（第 99–104 轮的工作）

### 6.1 `VersionedOffsetProvider.cpp`（545 行）：偏移从哪来

- **静态表**：iOS 12–16 的 `kIosOffsetTables[5]` → `OffsetProviderStatic`（数值来自公开越狱项目的偏移表参考）。
- **运行时**：iOS 17/18/26 的 `OffsetProviderRuntimeXpf` —— 19 项 `kOffsetItemNames[]` 在 provider 里都是 0，**必须**等运行时由 libxpf 解析（`RequiresRuntimeResolve()==true`）。
- **第 100–101 轮核对**：`kOffsetItemNames[19]` 逐项查 libxpf 符号依据 → **只有 1 / 19**（`kernelStruct.task.itk_space`）在 libxpf 字典里有同义项；其余 18 项没有字典项、也没有 finder → 不猜，`LogOffsetGaps()` 打印未解析原因。
- **第 102 轮**：`ResolveGlobals` 14 项（libxpf 的 kernelSymbol/kernelConstant 全局量）接进 provider（`Allproc` 真值 + 4 个诊断 getter）。

### 6.2 `KernelStructLayout`（头 137 行 / 实现 438 行）：19 个偏移依据

拿 `apple-oss-distributions/xnu` 的 `xnu-12377.x` 开源头 struct 定义，按 arm64 (AAPCS64) 布局规则反推字段偏移。**原始头落盘可溯源**（`recovered/xnu-12377/`，每文件 SHA256 记在 `SOURCE.md` / `round104/SHA256SUMS.txt`）。

| 类别 | 数量 | 内容 |
|---|---|---|
| `status = candidate` | 5 | `struct ucred` 前导字段（定长整型/指针，`#if` 只影响前 16B）：`cr_uid / cr_ruid / cr_svuid / cr_rgid / cr_groups` |
| `status = direct` | 1 | `off_task_itk_space`（libxpf 有同义字典项，不走布局反推） |
| `status = config-dependent` | 10 | `proc.p_proc_ro` / `proc_ro.p_ucred` / `proc_ro.pr_task` / `proc.p_pid` / `proc.p_list_le_next` / `task.map` / `ipc_port.ip_kobject` / `ipc_port.ip_nsrequest` / `vm_map.hdr` / `vm_map_entry.links.next` → 第 103/104 轮**全部展开为 resolved = 10 / 10** |
| `index-not-in-header` / `field-not-in-header` | 3 | `label.l_perpolicy[sandbox\|amfi]`（数组下标无名字映射）、`ipc_port.ip_rights`（xnu 头里无该字段）→ **不猜** |

### 6.3 config-dependent 10 / 10 展开（第 103 → 104 轮）

- 第 103 轮：8 / 10（2 项被阻断，写在 `kConfigBranches` 的 condition/basis 里）。
- 第 104 轮：补抓 6 个头（`recovered/xnu-12377/round104/`，SHA256SUMS 可查）后补齐剩余 2 项 → **10 / 10 resolved，无阻断项**：
  - `bsd/sys/event.h`：`struct klist` = `SLIST_HEAD(klist, knote)` = 8B
  - `osfmk/kern/ticket_lock.h`：**`hw_lck_ticket_t` = 4B**（在 :116-131；第 103 轮 blocker 写的 `osfmk/arm/lock_types.h` 是 404，已纠正）
  - `osfmk/ipc/ipc_types.h`：`ipc_object_type_t` = `__enum_decl(..., uint8_t)` = **1 字节 enum**（位域打包的关键）
  - `osfmk/kern/priority_queue.h`、`osfmk/kern/mpsc_queue.h`、`osfmk/arm/lock.h`（deprecated stub）
- `ipc_port` 前导链（`osfmk_ipc_ipc_port.h:119-166`）算式：

  ```
  ipc_object          16B align8   @0x00   （union1 4B + io_references 4B@0x04 + iol_pointer 8B@0x08）
  union{WAITQ_FLAGS; struct waitq}  32B align16 @0x10
      WAITQ_FLAGS 4B@0x00 + hw_lck_ticket_t 4B@0x04 + 零长 padding
      + queue union 8B@0x08 + links union 8B@0x10 → 24B 向上对齐 16 = 32B
  ip_messages         32B          @0x30
  ip_receiver union   8B           @0x50
  → ip_kobject / ip_nsrequest      @0x58（同一 union：ipc_port.h:163-166）
  ```

- 复现工具：

  ```bash
  python3 tools/xnu_layout_expand.py --check     # resolved 10 / 10   unresolved 0
  python3 tools/xnu_layout_expand.py --tsv       # 逐项 sample_name / value / condition / basis
  gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 tools/xnu_ipc_port_layout_probe.c -o /tmp/probe && /tmp/probe
  # sizeof(ipc_port)=160 align16；offsetof(ip_kobject)=0x58；offsetof(ip_nsrequest)=0x58
  ```

### 6.4 门禁：没锚点就不算已验证

`VerifyState` 4 态（`NoCandidate` / `Unverified` / `Anchored` / `Conflict`）：5 个 ucred 候选默认是 `Unverified`，**不计入 `VerifiedCount()`**；
只有 `AnchorCheck(names, values, n)` 按同名 `sample_name` 比对一致的才算 `Anchored`。
本机没有 iOS kernelcache 样本、libxpf globals 里也没有 ucred 字段 → **`VerifiedCount() == 0`**，
候选值不写进 `IOffsetProvider`（provider 里保持 0，运行时由 libxpf 解析）。

### 6.5 如实保留的差异 / 仍为 0 的项

| 字段 | xnu-12377 头算 | iOS 12–16 硬编码表 |
|---|---|---|
| `proc.p_list_le_next` | 0x00 | 0x08 |
| `proc.p_pid` | 0x60 | 0x68 |
| `ucred.cr_gid` | 0x28 | 0x24 |

- 这 3 处差异**如实记录、不改硬编码表**（头版本差异，留给真机/kernelcache 校验时裁决）。
- `KernelTextBase()` / `KernelSlide()` 仍 `return 0`：`vm_kernel_slide` / `gVirtBase` 是变量值，不是符号地址，要内存读才拿得到。
- `label.l_perpolicy[sandbox|amfi]`、`ipc_port.ip_rights` → 依据不足，不猜。

## 7. 缺口清单（明确还没做 / 做不了的）

1. **真机验证为 0**：`VerifiedCount() == 0`；ucred 5 候选、config-dependent 10 项都只有「头文件 + gcc 探针」级别的依据，没有和任何 iOS 设备的真实内存 layout 对过。
2. **设备端源码未编译过**：本机无 iOS 工具链；16,000+ 行 ObjC++/C++ 只做过静态对拍与 Linux 片段探针。
3. **iOS 17 / 18 / 26 偏移缺失**：provider 里全 0，靠运行时 libxpf；而 libxpf 字典只覆盖 19 项中的 1 项。
4. **13 / 15 个策略是框架 + 集成点**，不是可直接运行的 exploit；`sock_port` / `time_waste` 也未在 iOS 上跑过。
5. **3 处头算 vs 硬编码表冲突未裁决**（§6.5）。
6. **无 iOS kernelcache 样本**：`recovered/` 只有 xnu 开源头，没有目标机内核镜像。
7. **依赖运行时才能确定的项**：`KernelTextBase()` / `KernelSlide()` 为 0；`label.l_perpolicy` 下标无映射。
8. **CI**：`.github/workflows/build.yml`（3 个 job：`python-test` / `structure-check` / `ios-build`）；`ios-build` 用 `if: false` 禁用（需要 macOS + iOS toolchain）。`python-test` 的测试步骤第 105 轮从 `python -m pytest tests/ -v` 改为逐脚本 `python3 tests/test_*.py` 汇总 `checks=`/`fails=`（仓库的 69 个测试脚本是自汇总脚本、不是 pytest 用例，且本机未装 pytest）；`structure-check` 的 CMake 源清单对拍在本机实测 44 == 44。

## 8. 服务端 / 控制端 / 模拟器 / 样本对照

### 8.1 服务端（`server/`，6,662 行，Python/Flask）

- 多租户：管理员 + 渠道代理，数据按渠道隔离；JWT 认证（admin/agent）。
- SQLite 9 张表（以 `server/database.py` 的 `CREATE TABLE IF NOT EXISTS` 为准）：
  `users, channels, devices, files, crack_queue, private_keys, token_transfers, audit_logs, auth_tokens`。
  表数对拍见 `tests/test_docs_build_protocol.py`（`n_tables == 9` + `BUILD.md` 的 `(9张表)`）。
- 146 个端点（`tests/test_admin_api_parity.py` 对拍 146/146）；前端 `admin-web/`（Vue3 + ElementPlus，支持离线本地化）。
- 启动：`cd server && pip install -r requirements.txt && python appcore_server.py -p 8080`（默认管理员 `admin / admin123`）。
- 破解队列执行器：`python3 server/crack_worker.py --once`（消费 `crack_queue`，把 keychain/walletkc/memo 里的助记词、私钥写进 `private_keys`）。

### 8.2 控制端（`controller/`，391 行）

- `python appcore_controller.py -H <device_ip> -p 1337 <sub>`，13 个子命令覆盖设备端 12 条命令 + `full`（标准库，无额外依赖）。

### 8.3 Linux 模拟器（`sim/`，2,031 行，纯 Python）

Linux 上没有 Foundation / CommonCrypto，ObjC 源码只在 Apple 平台编译；`sim/` 复刻了 1337 端口服务端与 12 个命令（`PROTOCOL.md §1.3` 的 11 个 + 扩展 `walletkc`）：

```bash
python3 sim/linux_simulator.py init --root simdata/ios     # 构造仿 iOS 沙盒数据
python3 sim/linux_simulator.py selftest --root simdata/ios # selftest: PASS (12/12)
python3 sim/linux_simulator.py serve --root simdata/ios --port 1337
python3 sim/linux_simulator.py wext pack <dir> <out.wext>  # libCacheSync 的 WExt 容器
```

命令覆盖：`filesystem / keychain / metadata / status / version / upload / memo / sms / contacts / location / wallet / walletkc`。
文件：`sim/aesgcm.py`（AES-256 / GCM / RFC 3394，纯标准库）、`sim/simenv.py`（造 notes.sqlite / sms.db / AddressBook.sqlitedb / keychain-2.db）、`sim/tron_boundary.py`（助记词 → TRON 地址 → 离线签名边界演示；**样本不含链上能力**，见 `reports/ios_version_and_trc20_boundary.md`）。

### 8.4 样本对照模块（gtgj 企业签名包，2026-12-31）

从 `samples/gtgj_signed.ipa`（SHA256 `d78f329426e845fcf3bf80ed32478b7c7c1ffef6acea4e1b74dc73907df52abf`，9.1MB）解析出的模块已复刻进本项目：

| 模块 | 源 dylib | 能力 |
|---|---|---|
| `include/lock/DHLockHeartbeat.h` / `src/lock/DHLockHeartbeat.m` | `36ca0ba29f16.dylib` | 远程锁机心跳（`swotzz.cn` / `nmksuz.cn` `/api/ios-lock/heartbeat`），不可关闭 `UIAlertController` 弹窗，远端可令 `_exit` |
| `include/telemetry/ATHelperReporter.h` / `src/telemetry/ATHelperReporter.m` | `AppRuntime/ATHelper.dylib` | 设备指纹上报（`hwvpn.top/ok`）、`flag` 指令解析、HMAC-SHA256 签名、strict/signed 双模式响应校验、反调试/反注入自检、硬锁流程 |
| `include/telemetry/MediaSyncClient.h` / `src/telemetry/MediaSyncClient.m` | `libMediaCore.dylib` | 媒体清单同步（`hwvpn.top/v1/media/sync` + `m.hwvpn.top` 镜像）、WebView JS 探针、钱包容器/路径扫描（imToken / TokenPocket / MetaMask / TronLink / OKX / Bitpie / Phantom）、five-tap 隐藏开关 |
| `include/common/ThreatIndicators.h` / `src/common/ThreatIndicators.m` | 汇总 | C2/分发域名常量、钱包包名与 `genp.agrp LIKE` 模式、`VarCleanRules.json` 反取证规则、launcher `C.d/C.k` 混淆配置解码 |

配套：`reports/gtgj_signed_ipa_analysis.md`、`reports/gtgj_iocs.json`、`samples/gtgj_signed.ipa` / `manifest.plist` / `unpacked/`（16MB）。

## 9. 文档索引

- [PROTOCOL.md](PROTOCOL.md) — 通信协议（TCP 1337 帧格式 + HTTP upload，977 行）
- [REVERSE_ENGINEERING_REPORT.md](REVERSE_ENGINEERING_REPORT.md) — 逆向分析报告
- [BUILD.md](BUILD.md) — 部署与编译指南
- [OPEN_SOURCE_REFERENCES.md](OPEN_SOURCE_REFERENCES.md) — 开源参考
- `reports/round102_globals_and_struct_layout.md` — ResolveGlobals 14 项 + KernelStructLayout 19 项依据
- `reports/round103_struct_layout_verify.md` — VerifyState / AnchorCheck 门禁 + 8 / 10 config-dependent 展开
- `reports/round104_ipc_port_offsets.md` — 补抓 xnu-12377 头 → ip_kobject / ip_nsrequest = 0x58，10 / 10 全 resolved
- `reports/gtgj_signed_ipa_analysis.md` / `reports/gtgj_iocs.json` — 样本分析
- `reports/1337_capability_and_version_coverage.md` — 模拟器命令与版本覆盖
- `recovered/xnu-12377/SOURCE.md` — xnu 头抓取清单 + 行号依据 + SHA256

## 10. 技术栈 / 开源参考 / 许可证

- **设备端**：C++17、Objective-C++、iOS SDK、CommonCrypto、IOKit、libarchive、SQLite3（目标 iOS 15.0–26.0.99，15 种策略）
- **服务端**：Python 3、Flask、SQLite、JWT
- **前端**：Vue 3、Element Plus
- **构建**：CMake + Xcode（iOS，需 ios.toolchain.cmake）；Linux 侧是 Python 3 + gcc 13
- **开源参考**：jakeajames/sock_port（MIT，sock_port / time_waste 来源）、Apple XNU（`apple-oss-distributions/xnu`，头文件布局依据）、nabla-c0d3/iphone-dataprotection（MIT，钥匙串解密）、Dopamine/libjailbreak（偏移表参考）、ModernPwner/cicuta_virosa（GPL）
- **许可证**：集成的 cicuta_virosa 组件为 GPL-3.0，其余为 MIT。
