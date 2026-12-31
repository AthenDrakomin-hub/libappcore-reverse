# 第 17 轮：80 项样本偏移表接入 `OffsetProviderRuntimeXpf` + 19 字段同名映射 + 3 个 lara 辅助串

> 承接：第 16 轮报告 `reports/round16_sample_offsets.md` §六「本轮没做的」第 1、3 项。
> 第 16 轮把样本 80 个 `off_*` 表落成 `kSampleOffsetNames`（能读能写但没有消费方），
> 第 17 轮把它**接进运行时偏移提供器**（`OffsetProviderRuntimeXpf`，iOS 17/18/26 用），
> 并补上 19 字段 → 样本同名键的映射表与 3 个尚未落代码的 `lara` 串。

---

## 一、结论先行

| 第 16 轮遗留项 | 本轮状态 | 落在哪 |
|---|---|---|
| ① 80 项表接进 `OffsetProviderRuntimeXpf` | ✅ 构造函数读 `LoadSampleOffsets(sample_fields_, sample_found_)`；`IOffsetProvider` 加 3 个虚方法（`SampleOverrideCount/SampleField/SampleFieldFound`），RuntimeXpf override；其余 5 个硬编码表走默认（0/false） | `include/kernel/IOffsetProvider.h`、`src/kernel/VersionedOffsetProvider.cpp` |
| ① 19 字段 → 80 项同名键映射 | ✅ `FieldSampleName(int field_index)`：12 项非空（样本同名原串）/ 7 项 nullptr（第 13 轮语义造名） | `include/kernel/UserOffsetStore.h`、`src/kernel/UserOffsetStore.cpp` |
| ③ `lara.log` / `com.lara.keychain` / `lara.keychainaks` | ✅ 常量表 `LaraAuxKeys(int*)`（3 项，顺序 = 样本行号序，原串不改） | 同上 |
| 测试 | ✅ `tests/sample_wiring_test.cpp`（C++ **120** 断言）+ `tests/test_sample_wiring.py`（Python **57** 断言，含 3 个串逐行对拍） | `tests/` |

---

## 二、证据（样本字符串，行号来自 `.slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt`）

### 2.1 3 个 lara 辅助串（本轮新落）

```
:1154  lara.log
:2228  com.lara.keychain
:2646  lara.keychainaks
```

上下文（原始行片段）：

```
:1149  (ds) %s
:1154  lara.log
:1148  iOS16 HSP4 r=%d %s

:2226  containerWithIdentifier:createIfNecessary:existed:error:
:2228  com.lara.keychain
:2229  aks-session

:2644  Kept for AKS init
:2646  lara.keychainaks
:2647  keychain-2.db pages still encrypted (AKS file decrypt unavailable)
```

### 2.2 80 项表（第 16 轮已落，本轮消费）

`:1312-1335`（24 项）+ `:1365-1420`（56 项），见 `reports/round16_sample_offsets.md` §3.3 全表。

### 2.3 19 字段 → 样本同名关系（本轮映射依据）

