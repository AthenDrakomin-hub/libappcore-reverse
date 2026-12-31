# 第 25 轮：80 项样本偏移按 27 个内核结构分组 + `KernelStructAccessor` 组访问器 / 按名查找

> 承接：第 24 轮报告 `reports/round24_sample_status.md` §七 第 1 项
> ——「80 项里其余 68 项（`off_inpcb_*` / `off_socket_*` / `off_vnode_*` / `off_mount_*` 等）
> 按结构分组补 `KernelStructAccessor` 组访问器（把样本 `off_*` 键真正接到读写路径上，
> 而不只是计数）」。
> 第 16 轮已把 80 个 `off_*` 键原串落进 `UserOffsetStore::SampleOffsetNames()`，
> 第 17 轮接到 `IOffsetProvider::SampleField`，第 20 轮 `KernelStructAccessor` 有「按 idx 读」的
> `SampleOffset / ReadSampleU64 / ReadSampleU32` —— 但按结构调用时仍要硬记 80 表下标。
> 本轮把 80 项按所属内核结构分成 **27 组**（新增 `kernel::SampleStructGroups`），
> 并给 `KernelStructAccessor` 补 5 个「按名字 / 按结构组」的入口。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新增模块 | `include/kernel/SampleStructGroups.h` + `src/kernel/SampleStructGroups.cpp` |
| 分组结果 | **27 组 / 80 项全覆盖**：`thread(17) proc(8) proc_ro(2) ucred(1) task(4) vm_object(2) inpcb(5) inpcbinfo(1) socket(3) protosw(1) kalloc_type_view(1) filedesc(2) fileproc(1) fileglob(2) vnode(10) mount(1) namecache(2) arm_saved_state(3) ipc_space(1) ipc_entry(1) ipc_port(1) arm_kernel_saved_state(1) vm_map(1) vm_map_header(2) vm_map_entry(3) vm_named_entry(2) label(2)` |
| 新 API（`SampleStructGroups.h`） | `SampleStructGroupCount()`（27）/ `SampleStructGroupAt(i)` / `FindSampleStructGroup(name)` / `SampleStructName(SampleStructId)` / `SampleIndexForName(offset_key)` / `SampleStructGroupForName(offset_key)` / `SampleGroupedIndexTotal()`（80） |
| `SampleStructGroup` 结构 | `{ SampleStructId id; const char* name; const int* indices; int count; }`（静态存储，无需释放） |
| 新 API（`KernelStructAccessor`，+5 成员） | `SampleOffsetForName` / `ReadSampleNamedU64` / `ReadSampleNamedU32` / `SampleGroupResolved` / `ReadSampleGroupU64`（成员数 40 → **45**） |
| 语义 | 按名/按组解析失败（未知名 / 未知组 / `idx` 越界 / 未命中）一律返回 0 / false，**不下发读请求**；`ReadSampleGroupU64` 按 `group.count` 截断 `max_count`，`out_values/out_found` 可传 `nullptr` |
| 新增测试 | `tests/sample_struct_groups_test.cpp`（**295 断言**）+ `tests/test_sample_struct_groups.py`（**151 断言**） |
| 既有测试更新 | `test_kernel_struct_accessor.py` 成员数 40 → 45（+2 断言，153 → 163）；5 个测试的 g++ 命令补 `SampleStructGroups.cpp`（链接新符号） |
| 文档 | `README.md` 头文件计数 44 → **45**（`test_docs_consistency.py` 对拍）；`CMakeLists.txt` 收录 `src/kernel/SampleStructGroups.cpp` |
| 回归 | 全部 15 个测试脚本全绿（见 §五） |

---

## 二、27 组分组表（唯一定义源：`SampleStructGroups.cpp` 的 `kGroups[27]`）

