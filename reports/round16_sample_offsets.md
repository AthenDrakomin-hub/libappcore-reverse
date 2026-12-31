# 第 16 轮：样本 80 个 `off_*` 偏移键全表落库（`lara.offset.<name>`）

> 承接：第 13 轮 `reports/round13_xpf_useroffset_ios1718.md` 只落了 19 个 `off_*` 名
> （`kOffsetFieldNames[19]`，其中 7 个是当时按语义造的名，样本里没有）。
> 第 16 轮把样本 `libuiopsersvc` 里**全部 80 个 `off_*` 原串**按出现顺序一字不改落成仓库表，
> 并加批量读写 API + 双层测试（C++ 293 断言 / Python 118 断言，含逐项顺序对拍与行号锚点）。

---

## 一、结论先行

| 项 | 状态 | 落在哪 |
|---|---|---|
| 样本全部 80 个 `off_*` 偏移键（顺序 = 样本出现顺序，原串不改） | ✅ `kSampleOffsetNames[80]` + `SampleOffsetNames(int*)` | `src/kernel/UserOffsetStore.cpp`、`include/kernel/UserOffsetStore.h` |
| 80 项批量读 | ✅ `LoadSampleOffsets(uint64_t* out_values, bool* out_found)`（自动 `lara.offset.` 前缀） | 同上 |
| 80 项批量写（带 has 掩码） | ✅ `SaveSampleOffsets(const uint64_t* values, const bool* has)`（`has==nullptr` = 全写） | 同上 |
| 第 13 轮 19 项 `kOffsetFieldNames` 表 | 保持独立不动（19 字段 = IOffsetProvider 19 字段） | 同上：与样本同名 **12** 项，无同名 **7** 项（语义造名） |
| 测试 | ✅ `tests/sample_offsets_test.cpp`（C++ 293 断言）+ `tests/test_sample_offsets.py`（Python 118 断言，含 80 项顺序逐一相等 + 行号锚点 `:1312` / `:1365` + 编译跑 C++） | `tests/` |

**两套表的区别（必须记牢）**
- `kOffsetFieldNames[19]` = IOffsetProvider 接口的 19 个字段名（与 libxpf 19 项同序），**第 13 轮的实现层命名**；19 项里 7 项在样本中没有同名键：
  `off_ucred_cr_uid`、`off_ucred_cr_ruid`、`off_ucred_cr_svuid`、`off_ucred_cr_gid`、`off_ucred_cr_groups`、`off_ipc_port_ip_rights`、`off_ipc_port_ip_nsrequest`。
- `kSampleOffsetNames[80]` = **样本原串**（一字不改、按出现顺序），写进存储时走 `lara.offset.<name>`，与样本 `:1421` 的 `lara.offset.%s` 格式串完全一致。

---

## 二、证据（样本字符串，行号来自 `.slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt`）

### 2.1 两段行号

| 段 | 行范围 | 项数 | 内容分组 |
|---|---|---|---|
| 段一 | `:1312-1335` | 24（#0–#23） | thread / proc / ucred / task / vm_object |
| 段二 | `:1365-1420` | 56（#24–#79） | inpcb / socket / protosw / kalloc_type_view / thread_machine / proc / filedesc / fileglob / vnode / mount / namecache / arm_saved_state / ipc / arm_kernel_saved_state / vm_map / vm_object / vm_named_entry / label |

提取方式（本仓库复跑脚本口径）：

```bash
strings -a libuiopsersvc | grep -E '^off_[a-z0-9_]+$' | nl
# 全量 80 个唯一名，两段连续区域
grep -nE '^off_[a-z0-9_]+$' .slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt | head -3
# 1312:off_thread_t_tro
# 1313:off_thread_ro_tro_proc
# 1314:off_thread_ro_tro_task
```

### 2.2 关键行号锚点（测试里逐项钉死）

```
:1312 off_thread_t_tro                 (#0  段一首项)
:1365 off_inpcb_inp_list_le_next       (#24 段二首项)
:1420 off_label_l_perpolicy_sandbox    (#79 末项)
:1421 lara.offset.%s                   (键格式串)
```

### 2.3 顺序敏感锚点（中间点，防「表顺序被重排」）

```
#11 off_thread_task_threads_next
#12 off_proc_p_proc_ro
#19 off_ucred_cr_label
#20 off_task_itk_space
#23 off_vm_object_ref_count
#40 off_proc_p_list_le_next
#42 off_proc_ro_p_ucred
#43 off_task_map
#67 off_ipc_port_ip_kobject
#69 off_vm_map_hdr
#71 off_vm_map_entry_links_next
#78 off_label_l_perpolicy_amfi
#79 off_label_l_perpolicy_sandbox
```

