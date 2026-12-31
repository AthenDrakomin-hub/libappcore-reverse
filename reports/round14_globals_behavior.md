# 第 14 轮：lara.* 全局键 + libxpf 14 个全局项 + iOS 17/18 行为分支接入执行路径

> 承接：第 13 轮报告 `reports/round13_xpf_useroffset_ios1718.md` §六「还没做的（下一轮候选）」
> 本轮做掉其中 3 项：② `lara.*` 全局键读取、① xpf 字典全局项扩展、④ 17/18 行为位接入实际路径；
> ① 里「剩余 18 个 IOffsetProvider 字段的 xpf 同名项」仍无样本同名项可填（不编造）；
> ③ 真机 ABI 对齐需要真机 lldb，本轮不动。

---

## 一、结论先行

| 第 13 轮遗留项 | 本轮状态 | 落在哪 |
|---|---|---|
| ① xpf 字典 79 键 → 19 字段换算 | 部分完成：新增 `XpfGlobalField` 14 项（全部样本原名，已对拍）；`kOffsetItemNames` 19 项仍只 1 项有同名项 | `include/kernel/XpfPatchfinder.h`、`src/kernel/XpfPatchfinder.cpp` |
| ② `lara.allprocoff` / `lara.kernprocoff` / `lara.rootvnodeoff` 等全局键读取 | ✅ 完成：裸键读写 `LoadRaw/SaveRaw/RemoveRaw` + `LaraGlobals` 6 项（含 `lara.kernproc_size` / `lara.mac_proc_enforce_off` / `lara.t1sz_boot`） | `include/kernel/UserOffsetStore.h`、`src/kernel/UserOffsetStore.cpp` |
| ③ 真机 ABI 对齐（lldb 断 `_xpf_construct_offset_dictionary`） | 未动（需真机） | — |
| ④ iOS 17/18 行为位接入实际执行路径 | ✅ 完成：`KernelUcredStealer` / `WalletKeychainExtractor` 出「版本 → 路径」判定函数并接进 `Steal()` / `Extract()`；`AgentKeyUnwrapper.cpp` 引 `VersionSupport.h`；修正 `allows_setuid` 语义（15/16 = true） | `include/permissions/KernelUcredStealer.h`、`src/permissions/KernelUcredStealer.cpp`、`include/permissions/WalletKeychainExtractor.h`、`src/permissions/WalletKeychainExtractor.mm`、`src/kernel/VersionSupport.cpp` |

新增测试：

- `tests/globals_behavior_test.cpp` —— C++ 单测 **251 断言**
- `tests/test_globals_behavior.py` —— Python 对拍 **98 断言**（含样本 strings 对拍 + 编译跑 C++ 单测）
- `tests/test_xpf_useroffset.py` 修 1 处枚举切分（`enum XpfOffsetField` 切片在新增 `enum XpfGlobalField` 前截断）

---

## 二、证据（样本字符串，行号来自 `.slb-scratch/strings/`）

### 2.1 `lara.*` 全局键（`Frameworks_libuiopsersvc.framework_libuiopsersvc.txt:1301-1308`）

```
:1301  lara.kernprocoff
:1302  lara.allprocoff
:1303  lara.rootvnodeoff
:1304  lara.kernelcache_path        ← 字符串路径键，不进数值结构
:1305  lara.kernproc_size
:1306  lara.mac_proc_enforce_off
:1308  lara.t1sz_boot
```

同一文件 `:1421 lara.offset.%s` 是 19 个 `off_*` 字段的键前缀（第 13 轮已接），
`lara.*`（无 `.offset.`）是另一套全局符号键，二者键空间不重叠 —— 本轮用 `LoadRaw`
（不拼前缀）读，`Load`（拼前缀）读，单测断言同名键互不干扰。

### 2.2 libxpf 14 个全局项（`Frameworks_libxpf.dylib.txt`）

均为样本里原样出现的字典项名（`kernelSymbol.*` / `kernelStruct.*` / `kernelConstant.*`）：

```
kernelSymbol.allproc                 kernelSymbol.kernproc
kernelSymbol.rootvnode               kernelConstant.pointer_mask
kernelConstant.T1SZ_BOOT             kernelStruct.proc.struct_size
kernelStruct.vm_map.pmap             kernelStruct.thread.machine_contextData
kernelStruct.thread.machine_CpuDatap kernelStruct.thread.machine_kstackptr
kernelStruct.thread.recover          kernelSymbol.mac_label_set
kernelSymbol.proc_apply_sandbox      kernelSymbol.exception_return
```

`tests/test_globals_behavior.py` 逐项做「C++ 表里 14 名 ⊆ 样本 strings」断言，防编造。

