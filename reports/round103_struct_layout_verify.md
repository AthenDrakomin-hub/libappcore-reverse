# 第 103 轮：ucred 5 候选进门禁（未校验状态 + 锚点校验口）+ 10 项 config-dependent 宏展开 + KernelTextBase/KernelSlide 依据

日期：2026-12-31
基线 commit：`aa9590d`（第 102 轮）

## 0. 概述

第 102 轮留下了三处缺口，本轮逐项收掉（不猜、不把未验证值当已验证值用）：

1. **5 个 ucred 候选偏移接入 provider，但带「未校验」状态与锚点校验接口**：
   `KernelStructLayout` 加 `VerifyState` 状态机（`NoCandidate / Unverified / Anchored / Conflict`）+ `AnchorValue / AnchorCheck(...)`；
   `VerifiedCount()` 只数 `state == Anchored` 的项 —— 默认（没调锚点校验）仍是 **0**；
   `OffsetProviderRuntimeXpf` 新增 8 个只读诊断口（`CandidateFieldCount` / `CandidateOffset` / `CandidateState` /
   `CandidateStateName` / `UnverifiedCandidateCount` / `VerifiedCount` / `AnchorVerify` / `AnchorVerifyWithGlobals` /
   `AnchorVerifyWithStaticTable`），**候选值不写 `fields_`、不走 19 个 getter 外露**（`UcredUID()` 等仍读 `fields_` → 0）。
2. **10 个 config-dependent 偏移不依赖 clang 展开**：把 xnu-12377 头里相关宏条件逐条列出（`__xnu_struct_group` / `SMR_POINTER` /
   `LIST_ENTRY` / `lck_mtx_t`+`LCK_MTX_USE_ARCH` / `lck_rw_t` / `os_refcnt_t` / `decl_lck_mtx_data` / `XNU_PTRAUTH_SIGNED_PTR`），
   按 arm64 (AAPCS64) 手算字段排布，写成可复现脚本 `tools/xnu_layout_expand.py`（`--tsv` / `--check`）。
   **结果：resolved 8 / 10**；阻断 2 项（`off_ipc_port_ip_kobject` / `off_ipc_port_ip_nsrequest`）写明阻断点。
3. **`KernelTextBase()` / `KernelSlide()` 找 libxpf / xnu 头依据**：xnu 头里 `vm_kernel_slide`（`arm_vm_init.c:105`）/
   `gVirtBase/gPhysBase`（`:125-127`）都是**内核内存里的变量值**（不是符号地址、不是结构偏移），必须内存读才能拿；
   libxpf strings 有 `kernelSymbol.gVirtBase` 等但不在 `kGlobalItemNames[14]` 里、且 `kernelSymbol.*` 经 `ResolveItem` 拿的是**符号地址**不是变量值 →
   **两处仍 `return 0;` 不猜**，注释里补了依据出处。

改动文件：

| 文件 | 基线行数 | 现行数 |
|---|---|---|
| `include/kernel/KernelStructLayout.h` | 77 | **133** |
| `src/kernel/KernelStructLayout.cpp` | 226 | **421** |
| `src/kernel/VersionedOffsetProvider.cpp` | 465 | **545** |
| `PROTOCOL.md` | 975 | 976（+1 行第 103 轮摘要） |
| `tools/xnu_layout_expand.py` | — | 新增（宏条件表 + 手算展开 + `--tsv` / `--check`） |
| `tests/test_round103_struct_layout_verify.py` | — | 新增（155 断言 + driver 157 断言） |
| `recovered/xnu-12377/round103/` | — | 新增 17 个头文件 + `SHA256SUMS.txt` |

---

## 1. 任务 1：5 个 ucred 候选接入 provider（带未校验状态 + 锚点校验接口）

### 1.1 `KernelStructLayout` 状态机（`include/kernel/KernelStructLayout.h` 新增）