---

## 三、交付明细

### 3.1 `include/kernel/UserOffsetStore.h`（+20）

```cpp
// 样本全部 80 个 off_* 偏移键（第 16 轮）
static const char* const* SampleOffsetNames(int* count);   // 80，样本出现顺序
static int LoadSampleOffsets(uint64_t* out_values, bool* out_found);  // 返回命中数
static int SaveSampleOffsets(const uint64_t* values, const bool* has); // 返回写入数
```

语义约定：
- `LoadSampleOffsets(nullptr, nullptr)` → 返回 0（空参保护，同 `LoadAll`）。
- `LoadSampleOffsets(out_values, nullptr)` → 只回值；
- `LoadSampleOffsets(nullptr, out_found)` → 只回存在位；
- `SaveSampleOffsets(values, nullptr)` → 写全部 80 项；
- `SaveSampleOffsets(values, has)` → 只写 `has[i]==true` 的项（未写的旧键保持原值，不删除）；
- 键名 = `lara.offset.` + 原串（与既有 `LoadAll(name, n, ...)` 同一条路径）。

### 3.2 `src/kernel/UserOffsetStore.cpp`（+114）

- `kSampleOffsetNames[80]`：每项带 `// #N` 序号注释，分两段注释块（段一 `:1312-1335` / 段二 `:1365-1420`），顺序 **等于** 样本出现顺序，字符串 **一字不改**。
- 实现：

```cpp
const char* const* UserOffsetStore::SampleOffsetNames(int* count) {
    if (count) *count = (int)(sizeof(kSampleOffsetNames) / sizeof(kSampleOffsetNames[0]));
    return kSampleOffsetNames;
}

int UserOffsetStore::LoadSampleOffsets(uint64_t* out_values, bool* out_found) {
    return LoadAll(kSampleOffsetNames,
                   (int)(sizeof(kSampleOffsetNames) / sizeof(kSampleOffsetNames[0])),
                   out_values, out_found);
}

int UserOffsetStore::SaveSampleOffsets(const uint64_t* values, const bool* has) {
    if (!values) return 0;
    const int n = (int)(sizeof(kSampleOffsetNames) / sizeof(kSampleOffsetNames[0]));
    int written = 0;
    for (int i = 0; i < n; i++) {
        if (has && !has[i]) continue;
        if (Save(kSampleOffsetNames[i], values[i])) written++;
    }
    return written;
}
```

### 3.3 80 项全表（`kSampleOffsetNames`，按样本顺序）