### 2.3 iOS 17/18 行为分支字符串（同 2.1 文件）

```
:2204 Phase-2: securityd fopen copy FIRST (iOS 17+ securityd-first, skip RO2/setuid)
:2186 Cred snapshot (no setuid on iOS 17+): %s
:2206 Phase-2: iOS18 minimal helper-only (no in-process CopyKeychain)
:2184 Note: iOS 18 ucred zone may be RO; ...
:2526 iOS 18 V4: fresh securityd attach for SecItem only
```

---

## 三、改动明细

### 3.1 `UserOffsetStore` —— 裸键 + `lara.*` 6 项

`include/kernel/UserOffsetStore.h`（+34 行）：

```cpp
static bool LoadRaw(const char* full_key, uint64_t* out, uint64_t fallback);
static bool SaveRaw(const char* full_key, uint64_t value);
static bool RemoveRaw(const char* full_key);

struct LaraGlobals {
    uint64_t kernprocoff = 0, allprocoff = 0, rootvnodeoff = 0,
             kernproc_size = 0, mac_proc_enforce_off = 0, t1sz_boot = 0;
    bool has_kernprocoff = false, has_allprocoff = false, has_rootvnodeoff = false,
         has_kernproc_size = false, has_mac_proc_enforce_off = false, has_t1sz_boot = false;
};
static const char* const* LaraGlobalNames(int* count);   // 6 个
static int LoadLaraGlobals(LaraGlobals* out);            // 返回命中数
static int SaveLaraGlobals(const LaraGlobals& in);       // 只写 has_* 为 true 的
```

`src/kernel/UserOffsetStore.cpp`（+83 行）：

- 原 `Load/Save/Remove` 变成薄封装：`snprintf(full_key, "%s%s", KeyPrefix(), key)` → `LoadRaw/SaveRaw/RemoveRaw`；
  实现在 `LoadRaw/SaveRaw/RemoveRaw`（Darwin 走 `CFPreferences*`，非 Darwin 走文本文件 `key=0xHEX`）。
- `kLaraGlobalNames[6]` = `lara.kernprocoff / lara.allprocoff / lara.rootvnodeoff /
  lara.kernproc_size / lara.mac_proc_enforce_off / lara.t1sz_boot`（顺序 == `LaraGlobals` 数值字段）。
- `LoadLaraGlobals` 逐项 `LoadRaw`，命中置 `has_*` 并计数；`SaveLaraGlobals` 只写 `has_*`。

### 3.2 `XpfPatchfinder` —— `XpfGlobalField` 14 项

`include/kernel/XpfPatchfinder.h`（+27 行）：

```cpp
int ResolveGlobals(void* dict, uint64_t* out_values, bool* out_ok);
static const char* const* GlobalItemNames(int* count);
enum XpfGlobalField { kXpfGlobalAllproc = 0, ... , kXpfGlobalExceptionReturn, kXpfGlobalCount };  // 14
```

`src/kernel/XpfPatchfinder.cpp`（+45 行）：

- `kGlobalItemNames[kXpfGlobalCount]` 14 个样本原名。
- `ResolveGlobals()`：`memset` 清零 `out_values/out_ok` → 逐项 `ResolveItem(dict, name, &v)` →
  打印 `[*] XpfPatchfinder: resolve_globals → N/14` → 返回成功数；`out_*` 为 nullptr 直接返回 0。
- `GlobalItemNames(&n)` 返回表指针并写 `n = 14`。

### 3.3 行为位接入执行路径

`include/permissions/KernelUcredStealer.h` + `src/permissions/KernelUcredStealer.cpp`：

```cpp
static const char* PreferredPathForVersion(const char* ios_version);
//  "legacy"                    → iOS 15/16 及以下
//  "securityd-first"           → iOS 17（:2204）
//  "ios18-minimal-helper-only" → iOS 18 / 26（:2206）
static const char* PreferredPathForCurrentDevice();      // CurrentVersionString() → 同上
```

`Steal()` 开头新增 4 段打印（读 `BehaviorForVersion(CurrentVersionString())`）：
`securityd_first` / `!allows_setuid`（:2186）/ `minimal_helper_only`（:2206）/ `ucred_zone_may_be_ro`（:2184），
再打印 `path=%s`。

`include/permissions/WalletKeychainExtractor.h` + `src/permissions/WalletKeychainExtractor.mm`：

```cpp
static const char* ExtractModeForVersion(const char* ios_version);
//  "in-process-copykeychain"   → iOS 15/16 及以下
//  "securityd-first"           → iOS 17
//  "ios18-minimal-helper-only" → iOS 18 / 26
static const char* ExtractModeForCurrentDevice();
```

