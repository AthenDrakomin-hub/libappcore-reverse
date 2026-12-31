# 第 102 轮：ResolveGlobals 14 项接线 + 18 个偏移换路子（XNU struct 布局反推）

日期：2026-12-31
基线 commit：`a4d4857`（第 101 轮）

## 0. 概述

本轮两件事：

1. **ResolveGlobals 14 项接进 `VersionedOffsetProvider`**：第 100 轮接的是 `ResolveOffsetSet`（19 字段，libxpf 只命中 1 项）；`ResolveGlobals`（14 项，`kGlobalItemNames` 全非空）一直有 API 没接线。本轮把 14 项结果接进 `EnsureXpfResolved()` 缓存 + `OffsetProviderRuntimeXpf` 的 `global_fields_`，`Allproc()` 从恒 0 改为真值，并加 4 个诊断 getter。
2. **18 个 libxpf 无依据偏移换路子**：第 101 轮证明 18 项在 libxpf 里既无字典项也无 finder。本轮改从 XNU 开源头文件（`xnu-12377.121.6`）的 struct 布局按 arm64 (AAPCS64) 规则反推字段偏移：**5 项 ucred 候选能算**，其余 13 项写明不能算的原因；候选值不写进 `IOffsetProvider`（锚点门禁 `VerifiedCount()==0`，本机没有 kernelcache 样本）。

## 1. ResolveGlobals 14 项接线（`src/kernel/VersionedOffsetProvider.cpp`，407 → 465 行）

### 1.1 缓存结构 `XpfResolveCache` 新增字段

```cpp
int global_resolved = 0;
uint64_t global_values[kXpfGlobalCount] = {0};   // 14
bool global_ok[kXpfGlobalCount] = {false};       // 14
```

### 1.2 `EnsureXpfResolved()` 末尾（`ResolveOffsetSet` 打印之后、`return true` 之前）

```cpp
c.global_resolved = pf.ResolveGlobals(c.dict, c.global_values, c.global_ok);
printf("[+] RuntimeXpf: libxpf resolved %d/%d global item(s)\n", c.global_resolved, (int)kXpfGlobalCount);
for (int i = 0; i < (int)kXpfGlobalCount; i++)
    if (c.global_ok[i]) printf("[+] RuntimeXpf: libxpf global[%d] = 0x%llx\n", i, (unsigned long long)c.global_values[i]);
```

### 1.3 `OffsetProviderRuntimeXpf` 构造体（`if (xpf_started_)` 内，`applied ... offset(s)` 之后）

```cpp
xpf_global_resolved_count_ = xc.global_resolved;
for (int i = 0; i < (int)kXpfGlobalCount; i++) {
    if (xc.global_ok[i]) {
        global_fields_[i] = xc.global_values[i];
        global_found_[i] = true;
        xpf_global_applied_count_++;
    }
}
if (xpf_global_applied_count_ > 0)
    printf("[+] RuntimeXpf: applied %d libxpf-resolved global item(s)\n", xpf_global_applied_count_);
```

### 1.4 getter

- `Allproc()`：`return 0;` → `return global_fields_[kXpfGlobalAllproc];`
- `KernelTextBase()` / `KernelSlide()`：**仍 return 0**。理由：`kGlobalItemNames[14]` 里没有 text base / slide 项（14 项 = allproc / kernproc / rootvnode / pointer_mask / T1SZ_BOOT / proc.struct_size / vm_map.pmap / thread.machine_contextData / machine_CpuDatap / machine_kstackptr / thread.recover / mac_label_set / proc_apply_sandbox / exception_return）；libxpf 的 `kernelSymbol.gVirtBase` / `gPhysBase` 语义不是 text base（是物理/虚拟基址），没有把握，不填。
- 新增：
  ```cpp
  int XpfGlobalResolvedCount() const;      // 0..14
  int XpfGlobalAppliedCount() const;       // 实际落进 global_fields_ 的项数
  uint64_t GlobalField(int idx) const;     // 越界 0，顺序 = XpfGlobalField
  bool GlobalFieldFound(int idx) const;    // 越界 false ← global_found_[idx]
  ```