| 枚举 | 组名 | 项数 | 80 表下标 | 名字前缀 |
|---|---|---|---|---|
| `kThread` | `thread` | 17 | 0–11, 35–39 | `off_thread_*` |
| `kProc` | `proc` | 8 | 12–17, 40–41 | `off_proc_p_*` |
| `kProcRO` | `proc_ro` | 2 | 18, 42 | `off_proc_ro_*` |
| `kUcred` | `ucred` | 1 | 19 | `off_ucred_cr_label` |
| `kTask` | `task` | 4 | 20–22, 43 | `off_task_*` |
| `kVmObject` | `vm_object` | 2 | 23, 75 | `off_vm_object_*` |
| `kInpcb` | `inpcb` | 5 | 24–28 | `off_inpcb_inp_*` |
| `kInpcbinfo` | `inpcbinfo` | 1 | 29 | `off_inpcbinfo_ipi_zone` |
| `kSocket` | `socket` | 3 | 30–32 | `off_socket_so_*` |
| `kProtosw` | `protosw` | 1 | 33 | `off_protosw_pr_input` |
| `kKallocTypeView` | `kalloc_type_view` | 1 | 34 | `off_kalloc_type_view_kt_zv_zv_name` |
| `kFiledesc` | `filedesc` | 2 | 44–45 | `off_filedesc_fd_*` |
| `kFileproc` | `fileproc` | 1 | 46 | `off_fileproc_fp_glob` |
| `kFileglob` | `fileglob` | 2 | 47–48 | `off_fileglob_fg_*` |
| `kVnode` | `vnode` | 10 | 49–58 | `off_vnode_v_*` |
| `kMount` | `mount` | 1 | 59 | `off_mount_mnt_flag` |
| `kNamecache` | `namecache` | 2 | 60–61 | `off_namecache_nc_*` |
| `kArmSavedState` | `arm_saved_state` | 3 | 62–64 | `off_arm_saved_state64_*` / `off_arm_saved_state_uss_ss_64` |
| `kIpcSpace` | `ipc_space` | 1 | 65 | `off_ipc_space_is_table` |
| `kIpcEntry` | `ipc_entry` | 1 | 66 | `off_ipc_entry_ie_object` |
| `kIpcPort` | `ipc_port` | 1 | 67 | `off_ipc_port_ip_kobject` |
| `kArmKernelSavedState` | `arm_kernel_saved_state` | 1 | 68 | `off_arm_kernel_saved_state_sp` |
| `kVmMap` | `vm_map` | 1 | 69 | `off_vm_map_hdr` |
| `kVmMapHeader` | `vm_map_header` | 2 | 70, 74 | `off_vm_map_header_*` |
| `kVmMapEntry` | `vm_map_entry` | 3 | 71–73 | `off_vm_map_entry_*` |
| `kVmNamedEntry` | `vm_named_entry` | 2 | 76–77 | `off_vm_named_entry_*` |
| `kLabel` | `label` | 2 | 78–79 | `off_label_l_perpolicy_*` |

