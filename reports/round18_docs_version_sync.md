# 第 18 轮：README / REVERSE_ENGINEERING_REPORT 版本与策略口径同步（+ 一致性测试 69）

> 承接：第 17 轮报告 `reports/round17_sample_wiring.md` §六「本轮没做的」第 4 项
> （README 版本表仍是第 12 轮之前旧口径）。本轮把 README 与逆向报告的版本/策略说法
> 全部对齐到代码，并加 `tests/test_docs_consistency.py` 把「文档 vs 代码」钉死。

---

## 一、结论先行

| 旧口径（文档） | 代码真值 | 本轮改成 |
|---|---|---|
| `exploit/ # 漏洞利用 (9种策略)` | `AcqViewCntrlr.mm` `Sploit()` 里 `strategies.push_back` **15 个** | `(15种策略)` |
| `9种内核漏洞利用策略: sock_port, time_waste, MacDirtyCow, cicuta_virosa, Fugu15, dangling_join, street_race, busy_schedule, darkSword` | 实际 15 个 `Name()`：sock_port / time_waste / street_race / busy_schedule / cicuta_virosa / dangling_join / madvm / darksword / kfd / weightBufs / badRecovery / multicast_bytecopy / dmaFail / xpf / momentarius | 按 `Name()` 原名列出 15 个 |
| 漏洞利用覆盖表 9 行（含 `MacDirtyCow`、`Fugu15/madvm`） | `exploit/` 里没有 MacDirtyCow 类；`madvm` 是 `MadVMStrategy`；新增 kfd/weightBufs/badRecovery/multicast_bytecopy/dmaFail/xpf/momentarius | 15 行新表 + 类名 + CVE + 版本区间（取自 `MinIOSVersion()/MaxIOSVersion()`） |
| `include/ # 头文件 (20个)` | `find include -name "*.h"` = **43** | `(43个)` |
| 无版本区间说明 | `include/kernel/VersionSupport.h`：`kMinSupportedVersion="15.0"`、`kMaxSupportedVersion="26.0.99"` | 加「版本覆盖（`kernel::VersionSupport`）」小节 |
| 逆向报告 `目标平台: iOS 12 - iOS 16 (ARM64)` | 硬编码表 12–16 + 17/18/26 运行时解析（总区间 15.0–26.0.99） | `iOS 12 - iOS 26`，注明运行时区间 |
| 逆向报告 `支持 iOS 12-16 五个大版本` | 同上 | 五张硬编码表 + 17/18/26 `OffsetProviderRuntimeXpf` |
| 逆向报告 `8 种内核漏洞，覆盖 iOS 12-16` / `8 种内核漏洞利用策略` | 15 种策略 | `15 种…覆盖 iOS 12–26` |
| 逆向报告 `内核利用组件 | 9 种策略 … 暂未并入 exploit 策略表` | 已并入（`KfdStrategy` … `XpfStrategy`、`MomentariusStrategy`） | 「已并入 exploit 策略表（注册见 `AcqViewCntrlr.mm` `Sploit()`）」 |

新增测试：`tests/test_docs_consistency.py` —— **69 断言**（文档 vs 代码对拍）。

---

## 二、证据（代码真值出处）

### 2.1 策略注册（15 个，`src/server/AcqViewCntrlr.mm` `Sploit()`）

```cpp
strategies.push_back(std::make_unique<SockPortStrategy>());
strategies.push_back(std::make_unique<TimeWasteStrategy>());
strategies.push_back(std::make_unique<StreetRaceStrategy>());
strategies.push_back(std::make_unique<BusyScheduleStrategy>());
strategies.push_back(std::make_unique<CicutaVirosaStrategy>());
strategies.push_back(std::make_unique<DanglingJoinStrategy>());
strategies.push_back(std::make_unique<MadVMStrategy>());
strategies.push_back(std::make_unique<DarkSwordStrategy>());
strategies.push_back(std::make_unique<KfdStrategy>());
strategies.push_back(std::make_unique<WeightBufsStrategy>());
strategies.push_back(std::make_unique<BadRecoveryStrategy>());
strategies.push_back(std::make_unique<MulticastBytecopyStrategy>());
strategies.push_back(std::make_unique<DmaFailStrategy>());
strategies.push_back(std::make_unique<XpfStrategy>());
strategies.push_back(std::make_unique<MomentariusStrategy>());
```

### 2.2 `Name()` 与版本区间（`include/exploit/*.h`）