| # | 键名 | # | 键名 |
|---|---|---|---|
| 0 | `off_thread_t_tro` | 40 | `off_proc_p_list_le_next` |
| 1 | `off_thread_ro_tro_proc` | 41 | `off_proc_p_list_le_prev` |
| 2 | `off_thread_ro_tro_task` | 42 | `off_proc_ro_p_ucred` |
| 3 | `off_thread_ctid` | 43 | `off_task_map` |
| 4 | `off_thread_options` | 44 | `off_filedesc_fd_ofiles` |
| 5 | `off_thread_mutex_lck_mtx_data` | 45 | `off_filedesc_fd_cdir` |
| 6 | `off_thread_machine_kstackptr` | 46 | `off_fileproc_fp_glob` |
| 7 | `off_thread_machine_jop_pid` | 47 | `off_fileglob_fg_data` |
| 8 | `off_thread_machine_rop_pid` | 48 | `off_fileglob_fg_flag` |
| 9 | `off_thread_guard_exc_info_code` | 49 | `off_vnode_v_ncchildren_tqh_first` |
| 10 | `off_thread_ast` | 50 | `off_vnode_v_nclinks_lh_first` |
| 11 | `off_thread_task_threads_next` | 51 | `off_vnode_v_parent` |
| 12 | `off_proc_p_proc_ro` | 52 | `off_vnode_v_data` |
| 13 | `off_proc_p_pid` | 53 | `off_vnode_v_name` |
| 14 | `off_proc_p_fd` | 54 | `off_vnode_v_usecount` |
| 15 | `off_proc_p_flag` | 55 | `off_vnode_v_iocount` |
| 16 | `off_proc_p_textvp` | 56 | `off_vnode_v_writecount` |
| 17 | `off_proc_p_name` | 57 | `off_vnode_v_flag` |
| 18 | `off_proc_ro_pr_task` | 58 | `off_vnode_v_mount` |
| 19 | `off_ucred_cr_label` | 59 | `off_mount_mnt_flag` |
| 20 | `off_task_itk_space` | 60 | `off_namecache_nc_vp` |
| 21 | `off_task_threads_next` | 61 | `off_namecache_nc_child_tqe_next` |
| 22 | `off_task_task_exc_guard` | 62 | `off_arm_saved_state64_lr` |
| 23 | `off_vm_object_ref_count` | 63 | `off_arm_saved_state64_pc` |
| 24 | `off_inpcb_inp_list_le_next` | 64 | `off_arm_saved_state_uss_ss_64` |
| 25 | `off_inpcb_inp_pcbinfo` | 65 | `off_ipc_space_is_table` |
| 26 | `off_inpcb_inp_socket` | 66 | `off_ipc_entry_ie_object` |
| 27 | `off_inpcb_inp_depend6_inp6_icmp6filt` | 67 | `off_ipc_port_ip_kobject` |
| 28 | `off_inpcb_inp_depend6_inp6_chksum` | 68 | `off_arm_kernel_saved_state_sp` |
| 29 | `off_inpcbinfo_ipi_zone` | 69 | `off_vm_map_hdr` |
| 30 | `off_socket_so_usecount` | 70 | `off_vm_map_header_nentries` |
| 31 | `off_socket_so_proto` | 71 | `off_vm_map_entry_links_next` |
| 32 | `off_socket_so_background_thread` | 72 | `off_vm_map_entry_vme_object_or_delta` |
| 33 | `off_protosw_pr_input` | 73 | `off_vm_map_entry_vme_alias` |
| 34 | `off_kalloc_type_view_kt_zv_zv_name` | 74 | `off_vm_map_header_links_next` |
| 35 | `off_thread_machine_upcb` | 75 | `off_vm_object_vo_un1_vou_size` |
| 36 | `off_thread_machine_contextdata` | 76 | `off_vm_named_entry_backing_copy` |
| 37 | `off_thread_mach_exc_info_code` | 77 | `off_vm_named_entry_size` |
| 38 | `off_thread_mach_exc_info_os_reason` | 78 | `off_label_l_perpolicy_amfi` |
| 39 | `off_thread_mach_exc_info_exception_type` | 79 | `off_label_l_perpolicy_sandbox` |

### 3.4 测试（新文件 2 个，+293 行）

**`tests/sample_offsets_test.cpp`（170 行，C++ 293 断言）** —— 5 段：

1. 表本身：80 项 / 全 `off_` 前缀 / 无重复 / 14 个顺序锚点（见 §2.3）/ `OffsetNames` 仍 19 项且 `[0]==off_proc_p_proc_ro` / 19 项中 **12 项** 与 80 项表同名 / 7 个语义造名不在 80 项表。
2. 空参数保护：`LoadSampleOffsets(nullptr,nullptr)==0`、`LoadAll(nullptr,0,nullptr,nullptr)==0`、`SaveSampleOffsets(nullptr,nullptr)==0`。
3. 读写往返：空文件 0 命中（vals 全 0 / found 全 false）→ 写 3 项（`has[5]=false` 不写）→ 回读命中 3 → 校验 `lara.offset.` 前缀键名、`has==nullptr` 全写 80、覆盖写、`out_found==nullptr`、删 1 个 → 79。
4. 用例末尾 `remove(TMP)` + `SetFilePathForTesting(nullptr)` 复位。
5. 统计行 `[sample_offsets_test] checks=%d fails=%d`。

**`tests/test_sample_offsets.py`（123 行，Python 118 断言）** —— 5 段：

1. 符号/纳管：3 个符号在 `.h`/`.cpp`、`CMakeLists.txt` 含 `src/kernel/UserOffsetStore.cpp`、测试文件存在且含统计行格式与 `Load/SaveSampleOffsets` 覆盖。
2. 从 `.cpp` 正则抽 `kSampleOffsetNames[]` → 断言 80 项、无重复。
3. **样本对拍**：从 samples strings 抽全部 `off_*`（80）→ `repo_names == sample` **顺序逐一相等**（不等则打印首个差异下标）；行号锚点 `off_thread_t_tro` 在 `:1312`、`off_inpcb_inp_list_le_next` 在 `:1365`；首/第 24/末项核对；7 个语义造名既不在样本也不在表。
4. 全部项 `off_` 前缀。
5. 用 `g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/sample_offsets_test.cpp src/kernel/UserOffsetStore.cpp -ldl` 编译并运行，断言：统计行存在、`fails==0`、`checks>=150`。

---

## 四、验证（可复跑）

