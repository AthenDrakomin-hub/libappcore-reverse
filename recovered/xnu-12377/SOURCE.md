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