```cpp
enum VerifyState { kVerifyNoCandidate = 0, kVerifyUnverified = 1, kVerifyAnchored = 2, kVerifyConflict = 3 };
static const char* VerifyStateName(int state);   // "no-candidate"/"unverified"/"anchored"/"conflict"，越界 nullptr

struct AnchorValue { const char* sample_name; uint64_t value; };
static int AnchorCheck(const AnchorValue* anchors, int n, int* out_states);  // 返回 anchored 数
static int VerifyStateOf(int field_index);   // 越界 kVerifyNoCandidate
static int UnverifiedCount();                // 默认 5（5 个 ucred 候选）
static void ResetVerifyState();              // candidate → Unverified，其余 → NoCandidate
static int VerifiedCount();                  // 只数 state == kVerifyAnchored
```

`AnchorCheck` 语义（`src/kernel/KernelStructLayout.cpp:252`）：

- 每次调用先把 19 项重置：`candidate → Unverified`、非 candidate → `NoCandidate`；
- 对每个 candidate 项按 `sample_name` 同名比对 anchors：
  - 锚点无同名项 → 保持 `Unverified`（**不计入 VerifiedCount**）
  - 同名且 `value == 候选值` → `Anchored`
  - 同名且 `value != 候选值` → `Conflict`（同样不计入）
  - 同名锚点只取第一条；
- `out_states[19]` 可传 nullptr；返回值 == Anchored 项数 == 之后的 `VerifiedCount()`。

### 1.2 `VersionedOffsetProvider` 的诊断口（`OffsetProviderRuntimeXpf` 内，`SampleOverrideCount()` 之前）

```cpp
int CandidateFieldCount() const;                 // == KernelStructLayout::CandidateCount() == 5
bool CandidateOffset(int idx, uint64_t* out) const;
int CandidateState(int idx) const;               // VerifyStateOf
const char* CandidateStateName(int idx) const;   // "unverified" / "anchored" / "conflict" / "no-candidate"
int UnverifiedCandidateCount() const;            // UnverifiedCount()
int VerifiedCount() const;                       // 只数 Anchored
int AnchorVerify(const KernelStructLayout::AnchorValue* anchors, int n);
int AnchorVerifyWithGlobals();                   // 用 global_found_ 命中的 kGlobalItemNames 当锚点（无 ucred 名 → 0）
int AnchorVerifyWithStaticTable(int major);      // 用 kIosOffsetTables 的 ucred 5 项当锚点
```

**硬约束（测试逐条断言）**：

- 候选值**不写 `fields_`**（`fields_` 只在用户覆盖 / libxpf 解析时被填）；
- 19 个 getter 形态不变：`uint32_t UcredUID() const override { return (uint32_t)fields_[kXpfUcredUID]; }` 等仍读 `fields_` → 默认 **0**；
- `VerifiedCount()` 默认 **0**（5 个 ucred 候选全是 `Unverified`）。

### 1.3 三个锚点校验口的行为（driver 实测）

| 调用 | 结果 |
|---|---|
| 默认（未调任何 AnchorVerify） | `CandidateCount()==5`、`UnverifiedCandidateCount()==5`、`VerifiedCount()==0`、`UcredUID()==0` |
| `AnchorVerifyWithStaticTable(15)`（或 16） | 硬编码表 uid 0x18 / ruid 0x1c / svuid 0x20 / groups 0x28 与候选一致 → **anchored=4**、`VerifiedCount()==4`；`UcredGID` 锚点值 0x24 vs 候选 0x28 → `kVerifyConflict`（不计入）；getter 仍 0 |
| `AnchorVerifyWithGlobals()` | libxpf 14 项 globals 里没有 ucred 字段名 → **anchored=0**，状态回 `Unverified`（5），`VerifiedCount()==0` |
| `AnchorVerifyWithStaticTable(11)` | 不在 `kIosOffsetTables`（12–16）之列 → `IosTableForMajor` nullptr → `AnchorCheck(nullptr,0,nullptr)` 重置 → 返回 0 |
| `ResetVerifyState()` | 回初始（5 Unverified / 0 Verified） |

> 锚点校验通过也不会把值写进 getter —— 门禁只是「可被验证的候选」标记，不改变 `IOffsetProvider` 的输出面。

---

## 2. 任务 2：10 个 config-dependent 偏移的宏条件与手算展开（不依赖 clang）