**最长前缀归属**（易混组，测试逐项钉死）：
- `off_inpcbinfo_ipi_zone`(#29) → `inpcbinfo`（不是 `inpcb`）
- `off_vm_map_hdr`(#69) → `vm_map`；`off_vm_map_header_*`(#70/#74) → `vm_map_header`；
  `off_vm_map_entry_*`(#71–73) → `vm_map_entry`
- `off_arm_saved_state64_*`(#62–63) → `arm_saved_state`；`off_arm_kernel_saved_state_sp`(#68) → `arm_kernel_saved_state`
- `off_proc_p_*` → `proc`；`off_proc_ro_*` → `proc_ro`

---

## 三、改动明细

### 3.1 新增 `include/kernel/SampleStructGroups.h`（+109 行）

```cpp
enum class SampleStructId : int {
    kThread = 0, kProc, kProcRO, kUcred, kTask, kVmObject,
    kInpcb, kInpcbinfo, kSocket, kProtosw, kKallocTypeView,
    kFiledesc, kFileproc, kFileglob, kVnode, kMount, kNamecache,
    kArmSavedState, kIpcSpace, kIpcEntry, kIpcPort, kArmKernelSavedState,
    kVmMap, kVmMapHeader, kVmMapEntry, kVmNamedEntry, kLabel,
    kCount
};

struct SampleStructGroup {
    SampleStructId id;
    const char* name;
    const int* indices;   // 指向 80 表下标数组（静态存储）
    int count;
};

int SampleStructGroupCount();                                  // 27
const SampleStructGroup* SampleStructGroupAt(int i);           // 越界 → nullptr
const SampleStructGroup* FindSampleStructGroup(const char* name);
const char* SampleStructName(SampleStructId id);
int SampleIndexForName(const char* offset_key);                 // 未知 → -1
const SampleStructGroup* SampleStructGroupForName(const char* offset_key);
int SampleGroupedIndexTotal();                                  // 27 组 count 之和 == 80
```

### 3.2 新增 `src/kernel/SampleStructGroups.cpp`（+204 行）

- 27 个 `static const int kIdx*[]` 下标数组（例如 `kIdxThread[] = {0..11, 35..39}`）。
- `static const SampleStructGroup kGroups[] = { GRP(kThread, "thread", kIdxThread), ... }`（27 行，表序 == 枚举序）。
- `SampleStructName(id)`：越界 → nullptr；另校验 `kGroups[v].id == id`（表序与枚举序不一致就返回 nullptr，不猜）。
- `SampleIndexForName(key)`：`UserOffsetStore::SampleOffsetNames(&n)` 线性 `strcmp` 80 项，命中返回下标，否则 -1（nullptr 输入 → -1）。
- `SampleStructGroupForName(key)`：`SampleIndexForName` → 在 27 组里找包含该下标的 group。
- `SampleGroupedIndexTotal()`：27 组 count 累加。

### 3.3 `include/kernel/KernelStructAccessor.h`（+15）

```cpp
    // ---- 按结构分组的样本偏移访问（第 25 轮，见 kernel/SampleStructGroups.h）----
    uint64_t SampleOffsetForName(const char* offset_key) const;
    bool ReadSampleNamedU64(uint64_t base, const char* offset_key, uint64_t* out) const;
    bool ReadSampleNamedU32(uint64_t base, const char* offset_key, uint32_t* out) const;
    int SampleGroupResolved(const char* struct_name) const;
    int ReadSampleGroupU64(uint64_t base, const char* struct_name,
                           uint64_t* out_values, bool* out_found, int max_count) const;
```

### 3.4 `src/kernel/KernelStructAccessor.cpp`（+49）

```cpp
#include "kernel/SampleStructGroups.h"   // 第 25 轮

uint64_t KernelStructAccessor::SampleOffsetForName(const char* offset_key) const {
    if (offset_key == nullptr) return 0;
    return SampleOffset(SampleIndexForName(offset_key));
}

bool KernelStructAccessor::ReadSampleNamedU64(uint64_t base, const char* offset_key, uint64_t* out) const {
    if (offset_key == nullptr) return false;
    return ReadSampleU64(base, SampleIndexForName(offset_key), out);
}

bool KernelStructAccessor::ReadSampleNamedU32(uint64_t base, const char* offset_key, uint32_t* out) const {
    if (offset_key == nullptr) return false;
    return ReadSampleU32(base, SampleIndexForName(offset_key), out);
}

int KernelStructAccessor::SampleGroupResolved(const char* struct_name) const {
    if (off_ == nullptr || struct_name == nullptr) return 0;
    const SampleStructGroup* g = FindSampleStructGroup(struct_name);
    if (g == nullptr) return 0;
    int n = 0;
    for (int i = 0; i < g->count; i++) {
        int idx = g->indices[i];
        if (idx >= 0 && idx < 80 && off_->SampleFieldFound(idx)) n++;
    }
    return n;
}

int KernelStructAccessor::ReadSampleGroupU64(uint64_t base, const char* struct_name,
                                             uint64_t* out_values, bool* out_found,
                                             int max_count) const {
    if (struct_name == nullptr || max_count <= 0) return 0;
    const SampleStructGroup* g = FindSampleStructGroup(struct_name);
    if (g == nullptr) return 0;
    int n = g->count < max_count ? g->count : max_count;
    int ok = 0;
    for (int i = 0; i < n; i++) {
        uint64_t v = 0;
        bool got = ReadSampleU64(base, g->indices[i], &v);
        if (out_values != nullptr) out_values[i] = got ? v : 0;
        if (out_found != nullptr) out_found[i] = got;
        if (got) ok++;
    }
    return ok;
}
```

**语义要点**：
- `SampleOffsetForName("未知键")` → `SampleIndexForName` 返回 -1 → `SampleOffset(-1)` 内部 `idx < 0` 早退 → 0，且**零读请求**（C++ 单测对 `km.read_calls` 做前后相等断言）。
- `SampleGroupResolved` 只读 `off_`（`SampleFieldFound`），`km == nullptr` 也可用；与 19 字段的 `UsableFieldCount` 互相独立。
- `ReadSampleGroupU64` 每项都走 `ReadSampleU64`（`SampleOffset(idx)` → 未命中 / 偏移 0 → false，不发读请求；8 字节短读 → false）。

### 3.5 `CMakeLists.txt`（+1）

```cmake
    src/kernel/KernelStructAccessor.cpp    # 第 20 轮：...
    src/kernel/SampleStructGroups.cpp      # 第 25 轮：80 项样本偏移（off_*）按 27 个内核结构分组
```

### 3.6 `README.md`（+1 / −1）

```diff
-├── include/                # 头文件 (44个)
+├── include/                # 头文件 (45个)
```

### 3.7 既有测试同步

- `tests/test_kernel_struct_accessor.py`：`EXPECT_METHODS` 加 5 个新方法，`len == 40` → **`len == 45`**（断言 153 → 163）。
- 5 个测试的 g++ 命令补 `"src/kernel/SampleStructGroups.cpp"`（`KernelStructAccessor.cpp` 现在引用
  `SampleIndexForName` / `FindSampleStructGroup`，不加上会 undefined reference）：
  `test_globals_behavior.py` / `test_kernel_struct_accessor.py` / `test_securityd_path.py` /
  `test_status_offsets.py` / `test_ucred_stealer_accessor.py`。

---

## 四、测试明细

### 4.1 `tests/sample_struct_groups_test.cpp`（295 断言，新文件）

| 段 | 内容 |
|---|---|
| 1 | 组数 27；`SampleStructGroupAt(-1/27) == nullptr`；`SampleStructName(kCount)` / `(SampleStructId)-1 == nullptr` |
| 2 | 27 组下标全覆盖：都在 [0,80)、无重复（`dup_count == 0`）、`seen[i] == 1` 共 80 项、`SampleGroupedIndexTotal() == 80` |
| 3 | 表序 == 枚举序（`(int)g->id == gi`）；`SampleStructName(g->id) == g->name`；`FindSampleStructGroup(name) == g`；`nullptr` / `""` / `"no_such_struct"` → nullptr |
| 4 | 80 项逐项：`SampleIndexForName(names[i]) == i`；`SampleStructGroupForName(names[i])` 非空且含 i；名字以 `"off_" + g->name` 开头 |
| 5 | 关键下标对拍（`off_proc_p_proc_ro == 12` / `off_proc_ro_p_ucred == 42` / `off_inpcbinfo_ipi_zone == 29` / `off_vm_map_hdr == 69` / `off_vm_map_header_nentries == 70` / `off_arm_saved_state64_lr == 62` / `off_label_l_perpolicy_sandbox == 79` 等 17 条）+ 组分字段数（vnode=10、proc=8、proc_ro=2、label=2、arm_saved_state=3 …） |
| 6 | `KernelStructAccessor`：按名读 / `ReadSampleNamedU64` / `U32`（含 `base==0`、`out==nullptr`、未命中键零读请求校验 `km.read_calls == before`）/ `SampleGroupResolved("proc") == 2`、`("task") == 1`、`("ucred") == 0` / `ReadSampleGroupU64`：proc 组 8 项只 #12 是完整 8 字节 → `ok == 1`（`#13` 只有 4 字节短读 → false）；`max_count` 1 → 1、0 / −3 → 0；未知组名 / nullptr → 0；`out_values/out_found` 传 nullptr 仍返回计数；task 组 `#20` 命中；`accNoMem`（km=nullptr）`SampleGroupResolved` 仍 2、`ReadSampleGroupU64` 全 false |

### 4.2 `tests/test_sample_struct_groups.py`（151 断言，新文件）

1. 头文件：`enum class SampleStructId : int {` / 27 枚举名 / `kCount` / `struct SampleStructGroup` 4 字段 / 7 个函数声明在 .h 且在 .cpp 有实现。
2. 源文件：正则解析 27 个 `kIdx*` 数组 + 27 行 `GRP(...)` 表，`(枚举,组名)` 顺序对拍；每组字段数 == 期望表；下标越界 0 条；总数 80；`sorted(all_idx) == range(80)`；与 `UserOffsetStore.cpp` 的 `kSampleOffsetNames[80]` 对拍（80 项名字全解析）；反向 `idx→组名` 后逐项断言 `names[i].startswith("off_" + group)`；8 条关键归属对拍（含 `inpcbinfo` ≠ `inpcb`、`vm_map` / `vm_map_header` / `vm_map_entry` 三分）。
3. `KernelStructAccessor.h/.cpp`：5 个新方法声明 + 实现；`#include "kernel/SampleStructGroups.h"`；对 5 个函数体逐个断言守卫与转发形态（`offset_key == nullptr`、`SampleOffset(SampleIndexForName(offset_key))`、`off_ == nullptr`、`idx >= 0 && idx < 80`、`off_->SampleFieldFound(idx)`、`max_count <= 0`、`g->count < max_count ? g->count : max_count`、`ReadSampleU64(base, g->indices[i], &v)`、`out_values != nullptr` / `out_found != nullptr`）。
4. `CMakeLists.txt` 收录 `src/kernel/SampleStructGroups.cpp`。
5. `README.md` 头文件计数 == `include/*.h` 实际数（45）。
6. 编译并运行 C++ 单测：`checks >= 295` 且 `fails == 0` 且退出码 0。

---

## 五、全量回归（第 25 轮收尾实测，15 个脚本）

```
test_1337_simulator.py            PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          251 (C++) + 98
test_kernel_struct_accessor.py    179 (C++) + 163   ← Python +10（成员 45）
test_keychain_parser.py           OK (11 tests)
test_sample_offsets.py            293 (C++) + 118
test_sample_struct_groups.py      151                ← 新增（含 C++ 295 断言）
test_sample_wiring.py             120 (C++) + 57
test_securityd_path.py            135 (C++) + 80
test_status_offsets.py            29 (C++) + 58
test_ucred_stealer_accessor.py    48 (C++) + 72
test_version_coverage.py          72 (C++) + 20
test_xpf_useroffset.py            151 (C++) + 68
```

---

## 六、踩坑

1. **链接爆炸**：`KernelStructAccessor.cpp` 一 include `SampleStructGroups.h` 并调用
   `SampleIndexForName` / `FindSampleStructGroup`，所有「把 KernelStructAccessor.cpp 单独拉进 g++ 命令」的
   Python 测试（5 个）就缺符号 → undefined reference、整脚本 fails=1。
   修法：在 5 个测试的 g++ 命令里补 `src/kernel/SampleStructGroups.cpp`。
   → 以后往 KernelStructAccessor 加外部依赖，要同步扫 `grep -l "KernelStructAccessor.cpp" tests/*.py`。
2. **`SampleStructName` 不能只看 `kGroups[v].id`**：`kGroups` 表序与枚举序在编译期不一定一致，所以
   实现里加了 `if (kGroups[v].id != id) return nullptr;`，C++ 测试另断言 `(int)g->id == gi`（表序 == 枚举序）。
3. **`ReadSampleGroupU64` 的 `#13` 短读**：`off_proc_p_pid` 值只有 4 字节（`PutU32`），按 u64 读会短读 →
   `ReadSampleU64` 返回 false；所以 proc 组 8 项里 `ok == 1` 而不是 2 —— 断言已按此写，
   不能把「4 字节字段用 ReadSampleGroupU64 读」说成成功（要读 32 位字段用 `ReadSampleNamedU32`）。
4. **README 头文件计数**：`test_docs_consistency.py` 会拿 `README.md` 的「头文件 (N个)」和 `include/` 下 `.h` 实
   数对拍 —— 新增 `SampleStructGroups.h` 后必须同步 44 → 45，否则那个测试红。

---

## 七、后续（下一轮候选）

1. `KernelStructAccessor` 的 setter 族仍缺 label 两个 perpolicy 指针的写入口
   （`SetLabelSandbox` / `SetLabelAMFI`，对应 `LabelSandbox() / LabelAMFI()`），
   以及 `UcredGroups` 的 32 位组读之外还需要 `SampleGroupResolved` 之类组级「已解析状态」的统一消费。
2. `status` / `version` 输出可再带 `runtime=<bool>`（`IOffsetProvider::RequiresRuntimeResolve()`），
   把「硬编码表 vs RuntimeXpf 占位表」暴露给训练端。
3. `SampleStructGroups` 与 19 字段 `IOffsetProvider` 的映射（第 17 轮 `FieldSampleName[19]`）可再做一个
   「组级 → 19 字段」桥接：例如 `SampleGroupResolved("proc")` 与 `ProcProcRO/ProcPid/ProcListNext` 的对应关系表。
4. `tests/test_sample_struct_groups.py` 可加一条：`SampleStructGroupAt(i)->count` 与 `SampleOffsetNames`
   前缀分布的反向统计一致（当前已做逐项前缀，未做统计对拍）。

---

## 八、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/SampleStructGroups.h` | 新增 109 行（27 组枚举 + struct + 7 个函数声明） |
| `src/kernel/SampleStructGroups.cpp` | 新增 204 行（27 个 kIdx 数组 + kGroups[27] 表 + 7 个实现） |
| `include/kernel/KernelStructAccessor.h` | +15（5 个新方法声明 + 第 25 轮注释） |
| `src/kernel/KernelStructAccessor.cpp` | +49（include + 5 个实现） |
| `CMakeLists.txt` | +1（收录 SampleStructGroups.cpp） |
| `README.md` | +1 / −1（头文件计数 44 → 45） |
| `tests/sample_struct_groups_test.cpp` | 新增（295 断言） |
| `tests/test_sample_struct_groups.py` | 新增（151 断言） |
| `tests/test_kernel_struct_accessor.py` | +5 / −1（成员 45 + 断言 163） |
| `tests/test_globals_behavior.py` | +1（g++ 命令补 SampleStructGroups.cpp） |
| `tests/test_securityd_path.py` | +1（同上） |
| `tests/test_status_offsets.py` | +1（同上） |
| `tests/test_ucred_stealer_accessor.py` | +1（同上） |
| `reports/round25_sample_struct_groups.md` | 新增（本文件） |
