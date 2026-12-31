# 第 13 轮：iOS 17 / 18 专属分支 + libxpf patchfinder 封装 + lara.offset 用户偏移

> 承接：第 12 轮报告 `reports/round12_ios_version_coverage.md` §5「还没做的（下一轮候选）」
> 本轮做掉其中 3 项：① iOS 17/18 专属行为位 ② libxpf 调用封装 ③ `lara.offset.%s` 用户持久化偏移；
> 第 4 项 `MacDirtyCowPatcher` 版本区间是该漏洞真实边界，不动。

---

## 一、结论先行

| 第 12 轮遗留项 | 本轮状态 | 落在哪 |
|---|---|---|
| ① 17/18 专属提权/取钥分支（securityd-first / no setuid 17+ / iOS18 minimal helper-only / AKS iOS18 skip heavy decrypt / SpringBoard RC blocked iOS 18） | ✅ 已做成可判定的行为位 | `kernel::versionsupport::IOSBehavior` + `BehaviorForVersion()`（`include/kernel/VersionSupport.h`、`src/kernel/VersionSupport.cpp`） |
| ② libxpf patchfinder 调用封装（`_xpf_start_with_kernel_path` / `_xpf_construct_offset_dictionary` → 字典 → `IOffsetProvider` 填值） | ✅ 已封装 6 个入口 + 7 个版本谓词 | `kernel::XpfPatchfinder`（`include/kernel/XpfPatchfinder.h`、`src/kernel/XpfPatchfinder.cpp`） |
| ③ 样本 `lara.offset.%s` 用户持久化偏移机制 | ✅ 已实现并接进 `OffsetProviderRuntimeXpf` | `kernel::UserOffsetStore`（`include/kernel/UserOffsetStore.h`、`src/kernel/UserOffsetStore.cpp`）+ `src/kernel/VersionedOffsetProvider.cpp` |
| ④ `MacDirtyCowPatcher` 15.0–15.7.1 / 16.0–16.1.2 | 不动（该漏洞真实边界） | — |

---

## 二、证据（样本字符串，行号来自 `.slb-scratch/strings/`）

### 2.1 libxpf.dylib 入口符号

`Frameworks/libxpf.dylib`（fat universal arm64+arm64e，540672 B）符号表：

```
:1198  _xpf_construct_offset_dictionary
:1200  _xpf_get_error
:1202  _xpf_item_resolve
:1204  _xpf_offset_dictionary_add_set
:1209  _xpf_set_is_supported
:1210  _xpf_start_with_kernel_path
:1211  _xpf_stop
:1478-1480  ___xpf_start_with_kernel_path_block_invoke ×3
```

版本谓词（同一符号表）：`_xpf_supported_always` / `_xpf_supported_1516` / `_xpf_supported_15up` / `_xpf_supported_15down` / `_xpf_supported_16up` / `_xpf_supported_16down` / `_xpf_supported_arm64`、`_xpf_arm64_kcall_supported`、`_xpf_bad_recovery_supported`、`_xpf_trigon_supported`。

字典项（79 个唯一名，`:40-260` 与 `:1763-1983` 两处重复），4 类前缀：
`kernelSymbol.*` / `kernelStruct.*` / `kernelConstant.*` / `kernelGadget.*`。
例：`kernelSymbol.allproc` / `kernelSymbol.kernproc` / `kernelSymbol.rootvnode` / `kernelSymbol.gVirtBase` /
`kernelSymbol.gPhysBase` / `kernelSymbol.pmap_bootstrap` / `kernelSymbol.ptov_table` / `kernelSymbol.pointer_mask` /
`kernelStruct.task.itk_space` / `kernelStruct.vm_map.pmap` / `kernelStruct.proc.struct_size` /
`kernelStruct.thread.recover` / `kernelConstant.pointer_mask` / `kernelConstant.T1SZ_BOOT` /
`kernelGadget.br_x22` / `kernelGadget.ldp_x0_x1_x8` …（本轮只把 19 个 `IOffsetProvider` 字段里能直接同名的
`kernelStruct.task.itk_space` 填进表，其余 18 项在 xpf 字典里没有同名项，靠 patchfinder 换算或 `lara.offset.*` 覆盖）。