```bash
cd /home/slb/Desktop/libappcore-reverse

# 本轮新增
python3 tests/test_sample_offsets.py
# → [sample_offsets_test] checks=293 fails=0
# → [test_sample_offsets] checks=118 fails=0

# 回归（第 12–15 轮）
python3 tests/test_version_coverage.py    # 72/0 + 20/0
python3 tests/test_xpf_useroffset.py      # 151/0 + 68/0
python3 tests/test_globals_behavior.py    # 251/0 + 98/0
python3 tests/test_securityd_path.py      # 135/0 + 80/0
python3 tests/test_admin_api_parity.py    # 146/146 端点
python3 tests/test_1337_simulator.py      # RESULT: PASS
python3 tests/test_keychain_parser.py     # Ran 11 tests OK

# 单独编 C++ 单测（如想看过程）
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/sample_offsets_test.cpp \
    src/kernel/UserOffsetStore.cpp -ldl -o .slb-scratch/sample_offsets_test
.slb-scratch/sample_offsets_test
```

第 16 轮实测输出（2026-12-31）：

```
[sample_offsets_test] checks=293 fails=0
[test_sample_offsets] checks=118 fails=0
[version_support_test] checks=72 fails=0 / [test_version_coverage] checks=20 fails=0
[xpf_useroffset_test] checks=151 fails=0 / [test_xpf_useroffset] checks=68 fails=0
[globals_behavior_test] checks=251 fails=0 / [test_globals_behavior] checks=98 fails=0
[securityd_path_test] checks=135 fails=0 / [test_securityd_path] checks=80 fails=0
通过 146/146
RESULT: PASS
Ran 11 tests in 0.001s — OK
```

---

## 五、本轮踩的坑（已修）

1. **交集数写错**：原断言 `overlap == 13`（19 项表与 80 项表同名数）—— 实际 `19 - 7 = 12`（7 个语义造名在样本里根本没有同名键）。C++ 单测报 `FAIL tests/sample_offsets_test.cpp:80 overlap == 13`。改为 `CHECK(overlap == 12)`，注释同步改为「19 项里有 12 项能在 80 项表里找到同名（19 - 7 个语义造名）」。
2. **Python 里留了一行占位断言**：`check("tests/sample_offsets_test.cpp" in test_cpp or True, "占位")` 永远为真（`or True`），形同空断言。改为三条真断言：`TEST_CPP.exists()`、测试文件含统计行格式串、C++ 单测覆盖 `LoadSampleOffsets`/`SaveSampleOffsets` 两个符号。
3. **`checks >= 150` 阈值**：C++ 实际 293（80 项 × 2 段空文件循环 + 14 锚点 + 往返），恰好高于阈值，不需要调。
4. 其它：非 Darwin 文本存储路径下键名走既有 `lara.offset.%s` 前缀，`Load("off_task_itk_space", ...)` / `Has(...)` 语义与 19 项表一致，不需要新写文件格式逻辑。

---

## 六、本轮没做的 / 后续

1. **80 项表还没接进 `OffsetProviderRuntimeXpf`**：目前 `OffsetProviderRuntimeXpf` 的 19 个字段仍是 `kOffsetFieldNames` 那套；80 项里除了 12 项同名，其余 68 项在运行时**还没有消费方**（`lara.offset.<name>` 能读能写，但没有代码拿它去算内核地址）。下一轮可做的：把 80 项映射到 `IOffsetProvider` 的字段（同名 12 项直接对应），把剩下 68 项做成「可选解析项」结构体。
2. **`off_*` 的**数值**仍是 0**：第 16 轮只落「键名表 + 读写通道」，**没有**任何真实偏移值；真正数值需要真机 + `lara.offset.*` 用户覆盖或 patchfinder 解析，本仓库不编造。
3. **`lara.log`（:1154）/ `com.lara.keychain`（:2228）/ `lara.keychainaks`（:2646）** 三个串仍未落代码。
4. `README.md` 版本表仍是「9 种策略 / iOS 12-16」旧口径，未同步到 15.0–26.0.99。
5. ObjC++（`AcqViewCntrlr.mm` 等）在 Linux 无 objc 运行时，仍只能静态审读，无法编单测。

---

## 附：本轮改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/UserOffsetStore.h` | +20（3 个静态 API 声明 + 两套表说明注释） |
| `src/kernel/UserOffsetStore.cpp` | +114（`kSampleOffsetNames[80]` + 3 个实现） |
| `tests/sample_offsets_test.cpp` | 新 170 行（C++ 293 断言） |
| `tests/test_sample_offsets.py` | 新 123 行（Python 118 断言） |
| `reports/round16_sample_offsets.md` | 新（本文件） |
