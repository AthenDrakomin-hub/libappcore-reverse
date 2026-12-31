# recovered/xnu-12377 — XNU 源码头文件（第 102 轮抓取）

用途：第 102 轮「18 个 libxpf 无依据偏移 → 从 kernelcache struct 布局反推」的一手依据。
按 arm64 (AAPCS64) 结构布局规则，对 XNU 头文件里的 struct 定义逐字段推算字段偏移（见
`src/kernel/KernelStructLayout.cpp`）。

## 来源

| 项 | 值 |
|---|---|
| 仓库 | https://github.com/apple-oss-distributions/xnu |
| 分支 | `main` |
| 对应 tag | `xnu-12377.121.6`（`api.github.com/repos/apple-oss-distributions/xnu/tags` 首项，2026-12-31 查询） |
| 抓取方式 | `curl -sS https://raw.githubusercontent.com/apple-oss-distributions/xnu/main/<path>` |
| 抓取日期 | 2026-12-31 |

## 文件清单（SHA256）

| 本地文件 | 仓库路径 | 行数 | SHA256 |
|---|---|---|---|
| `bsd_sys_proc_internal.h` | `bsd/sys/proc_internal.h` | 1102 | `574ab558cfc7e2cb843014f2b000b3f7eba3c8bf210e0baefa661c232ef5e5cc` |
| `bsd_sys_proc_ro.h` | `bsd/sys/proc_ro.h` | 116 | `7bcf11cede670951ec3234f115d8189884efee778e2774f0bc5bf0dee6ec2e4d` |
| `bsd_sys_ucred.h` | `bsd/sys/ucred.h` | 228 | `25b62ef73d2cc2c58c5081e4fea84906d4bffeff428d60f9111ed67c280a6f0b` |
| `osfmk_kern_task.h` | `osfmk/kern/task.h` | 1619 | `6791720e2e7c4d1ed276c46d4413aa8279359c70d9b4d3443e879fe8266a516e` |
| `osfmk_kern_thread.h` | `osfmk/kern/thread.h` | 2026 | `09afc1ed9991774b226d6ed91672dcdfeea8669bcc7df98d19230aea182dda0c` |
| `osfmk_ipc_ipc_port.h` | `osfmk/ipc/ipc_port.h` | 1022 | `3ae68381dd03bde2e071f92561befdbd46e2cc2649662a00dfbb289bd111ad97` |
| `osfmk_vm_vm_map.h` | `osfmk/vm/vm_map.h` | 586 | `0a5deeb5ce27920a29cecfd02a1393a65a41f90b734b3b022cf05df495563a4e` |
| `osfmk_vm_vm_map_xnu.h` | `osfmk/vm/vm_map_xnu.h` | — | `d2cfc46aac0c0d0816d9b09750c5123d7b827b798d500746880ecadd3ecea428` |
| `security_label.h` | `security/_label.h` | — | `c572bbc0324d222e7c10682cb0b0c18658a910eca7864d9d2f56ed24619910d6` |
| `security_mac_internal.h` | `security/mac_internal.h` | 343 | `2ee9a46a225c57c00367d7d931301994cf64d43fefb7f3288f11757ceea5b309` |

> 注：`osfmk_vm_vm_map.h` 只含 API 声明，**没有** `struct vm_map` / `struct vm_map_entry` 定义；
> 实际定义在 `osfmk_vm_vm_map_xnu.h`（`struct vm_map_entry` :168、`struct _vm_map` :378）。
> `security_mac_internal.h` 只有外部化/内部化函数声明，**没有** `struct label` 定义；
> `struct label` 在 `security_label.h`（:86，`l_perpolicy[MAC_MAX_SLOTS]` :88；MAC_MAX_SLOTS 依
> `XNU_TARGET_OS_OSX` / `CONFIG_VNGUARD` 取 7 / 4 / 3）。

## 关键行号（KernelStructLayout.cpp 引用）

- `bsd_sys_proc_internal.h`: `struct proc` 271；`p_list` 273；`p_proc_ro` 277；`p_pid` 290
- `bsd_sys_proc_ro.h`: `struct proc_ro` 74；`pr_task` 76；`p_ucred`（SMR_POINTER）84
- `bsd_sys_ucred.h`: `struct ucred` 146；`cr_uid` 160；`cr_ruid` 161；`cr_svuid` 162；
  `cr_ngroups` 163；`cr_groups[NGROUPS]` 167；`#define cr_gid cr_groups[0]` 211
- `security_label.h`: `struct label` 86；`l_perpolicy[MAC_MAX_SLOTS]` 88；MAC_MAX_SLOTS 72/75/77
- `osfmk_kern_task.h`: `struct task` 220；`map` 243；`itk_space` 305
- `osfmk_ipc_ipc_port.h`: `struct ipc_port` 118；`ip_kobject` 164；`ip_nsrequest` 165；
  `ip_srights` 192；`ip_sorights` 193（**无 `ip_rights` 字段**）
- `osfmk_vm_vm_map_xnu.h`: `struct vm_map_entry` 168；`links` 169；`struct _vm_map` 378；`hdr` 380

---

## 第 104 轮补抓（round104/，9 个文件）

用途：第 103 轮留下的 2 个 config-dependent 偏移（`off_ipc_port_ip_kobject` / `off_ipc_port_ip_nsrequest`）
靠它们展开 —— `struct ipc_object` / `struct waitq` / `struct ipc_mqueue` 三处未展开尺寸的补齐。