可复现工具：`tools/xnu_layout_expand.py`（`python3 tools/xnu_layout_expand.py` 人读 / `--tsv` 机器可读 / `--check` 自检要求 resolved 8/10）。

### 2.1 宏展开规则表（全部来自 `recovered/xnu-12377/round103/` 的 xnu-12377.121.6 头）

| 宏/类型 | 出处 | 展开 |
|---|---|---|
| `__xnu_struct_group(group_type, group_name, ...)` | `bsd/sys_cdefs.h:1321-1334`（C++ 分支） | `struct group_type __VA_ARGS__; union { struct __VA_ARGS__; struct group_type group_name; };` → 成员偏移同内层 struct，union 大小取最大成员 |
| `SMR_POINTER(type_t)` | `osfmk/kern/smr_types.h:84-95` | `struct { type_t volatile __smr_ptr; }` = 8B align 8 |
| `LIST_ENTRY(type)` | `bsd/sys/queue.h` | `struct { type *le_next; type **le_prev; }` = 16B align 8 |
| `struct smr_node` | `osfmk/kern/smr_types.h:73-76` | `{smrn_next 8B, smrn_cb 8B}` = 16B |
| `XNU_PTRAUTH_SIGNED_PTR` | 属性宏（`__ptrauth` 限定） | 不改尺寸，指针 8B |
| `decl_lck_mtx_data(class, name)` | `osfmk/kern/lock_mtx.h:86` | `class lck_mtx_t name`（内嵌一把锁，非指针） |
| `LCK_MTX_USE_ARCH` | `osfmk/kern/lock_types.h:267-271` | `#if __x86_64__ → 1`，`#else → 0` → **arm64 = 0**，`lck_mtx_t = lck_mtx_s` |
| `lck_mtx_t`（arm64） | `lock_mtx.h:43-83` | `{ uint32 tsid:24; uint8 type:8; uint32 grp; lck_mtx_state_t lck_mtx; }`；`lck_mtx_state_t` = union 最大 `uint64 val` = 8B → **16B align 8** |
| `lck_rw_t`（`MACH_KERNEL_PRIVATE`） | `osfmk/kern/lock_rw.h:59-65` | `{ uint32 :24/:8 (4B); uint32 padding (4B); lck_rw_word_t (4B); uint32 owner (4B); }` = **16B**（头注 `arm: 8 arm64: 16 x86: 16`） |
| `os_refcnt_t` | `libkern/os/refcnt.h:55-61` + `refcnt_internal.h:4-9` | `OS_REFCNT_DEBUG` 未定义 → `struct os_refcnt { os_ref_atomic_t ref_count; }` = `_Atomic(uint32_t)` = **4B align 4** |

条件基线（arm64 RELEASE 内核）：`__x86_64__` 未定义 → `LCK_MTX_USE_ARCH 0`；`DEVELOPMENT || DEBUG` 未定义；
`OS_REFCNT_DEBUG` 未定义；`MACH_KERNEL_PRIVATE = 1`；`VM_MAP_STORE_USE_RB` 默认开（`vm_map_store_internal.h:33 #ifndef → #define`，不影响 links）。

### 2.2 8 项 resolved 的手算结果（`<=> ConfigBranches` / `--tsv` 逐项一致）