- 新增成员：`xpf_global_resolved_count_`、`xpf_global_applied_count_`、`uint64_t global_fields_[kXpfGlobalCount]`、`bool global_found_[kXpfGlobalCount]`。

### 1.5 接线后的行为（fake libxpf 实测）

| 场景 | 结果 |
|---|---|
| 未设 `lara.kernelcache_path` | `XpfStarted()==false`，`XpfGlobalResolvedCount()==0`，`Allproc()==0` |
| 设 `/fake/kernelcache`（fake libxpf 应答 4 个 global 名） | `XpfGlobalResolvedCount()==4`，`XpfGlobalAppliedCount()==4`，`Allproc()==0x123456`，`GlobalField(kXpfGlobalProcStructSize)==0x600`，`GlobalField(kXpfGlobalVMMapPmap)==0x48`，`GlobalField(kXpfGlobalMacLabelSet)==0xffff00001234`，未命中项 `0/false` |
| iOS 17/18/26 三次 `SelectOffsetTable` | 共用同一缓存，3 个 provider 都 `Allproc()==0x123456`、`AppliedCount()==4` |
| iOS 14 硬编码表 | 不受影响：`Allproc()==0`、`TaskItkSpace()==0x380` |

`XpfResolvedCount()` 仍 1（19 字段仍只 `task_itk_space` 命中，第 101 轮结论不变）。

## 2. 18 个偏移换路子：XNU struct 布局反推（`KernelStructLayout`）

### 2.1 依据（`recovered/xnu-12377/`，10 个头文件 + SOURCE.md）

来源：`apple-oss-distributions/xnu` main 分支，对应 tag `xnu-12377.121.6`，2026-12-31 抓取，逐文件 SHA256 见 `recovered/xnu-12377/SOURCE.md`。

| 文件 | 内容 |
|---|---|
| `bsd_sys_proc_internal.h` | `struct proc`（:271） |
| `bsd_sys_proc_ro.h` | `struct proc_ro`（:74） |
| `bsd_sys_ucred.h` | `struct ucred`（:146）/ `struct posix_cred`（:155） |
| `osfmk_kern_task.h` | `struct task`（:220） |
| `osfmk_kern_thread.h` | `struct thread` |
| `osfmk_ipc_ipc_port.h` | `struct ipc_port`（:118） |
| `osfmk_vm_vm_map.h` | 只有 API 声明，**无 struct 定义** |
| `osfmk_vm_vm_map_xnu.h` | `struct vm_map_entry`（:168）、`struct _vm_map`（:378，即 `vm_map`） |
| `security_label.h` | `struct label`（:86，`l_perpolicy[MAC_MAX_SLOTS]` :88） |
| `security_mac_internal.h` | 只有 externalize/internalize 声明，**无 struct label** |

> 发现的两个坑：公开 `osfmk/vm/vm_map.h` 里没有 `struct vm_map`；`security/mac_internal.h` 里没有 `struct label`。补抓 `osfmk/vm/vm_map_xnu.h` 与 `security/_label.h` 后才有定义。

### 2.2 arm64 (AAPCS64) 布局规则（`KernelStructLayout::ComputeOffsets`）

- 字段偏移向上对齐到 `min(align, 8)`；
- 结构总大小向上对齐到最大成员对齐（cap 8）；
- 例：`struct ucred`（BSD_KERNEL_PRIVATE 分支）：

```
cr_rw          8B@8  → 0x00
cr_unused      8B@8  → 0x08
cr_ref         8B@8  → 0x10
cr_posix.cr_uid     4B@4 → 0x18    ← candidate
cr_posix.cr_ruid    4B@4 → 0x1c    ← candidate
cr_posix.cr_svuid   4B@4 → 0x20    ← candidate
cr_posix.cr_ngroups 2B@2 → 0x24
__cr_padding        2B@2 → 0x26
cr_posix.cr_groups  64B@4→ 0x28    ← candidate（NGROUPS=16）
cr_posix.cr_rgid    4B@4 → 0x68
cr_posix.cr_svgid   4B@4 → 0x6c
cr_posix.cr_gmuid   4B@4 → 0x70
cr_posix.cr_flags   4B@4 → 0x74
cr_label            8B@8 → 0x78
（总大小 0x80）
```