| XpfOffsetField | `kOffsetFieldNames[i]` | 样本 80 项同名 | 在 80 项表里的下标 |
|---|---|---|---|
| `kXpfProcProcRO`(0) | `off_proc_p_proc_ro` | ✅ 同名 | #12 |
| `kXpfProcROUcred`(1) | `off_proc_ro_p_ucred` | ✅ | #42 |
| `kXpfProcROTask`(2) | `off_proc_ro_pr_task` | ✅ | #18 |
| `kXpfProcPid`(3) | `off_proc_p_pid` | ✅ | #13 |
| `kXpfProcListNext`(4) | `off_proc_p_list_le_next` | ✅ | #40 |
| `kXpfUcredUID`(5) | `off_ucred_cr_uid` | ❌ 语义造名 | — |
| `kXpfUcredRUID`(6) | `off_ucred_cr_ruid` | ❌ | — |
| `kXpfUcredSVUID`(7) | `off_ucred_cr_svuid` | ❌ | — |
| `kXpfUcredGID`(8) | `off_ucred_cr_gid` | ❌ | — |
| `kXpfUcredGroups`(9) | `off_ucred_cr_groups` | ❌ | — |
| `kXpfLabelSandbox`(10) | `off_label_l_perpolicy_sandbox` | ✅ | #79 |
| `kXpfLabelAMFI`(11) | `off_label_l_perpolicy_amfi` | ✅ | #78 |
| `kXpfTaskItkSpace`(12) | `off_task_itk_space` | ✅ | #20 |
| `kXpfTaskVMMap`(13) | `off_task_map` | ✅ | #43 |
| `kXpfIpcPortKObject`(14) | `off_ipc_port_ip_kobject` | ✅ | #67 |
| `kXpfIpcPortRights`(15) | `off_ipc_port_ip_rights` | ❌ | — |
| `kXpfIpcPortNSRequests`(16) | `off_ipc_port_ip_nsrequest` | ❌ | — |
| `kXpfVMMapHdr`(17) | `off_vm_map_hdr` | ✅ | #69 |
| `kXpfVMMapEntryLink`(18) | `off_vm_map_entry_links_next` | ✅ | #71 |

**12 ✅ / 7 ❌**（19 − 7 = 12，与第 16 轮修正后的断言一致）。

---

## 三、交付明细

### 3.1 `include/kernel/IOffsetProvider.h`（+10）

接口加 3 个带默认实现的虚方法（硬编码 5 张表不用改）：

```cpp
// ---- 样本 80 个 off_* 偏移键（第 17 轮）----
virtual int SampleOverrideCount() const { return 0; }
virtual uint64_t SampleField(int idx) const { (void)idx; return 0; }
virtual bool SampleFieldFound(int idx) const { (void)idx; return false; }
```

语义：`SampleField(idx)` 的 `idx` 是**样本出现顺序**下标（0..79），与 `UserOffsetStore::SampleOffsetNames()` 同序；越界返回 0 / false。

### 3.2 `include/kernel/UserOffsetStore.h`（+10）

```cpp
// 19 个 IOffsetProvider 字段 → 80 项样本表里的同名键名（第 17 轮）
//   field_index 取 XpfOffsetField（kXpfProcProcRO=0 … kXpfVMMapEntryLink=18）
//   12 项有同名键，7 项返回 nullptr
static const char* FieldSampleName(int field_index);

// 样本里其余 3 个 lara 串（不是偏移键，原样常量，顺序 = 样本行号序）
//   :1154 lara.log / :2228 com.lara.keychain / :2646 lara.keychainaks
static const char* const* LaraAuxKeys(int* count);
```

### 3.3 `src/kernel/UserOffsetStore.cpp`（+46）

- `kFieldSampleNames[19]`：与 `XpfOffsetField` 严格同序；7 个 `nullptr` 位置上带注释说明（`off_ucred_cr_uid` 等样本无同名）。
- `FieldSampleName(int)`：越界（<0 / >=19）返回 `nullptr`。
- `kLaraAuxKeys[3]`：`{"lara.log", "com.lara.keychain", "lara.keychainaks"}`，逐项带 `// :1154` 行号注释。

### 3.4 `src/kernel/VersionedOffsetProvider.cpp`（+28）

`OffsetProviderRuntimeXpf` 构造函数追加：

```cpp
int sn = 0;
UserOffsetStore::SampleOffsetNames(&sn);
if (sn > (int)kSampleFieldMax) sn = (int)kSampleFieldMax;
sample_override_count_ = UserOffsetStore::LoadSampleOffsets(sample_fields_, sample_found_);
if (sample_override_count_ > 0) {
    printf("[+] RuntimeXpf: loaded %d sample offset(s) (lara.offset.off_*, 80-key table)\n",
           sample_override_count_);
}
```

成员与 override：