| # | sample_name | 值 | 依据算式 |
|---|---|---|---|
| 0 | `off_proc_p_proc_ro` | `0x18` | `struct proc`：union@0x00（`LIST_ENTRY(proc)` 16B == `smr_node` 16B，取 16）→ `p_pptr` 8B@0x10 → `p_proc_ro`@**0x18** |
| 1 | `off_proc_ro_p_ucred` | `0x28` | `struct proc_ro`：`pr_proc`@0x00 → `pr_task`@0x08 → union@0x10（`proc_ro_data`：`p_uniqueid` 8B@+0x00、`p_idversion` 4B@+0x08、`p_orig_ppid` 4B@+0x0c、`p_orig_ppidversion` 4B@+0x10、`p_csflags` 4B@+0x14、`p_ucred` SMR 8B align 8 @+0x18）→ 0x10+0x18 = **0x28** |
| 2 | `off_proc_ro_pr_task` | `0x08` | `pr_proc` 8B@0x00 → `pr_task`@**0x08**（无条件） |
| 3 | `off_proc_p_pid` | `0x60` | union 16@0x00, `p_pptr`@0x10, `p_proc_ro`@0x18, 9×4B（p_ppid/p_pgrpid/p_uid/p_gid/p_ruid/p_rgid/p_svuid/p_svgid/p_sessionid）@0x20..0x44, pad@0x44, `p_puniqueid` 8B@0x48, `p_mlock`(lck_mtx_t 16B)@0x50 → `p_pid`@**0x60**（CONFIG_PERSONAS/CONFIG_AUDIT 在 p_pid 之后，不影响前导） |
| 4 | `off_proc_p_list_le_next` | `0x00` | `struct proc` 首 union 首成员即 `p_list`，`LIST_ENTRY` 的 `le_next` 在首 → **0x00**（与硬编码表 0x08 差 8B，如实记录不改表） |
| 5 | `off_task_map` | `0x28` | `struct task`：`lock`(lck_mtx_t 16B)@0x00, `ref_count`(os_refcnt_t 4B)@0x10, 4×bool@0x14, `vtimers`@0x18, `loadTag`@0x1c, `task_uniqueid` 8B@0x20 → `map`@**0x28**（DEVELOPMENT\|\|DEBUG 假 → 无 ref_group/ref_group_lock） |
| 8 | `off_vm_map_hdr` | `0x10` | `struct _vm_map { lck_rw_t lock; struct vm_map_header hdr; ... }`，lck_rw_t=16 → hdr@**0x10** |
| 9 | `off_vm_map_entry_links_next` | `0x08` | `struct vm_map_entry.links@0x00` → `vm_map_links{ uintptr_t prev:48; uint8_t vme_zero_wire_count_waiters:1; (8B 存储单元)@0x00; struct vm_map_entry *next; @0x08 }` → next@**0x08** |

### 2.3 2 项 unresolved（阻断点写明，不猜）

| sample_name | 阻断原因 |
|---|---|
| `off_ipc_port_ip_kobject` | 依赖 `struct ipc_object` / `struct waitq` / `struct ipc_mqueue` 三个未展开尺寸：`ipc_object.h:220` 的 union 位域**跨 enum / uint8_t / bool 三种基类型**（`ipc_object_state_t io_state:3; uint8_t io_filtered:1, __io_unused1:4; bool io_label_lock;`）→ GCC/Clang 打包规则各自实现，不手算；`waitq.h:272-316` 的 `WAITQ_FLAGS()` 位域 + `hw_lck_ticket_t`（`osfmk/arm/lock_types.h` 未抓）+ union 含 `priority_queue_sched_max`；`ipc_mqueue.h:83-116` 依赖 `struct klist`（`bsd/sys/event.h` 未抓）。头自带 `WQ_OPAQUE_SIZE 40` 只是 opaque 常量，不能当字段偏移依据 |
| `off_ipc_port_ip_nsrequest` | xnu-12377 `ipc_port.h:162-166`：`ip_kobject`(:164) 与 `ip_nsrequest`(:165) **在同一个 union** → 同偏移；阻断同上 |

---

## 3. 任务 3：`KernelTextBase()` / `KernelSlide()` 的 xnu 头 / libxpf 依据（结论：仍 0）

### 3.1 xnu 头依据（`recovered/xnu-12377/round103/osfmk_arm64_arm_vm_init.c` 等）

- `osfmk/arm64/arm_vm_init.c:105` `SECURITY_READ_ONLY_LATE(vm_offset_t) vm_kernel_slide;`
- `:125-127` `SECURITY_READ_ONLY_LATE(unsigned long) gVirtBase; / gPhysBase; / gPhysSize;`
- `:395/:420` `return pa - gPhysBase + gVirtBase;`（`phystokv`）；`:435` `va - gVirtBase + gPhysBase`（`kvtophys`）
- `:1826-1827` `gVirtBase = args->virtBase; gPhysBase = args->physBase;`
- `osfmk/arm64/machine_routines.c:1913` `slid_vaddr = vaddr + vm_kernel_slide;`、`:1947` `return vaddr - vm_kernel_slide;`