`cr_gid` 在头里是宏 `#define cr_gid cr_groups[0]`（`bsd_sys_ucred.h:211`）→ 与 `cr_groups` 同址 0x28。

### 2.3 19 项结论表

| idx | sample_name | xnu struct.field | header:line | status | 值 |
|---|---|---|---|---|---|
| 0 | off_proc_p_proc_ro | proc.p_proc_ro | bsd_sys_proc_internal.h:277 | config-dependent | — |
| 1 | off_proc_ro_p_ucred | proc_ro.p_ucred | bsd_sys_proc_ro.h:84 | config-dependent | — |
| 2 | off_proc_ro_pr_task | proc_ro.pr_task | bsd_sys_proc_ro.h:76 | config-dependent | — |
| 3 | off_proc_p_pid | proc.p_pid | bsd_sys_proc_internal.h:290 | config-dependent | — |
| 4 | off_proc_p_list_le_next | proc.p_list.le_next | bsd_sys_proc_internal.h:273 | config-dependent | — |
| 5 | off_ucred_cr_uid | ucred.cr_uid | bsd_sys_ucred.h:160 | **candidate** | 0x18 |
| 6 | off_ucred_cr_ruid | ucred.cr_ruid | bsd_sys_ucred.h:161 | **candidate** | 0x1c |
| 7 | off_ucred_cr_svuid | ucred.cr_svuid | bsd_sys_ucred.h:162 | **candidate** | 0x20 |
| 8 | off_ucred_cr_gid | ucred.cr_gid(=cr_groups[0]) | bsd_sys_ucred.h:211 | **candidate** | 0x28 |
| 9 | off_ucred_cr_groups | ucred.cr_groups[16] | bsd_sys_ucred.h:167 | **candidate** | 0x28 |
| 10 | off_label_l_perpolicy_sandbox | label.l_perpolicy[...] | security_label.h:88 | index-not-in-header | — |
| 11 | off_label_l_perpolicy_amfi | label.l_perpolicy[...] | security_label.h:88 | index-not-in-header | — |
| 12 | off_task_itk_space | task.itk_space | osfmk_kern_task.h:305 | direct | (libxpf 0x388，第 101 轮) |
| 13 | off_task_map | task.map | osfmk_kern_task.h:243 | config-dependent | — |
| 14 | off_ipc_port_ip_kobject | ipc_port.ip_kobject | osfmk_ipc_ipc_port.h:164 | config-dependent | — |
| 15 | off_ipc_port_ip_rights | (头里无 ip_rights) | osfmk_ipc_ipc_port.h:192 | field-not-in-header | — |
| 16 | off_ipc_port_ip_nsrequest | ipc_port.ip_nsrequest | osfmk_ipc_ipc_port.h:165 | config-dependent | — |
| 17 | off_vm_map_hdr | vm_map(_vm_map).hdr | osfmk_vm_vm_map_xnu.h:380 | config-dependent | — |
| 18 | off_vm_map_entry_links_next | vm_map_entry.links.next | osfmk_vm_vm_map_xnu.h:169 | config-dependent | — |

分布：candidate 5 / config-dependent 10 / index-not-in-header 2 / field-not-in-header 1 / direct 1 = 19。

### 2.4 为什么其余 14 项不能算（不猜）