抓取方式同前：`curl -sS https://raw.githubusercontent.com/apple-oss-distributions/xnu/main/<path>`（2026-12-31）。

| 本地文件（recovered/xnu-12377/round104/） | 仓库路径 | SHA256 |
|---|---|---|
| `bsd_sys_event.h` | `bsd/sys/event.h` | `a172b971272e10ced09ea58b2d74aea333901b8a7ed27864a261df79adc4714c` |
| `osfmk_arm_lock.h` | `osfmk/arm/lock.h` | `ee8fa353bb1444afab4573485f86b1d067be911280088c1bcabdd15701ecbd24` |
| `osfmk_ipc_ipc_types.h` | `osfmk/ipc/ipc_types.h` | `71adf2d6bbe806b84a3cfe2dfaacb6c671fda2ff0fe07bea9c2e89064160d6a4` |
| `osfmk_kern_mpsc_queue.h` | `osfmk/kern/mpsc_queue.h` | `361d9a14e9b024f346dffe9c040512b0bd41fa977c29980083d44e8e334b95ec` |
| `osfmk_kern_priority_queue.h` | `osfmk/kern/priority_queue.h` | `673ab1518e2812d69d72e528a614361b40dbe6b382fdc51fe69e3f9f92e45076` |
| `osfmk_kern_ticket_lock.h` | `osfmk/kern/ticket_lock.h` | `7a2bc82c1e033a98521981bcacc13ed4f31fed6741bae1a5c05853beada40d23` |
| `osfmk_kern_locks.h` | `osfmk/kern/locks.h` | `3563a9b9641b1c0861d888821c9858900a8147a295d8b8cba9f1a048b5e4882a` |
| `osfmk_mach_message.h` | `osfmk/mach/message.h` | `ad64b7b413b42e196dc43a54a5978aa049b9133db1fe9369893f12ad4718c615` |
| `osfmk_mach_port.h` | `osfmk/mach/port.h` | `0ec7d265d9d27ea8911506038edbf7e14498340661470157ea31913736c3473c` |

> 后 3 个（`osfmk_kern_locks.h` / `osfmk_mach_port.h` / `osfmk_mach_message.h`）是
> 第 104 轮同批抓取、先前只在 `.slb-scratch/round104_xnu/` 暂存，第 105 轮补入 recovered
> 存档（不参与 ipc_port 算式；`locks.h` 是 `hw_lck_ticket_t` 的 deprecated 指向目标，
> `mach/port.h:144/156` 是 `ipc_port_t` / `mach_port_t` 的 typedef，`mach/message.h:603`
> 是 `mach_msg_header_t` 的收尾行）。

### 第 104 轮关键行号

- `osfmk_kern_ticket_lock.h`: `typedef union hw_lck_ticket_s` 116；`uint32_t lck_value` 131 →
  **`hw_lck_ticket_t` = 4B align 4**（第 103 轮 blocker 里写「定义在 osfmk/arm/lock_types.h」是错的）
- `bsd_sys_event.h`: `SLIST_HEAD(klist, knote)` 375；`bsd/sys/queue.h:242-249` 的 SLIST_HEAD 宏
  → `struct klist { struct knote *slh_first; }` = 8B align 8
- `osfmk_ipc_ipc_types.h`: `__enum_decl(ipc_object_type_t, uint8_t, {...})` 219 → 1 字节 enum
  （解开 ipc_object union 位域打包的关键）
- `osfmk_kern_priority_queue.h`: `struct priority_queue_sched_max` 271 → `pq_root` 1 指针 8B
- `osfmk_kern_mpsc_queue.h`: `struct mpsc_queue_chain` 50 → `mpqc_next` 1 指针 8B
- `osfmk_arm_lock.h`: deprecated stub（`#warning This header is deprecated. Use <kern/locks.h> instead.`），
  无 `hw_lck_ticket_t`；**404 路径**（本轮抓取返回 `404: Not Found`）：
  `osfmk/arm/lock_types.h`、`osfmk/arm64/lock.h`、`osfmk/arm64/lock_types.h`

### 第 104 轮展开结果（本地 gcc 探针 tools/xnu_ipc_port_layout_probe.c 实测）

`gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 tools/xnu_ipc_port_layout_probe.c -o .slb-scratch/round104_layout_probe && .slb-scratch/round104_layout_probe`

| 量 | 值 |
|---|---|
| `sizeof(struct ipc_object)` | 16（align 8） |
| `sizeof(struct waitq)` | 32（align 16，WQ_OPAQUE_ALIGN=16） |
| `sizeof(struct ipc_mqueue)` | 32（align 8） |
| `sizeof(struct ipc_port)` | 160（align 16） |
| `offsetof(struct ipc_port, ip_object)` | 0x00 |
| `offsetof(struct ipc_port, ip_waitq)` | 0x10 |
| `offsetof(struct ipc_port, ip_messages)` | 0x30 |
| `offsetof(struct ipc_port, ip_receiver)` | 0x50 |
| **`offsetof(struct ipc_port, ip_kobject)`** | **0x58** |
| **`offsetof(struct ipc_port, ip_nsrequest)`** | **0x58**（与 ip_kobject 同一 union，ipc_port.h:163-166） |
