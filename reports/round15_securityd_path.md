# 第 15 轮：iOS 17/18 securityd-first 拷贝路径阶段判定 + lara.kernelcache_path 接入

> 承接：第 14 轮报告 `reports/round14_globals_behavior.md` §五「本轮没做的 / 仍待真机」
> 本轮做掉其中**第 3 项**（`lara.kernelcache_path` 字符串键 + 其余 `lara.*` 裸键）与**第 4 项**（iOS 17/18 行为位从「打印提示」
> 升级为「阶段判定表」并接进 `KernelUcredStealer::Steal()` 执行路径）；
> 第 1、2 项（18 个 xpf 同名项 / 真机 ABI）与第 5 项（ObjC++ 无法在 Linux 编单测）仍是真机项，不动。

---

## 一、结论先行

| 第 14 轮遗留项 | 本轮状态 | 落在哪 |
|---|---|---|
| ③ `lara.kernelcache_path` 字符串全局键 | ✅ 完成：`LoadStringRaw/SaveStringRaw/RemoveStringRaw`（裸键，不拼 `lara.offset.` 前缀）；`XpfPatchfinder::StoredKernelPath / StartWithStoredKernelPath` 接入 | `include/kernel/UserOffsetStore.h`、`src/kernel/UserOffsetStore.cpp`、`include/kernel/XpfPatchfinder.h`、`src/kernel/XpfPatchfinder.cpp` |
| ③ 其余 `lara.*` 裸键（`:1307 t1sz_boot` / `:1309 smr_base` / `:1310 sizeof_ipc_entry` / `:1311 pac_mask`） | ✅ 完成：`ExtraGlobals` 4 项 + `ExtraGlobalNames / LoadExtraGlobals / SaveExtraGlobals` | `include/kernel/UserOffsetStore.h`、`src/kernel/UserOffsetStore.cpp` |
| ④ iOS 17/18 「securityd 拷贝优先 / 最小 helper-only」分支流程 | ✅ 部分完成：新增阶段机 `SecuritydFirstPath`（10 阶段 / 8 阻塞 / 12 条样本原串判读），`KernelUcredStealer::CopyPlanForVersion` + `Steal()` 接入；**实际 fork securityd / MIG 通道**仍待真机 | `include/permissions/SecuritydFirstPath.h`、`src/permissions/SecuritydFirstPath.cpp`、`include/permissions/KernelUcredStealer.h`、`src/permissions/KernelUcredStealer.cpp` |

新增测试：

- `tests/securityd_path_test.cpp` —— C++ 单测 **135 断言**（阶段判定 / 版本分支 / 名字表 / 字符串键 / ExtraGlobals / 接入口）
- `tests/test_securityd_path.py` —— Python 对拍 **80 断言**（CMake 纳管、符号、证据行号逐行对拍、名字表覆盖、编译跑 C++ 单测）
- `tests/xpf_useroffset_test.cpp` 追加 14 断言（`StoredKernelPath` 5. 段），从 137 → **151 断言**
- `tests/test_globals_behavior.py` 编译命令追加 `src/permissions/SecuritydFirstPath.cpp`（KernelUcredStealer 现在依赖它）

---

## 二、证据（样本字符串，行号来自 `.slb-scratch/strings/`）

文件：`.slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt`

### 2.1 iOS 17/18 分支原串

```
:2204 Phase-2: securityd fopen copy FIRST (iOS 17+ securityd-first, skip RO2/setuid)
:2206 Phase-2: iOS18 minimal helper-only (no in-process CopyKeychain)
:2184 Note: iOS 18 ucred zone may be RO; fopen needs RORestrictedUcredPatcher-style write or securityd copy.
:2186 Cred snapshot (no setuid on iOS 17+): %s
:2750 SpringBoard RC: blocked on iOS 18 until IdnWeb helper fails (prevents black screen)
:2773 securityd attach v1.4: inject+guard AST propagate+poll (%ds)
:2774 securityd attach: iOS 18 MIG-first v1.14 fast cap %ds
:2800 securityd attach: iOS18 configured to skip plain retry after MIG failure
:2526 iOS 18 V4: fresh securityd attach for SecItem only (copy attach kept for GCM)...
:2138 (kc) iOS16: ignore securityd fallback (local fopen after sbx)
```

### 2.2 securityd 拷贝 / attach 的阻塞（判读串）

