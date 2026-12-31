# 第 104 轮：补抓 xnu-12377 缺失头 → ipc_port 的 ip_kobject / ip_nsrequest 展开为 0x58（10 / 10 全 resolved）

日期：2026-12-31
基线 commit：`e92b6db`（第 103 轮）

## 0. 概述

第 103 轮留了 2 个 config-dependent 偏移阻断（`off_ipc_port_ip_kobject` / `off_ipc_port_ip_nsrequest`），
阻断点是三个「未展开类型」：`struct ipc_object` / `struct waitq` / `struct ipc_mqueue`（依赖 `hw_lck_ticket_t`、
`struct klist`、`priority_queue_sched_max`）。本轮把缺口收掉：

1. **补抓 xnu-12377 头**（6 个文件 → `recovered/xnu-12377/round104/` + `SHA256SUMS.txt`）：
   `bsd/sys/event.h`（`SLIST_HEAD(klist, knote)`）、`osfmk/kern/ticket_lock.h`（`hw_lck_ticket_t`）、
   `osfmk/ipc/ipc_types.h`（`ipc_object_type_t` = 1 字节 enum）、`osfmk/kern/priority_queue.h`、
   `osfmk/kern/mpsc_queue.h`、`osfmk/arm/lock.h`（deprecated stub）。
   **纠正第 103 轮 blocker 文案**：`hw_lck_ticket_t` 不在 `osfmk/arm/lock_types.h`（该路径 404），
   在 `osfmk/kern/ticket_lock.h:116-131`。
2. **本地 gcc 探针展开 ipc_port 前导链**（`tools/xnu_ipc_port_layout_probe.c`，正式保留）：
   `sizeof(ipc_object)=16 align8` / `sizeof(waitq)=32 align16`（`WQ_OPAQUE_ALIGN=16`）/
   `sizeof(ipc_mqueue)=32` / `sizeof(ipc_port)=160` → **`offsetof(ipc_port, ip_kobject) = 0x58 == offsetof(ipc_port, ip_nsrequest)`**
   （`ipc_port.h:163-166` 同一 union）。
3. **`kConfigBranches` 10 / 10 resolved**：`tools/xnu_layout_expand.py` 的 `STRUCTS` 补 5 个 ipc 结构 +
   `IPC_PORT_PREFIX` + `STRUCT_ALIGNMENTS`（waitq 16 对齐）→ idx14 / idx16 = `0x58`，`--check` 期望 10/10；
   `src/kernel/KernelStructLayout.cpp` 的 `kConfigBranches` idx14/16 改 `0x58, true`，`ConfigResolvedCount() == 10`。

改动文件：

| 文件 | 基线行数 | 现行数 |
|---|---|---|
| `include/kernel/KernelStructLayout.h` | 133 | **137**（注释 8/10 → 10/10 + 第 104 轮说明） |
| `src/kernel/KernelStructLayout.cpp` | 421 | **438**（kConfigBranches idx14/16 → 0x58 true + basis） |
| `tools/xnu_layout_expand.py` | 355 | **448**（ipc 5 结构 + IPC_PORT_PREFIX + 16 对齐 + 10/10） |
| `tools/xnu_ipc_port_layout_probe.c` | — | **新增 178**（gcc 探针，正式工具） |
| `tests/test_round104_ipc_port_offsets.py` | — | **新增 406**（111 断言 + driver 58 断言） |
| `tests/test_round103_struct_layout_verify.py` | 477 | 同步（8 → 10，行数 137/438） |
| `recovered/xnu-12377/round104/` | — | 新增 6 个头 + `SHA256SUMS.txt` |
| `recovered/xnu-12377/SOURCE.md` | — | 补第 104 轮抓取表 + 关键行号 + 探针实测表 |
| `PROTOCOL.md` | 976 | 977（+1 行第 104 轮摘要） |
| `reports/round104_ipc_port_offsets.md` | — | 本文件 |

---