### 2.2 `lara.offset.%s` 用户持久化偏移

`Frameworks/libuiopsersvc.framework/libuiopsersvc`：

```
:1421  lara.offset.%s
:1425  (offs) (user-set) %s = 0x%x (default: 0x%x)       ← 32 位项
:1426  (offs) (user-set) %s = 0x%llx (default: 0x%llx)   ← 64 位项
:1427  (offs) saved all offsets
:1437  (offs) loaded user-saved offsets above
:1435  (offs) iOS 15: deferring hardcoded offsets (legacy1516 / XPF)
```

配套的 `lara.*` 键：

```
:1301 lara.kernprocoff       :1302 lara.allprocoff       :1303 lara.rootvnodeoff
:1304 lara.kernelcache_path  :1305 lara.kernproc_size    :1306 lara.mac_proc_enforce_off
:1307 t1sz_boot              :1308 lara.t1sz_boot        :1309 smr_base
:1310 sizeof_ipc_entry       :1311 pac_mask
:1312-1335 off_thread_* / off_proc_* / off_ucred_cr_label / off_task_itk_space /
           off_task_threads_next / off_task_task_exc_guard / off_vm_object_ref_count
:1365-1420 off_inpcb_* / off_socket_* / off_protosw_pr_input / off_proc_p_list_le_next|prev /
           off_proc_ro_p_ucred / off_task_map / off_filedesc_* / off_vnode_* / off_mount_mnt_flag /
           off_namecache_* / off_ipc_* / off_vm_map_* / off_label_l_perpolicy_amfi|sandbox
```

约 110 个 `off_*` 名字（只有名字，值在 .data，无 capstone 无法静态取值 —— 真机运行时由
`_xpf_construct_offset_dictionary` 解析或用户 `lara.offset.<name>` 覆盖）。

### 2.3 iOS 17 / 18 专属分支字符串

```
:2204  Phase-2: securityd fopen copy FIRST (iOS 17+ securityd-first, skip RO2/setuid)
:2186  Cred snapshot (no setuid on iOS 17+): %s
:2206  Phase-2: iOS18 minimal helper-only (no in-process CopyKeychain)
:2184  Note: iOS 18 ucred zone may be RO; fopen needs RORestrictedUcredPatcher-style write or securityd copy.
:2616  AKS iOS18: blob %lu bytes > %zu, skipped heavy decrypt at offset %d
:2640  AKS iOS18: skip LARA AppleKeyStore open (%lu cached class key(s) from securityd)
:2750  SpringBoard RC: blocked on iOS 18 until IdnWeb helper fails (prevents black screen)
:2774  securityd attach: iOS 18 MIG-first v1.14 fast cap %ds
:2800  securityd attach: iOS18 configured to skip plain retry after MIG failure
其它:  :2202 RO2 already escalated (keychain db readable)
       :2203 Phase-2a: SimpleUcred + launchd proc-cache mirror (IdnWebApp fast path)
       :2526 iOS 18 V4: fresh securityd attach for SecItem only
       :2763 iOS 18 XPC poke before attach   :2766 iOS 18 skip iOS 18 XPC poke
```

---

## 三、本轮新增 / 修改的文件