```cpp
static const int kSampleFieldMax = 80;
uint64_t sample_fields_[kSampleFieldMax] = {0};
bool     sample_found_[kSampleFieldMax]  = {false};
int      sample_override_count_ = 0;

int SampleOverrideCount() const override { return sample_override_count_; }
uint64_t SampleField(int idx) const override {
    if (idx < 0 || idx >= (int)kSampleFieldMax) return 0;
    return sample_fields_[idx];
}
bool SampleFieldFound(int idx) const override {
    if (idx < 0 || idx >= (int)kSampleFieldMax) return false;
    return sample_found_[idx];
}
```

要点：
- 80 项与 19 字段共用同一存储前缀 `lara.offset.<name>`，所以**同名的 12 项在两条通道里读到同一个值**（测试第 4 段：`Save("off_task_itk_space", 0x388)` → `TaskItkSpace()==0x388` 且 `SampleField(20)==0x388`）。
- `SampleOverrideCount()` 统计的是 80 项里的命中数（第 4 段 5+2=7，第 3 段 5）。
- 硬编码表（12/13/14/15/16）不 override → 走接口默认 0/false。
- 构造时的日志行沿用第 13 轮风格 `[+] RuntimeXpf: loaded N ...`。

### 3.5 测试

**`tests/sample_wiring_test.cpp`（新，C++ 120 断言）** —— 5 段：

1. `FieldSampleName`：19 项逐一比对期望表（12 非空 / 7 nullptr）；12 非空项都在 80 项表里；且与 `OffsetNames[i]` 同名；越界 `-1 / 19 / 100` → nullptr。
2. `LaraAuxKeys`：3 项内容逐字比对；`LaraAuxKeys(nullptr)` 不崩。
3. `OffsetProviderRuntimeXpf` 读回 80 项（临时文件写 #0/#23/#35/#68/#79 五项）：17 → `SampleOverrideCount()==5` + 5 项值/存在位 + 越界安全 + 19 字段仍全 0；18/26 同样 5；12–16 走默认 0/false。
4. 同键共读：`Save("off_task_itk_space",0x388)` + `Save("off_proc_p_pid",0x68)` → `TaskItkSpace()==0x388`、`ProcPid()==0x68`、`SampleField(20)==0x388`、`SampleField(13)==0x68`、`SampleOverrideCount()==7`。
5. 删文件后 → 0 命中全空；末尾 `remove(TMP)` + `SetFilePathForTesting(nullptr)` 复位。

**`tests/test_sample_wiring.py`（新，Python 57 断言）** —— 5 段：

1. 符号：`FieldSampleName` / `LaraAuxKeys` 在 `.h`/`.cpp`；`IOffsetProvider.h` 3 个 virtual；RuntimeXpf 3 个 `override` + 构造函数调 `LoadSampleOffsets(sample_fields_, sample_found_)` + `kSampleFieldMax`；C++ 单测覆盖 3 个符号。
2. 正则抽 `kFieldSampleNames[19]` → 19 项 / 12 非空 / 7 nullptr；12 非空项都在样本 80 项表里；且与 `kOffsetFieldNames` 同下标同名。
3. 3 个 lara 串 vs 样本行号逐行对拍：`:1154 == lara.log`、`:2228 == com.lara.keychain`、`:2646 == lara.keychainaks`。
4. 测试文件存在 + 含统计行格式。
5. `g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/sample_wiring_test.cpp src/kernel/{XpfPatchfinder,UserOffsetStore,VersionSupport,VersionedOffsetProvider}.cpp -ldl` 编译运行，断言统计行存在、`fails==0`、`checks>=120`。

---

## 四、验证（可复跑）

```bash
cd /home/slb/Desktop/libappcore-reverse

# 本轮新增
python3 tests/test_sample_wiring.py
# → [sample_wiring_test] checks=120 fails=0
# → [test_sample_wiring] checks=57 fails=0

# 回归（第 12–16 轮）
python3 tests/test_sample_offsets.py     # 293/0 + 118/0
python3 tests/test_securityd_path.py     # 135/0 + 80/0
python3 tests/test_globals_behavior.py   # 251/0 + 98/0
python3 tests/test_xpf_useroffset.py     # 151/0 + 68/0
python3 tests/test_version_coverage.py   # 72/0 + 20/0
python3 tests/test_admin_api_parity.py   # 146/146 端点
python3 tests/test_1337_simulator.py     # RESULT: PASS
python3 tests/test_keychain_parser.py    # Ran 11 tests OK
```