## 1. 任务 1：补抓缺失头（recovered/xnu-12377/round104/）

抓取方式：`curl -sS https://raw.githubusercontent.com/apple-oss-distributions/xnu/main/<path>`（2026-12-31，
仓库 `apple-oss-distributions/xnu` main，tag `xnu-12377.121.6`）。

| 本地文件 | 仓库路径 | SHA256 |
|---|---|---|
| `bsd_sys_event.h` | `bsd/sys/event.h` | `a172b971272e10ced09ea58b2d74aea333901b8a7ed27864a261df79adc4714c` |
| `osfmk_arm_lock.h` | `osfmk/arm/lock.h` | `ee8fa353bb1444afab4573485f86b1d067be911280088c1bcabdd15701ecbd24` |
| `osfmk_ipc_ipc_types.h` | `osfmk/ipc/ipc_types.h` | `71adf2d6bbe806b84a3cfe2dfaacb6c671fda2ff0fe07bea9c2e89064160d6a4` |
| `osfmk_kern_mpsc_queue.h` | `osfmk/kern/mpsc_queue.h` | `361d9a14e9b024f346dffe9c040512b0bd41fa977c29980083d44e8e334b95ec` |
| `osfmk_kern_priority_queue.h` | `osfmk/kern/priority_queue.h` | `673ab1518e2812d69d72e528a614361b40dbe6b382fdc51fe69e3f9f92e45076` |
| `osfmk_kern_ticket_lock.h` | `osfmk/kern/ticket_lock.h` | `7a2bc82c1e033a98521981bcacc13ed4f31fed6741bae1a5c05853beada40d23` |

**404 的路径**（`raw.githubusercontent.com` 返回 `404: Not Found`）：

- `osfmk/arm/lock_types.h`
- `osfmk/arm64/lock.h`
- `osfmk/arm64/lock_types.h`

### 1.1 关键一手依据（行号）

- `osfmk/kern/ticket_lock.h:116-131`：`typedef union hw_lck_ticket_s { struct { uint8_t lck_type; uint8_t lck_valid:1, lck_is_pv:1, lck_unused:6; union { struct { uint8_t cticket; uint8_t nticket; }; uint16_t tcurnext; }; }; uint32_t lck_value; } hw_lck_ticket_t;`
  → **4B align 4**。（第 103 轮 blocker 里写「定义在 osfmk/arm/lock_types.h」是错的：该路径不存在；
  `osfmk/arm/lock.h` 只是 `#warning This header is deprecated. Use <kern/locks.h> instead.` 的 stub。）
- `bsd/sys/event.h:375`：`SLIST_HEAD(klist, knote);` + `bsd/sys/queue.h:242-249`（`SLIST_HEAD(name,type)` = `struct name { struct type *slh_first; }`）
  → **`struct klist` = 8B align 8**。
- `osfmk/ipc/ipc_types.h:219`：`__enum_decl(ipc_object_type_t, uint8_t, { … IOT_PORT_SET, IOT_PORT … })`
  → **1 字节 enum**（解开 `ipc_object` union 位域打包的关键）；`ipc_object_state_t` = `__enum_closed_decl(…, uint8_t, …)`（`ipc_object.h`）。
- `osfmk/kern/priority_queue.h:271`：`struct priority_queue_sched_max { struct priority_queue_entry_sched *pq_root; }` → 1 指针 8B。
- `osfmk/kern/mpsc_queue.h:50-56`：`struct mpsc_queue_chain { struct mpsc_queue_chain *mpqc_next; }` → 1 指针 8B。

---

## 2. 任务 2：ipc_port 前导展开（本地 gcc 探针）

探针：`tools/xnu_ipc_port_layout_probe.c`（178 行，镜像 xnu-12377 头的选段），编译命令：

```bash
gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 tools/xnu_ipc_port_layout_probe.c -o .slb-scratch/round104_layout_probe \
  && .slb-scratch/round104_layout_probe
```