→ text base = `gVirtBase` 这个**变量的内容**，slide = `vm_kernel_slide` 这个**变量的内容** —— 都是运行期内核内存里的值，不是符号地址、不是结构体偏移，xnu 头里没有任何常量可推。

### 3.2 libxpf 依据（`samples/unpacked/Payload/OPEN.app/Frameworks/libxpf.dylib` strings）

strings 里有 `kernelSymbol.gVirtBase` / `gPhysBase` / `gPhysSize` / `phystokv` / `ptov_table` / `pmap_bootstrap` / `arm_vm_init` / `iorvbar` 等，但：

1. **不在 `kGlobalItemNames[14]`** 里（14 项 = allproc / kernproc / rootvnode / pointer_mask / T1SZ_BOOT / proc.struct_size / vm_map.pmap / thread.machine_contextData / machine_CpuDatap / machine_kstackptr / thread.recover / mac_label_set / proc_apply_sandbox / exception_return）；
2. `kernelSymbol.*` 经 `ResolveItem` 拿的是**符号地址**，不是变量值（`gVirtBase` 符号地址 ≠ text base 值）；
3. 本机无内核内存读能力（无 kernelcache 样本）→ 无法取值。

### 3.3 代码落点

`src/kernel/VersionedOffsetProvider.cpp`：iOS 12–16 分支（约 :137 附近）`KernelTextBase()/Allproc()/KernelSlide()` 前补 6 行注释（goes `vm_kernel_slide` / `gVirtBase` / `phystokv` / `slid_vaddr` 出处）；RuntimeXpf 分支（约 :337 附近）补 5 行注释（libxpf strings 有但不可用的三条理由）。
**两处 `KernelTextBase()` / `KernelSlide()` 仍 `return 0;`**（测试断言两处各 ≥2 处 return 0 形态未被改）。

---

## 4. 差异记录（如实，不改硬编码表）

| 项 | 头算值 | iOS 12–16 硬编码表 | 说明 |
|---|---|---|---|
| `off_proc_p_list_le_next` | `0x00` | `0x08` | 头版本差异，差 8B |
| `off_proc_p_pid` | `0x60` | `0x68` | 头版本差异，差 8B |
| `ucred_gid` | `0x28` | `0x24` | 第 102 轮已知（0x24 恰为 `cr_ngroups` 偏移） |

**不改硬编码表**；`tests/test_round102_globals_struct_layout.py` 等既有断言表值不变。这三条在 `ConfigBranch.basis` / 报告 / 测试里如实记录，等真 kernelcache 验证后统一。

---

## 5. 测试

```
$ python3 tests/test_round103_struct_layout_verify.py
[info] round103_driver asserts=157 fails=0
[test_round103_struct_layout_verify] checks=155 fails=0
```

`tests/test_round103_struct_layout_verify.py`（`BASE_COMMIT="aa9590d"`）：

- **static**：行数 133 / 421 / 545；头文件 API 声明逐条（VerifyState / AnchorValue / AnchorCheck / VerifyStateOf / UnverifiedCount / ResetVerifyState / ConfigBranch / ConfigBranches / kConfigBranchCount / ConfigResolved / ConfigResolvedCount / ConfigCondition / VerifiedCount）；
  `kConfigBranches` 10 条正则抽出对拍顺序/值/resolved；`tools/xnu_layout_expand.py --tsv` 与 `--check` 输出对拍（`resolved 8 / 10`）；
  宏关键词（`LCK_MTX_USE_ARCH` / `lck_mtx_t` / `lck_rw_t` / `os_refcnt_t` / `__xnu_struct_group`（C++ 分支逐字）/ `SMR_POINTER` / `LIST_ENTRY` / `DEVELOPMENT || DEBUG` / `OS_REFCNT_DEBUG` / `WQ_OPAQUE_SIZE 40` / `VM_MAP_STORE_USE_RB`）；
  17 个头文件 + `SHA256SUMS.txt` 现场算 SHA256 比对；逐头文件关键行（`lck_mtx_tsid : 24;`、`decl_lck_mtx_data`、`#if __x86_64__ / LCK_MTX_USE_ARCH`、`} lck_rw_t; /* arm: 8 arm64: 16 x86: 16 */`、`struct os_refcnt`、`SMR_POINTER_DECL`、`WQ_OPAQUE_SIZE 40`、`uintptr_t prev : VM_ENTRY_PACKED_PTR_BITS;`、`gVirtBase`、`slid_vaddr = vaddr + vm_kernel_slide;` 等）；
  provider 注释关键词；`KernelTextBase()/KernelSlide()` 仍 `return 0;` 各 ≥2 处；候选不写 `fields_`；ucred getter 仍读 `fields_`；旧 API 未被破坏（对基线 `aa9590d` 去注释对拍）。