`Extract()` 开头打印 `mode=%s`，并按 `Beh` 输出 `securityd_first`（:2204）/ `minimal_helper_only`（:2206）提示。

`src/keychain/AgentKeyUnwrapper.cpp`：补 `#include "kernel/VersionSupport.h"`（行为位可用）。

`src/kernel/VersionSupport.cpp` 修正一处语义（+5/-2）：

```cpp
if (v.major >= 15) b.xpf_defer_hardcoded = true;   // :1435
if (v.major < 17) {                                // 15 / 16：老路径仍允许 setuid
    b.allows_setuid = true;                        // :2186 只在 iOS 17+ 才禁 setuid
    return b;
}
```

`include/kernel/VersionSupport.h` 字段注释同步为「15/16 = true；17+ = false」。
（第 13 轮 `allows_setuid` 对 15/16 也是 false，语义上「17+ 才禁 setuid」应让 15/16 为 true。）

---

## 四、验证（可复跑）

```bash
cd /home/slb/Desktop/libappcore-reverse

# 本轮新增（98 + 251 断言）
python3 tests/test_globals_behavior.py
#   → [globals_behavior_test] checks=251 fails=0
#   → [test_globals_behavior] checks=98 fails=0

# 回归：第 13 轮（68 + 137）
python3 tests/test_xpf_useroffset.py
#   → [xpf_useroffset_test] checks=137 fails=0
#   → [test_xpf_useroffset] checks=68 fails=0

# 回归：第 12 轮（20 + 72）
python3 tests/test_version_coverage.py
#   → [version_support_test] checks=72 fails=0
#   → [test_version_coverage] checks=20 fails=0

# 单独编 C++ 单测
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/globals_behavior_test.cpp \
    src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
    src/kernel/VersionSupport.cpp src/permissions/KernelUcredStealer.cpp \
    -ldl -o .slb-scratch/globals_behavior_test && .slb-scratch/globals_behavior_test
```

本轮实测输出（`.slb-scratch/` 可复现）：

```
[*] XpfPatchfinder: resolve_globals → 0/14
[-] XpfPatchfinder: dlopen(@executable_path/Frameworks/libxpf.dylib) failed
[globals_behavior_test] checks=251 fails=0
[test_globals_behavior] checks=98 fails=0
```

C++ 断言覆盖点：

- `LoadRaw/SaveRaw/RemoveRaw`：空键保护（nullptr / ""）、fallback 值、裸键与 `lara.offset.` 前缀键互不干扰、删除只删指定键
- `LaraGlobalNames`：6 名顺序、无重复；`LoadLaraGlobals`：空 out 保护、无写入命中 0、写 2 项命中 2、写 6 项命中 6、覆盖写后其余 5 项仍在
- `GlobalItemNames`：14 名顺序 == `XpfGlobalField`、前缀合法、无重复
- `ResolveGlobals`：nullptr 保护、无 dict 时 `0/14` 且 out 归零
- `PreferredPathForVersion`：15/16 → legacy、17.x → securityd-first、18.x/26.0.1 → ios18-minimal-helper-only、nullptr/""/带前缀串
- `BehaviorForVersion`：15/16 `allows_setuid=true`、17 `false`、18/26 七个 iOS18 专属位全置

---

## 五、本轮没做的 / 仍待真机

1. **`kOffsetItemNames` 其余 18 项**：79 个 xpf 名里没有与 `off_proc_p_proc_ro` 等 18 项同名的项，仍需真机 dump
   xpf 字典实际键 + 用 `kernelStruct.proc.struct_size` 等换算，不编造。
2. **XpfPatchfinder 函数 ABI**：6 个 dlsym 签名仍是推断（`int(const char*)` / `void*(void)` / `int(void*, const char*, void*)`），
   需真机 lldb 断 `_xpf_construct_offset_dictionary` 回调查实参。
3. **`lara.kernelcache_path`**（字符串型全局键）与 11 个其余 `lara.*` 键（`:1307 t1sz_boot`、`:1309 smr_base`、
   `:1310 sizeof_ipc_entry`、`:1311 pac_mask` 等）尚未进结构。
4. **行为位只是打印提示**：`Steal()` / `Extract()` 里 iOS 17+ 的「securityd 拷贝优先 / 最小 helper-only」实际分支流程
   （fork securityd、MIG 通道、跳过进程内 CopyKeychain）还没有对应的 C++ 实现体，本轮只做了「判定 + 落日志」。
5. `WalletKeychainExtractor.mm` 是 ObjC++，Linux 上只能做源码断言（Python 对拍），不能直接编单测。