（`-DWQ_OPAQUE_ALIGN=16` 必需：`struct waitq` 带 `__attribute__((aligned(WQ_OPAQUE_ALIGN)))`，宏在 `osfmk/kern/waitq.h` 定义为 16。）

实测输出（关键）：

```
sizeof(ipc_object)            = 16 (align 8)
sizeof(hw_lck_ticket_t)       = 4
sizeof(waitq)                 = 32 (align 16)
sizeof(struct klist)          = 8
sizeof(ipc_mqueue)            = 32 (align 8)
sizeof(ipc_port)              = 160 (align 16)

ipc_port.ip_object            = 0x0
ipc_port.ip_waitq             = 0x10
ipc_port.ip_messages          = 0x30
ipc_port.ip_receiver          = 0x50
ipc_port.ip_kobject           = 0x58   ← 目标
ipc_port.ip_nsrequest         = 0x58   ← 同一 union，同偏移
```

### 2.1 展开算式（与 `tools/xnu_layout_expand.py` 逐项一致）

**struct ipc_object**（`osfmk_ipc_ipc_object.h:220-249`，16B align 8）：

| 字段 | 偏移 | 尺寸 | 依据 |
|---|---|---|---|
| `union{ 位域struct; io_bits }` | 0x00 | 4 | `io_type` 1B（`ipc_object_type_t` 是 uint8 enum）+ `io_state:3 \| io_filtered:1 \| __io_unused1:4` 共 1B（同一 uint8 存储单元）+ `io_label_lock` bool 1B + `__io_unused2` 1B → 4B；`io_bits` = `natural_t`(uint32) 4B → union 4B |
| `io_references` | 0x04 | 4 | `os_ref_atomic_t` = `_Atomic(uint32_t)`（同 os_refcnt_t） |
| `iol_pointer`（union） | 0x08 | 8 | 6 个成员全 8B 指针/`unsigned long` → 8 |

**struct waitq**（`osfmk_kern_waitq.h:272-283` `WAITQ_HDR` + `:305-308` `struct waitq`，32B align 16）：

| 字段 | 偏移 | 尺寸 | 依据 |
|---|---|---|---|
| `WAITQ_FLAGS` 位域 struct | 0x00 | 4 | arm64 `waitq_flags_t` = `uint32_t` → 存储单元 4B；`waitq_type:3` + `fifo:1` + `preposted:1` + `eventmask:27` = 32 bit |
| `waitq_interlock` | 0x04 | 4 | `hw_lck_ticket_t`（`ticket_lock.h:116-131`） |
| `waitq_padding[sizeof(waitq_flags_t) - sizeof(hw_lck_ticket_t)]` | 0x08 | **0** | 4 − 4 = 0 长度数组，不占位（探针 `waitq.waitq_queue=0x08` 证实） |
| `waitq_queue`（union） | 0x08 | 8 | `circle_queue_head_t` = 1 指针；`priority_queue_sched_max` = 1 指针（`priority_queue.h:271`）；`turnstile*` 指针 → 8 |
| `waitq_links`（union） | 0x10 | 8 | `circle_queue_head_t` / `waitq_link_list_t` / `void*` / `mpsc_queue_chain` 全 8B → 8 |

→ 结构体 24B 但 `__attribute__((aligned(16)))` → **sizeof = 32**（这一步是 0x58 的关键：
`ip_waitq` 把 `ip_messages` 推到 0x30，否则得 0x50）。

**struct klist**（`bsd/sys/event.h:375` `SLIST_HEAD(klist, knote)` + `queue.h` SLIST_HEAD 宏）：
`struct klist { struct knote *slh_first; }` = **8B**。

**struct ipc_mqueue**（`osfmk_ipc_ipc_mqueue.h:83-116`，32B align 8）：