```
:2390 securityd copy BLOCKED: v_Data final mode (local/server upload only)
:2391 securityd copy: reuse export this boot (no re-attach)
:2392 securityd copy BLOCKED: prepare already done this boot
:2393 securityd copy skipped: exploit not ready
:2398 securityd copy skipped: max %d attach per upload (retry after reboot or wait ~30s)
:2399 securityd copy skipped: SpringBoard RemoteCall not ready
:2400 securityd copy skipped: keychainRemoteSkipSecurityd=true
:2401 securityd copy skipped: attach poisoned THIS BOOT (prior timeout/black screen)
:2755 securityd attach BLOCKED: v_Data final local-only mode (zero attach)
:2756 securityd attach BLOCKED: prepare already succeeded this boot
:2758 securityd attach skipped: poisoned from prior timeout THIS BOOT
```

### 2.3 lara.* / 裸键（`:1304`、`:1307-1311`）

```
:1301 lara.kernprocoff          （第 14 轮已进 LaraGlobals）
:1302 lara.allprocoff
:1303 lara.rootvnodeoff
:1304 lara.kernelcache_path     ← 字符串路径键（本轮 LoadStringRaw）
:1305 lara.kernproc_size
:1306 lara.mac_proc_enforce_off
:1307 t1sz_boot                 ← 裸键（本轮 ExtraGlobals）
:1308 lara.t1sz_boot
:1309 smr_base                  ← 裸键（本轮 ExtraGlobals）
:1310 sizeof_ipc_entry          ← 裸键（本轮 ExtraGlobals）
:1311 pac_mask                  ← 裸键（本轮 ExtraGlobals）
```

---

## 三、交付明细

### 3.1 `SecuritydFirstPath` —— 阶段机（新文件）

`include/permissions/SecuritydFirstPath.h`（116 行）：

```cpp
enum class SecuritydPhase {   // 10 项，顺序即样本执行顺序
    kCheckPreconditions, kBlocked, kLegacyInProcess, kSecuritydFirst,
    kIos18HelperFirst, kSpringBoardRc, kSecuritydAttach, kFopenCopy,
    kSecItemV4, kDone,
};
enum class SecuritydBlock {   // 8 项，一一对应样本串
    kNone, kExploitNotReady, kVDataFinalLocalOnly, kKeychainRemoteSkip,
    kPoisonedThisBoot, kPrepareDoneThisBoot, kMaxAttachReached, kSbRcNotReady,
};
struct SecuritydCopyState {
    bool exploit_ready, sb_rc_ready, poisoned_this_boot, succeeded_this_boot;
    bool prepare_done_this_boot, vdata_final_local_only;
    bool keychain_remote_skip_securityd, helper_failed;
    int  attach_attempts = 0;
    int  max_attach_per_upload = 3;   // :2398 "%d" 是格式化参数，这里取保守默认
};
struct SecuritydCopyPlan {
    SecuritydPhase next; SecuritydBlock block;
    const char* reason; int evidence_line;   // 样本原串 + 行号（判读依据）
};
SecuritydCopyPlan PlanForVersion(const SecuritydCopyState&, const char* ios_version);
const char* PhaseName(SecuritydPhase);
const char* BlockName(SecuritydBlock);
```

`src/permissions/SecuritydFirstPath.cpp`（122 行）：

判定顺序（照样本优先级）：

1. `exploit_ready == false` → `kBlocked / kExploitNotReady`（:2393）
2. `vdata_final_local_only` → `kBlocked / kVDataFinalLocalOnly`（:2755；:2390 同义）
3. `keychain_remote_skip_securityd` → `kBlocked / kKeychainRemoteSkip`（:2400）
4. `poisoned_this_boot` → `kBlocked / kPoisonedThisBoot`（:2401 / :2758）
5. `succeeded_this_boot` → `kDone / kNone`（:2391，复用 export 不重 attach）
6. `prepare_done_this_boot` → `kBlocked / kPrepareDoneThisBoot`（:2392 / :2756）
7. `attach_attempts >= max_attach_per_upload` → `kBlocked / kMaxAttachReached`（:2398）
8. 版本分支（`BehaviorForVersion`）：
   - `minimal_helper_only`（18/26）：helper 未失败 → `kIos18HelperFirst`（:2206）；
     helper 已失败 + `!sb_rc_ready` → `kSpringBoardRc / kSbRcNotReady`（:2399）；
     helper 已失败 + `sb_rc_ready` → `kSecuritydAttach`（:2774 MIG-first v1.14）
   - `securityd_first`（17）：`!sb_rc_ready` → `kSpringBoardRc / kSbRcNotReady`（:2399）；
     否则 → `kSecuritydAttach`（:2773 attach v1.4）
   - 其余（15/16 / 空串 / nullptr）→ `kLegacyInProcess`（:2138）