- **runtime driver**（`#include "../src/kernel/VersionedOffsetProvider.cpp"`，fake libxpf，g++ 真编译）：5 候选值 0x18/0x1c/0x20/0x28/0x28、默认 `UnverifiedCandidateCount()==5` / `VerifiedCount()==0` / 5 个 ucred getter 全 0；
  `AnchorVerifyWithStaticTable(15)==4` 且 `VerifiedCount()==4` 且 `CandidateState(kXpfUcredGID)==kVerifyConflict`；`AnchorVerify` 通用口 == 4；`ResetVerifyState()` 后 `AnchorVerifyWithGlobals()==0` 且 `VerifiedCount()==0`、`UnverifiedCandidateCount()==5`；
  `AnchorVerifyWithStaticTable(11)==0`（未知 major → nullptr 重置）；`KernelTextBase()==0`、`KernelSlide()==0`；
  `ConfigResolved(idx,...)` 对 8 项 resolved 返回 true 且值对、2 项 unresolved 返回 false、非 config-dependent 项返回 false、越界安全；`ConfigResolvedCount()==8`；`ConfigCondition` 文案非空；stdout 断言 `anchored=4` / `static15 anchored=4 verified=4` / `globals anchored=0` / `round103_driver checks=157 fails=0`。

### 回归（同步 3 处旧测试行数/计数断言后全绿）

| 测试 | 结果 | 同步项 |
|---|---|---|
| `test_round102_globals_struct_layout` | 122 + driver 252，fails=0 | 行数 465→545 / 77→133 / 226→421 |
| `test_round101_xpf_offset_evidence` | 79 + driver 233，fails=0 | — |
| `test_round100_xpf_runtime_wiring` | 78 + driver 40，fails=0 | 行数 465→545；`XpfPatchfinder::` 计数 2→3（第 102 轮 `GlobalItemNames` 调用已是 3） |
| `test_xpf_patchfinder_refactor` | 53，fails=0 | — |
| `test_xpf_useroffset` | 68 + 151，fails=0 | — |
| `test_globals_behavior` | 98 + 251，fails=0 | — |
| `test_sample_offsets` | 118 + 293，fails=0 | — |
| `test_status_offsets` | 210 + 51，fails=0 | — |
| `test_version_coverage` | 70 + 72，fails=0 | — |

---

## 6. 剩余缺口

1. **`KernelTextBase()` / `KernelSlide()` 仍 0**：需要真 kernelcache（`im4p`）内存读或 `kernelSymbol.*` 变量值解析能力才能拿，本机没有样本，不猜。
2. **`ip_kobject` / `ip_nsrequest` 两个 config-dependent 偏移仍未展开**：需补抓 `osfmk/arm/lock_types.h`（`hw_lck_ticket_t`）、`bsd/sys/event.h`（`struct klist`），并用真编译器（clang）对 `ipc_object` 位域打包做实测（GCC/Clang 对跨基类型位域打包有实现差异）→ 本机无 clang。
3. **3 处头算值 vs 硬编码表差异**（`p_list_le_next` 0x00 vs 0x08、`p_pid` 0x60 vs 0x68、`ucred_gid` 0x28 vs 0x24）：等真 kernelcache 交叉验证后统一，不改表。
4. **`VerifiedCount()` 默认 0 的锚点来源仍只有硬编码表**：`libxpf` 14 项 globals 无 ucred 字段名 → `AnchorVerifyWithGlobals()==0`；将来 libxpf 字典补上 `kernelStruct.ucred.*` 可直接喂进 `AnchorCheck`。