| 字段 | 偏移 | 尺寸 |
|---|---|---|
| `imq_messages`（circle_queue_head_t） | 0x00 | 8 |
| `imq_seqno`（mach_port_seqno_t） | 0x08 | 4 |
| `imq_receiver_name`（mach_port_name_t） | 0x0c | 4 |
| `imq_msgcount` | 0x10 | 2 |
| `imq_qlimit` | 0x12 | 2 |
| `imq_context` | 0x14 | 4 |
| `union{ struct klist; knote*; turnstile*; thread_t; thread_t }` | 0x18 | 8 |

→ sizeof = 32。

**struct ipc_port 前导**（`osfmk_ipc_ipc_port.h:118-166`）：

| 段 | 偏移 | 尺寸 | 依据 |
|---|---|---|---|
| `ip_object` | 0x00 | 16 | `struct ipc_object` |
| `union{ WAITQ_FLAGS(ip_waitq,…); struct waitq }` | 0x10 | 32 (align 16) | max(4, 32) = 32；16 对齐 → 从 0x10 起 |
| `ip_messages` | 0x30 | 32 | `struct ipc_mqueue` |
| `union{ ip_receiver; ip_destination; ip_timestamp }` | 0x50 | 8 | 3 个 8B 成员 |
| **`union{ uintptr_t ip_kobject; struct ipc_port* ip_nsrequest }`** | **0x58** | 8 | 同一 union（`ipc_port.h:163-166`）→ 两个偏移相同 |

链式自洽：`0x10 + 32 = 0x30` → `0x30 + 32 = 0x50` → `0x50 + 8 = 0x58`。

---

## 3. 任务 3：`kConfigBranches` 10 / 10（两处改动）

### 3.1 `src/kernel/KernelStructLayout.cpp`（421 → 438 行）

- `kConfigBranches` 的 **idx14 `off_ipc_port_ip_kobject`**：
  `value = 0x58`, `resolved = true`，
  condition = `arm64 RELEASE（__x86_64__=0；MACH_KERNEL_PRIVATE=1；WQ_OPAQUE_ALIGN=16）：ipc_object 16B align8 → ip_waitq union 32B align16 → ipc_mqueue 32B → ip_receiver union 8B`，
  basis 写全 5 段算式 + 行号（`ipc_port.h:119-166` / `ipc_object.h:220-249` / `waitq.h:272-283,305-308` /
  `ticket_lock.h:116-131` / `ipc_mqueue.h:83-116` / `event.h:375`）+ gcc 探针命令与结果。
- **idx16 `off_ipc_port_ip_nsrequest`**：`value = 0x58`, `resolved = true`，
  condition = 「同 ip_kobject（`ipc_port.h:163-166` 同一 union）」，basis 指回同一前导链并给探针实测 `offsetof(ip_nsrequest)=0x58`。
- `ConfigResolvedCount()` 结果 → **10**（原 8）；`ConfigResolved(14/16, &v)` 由 `false` 变 `true` 且 `v == 0x58`。

### 3.2 `include/kernel/KernelStructLayout.h`（133 → 137 行）

- `ConfigResolvedCount()` 注释 `8 / 10` → `10 / 10（第 104 轮补齐 ipc_port 两项）`；
- 在 config-dependent 段头补第 104 轮说明（补抓的 5 个头 + `ip_kobject / ip_nsrequest = 0x58` → resolved 10/10，无阻断项）。

### 3.3 `tools/xnu_layout_expand.py`（355 → 448 行）

- `STRUCTS` 新增：`struct ipc_object` / `hw_lck_ticket_t` / `struct waitq` / `struct klist` / `struct ipc_mqueue`；
- 新增 `IPC_PORT_PREFIX`（5 段：ip_object → ip_waitq union → ip_messages → ip_receiver → ip_kobject union）；
- 新增 `STRUCT_ALIGNMENTS = {"struct waitq": 16}`；`size_align_of` 把结构级 `aligned(N)` 计入
  （总大小向上对齐 N，`layout()` / `field_offsets()` 的对齐上限 8 → 16）；
  **不处理这个 16 对齐会得到 0x50（错），处理后才与 gcc 探针一致得 0x58**；