- **config-dependent（10 项）**：`struct proc / proc_ro / task / ipc_port / _vm_map / vm_map_entry` 的字段偏移取决于前导字段，而前导字段是 xnu 构建宏展开的：`lck_mtx_t` / `decl_lck_mtx_data` / `lck_rw_t`（`CONFIG_LOCK_STAT` 等）、`os_refcnt_t` / `os_ref_atomic_t`、`queue_chain_t`、`SMR_POINTER`、`__xnu_struct_group(proc_ro_data, proc_data, {...})`、`XNU_PTRAUTH_SIGNED_PTR` / `OS_PTRAUTH_SIGNED_PTR_AUTH_NULL`、`CONFIG_PERSONAS` / `CONFIG_AUDIT` / `CONFIG_DTRACE` / `CONFIG_MACF` / `DEVELOPMENT` 等编译开关。本机无 xnu 构建环境（无 clang、无 SDK、无 config 头）→ 宏展不开 → 偏移不确定 → 不猜。
- **index-not-in-header（2 项）**：`struct label` 本身可展开（`struct label **l_owner; long l_perpolicy[MAC_MAX_SLOTS]`，`MAC_MAX_SLOTS` 在 iOS 上依 `CONFIG_VNGUARD` 取 4 或 3），但 sandbox / amfi 的 perpolicy 插槽下标是运行时按策略注册顺序分配的，头文件里没有名字→下标的映射 → 不能定值。
- **field-not-in-header（1 项，idx15）**：xnu-12377 的 `struct ipc_port` 里没有 `ip_rights` 字段（只有 `ip_srights` :192 / `ip_sorights` :193），样本键 `off_ipc_port_ip_rights` 对应哪个字段 / 是否为旧版本命名，无依据 → 不猜。
- **direct（1 项，idx12）**：`task.itk_space` 已有 libxpf 字典项（第 101 轮），不走布局反推。

### 2.5 与 iOS 12–16 硬编码表的差异（如实记录，不改表）

| 字段 | 硬编码表 `kIosOffsetTables[15/16]` | xnu-12377 头布局算 | 说明 |
|---|---|---|---|
| ucred_uid | 0x18 | 0x18 | 一致 |
| ucred_ruid | 0x1c | 0x1c | 一致 |
| ucred_svuid | 0x20 | 0x20 | 一致 |
| ucred_groups | 0x28 | 0x28 | 一致 |
| **ucred_gid** | **0x24** | **0x28**（`cr_gid == cr_groups[0]`） | 0x24 恰是 `cr_ngroups` 偏移；硬编码表的 gid 疑为 cr_ngroups 或旧布局口径，本轮不改硬编码表，仅在报告注明差异 |

`Candidate(kXpfUcredGID)==0x28`、`OffsetProviderStatic(14)->UcredGID()==0x24`，测试里两条都断言，把这个差异固定下来。

### 2.6 锚点门禁（候选不写进 provider）

`KernelStructLayout::VerifiedCount()` 恒返回 0，原因：

1. 本机没有 iOS kernelcache 样本（全盘 find `*kernelcache*` / `*.im4p` 无结果）；
2. libxpf 的 7 个 `kernelStruct.*` 锚点（`proc.struct_size` / `task.itk_space` / `thread.machine_contextData` / `machine_CpuDatap` / `machine_kstackptr` / `thread.recover` / `vm_map.pmap`）里没有 ucred 字段 → 5 个 ucred 候选也没有可对的锚点。

因此 `OffsetProviderRuntimeXpf` 的 `UcredUID()/UcredRUID()/UcredSVUID()/UcredGID()/UcredGroups()` 仍为 0（测试断言 `Candidate(kXpfUcredUID)==0x18` 而 `provider->UcredUID()!=0x18`）；候选值只存在于 `KernelStructLayout::Candidate()`，等拿到真 kernelcache 做过锚点校验后才可应用。

## 3. 改动文件

| 文件 | 变化 |
|---|---|
| `src/kernel/VersionedOffsetProvider.cpp` | 407 → 465 行（+58） |
| `include/kernel/KernelStructLayout.h` | 新增，77 行 |
| `src/kernel/KernelStructLayout.cpp` | 新增，226 行 |
| `recovered/xnu-12377/` | 新增 10 个头文件 + `SOURCE.md` |
| `CMakeLists.txt` | +1 行 `src/kernel/KernelStructLayout.cpp` |
| `tests/test_round102_globals_struct_layout.py` | 新增：122 断言 + g++ driver 252 断言 |
| `tests/test_round100_xpf_runtime_wiring.py` | 行数断言 407 → 465 同步（其余不变） |