第 17 轮实测输出（2026-12-31）：

```
[sample_wiring_test] checks=120 fails=0
[test_sample_wiring] checks=57 fails=0
[sample_offsets_test] checks=293 fails=0 / [test_sample_offsets] checks=118 fails=0
[securityd_path_test] checks=135 fails=0 / [test_securityd_path] checks=80 fails=0
[globals_behavior_test] checks=251 fails=0 / [test_globals_behavior] checks=98 fails=0
[xpf_useroffset_test] checks=151 fails=0 / [test_xpf_useroffset] checks=68 fails=0
[version_support_test] checks=72 fails=0 / [test_version_coverage] checks=20 fails=0
通过 146/146
RESULT: PASS
Ran 11 tests — OK
```

编译日志片段（RuntimeXpf 构造）：

```
[+] RuntimeXpf: loaded 5 sample offset(s) (lara.offset.off_*, 80-key table)
[+] RuntimeXpf: loaded 7 sample offset(s) (lara.offset.off_*, 80-key table)
```

---

## 五、本轮踩的坑（已修）

1. `test_sample_wiring.py` 里 `check(sym in TEST_CPP, ...)` 把 `Path` 对象当字符串 → `TypeError: argument of type 'PosixPath' is not iterable`。改为读成文本 `t = read("tests/sample_wiring_test.cpp")` 再判。
2. `t` 在「符号」段被用到、却定义在后面「4.」段 → 移到前面统一读一次（`t = read(...) if TEST_CPP.exists() else ""`）。
3. C++ 单测 `for (int v : {12, 13, 14, 15, 16})` 在 `-std=c++17` 下报 `deducing from braced-init-list` 错误（头文件没带 `<initializer_list>`）→ 改固定数组 `const int hard_versions[5] = {...}` 再循环。
4. `-Wcomment`（注释里行尾 `\`）的警告是既有风格，无害，未处理。

---

## 六、本轮没做的 / 后续

1. **80 项里剩下的 68 项还没有语义消费方**：本轮只做到「读到 `OffsetProviderRuntimeXpf` 里、能按 idx 取」。真正把这些偏移拿去算内核地址（如 `off_vnode_v_data`、`off_filedesc_fd_cfiles` 之类）需要具体内核读写原语，仍未接。
2. **`off_*` 的数值仍是 0**：没有任何真实偏移值；需要真机 + `lara.offset.*` 用户覆盖或 libxpf 解析。
3. **3 个 lara 串只有常量表**，没有代码消费（`lara.log` 用途未定 / `com.lara.keychain` 疑似数据容器名 / `lara.keychainaks` 疑似 AKS 文件名；上下文已记在 §2.1，不臆断语义）。
4. **README.md 版本表仍是旧口径**（「9 种策略 / iOS 12–16」），未同步到 `15.0–26.0.99`；本轮未改。
5. ObjC++（`AcqViewCntrlr.mm` 等）在 Linux 无 objc 运行时，仍只能静态审读。

---

## 附：本轮改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/IOffsetProvider.h` | +10（3 个虚方法默认实现） |
| `include/kernel/UserOffsetStore.h` | +10（`FieldSampleName` / `LaraAuxKeys` 声明） |
| `src/kernel/UserOffsetStore.cpp` | +46（`kFieldSampleNames[19]` + `kLaraAuxKeys[3]` + 两个实现） |
| `src/kernel/VersionedOffsetProvider.cpp` | +28（RuntimeXpf 读 80 项 + 3 个 override + 成员） |
| `tests/sample_wiring_test.cpp` | 新（C++ 120 断言） |
| `tests/test_sample_wiring.py` | 新（Python 57 断言） |
| `reports/round17_sample_wiring.md` | 新（本文件） |