- `BLOCKED{}` → `RESOLVED_104{}`（保留三结构的展开依据溯源）；
- idx14 / idx16 → `0x58, resolved=True`；`--check` 期望 `n_res == 10`，输出 `resolved 10 / 10   unresolved 0`。

---

## 4. 差异 / 纠错记录（如实记录，不改旧表）

| 项 | 第 103 轮写法 | 第 104 轮更正 |
|---|---|---|
| `hw_lck_ticket_t` 定义位置 | 「定义在 `osfmk/arm/lock_types.h`」 | **`osfmk/kern/ticket_lock.h:116-131`**；`osfmk/arm/lock_types.h` 404（raw 不存在）、`osfmk/arm/lock.h` 是 deprecated stub |
| `ip_kobject` / `ip_nsrequest` | 0（阻断） | **0x58**（gcc 探针 offsetof 实测，解析式逐段可核） |
| `ConfigResolvedCount()` | 8 | **10** |

（既有差异继续保留、不改硬编码表：`p_list.le_next` 头算 0x00 vs 表 0x08；`p_pid` 头算 0x60 vs 表 0x68；
`ucred cr_gid` 头算 0x28 vs 表 0x24 —— 见第 103 轮报告。）

---

## 5. 测试

- 新增 `tests/test_round104_ipc_port_offsets.py`：**111 断言 + driver 58 断言，fails=0**。
  - 静态：`round104/` 6 文件存在 + 现场算 SHA256 与 `SHA256SUMS.txt` 对拍；关键定义在正确文件
    （`hw_lck_ticket_t`@ticket_lock.h / `SLIST_HEAD(klist, knote)`@event.h / `__enum_decl(ipc_object_type_t, uint8_t`@ipc_types.h /
    `priority_queue_sched_max` / `mpsc_queue_chain` / arm lock.h 是 deprecated stub 且不含 `hw_lck_ticket_t`）；
    `kConfigBranches` idx14/16 == `0x58` `true` 且 condition/basis 不再含「阻断」、点名 `hw_lck_ticket_t` / `ticket_lock.h` / `struct klist` / `0x58`；
    头文件 `10 / 10` 且无 `8 / 10` 残留；脚本 `STRUCT_ALIGNMENTS` / `min(a, 16)` / `--tsv` 0x58 / `--check` 0 + `resolved 10 / 10` + `unresolved 0`；
    `SOURCE.md` 记 round104；行数 137 / 438。
  - 运行时 A（gcc 探针真编译真跑）：sizeof / align 4 项 + offsetof 6 项 + 链式自洽 3 条。
  - 运行时 B（g++ driver 直调 `KernelStructLayout`）：`ConfigResolvedCount()==10`、
    `ConfigResolved(14/16)==0x58`、其余 8 项值不变、非 config-dependent 仍 false、门禁语义不变
    （`CandidateCount()==5` / `UnverifiedCount()==5` / `VerifiedCount()==0`）。
- 同步 `tests/test_round103_struct_layout_verify.py`：`CONFIG_EXPECT` 10 项、`CONFIG_BLOCKED=[]`、
  `ConfigResolvedCount()==10`、`n_res==10` / `n_blk==0`、`ConfigResolved(idx14/16)==0x58`、
  行数断言 137 / 438 → **157 checks + driver 157 asserts，fails=0**。

复现命令：

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tools/xnu_layout_expand.py --check          # resolved 10 / 10   unresolved 0，exit 0
gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 tools/xnu_ipc_port_layout_probe.c -o .slb-scratch/round104_layout_probe \
  && .slb-scratch/round104_layout_probe | grep -E "sizeof\(ipc_|ip_kobject|ip_nsrequest"
python3 tests/test_round104_ipc_port_offsets.py     # checks=111 fails=0；round104_driver asserts=58 fails=0
python3 tests/test_round103_struct_layout_verify.py # checks=157 fails=0；round103_driver asserts=157 fails=0
```