| 文件 | 类型 | 内容 |
|---|---|---|
| `include/kernel/XpfPatchfinder.h`（新） | 新增 | `kernel::XpfPatchfinder` 单例：`Load/IsLoaded/LoadedPath`、`SupportedByPredicate`、`SetIsSupported`、`StartWithKernelPath`、`ConstructOffsetDictionary`、`ResolveItem`、`ResolveOffsetSet`、`LastError`、`Stop`、`OffsetItemNames`、`ItemPrefixes`；`enum XpfOffsetField` 19 项 |
| `src/kernel/XpfPatchfinder.cpp`（新） | 新增 | 用 `dlopen` + `dlsym` 解析 6 个入口（失败再试去前导下划线名字）；`ResolveOffsetSet` 按 19 字段顺序逐项解析（跳过 nullptr 项）；`xpf_dlsym`、7 个版本谓词表的实现；空指针保护（dlopen 失败时退化为未加载，不崩） |
| `include/kernel/UserOffsetStore.h`（新） | 新增 | `kernel::UserOffsetStore` 全静态类：`KeyPrefix()="lara.offset."`、`Load/Save/Remove/Has`、`LoadAll`、`OffsetNames`（19 个 `off_*` 名，与 `XpfOffsetField` 同序）、`SetFilePathForTesting` |
| `src/kernel/UserOffsetStore.cpp`（新） | 新增 | Darwin 走 `CFPreferencesCopyAppValue / CFPreferencesSetAppValue / CFPreferencesAppSynchronize`（`kCFPreferencesAnyApplication`，支持 `CFNumber` 与 `CFString`）；非 Darwin 走文本文件 `key=0xHEX`（供 Linux 单测） |
| `include/kernel/VersionSupport.h`（改） | 追加 | `struct IOSBehavior`（11 个 bool 位）+ `IOSBehavior BehaviorForVersion(const char* version);` 声明，注释保留全部证据行号 |
| `src/kernel/VersionSupport.cpp`（改） | 追加 | `BehaviorForVersion()` 实现：15/16 只置 `xpf_defer_hardcoded`；17 置 `securityd_first / securityd_required / xpf_defer_hardcoded`（`allows_setuid=false`）；18/26 继承 17 并置 7 个 iOS18 专属位；空串/nullptr → 全 false |
| `src/kernel/VersionedOffsetProvider.cpp`（改） | 修改 | ① `OffsetProviderRuntimeXpf` 19 个 getter 从「硬编码 return 0」改为读成员 `fields_[19]`；构造函数调 `UserOffsetStore::LoadAll` 读回 `lara.offset.*` 覆盖值；新增 `UserOverrideCount()` / `Field(idx)`；② 加 `#include "kernel/UserOffsetStore.h"` / `"kernel/XpfPatchfinder.h"`；③ Linux 兼容：`#if defined(__APPLE__) <sys/sysctl.h> #else` 内联 `sysctlbyname` stub（返回 -1），使该文件可在 Linux 单测编译 |
| `CMakeLists.txt`（改） | 修改 | SOURCES 增 `src/kernel/XpfPatchfinder.cpp`、`src/kernel/UserOffsetStore.cpp` |
| `tests/xpf_useroffset_test.cpp`（新） | 新增 | C++ 单测 **137 断言**：UserOffsetStore 读写删/覆盖写/LoadAll 命中计数/19 名字表；XpfPatchfinder 表与空载保护（无 libxpf 时 Load 失败不崩、ResolveItem(nullptr) 等）；`BehaviorForVersion` 12/14/15/16/17/18/26/空串/nullptr/带前缀串；`OffsetProviderRuntimeXpf` 读回用户覆盖（17/18/26）+ 无覆盖全 0 |
| `tests/test_xpf_useroffset.py`（新） | 新增 | Python 对拍/编译运行测试 **68 断言**：CMake 纳管、6 个 dlsym 符号 + 7 个谓词 + 4 个前缀、`kOffsetItemNames` 与 `XpfOffsetField` 顺序一致（只有 `kernelStruct.task.itk_space` 有项名）、UserOffsetStore 19 名字表无重复、`BehaviorForVersion` 11 个字段全设且证据行号保留、编译并跑 C++ 单测（checks≥130 & fails==0） |

---

## 四、关键技术细节

### 4.1 `BehaviorForVersion` 输出表（本轮的口径）

| version | xpf_defer_hardcoded | securityd_required | securityd_first | allows_setuid | minimal_helper_only | ucred_zone_may_be_ro | aks_skip_heavy_decrypt | aks_skip_lara_open | springboard_rc_blocked | securityd_mig_first | securityd_skip_plain_retry |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12 / 14 | false | false | false | false | false | false | false | false | false | false | false |
| 15 / 16 | **true** | false | false | false | false | false | false | false | false | false | false |
| 17.x | true | **true** | **true** | **false**（no setuid on iOS 17+） | false | false | false | false | false | false | false |
| 18.x / 26.x | true | true | true | false | **true** | **true** | **true** | **true** | **true** | **true** | **true** |