`PhaseName` 输出：`check-preconditions` / `blocked` / `legacy-in-process` / `securityd-first` /
`ios18-helper-first` / `springboard-rc` / `securityd-attach` / `fopen-copy` / `secitem-v4` / `done`。
`BlockName` 输出：`none` / `exploit-not-ready` / `vdata-final-local-only` / `keychain-remote-skip` /
`poisoned-this-boot` / `prepare-done-this-boot` / `max-attach-reached` / `sb-rc-not-ready`。

### 3.2 `UserOffsetStore` —— 字符串键 + 4 个裸键（改）

`include/kernel/UserOffsetStore.h`（+27）：

```cpp
static bool LoadStringRaw(const char* full_key, char* out, size_t out_size);
static bool SaveStringRaw(const char* full_key, const char* value);
static bool RemoveStringRaw(const char* full_key);
struct ExtraGlobals {
    uint64_t t1sz_boot, smr_base, sizeof_ipc_entry, pac_mask;
    bool has_t1sz_boot, has_smr_base, has_sizeof_ipc_entry, has_pac_mask;
};
static const char* const* ExtraGlobalNames(int* count);   // 4
static int LoadExtraGlobals(ExtraGlobals* out);           // 返回命中数
static int SaveExtraGlobals(const ExtraGlobals& in);      // 只写 has_* 为 true
```

`src/kernel/UserOffsetStore.cpp`（+202）：

- `file_get` / Darwin CFPreferences 数值读取增加「只认数字值」校验（`endp == eq+1` 跳过）——
  避免 `lara.kernelcache_path=/var/...` 这种字符串行被 `strtoull` 当成 0 的「伪命中」。
- `LoadStringRaw`：Darwin 走 `CFPreferencesCopyAppValue`（CFString）；非 Darwin 走 `file_get_str`（`key=value` 原样）。
  `out=nullptr / out_size=0` 时只判存在（返回 true/false）。
- `SaveStringRaw(key, nullptr)` 等价 `RemoveStringRaw(key)`。
- `kExtraGlobalNames[4] = {"t1sz_boot", "smr_base", "sizeof_ipc_entry", "pac_mask"}`（原样裸键，不拼前缀）。
- `LoadExtraGlobals` 逐项 `LoadRaw` 命中计数；`SaveExtraGlobals` 只写 `has_*`。

### 3.3 接入执行路径

`include/kernel/XpfPatchfinder.h` / `src/kernel/XpfPatchfinder.cpp`：

```cpp
static bool StoredKernelPath(char* out, size_t out_size);   // lara.kernelcache_path
bool StartWithStoredKernelPath();                           // Load() → 读路径 → StartWithKernelPath()
```

`StartWithStoredKernelPath` 打印 `[*] XpfPatchfinder: lara.kernelcache_path = %s`；
未设路径打印 `[-] XpfPatchfinder: lara.kernelcache_path not set` 并返回 false；
libxpf 未加载时 `StartWithKernelPath` 因 `!handle_` 直接返回 false（不崩）。

`include/permissions/KernelUcredStealer.h` / `src/permissions/KernelUcredStealer.cpp`：

```cpp
static SecuritydCopyPlan CopyPlanForVersion(const char* ios_version);
//   SecuritydCopyState{ exploit_ready=true } → PlanForVersion(st, ios_version)
```

`Steal()` 开头在原有 4 段行为位打印之后追加：

```cpp
[*] KernelUcredStealer: copy-phase=<phase> block=<block> (evidence :<line>)
[*] KernelUcredStealer: copy-reason=<样本原串>
```

即「行为位只落日志」升级为「阶段判定 + 判读串落日志」。

`CMakeLists.txt`：SOURCES 追加 `src/permissions/SecuritydFirstPath.cpp`。

---

## 四、验证（可复跑）

```bash
cd /home/slb/Desktop/libappcore-reverse

# 本轮新增（135 + 80 断言）
python3 tests/test_securityd_path.py
#   → [securityd_path_test] checks=135 fails=0
#   → [test_securityd_path] checks=80 fails=0

# 回归：第 13/15 轮（151 + 68）
python3 tests/test_xpf_useroffset.py
#   → [xpf_useroffset_test] checks=151 fails=0
#   → [test_xpf_useroffset] checks=68 fails=0

# 回归：第 14 轮（251 + 98）
python3 tests/test_globals_behavior.py
#   → [globals_behavior_test] checks=251 fails=0
#   → [test_globals_behavior] checks=98 fails=0

# 回归：第 12 轮（72 + 20）
python3 tests/test_version_coverage.py

# 其余回归
python3 tests/test_admin_api_parity.py     # 146/146 端点
python3 tests/test_1337_simulator.py       # RESULT: PASS
python3 tests/test_keychain_parser.py      # Ran 11 tests OK

# 单独编 C++ 单测
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/securityd_path_test.cpp \
    src/permissions/SecuritydFirstPath.cpp src/permissions/KernelUcredStealer.cpp \
    src/kernel/VersionSupport.cpp src/kernel/UserOffsetStore.cpp \
    -ldl -o .slb-scratch/securityd_path_test && .slb-scratch/securityd_path_test
```