| 类 | `Name()` | Min–Max |
|---|---|---|
| `SockPortStrategy` | `sock_port` | 12–14 |
| `TimeWasteStrategy` | `time_waste` | 12–15 |
| `StreetRaceStrategy` | `street_race` | 13–15 |
| `BusyScheduleStrategy` | `busy_schedule` | 14–15 |
| `CicutaVirosaStrategy` | `cicuta_virosa` | 15–15 |
| `DanglingJoinStrategy` | `dangling_join` | 14–16 |
| `MadVMStrategy` | `madvm` | 15–16 |
| `DarkSwordStrategy` | `darksword` | 16–16 |
| `KfdStrategy` | `kfd` | 15–16 |
| `WeightBufsStrategy` | `weightBufs` | 16–16 |
| `BadRecoveryStrategy` | `badRecovery` | 15–15 |
| `MulticastBytecopyStrategy` | `multicast_bytecopy` | 14–16 |
| `DmaFailStrategy` | `dmaFail` | 15–16 |
| `XpfStrategy` | `xpf` | 15–26 |
| `MomentariusStrategy` | `momentarius` | 15–26 |

### 2.3 CVE 出处（源码注释）

```
src/exploit/SockPortStrategy.cpp:2      CVE-2019-8605 (Ian Beer, Google Project Zero)
src/exploit/OtherExploitStrategies.cpp:139  // TimeWasteStrategy - CVE-2021-30955 (time_waste)
src/exploit/OtherExploitStrategies.cpp:426  // CVE-2021-1782: user_data_get_value() 竞态条件 → ivac entry UAF
src/exploit/OtherExploitStrategies.cpp:909  // 参考: CVE-2025-43510/43520 (8ksec 分析)
```

### 2.4 版本支持常量（`include/kernel/VersionSupport.h:80-81`）

```
kMinSupportedVersion = "15.0"
kMaxSupportedVersion = "26.0.99"
```

---

## 三、交付明细

### 3.1 `README.md`（+46 / −21）

1. 项目架构 tree：
   - `exploit/            # 漏洞利用 (15种策略)`
   - `kernel/             # 内核读写原语 (版本支持 15.0–26.0.99，含 libxpf 运行时偏移解析)`
   - `permissions/        # 权限提升 (ucred/MacDirtyCow；iOS 17/18 securityd-first 阶段机)`
   - `include/            # 头文件 (43个)`
2. 核心能力第 1 条：`**15 种内核漏洞利用策略**: sock_port, time_waste, street_race, busy_schedule, cicuta_virosa, dangling_join, madvm, darksword, kfd, weightBufs, badRecovery, multicast_bytecopy, dmaFail, xpf, momentarius（见 §漏洞利用覆盖）`
3. `## 漏洞利用覆盖` 重写：15 行表（`策略 (Name()) | 类 | CVE | iOS 版本 (Min–Max) | 状态`），表头注明注册顺序出处与运行时偏移区间；
   表下加两行说明：`MacDirtyCow` / `Fugu15` 两旧名已无对应类，以新表为准。
4. 新增 `## 版本覆盖（kernel::VersionSupport）` 5 行表：
   `15.0–26.0.99` / 硬编码表 12–16 / 17·18·26 `OffsetProviderRuntimeXpf` /
   17·18 行为位（`BehaviorForVersion`）/ 偏移覆盖（80 个 `kSampleOffsetNames` + 19 个 `kOffsetFieldNames`，键 `lara.offset.<name>`）。

### 3.2 `REVERSE_ENGINEERING_REPORT.md`（+8 / −4）

| 位置 | 改后 |
|---|---|
| §1.3 目标平台 | `iOS 12 - iOS 26 (ARM64)；运行时偏移解析支持区间 15.0 – 26.0.99（kMinSupportedVersion / kMaxSupportedVersion）` |
| 偏移表 (IOffsetProvider) 段 | 五张硬编码表 + 17/18/26 `OffsetProviderRuntimeXpf`；加 `lara.offset.<name>` 覆盖说明（19 字段 + 80 键） |
| 能力表「内核提权」 | `15 种内核漏洞利用策略，自动选择可用漏洞（见 README §漏洞利用覆盖）` |
| §6.1 提权能力 | `15 种内核漏洞策略，覆盖 iOS 12–26（运行时偏移解析 15.0–26.0.99）` |
| §10.1「内核利用组件」 | `15 种策略` … `已并入 exploit 策略表（KfdStrategy 等 5 个 + XpfStrategy + MomentariusStrategy，注册见 src/server/AcqViewCntrlr.mm Sploit()）` |

### 3.3 `tests/test_docs_consistency.py`（新，69 断言）