> 26 归 18 族：样本里没有 26 专属分支字符串，只有 `:1436 only supported offset for iOS 15.0 - 26.0.x` 这条区间串。

### 4.2 `OffsetProviderRuntimeXpf` 的取值优先级

```
1) lara.offset.<name> 用户覆盖（UserOffsetStore::LoadAll，命中则用）
2) 未命中 → 0（占位，待 libxpf patchfinder 解析）
```

`RequiresRuntimeResolve()` 恒为 true（用户覆盖只是其中一部分，其余仍待解析）。
`KernelTextBase / Allproc / KernelSlide` 仍返回 0（样本里 `lara.allprocoff` / `lara.kernprocoff` 语义对应
allproc/kernproc，但并非 text base，本轮不硬映射，留待下一轮）。

### 4.3 XpfPatchfinder 的 19 字段 ↔ xpf 字典项

`kOffsetItemNames[19]` 里目前只有 `kXpfTaskItkSpace(12)` = `"kernelStruct.task.itk_space"`
（79 个 xpf 名里唯一与 19 字段同义的一项）。其余 18 项为 `nullptr`，`ResolveOffsetSet` 会跳过。
这样设计是为了不编造不存在的 kernelStruct 名——等真机 dump 出 xpf 字典实际键后再补。

---

## 五、验证（可复跑）

```bash
cd /home/slb/Desktop/libappcore-reverse

# Python 对拍 + 编译运行 C++ 单测（68 + 137 断言）
python3 tests/test_xpf_useroffset.py
#   → [xpf_useroffset_test] checks=137 fails=0
#   → [test_xpf_useroffset] checks=68 fails=0

# 单独编译 C++ 单测
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/xpf_useroffset_test.cpp \
    src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
    src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
    -ldl -o .slb-scratch/xpf_useroffset_test && .slb-scratch/xpf_useroffset_test

# 回归第 12 轮（72 + 20 断言，不应被本轮破坏）
python3 tests/test_version_coverage.py
```

本轮实测输出（`.slb-scratch/` 下可复现）：

```
[-] XpfPatchfinder: dlopen(@executable_path/Frameworks/libxpf.dylib) failed
[*] XpfPatchfinder: resolve_offset_set → 0/19
[+] RuntimeXpf: user-set offset off_proc_p_pid = 0x68
[+] RuntimeXpf: user-set offset off_task_itk_space = 0x388
[+] RuntimeXpf: loaded 2 user-saved offset(s) (lara.offset.*)
[xpf_useroffset_test] checks=137 fails=0

[test_xpf_useroffset] checks=68 fails=0
```

---

## 六、还没做的（下一轮候选）

1. **xpf 字典 79 个键 → 19 字段的换算**：目前只有 `kernelStruct.task.itk_space` 直接同名，其余 18 项要
   按 libxpf 的 patchfinder 输出（`kernelSymbol.allproc` / `kernelStruct.proc.struct_size` 等）在真机上
   逐项验证后再填 `kOffsetItemNames`。
2. **`lara.allprocoff` / `lara.kernprocoff` / `lara.rootvnodeoff` 三个 `lara.*`（不带 `.offset.` 前缀）键的读取**：
   本轮 `UserOffsetStore` 只管 `lara.offset.<name>`，三个 64 位全局符号键尚未接。
3. **真机 ABI 对齐**：`XpfPatchfinder` 的 6 个函数签名按调用点推断（`int(const char*)` / `void*(void)` /
   `int(void*, const char*, void*)` …），需要真机用 lldb 断 `_xpf_construct_offset_dictionary` 回调确认。
4. **iOS 17/18 行为位接入实际执行路径**：本轮只产出 `IOSBehavior` 判定函数 + 单测，`KernelUcredStealer` /
   `WalletKeychainExtractor` / `AgentKeyUnwrapper` 里对应的 17/18 分支尚未改为读 `BehaviorForVersion()`。