C++ 断言覆盖点（135）：

- 前置阻塞 7·8 种（含多阻塞同时成立时的优先级：exploit > v_Data > poisoned > succeeded）
- `attach_attempts` 边界（2<3 不触发、1>=1 触发、自定义上限）
- 版本分支：15/16/nullptr/"" → legacy；17 SB-RC 未就绪/就绪；18 helper 未失败/已失败+SB 未就绪/已失败+SB 就绪；26 归 18 族；`"iOS 18.1"` 带前缀
- `PhaseName` 10 项 / `BlockName` 8 项全覆盖
- 字符串键：写/读/覆盖/删除、`nullptr` 只判存在、数值键与字符串键共存、同名键数值查询不命中
- `ExtraGlobals`：4 名顺序、只写 has_*、部分写/合并读、裸键 `t1sz_boot` 与 `lara.t1sz_boot` 互不干扰
- 接入：`KernelUcredStealer::CopyPlanForVersion` 15/16/17/18/26/nullptr；`PreferredPathForVersion` 三档一致

Python 对拍（80）：CMake 纳管、7 个新符号、`BehaviorForVersion` 已读、**12 条 (reason, line) 逐行对拍样本 strings 原文**、
10 阶段 / 8 阻塞名字齐全、`kExtraGlobalNames` 顺序、样本里 4 个裸键 + `lara.kernelcache_path` 真实存在、`file_get` 有 `endp` 数字校验、
接入符号在 `KernelUcredStealer` / `XpfPatchfinder` 存在、编译并跑 C++ 单测（checks≥110 & fails==0）。

---

## 五、本轮踩的坑（已修）

1. `securityd_path_test.cpp` 加第 6 段时把末尾的 `printf("[securityd_path_test] ...")` 一起替换掉了 →
   程序正常跑完但不输出统计行，Python 测试报「C++ 单测没有输出统计行」。补回 printf（135 断言）。
2. `StoredKernelPath(nullptr, 0)` 期望 false 导致 1 断言失败——`LoadStringRaw(out=nullptr)` 的语义是「只判存在」，
   键存在时返回 true。修正测试：键在 → true，删键后 → false。
3. `KernelUcredStealer.cpp` 现在 include `SecuritydFirstPath.h` → `test_globals_behavior.py` 编译命令必须加
   `src/permissions/SecuritydFirstPath.cpp`，否则链接 undefined。
4. `KernelUcredStealer.cpp` 原有 2 个 `-Wformat`（`%llx` 配 `uint64_t`）与 1 个 `-Wsign-compare` 警告是旧代码遗留，本轮未动（仅 warning）。

---

## 六、本轮没做的 / 仍待真机

1. **fork securityd / MIG 通道实体**：`kSecuritydAttach` / `kFopenCopy` / `kSecItemV4` 只有阶段名与判读串，
   实际 `fork/posix_spawn securityd`、`mach_msg` MIG v1.14 调用、`fopen` 拷 `keychain-2.db` 的实现体仍需真机 + lldb 还原。
2. **`kOffsetItemNames` 其余 18 项**（第 14 轮遗留）：libxpf 79 个名里无同名项，需真机 dump 字典键 + 换算。
3. **XpfPatchfinder 函数 ABI**（第 14 轮遗留）：6 个 dlsym 签名仍是推断，需真机 lldb 断 `_xpf_construct_offset_dictionary`。
4. **`WalletKeychainExtractor.mm`** 是 ObjC++，Linux 上只能源码断言；本轮未在 `.mm` 里接 `PlanForVersion`（`Extract()` 仍只有 `mode=%s` + 两条行为位提示），
   待能编 ObjC++ 的环境再补。
5. `ExtraGlobals` 4 键（裸键）目前只做了持久化读写，**尚未被 `OffsetProviderRuntimeXpf` 消费**
   （`t1sz_boot`/`pac_mask` 等的使用点在真机 patchfinder 与 PAC 剥离代码里）。