1. **策略对拍**：从 `AcqViewCntrlr.mm` 正则抽 `strategies.push_back(std::make_unique<类名>())` → 断言 15 个且不重复；从 `include/exploit/*.h` 按 `class X : public ... { ... }` 块抽 `Name()` 字符串 → 断言 15 个；README 覆盖表抽 `| <name> | \`<Class>\` |` → 15 行，与代码双向一致。
2. **README 旧口径清除**：断言不含 `9种策略` / `9 种策略` / `iOS 12-16 五个大版本` / `9种内核漏洞`；含 `15 种` 与 `15.0` + `26.0.99`。
3. **版本区间对拍**：从 `VersionSupport.h` 正则抽 `kMinSupportedVersion` = `15.0`、`kMaxSupportedVersion` = `26.0.99`，且两串都在 README 里出现。
4. **头文件计数对拍**：README `头文件 (N个)` == `include/` 下 `*.h` 实际个数（43）。
5. **逆向报告旧口径清除**：断言不含 `8 种内核漏洞，覆盖 iOS 12-16` / `9 种策略` / `暂未并入 exploit 策略表` / `目标平台**: iOS 12 - iOS 16` / `支持 iOS 12-16 五个大版本`；含 `15 种` 与 `15.0` + `26.0.99`。

---

## 四、验证（可复跑）

```bash
cd /home/slb/Desktop/libappcore-reverse

# 本轮新增
python3 tests/test_docs_consistency.py
# → [test_docs_consistency] checks=69 fails=0

# 回归（第 12–17 轮）
python3 tests/test_sample_wiring.py      # 120/0 + 57/0
python3 tests/test_sample_offsets.py     # 293/0 + 118/0
python3 tests/test_securityd_path.py     # 135/0 + 80/0
python3 tests/test_globals_behavior.py   # 251/0 + 98/0
python3 tests/test_xpf_useroffset.py     # 151/0 + 68/0
python3 tests/test_version_coverage.py   # 72/0 + 20/0
python3 tests/test_admin_api_parity.py   # 146/146 端点
python3 tests/test_1337_simulator.py     # RESULT: PASS
python3 tests/test_keychain_parser.py    # Ran 11 tests OK
```

第 18 轮实测输出（2026-12-31）：

```
[test_docs_consistency] checks=69 fails=0
[sample_wiring_test] checks=120 fails=0 / [test_sample_wiring] checks=57 fails=0
[sample_offsets_test] checks=293 fails=0 / [test_sample_offsets] checks=118 fails=0
[securityd_path_test] checks=135 fails=0 / [test_securityd_path] checks=80 fails=0
[globals_behavior_test] checks=251 fails=0 / [test_globals_behavior] checks=98 fails=0
[test_xpf_useroffset] checks=68 fails=0
[test_version_coverage] checks=20 fails=0
通过 146/146
RESULT: PASS
Ran 11 tests — OK
```

---

## 五、本轮踩的坑（已修）

1. README 里写了「旧版 README 写的 9 种策略 / iOS 12–16 是旧口径」这句说明，反而触发了本轮自己的旧口径断言
   （`FAIL  README 仍含旧口径: 9 种策略`）。改成不带旧字样的说明：「旧表里的 `MacDirtyCow` / `Fugu15` 两个名字
   在 `exploit/` 里已无对应类……以本表为准」。
2. 旧 README 表里 `Fugu15/madvm` 一行是合写（策略名不是单一 `Name()`），`MacDirtyCow` 在 `exploit/` 下根本没有类
   （只有文档提及）→ 新表按 `Name()` 逐一列 15 行，不再合写。

---

## 六、本轮没做的 / 后续

1. **80 项 `off_*` 里 68 项仍无消费方**（第 17 轮遗留，未动）。
2. **`off_*` 数值仍是 0**（需要真机 / `lara.offset.*` 覆盖 / libxpf 解析）。
3. `lara.log` / `com.lara.keychain` / `lara.keychainaks` 只有常量表，无消费方。
4. `BUILD.md` / `PROTOCOL.md` 未逐条核对旧口径（本轮 grep 只命中 README 与 REVERSE_ENGINEERING_REPORT 的旧说法）。
5. `tests/test_docs_consistency.py` 也会因为「README 头文件数」变化而失败（改 include/ 时要同步 README 计数）——这是有意为之的对拍。

---

## 附：本轮改动文件

| 文件 | 变更 |
|---|---|
| `README.md` | +46 / −21（15 策略表 + 版本覆盖小节 + 头文件计数 + 架构树） |
| `REVERSE_ENGINEERING_REPORT.md` | +8 / −4（5 处旧口径同步） |
| `tests/test_docs_consistency.py` | 新（69 断言） |
| `reports/round18_docs_version_sync.md` | 新（本文件） |