## 4. 测试结果

```
$ python3 tests/test_round102_globals_struct_layout.py
[info] round102_driver asserts=252
[test_round102_globals_struct_layout] checks=122 fails=0
```

driver 覆盖（fake libxpf.so，真实编译链接 `VersionedOffsetProvider.cpp` / `XpfPatchfinder.cpp` / `UserOffsetStore.cpp` / `VersionSupport.cpp` / `KernelStructLayout.cpp`）：

- FieldSources 19 条、与 `UserOffsetStore::OffsetNames` 同名同序、每条 `recovered/xnu-12377/...h:行` 引用文件存在且行号在范围内、status 分布 5/10/2/1/1；
- Candidate 5 项值 0x18/0x1c/0x20/0x28/0x28，非候选/越界返回 false，`CandidateCount()==5`；
- `ComputeOffsets` 14 字段 ucred 序列逐项偏移 + 对齐用例 + 非法参数返回 false + n=0 总大小 0；
- `VerifiedCount()==0`，`Status(-1)==nullptr`、`Status(19)==nullptr`；
- 未设 kernelcache_path → globals 全 0；
- 设 kernelcache_path → `XpfGlobalResolvedCount()==4` / `AppliedCount()==4` / `Allproc()==0x123456` / 4 个击中项值正确 / 未命中项 0+false / 越界安全 / 19 字段不受影响 / `TaskItkSpace()==0x388` 且 `UcredUID()==0`；
- 17/18/26 共用缓存；iOS 14 硬编码表 `Allproc()==0`、`TaskItkSpace()==0x380`、`UcredGID()==0x24`；
- stdout 三条：`libxpf resolved 4/14 global item(s)`、`libxpf global[0] = 0x123456`、`applied 4 libxpf-resolved global item(s)`。

回归（全 fails=0）：

| 测试 | 结果 |
|---|---|
| `test_round100_xpf_runtime_wiring` | 78 + driver 40 |
| `test_round101_xpf_offset_evidence` | 79 + driver 233 |
| `test_xpf_patchfinder_refactor` | 53 |
| `test_xpf_useroffset` | 68 + 151 |
| `test_globals_behavior` | 98 + 251 |
| `test_sample_offsets` | 118 + 293 |
| `test_status_offsets` | 210 + 51 |
| `test_version_coverage` | 70 + 72 |

## 5. 剩余缺口

1. **18 项字段偏移仍无可直接用的值**：libxpf 只覆盖 1/19（idx12），布局反推只给出 5 项 ucred 候选（未锚点校验）。要落地需要：
   - 真 iOS 17/18/26 kernelcache（`im4p`），用 libxpf 的 7 个 `kernelStruct.*` 锚点校验 `ComputeOffsets` 的布局假设；
   - 要算 proc / proc_ro / task / ipc_port / vm_map / vm_map_entry 的前导偏移，需要在 macOS + Xcode SDK 下把 xnu 头真编译（或从 kernelcache 里直接读 DWARF/类型信息），本机无 clang/SDK，做不了。
2. **`Allproc()` 已可用了（allproc 命中时）**，但 `KernelTextBase()` / `KernelSlide()` 仍 0：14 项里没有对应项，`kernelSymbol.gVirtBase` / `gPhysBase` 不是 text base / slide。
3. **`ucred_gid` 硬编码表值 0x24 与 XNU 头宏定义 0x28 的差异**未修（不改既有表，等 kernelcache 验证后统一）。
4. **`VerifiedCount()` 的锚点校验逻辑尚未实现**（当前恒 0）：等有 kernelcache 样本后需要接 `ResolveGlobals` 的 anchor 值与候选字段做交叉校验。
