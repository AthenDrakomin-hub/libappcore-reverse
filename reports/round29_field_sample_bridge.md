# 第 29 轮：`SampleStructGroups` ↔ 19 字段 `IOffsetProvider` 桥接表（5 函数 + KSA 3 入口）

> 承接：第 28 轮报告 `reports/round28_sim_profile.md` §六 第 1 项
> ——「`SampleStructGroups` 与 19 字段 `IOffsetProvider` 的桥接表（12 项有同名键、7 项为语义造名）
> → 在 `KernelStructAccessor` 加 `SampleGroupForField(int field_index)` 一族入口」。
> 第 16 轮把 80 个 `off_*` 键落进 `UserOffsetStore::SampleOffsetNames()`，
> 第 17 轮把 80 项接到 `IOffsetProvider::SampleField(idx)`，
> 第 25 轮把 80 项按 27 个内核结构分组（`SampleStructGroups`），
> 但「19 字段 `XpfOffsetField` 序」与「80 项样本下标」之间一直没有显式映射——
> 调用方要自己 `FieldSampleName(f)` 再 `SampleIndexForName(key)` 两步拼。
> 本轮把这两步固化成 5 个桥接函数，并给 `KernelStructAccessor` 加 3 个按字段读的入口。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 桥接函数（`kernel::`） | `SampleFieldCount()` 恒 19；`SampleIndexForField(f)`（19 字段 → 80 表下标，无同名键/越界 → −1）；`SampleStructGroupForField(f)`（→ 所属组，无 → nullptr）；`SampleStructGroupNameForField(f)`（→ 组名，无 → nullptr）；`SampleFieldKeyedCount()` 恒 12 |
| KSA 入口（`KernelStructAccessor`） | `SampleOffsetForField(f)` / `ReadSampleFieldU64(base, f, out)` / `SampleFieldResolved(f)`（0/1） |
| 数据事实 | 19 字段里 **12 项**在样本里有同名 `off_*` 键；**7 项**是语义造名（ucred 的 cr_uid/ruid/svuid/gid/groups = field 5–9；ipc_port 的 ip_rights/ip_nsrequest = field 15–16），样本无同名键 → 下标 −1 / 组 nullptr |
| 12 项下标 | `0→12, 1→42, 2→18, 3→13, 4→40, 10→79, 11→78, 12→20, 13→43, 14→67, 17→69, 18→71` |
| 12 项分组 | `0,3,4→proc`；`1,2→proc_ro`；`10,11→label`；`12,13→task`；`14→ipc_port`；`17→vm_map`；`18→vm_map_entry` |
| 测试 | `tests/sample_struct_groups_test.cpp` 295 → **347 断言**；`tests/test_sample_struct_groups.py` 151 → **192**；`tests/test_kernel_struct_accessor.py` 169 → **175**（`EXPECT_METHODS` 48 → **51**，C++ 198 不变） |
| 回归 | 15/15 全绿（见 §四） |
| 头文件计数 | `include/` 无新增 `.h` → README「头文件 (45个)」不变，`test_sample_struct_groups.py` 的对拍不用改 |

---

## 二、改动明细

### 2.1 `include/kernel/SampleStructGroups.h`（+11）

```cpp
// ---- 第 29 轮：19 字段 IOffsetProvider（XpfOffsetField 序）↔ 80 项样本偏移的桥接 ----
// 19 字段里 12 项在样本里有同名 off_* 键（UserOffsetStore::FieldSampleName 非空），
// 另外 7 项（ucred 的 cr_uid/ruid/svuid/gid/groups、ipc_port 的 ip_rights/ip_nsrequest）
// 是第 13 轮按语义造的名，样本里没有同名键 → 下标 -1 / 组 nullptr。
//   field_index 取 XpfOffsetField（kXpfProcProcRO=0 … kXpfVMMapEntryLink=18）
int SampleFieldCount();                                              // 恒 19
int SampleIndexForField(int field_index);                            // 19 字段 → 80 表下标；无同名键/越界 → -1
const SampleStructGroup* SampleStructGroupForField(int field_index); // 19 字段 → 所属组；无 → nullptr
const char* SampleStructGroupNameForField(int field_index);          // 19 字段 → 组名；无 → nullptr
int SampleFieldKeyedCount();                                         // 有同名样本键的字段数（恒 12）
```

`field_index` 取 `XpfPatchfinder.h` 的 `enum XpfOffsetField`：`kXpfProcProcRO=0 … kXpfVMMapEntryLink=18`，与 `IOffsetProvider` 的 19 个 getter 同序（`test_kernel_struct_accessor.py` 里有 `OFFSET_GETTERS` 顺序对拍）。

### 2.2 `src/kernel/SampleStructGroups.cpp`（+36）

```cpp
// ---- 第 29 轮：19 字段 IOffsetProvider ↔ 80 项样本偏移的桥接 ----------------

int SampleFieldCount() { return 19; }

int SampleIndexForField(int field_index) {
    if (field_index < 0 || field_index >= 19) return -1;
    // 19 字段 → 样本同名键（12 项有；7 项语义造名 → nullptr）
    const char* key = UserOffsetStore::FieldSampleName(field_index);
    if (key == nullptr) return -1;
    return SampleIndexForName(key);
}

const SampleStructGroup* SampleStructGroupForField(int field_index) {
    int idx = SampleIndexForField(field_index);
    if (idx < 0) return nullptr;
    for (int g = 0; g < kGroupCount; g++) {
        for (int j = 0; j < kGroups[g].count; j++) {
            if (kGroups[g].indices[j] == idx) return &kGroups[g];
        }
    }
    return nullptr;
}

const char* SampleStructGroupNameForField(int field_index) {
    const SampleStructGroup* g = SampleStructGroupForField(field_index);
    return g != nullptr ? g->name : nullptr;
}

int SampleFieldKeyedCount() {
    int n = 0;
    for (int f = 0; f < 19; f++) {
        if (UserOffsetStore::FieldSampleName(f) != nullptr) n++;
    }
    return n;
}
```

**数据来源**：`UserOffsetStore.cpp:377` 的 `kFieldSampleNames[19]`（`XpfOffsetField` 同序）：

| field | 键名 | 80 表下标 | 组 |
|---|---|---|---|
| 0 kXpfProcProcRO | `off_proc_p_proc_ro` | 12 | proc |
| 1 kXpfProcROUcred | `off_proc_ro_p_ucred` | 42 | proc_ro |
| 2 kXpfProcROTask | `off_proc_ro_pr_task` | 18 | proc_ro |
| 3 kXpfProcPid | `off_proc_p_pid` | 13 | proc |
| 4 kXpfProcListNext | `off_proc_p_list_le_next` | 40 | proc |
| 5–9 kXpfUcredUID/RUID/SVUID/GID/Groups | `nullptr` | −1 | nullptr |
| 10 kXpfLabelSandbox | `off_label_l_perpolicy_sandbox` | 79 | label |
| 11 kXpfLabelAMFI | `off_label_l_perpolicy_amfi` | 78 | label |
| 12 kXpfTaskItkSpace | `off_task_itk_space` | 20 | task |
| 13 kXpfTaskVMMap | `off_task_map` | 43 | task |
| 14 kXpfIpcPortKObject | `off_ipc_port_ip_kobject` | 67 | ipc_port |
| 15–16 kXpfIpcPortRights/NSRequests | `nullptr` | −1 | nullptr |
| 17 kXpfVMMapHdr | `off_vm_map_hdr` | 69 | vm_map |
| 18 kXpfVMMapEntryLink | `off_vm_map_entry_links_next` | 71 | vm_map_entry |

### 2.3 `include/kernel/KernelStructAccessor.h`（+8）

```cpp
    // ---- 19 字段（XpfOffsetField 序）↔ 80 项样本偏移的桥接（第 29 轮）----
    //   field_index 取 XpfOffsetField（kXpfProcProcRO=0 … kXpfVMMapEntryLink=18）。
    //   12 项在样本里有同名 off_* 键；7 项（ucred 5 项 + ipc_port 2 项）是语义造名，
    //   样本无同名键 → SampleIndexForField 为 -1 → 下面三个入口返回 0 / false。
    uint64_t SampleOffsetForField(int field_index) const;   // → SampleOffset(SampleIndexForField(field_index))
    bool ReadSampleFieldU64(uint64_t base, int field_index, uint64_t* out) const;
    int SampleFieldResolved(int field_index) const;         // 0/1（off_ 的 SampleFieldFound(idx)）
```

### 2.4 `src/kernel/KernelStructAccessor.cpp`（+24）

```cpp
// ---- 第 29 轮：19 字段（XpfOffsetField 序）↔ 80 项样本偏移的桥接 ----

// field_index → 80 表下标 → SampleOffset(idx)；无同名键 / 越界 / 未命中 → 0
uint64_t KernelStructAccessor::SampleOffsetForField(int field_index) const {
    int idx = SampleIndexForField(field_index);
    if (idx < 0) return 0;
    return SampleOffset(idx);
}

// 按 19 字段下标读样本 U64（走 ReadSampleU64）；无同名键 → false
bool KernelStructAccessor::ReadSampleFieldU64(uint64_t base, int field_index, uint64_t* out) const {
    int idx = SampleIndexForField(field_index);
    if (idx < 0) return false;
    return ReadSampleU64(base, idx, out);
}

// 该字段对应的样本键是否命中（0/1）；无同名键 / off_ == nullptr / 越界 → 0
int KernelStructAccessor::SampleFieldResolved(int field_index) const {
    if (off_ == nullptr) return 0;
    int idx = SampleIndexForField(field_index);
    if (idx < 0 || idx >= 80) return 0;
    return off_->SampleFieldFound(idx) ? 1 : 0;
}
```

**行为要点**：
- `SampleOffsetForField` 不看 `km_`，只看 `off_`（`SampleOffset` 内部 `off_ == nullptr → 0`）。
- `ReadSampleFieldU64` 无同名键时 `idx < 0` 直接 `return false`，**不下发读请求**；`off_` / `km_` 为空走 `ReadSampleU64` 的既有守卫。
- `SampleFieldResolved` 对 7 个无同名键字段恒 0；`off_ == nullptr` 恒 0；`off_->SampleFieldFound(idx)` 为虚函数，桩里命中 #12/#13/#20。

### 2.5 测试改动

- `tests/sample_struct_groups_test.cpp`：+119 行（第 8 段）→ 295 → **347 断言**。
  - `SampleFieldCount()==19` / `SampleFieldKeyedCount()==12`；
  - 19 项逐项对拍 `kFieldIdx[19]`（含 7 个 −1 → 组 nullptr / 组名 nullptr）；
  - 越界 `-1/19/100` → −1 / nullptr；
  - 与按名入口一致性：`SampleIndexForField(0) == SampleIndexForName("off_proc_p_proc_ro")` 等 6 条；
  - KSA：`SampleOffsetForField(0)==0x20 / (3)==0x68 / (12)==0x388 / (1)==0 / (5)==0 / (-1)==0 / (19)==0`；
    `(nullptr,&prov)→0x20`（只读 off_）、`(&km,nullptr)→0`（off_ 为空）；
  - `ReadSampleFieldU64`：`(BASE,0)` → 0x777000、`(BASE,12)` → 0xabc000、`(BASE,3)` 短读 false、`(BASE,1)` 未命中 false、`(BASE,5)` 无键 false、base=0 / out=nullptr false；
  - 无同名键 / 越界不产生读请求（`km.read_calls` 不变，4 条连续校验）；
  - `SampleFieldResolved`：0/3/12→1，1/5/15→0，越界→0，`(nullptr,&prov)`→1，`(&km,nullptr)` / `(nullptr,nullptr)`→0。
- `tests/test_sample_struct_groups.py`：151 → **192 断言**（+137 / −10 行）
  - `EXPECT_FUNCS` +5、`EXPECT_ACC_METHODS` +3；
  - 新增 `EXPECT_FIELD_IDX[19]` / `EXPECT_FIELD_GROUP[19]` 常量表；
  - 新增 `free_func_body()` helper（原 `func_body` 只认 `KernelStructAccessor::` 成员，自由函数需另写）；
  - 解析 `kFieldSampleNames[19]`（逐行 `nullptr|"…"`）→ 校验 19 项 / 12 非空 / 7 空 / field 5–9,15,16 为 nullptr → 逐项与 `names[80]` 下标 + `idx_to_group` 对拍；
  - 5 个自由函数体守卫（`return 19;`、`field_index < 0 || field_index >= 19`、`FieldSampleName(field_index)`、`SampleIndexForName(key)`、`SampleStructGroupForField(field_index)`、`g->name`、`kGroups[g].indices[j] == idx`）；
  - KSA 3 个入口函数体守卫（`SampleIndexForField(field_index)` → `SampleOffset(idx)` / `ReadSampleU64(base, idx, out)`；`off_ == nullptr` + `idx < 0 || idx >= 80` + `off_->SampleFieldFound(idx)`）；
  - C++ 断言数下限 `>= 295` → **`>= 347`**。
- `tests/test_kernel_struct_accessor.py`：169 → **175 断言**
  - `EXPECT_METHODS` +3（`SampleOffsetForField` / `ReadSampleFieldU64` / `SampleFieldResolved`）→ 48 → **51**；`len(EXPECT_METHODS) == 48` → **51**（头文件注释同步）；
  - 反向集合对拍（`.cpp` 里 `KernelStructAccessor::xxx(` 的集合 == `EXPECT_METHODS`）自动覆盖新增 3 个方法。

---

## 三、判读命令

```bash
# 1) 编译 + 跑 C++ 单测（第 29 轮桥接断言全在末尾）
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/sample_struct_groups_test.cpp \
  src/kernel/SampleStructGroups.cpp src/kernel/KernelStructAccessor.cpp \
  src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
  src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
  -ldl -o .slb-scratch/sample_struct_groups_test
./.slb-scratch/sample_struct_groups_test
# [sample_struct_groups_test] checks=347 fails=0

# 2) Python 结构对拍（192 断言：含 kFieldSampleNames 解析 / 映射表 / 函数体守卫）
python3 tests/test_sample_struct_groups.py
# [test_sample_struct_groups] checks=192 fails=0

# 3) KernelStructAccessor 成员集合对拍（51 成员）
python3 tests/test_kernel_struct_accessor.py
# [kernel_struct_accessor_test] checks=198 fails=0
# [test_kernel_struct_accessor] checks=175 fails=0
```

**一条命令看 19 字段 → 下标的实际取值**（不用进测试框架）：

```bash
cat > .slb-scratch/field_bridge_probe.cpp <<'EOF'
#include "kernel/SampleStructGroups.h"
#include "kernel/UserOffsetStore.h"
#include <cstdio>
using namespace kernel;
int main() {
    printf("field count=%d keyed=%d\n", SampleFieldCount(), SampleFieldKeyedCount());
    for (int f = 0; f < SampleFieldCount(); f++) {
        int idx = SampleIndexForField(f);
        const char* g = SampleStructGroupNameForField(f);
        const char* k = UserOffsetStore::FieldSampleName(f);
        printf("%2d  %-36s  idx=%3d  group=%s\n", f, k ? k : "(semantic-name)", idx, g ? g : "-");
    }
    return 0;
}
EOF
g++ -std=c++17 -O0 -Iinclude .slb-scratch/field_bridge_probe.cpp \
  src/kernel/SampleStructGroups.cpp src/kernel/UserOffsetStore.cpp -ldl \
  -o .slb-scratch/field_bridge_probe && ./.slb-scratch/field_bridge_probe
# field count=19 keyed=12
#  0  off_proc_p_proc_ro                       idx= 12  group=proc
#  1  off_proc_ro_p_ucred                      idx= 42  group=proc_ro
#  2  off_proc_ro_pr_task                      idx= 18  group=proc_ro
#  3  off_proc_p_pid                           idx= 13  group=proc
#  4  off_proc_p_list_le_next                  idx= 40  group=proc
#  5  (semantic-name)                          idx= -1  group=-
#  6  (semantic-name)                          idx= -1  group=-
#  7  (semantic-name)                          idx= -1  group=-
#  8  (semantic-name)                          idx= -1  group=-
#  9  (semantic-name)                          idx= -1  group=-
# 10  off_label_l_perpolicy_sandbox            idx= 79  group=label
# 11  off_label_l_perpolicy_amfi               idx= 78  group=label
# 12  off_task_itk_space                       idx= 20  group=task
# 13  off_task_map                             idx= 43  group=task
# 14  off_ipc_port_ip_kobject                  idx= 67  group=ipc_port
# 15  (semantic-name)                          idx= -1  group=-
# 16  (semantic-name)                          idx= -1  group=-
# 17  off_vm_map_hdr                           idx= 69  group=vm_map
# 18  off_vm_map_entry_links_next              idx= 71  group=vm_map_entry
```

**失败信号**：
- 如果 12 项里有任何 `idx == -1` → `kFieldSampleNames[f]` 与 `kSampleOffsetNames[80]` 拼写漂移（改 `UserOffsetStore.cpp` 后忘了同步）；
- 如果 7 项里有任何 `idx != -1` → `kFieldSampleNames` 的 `nullptr` 被填成了键名（说明是新增了同名键，需同步改 `EXPECT_FIELD_IDX` 与 C++ 测试的 `kFieldIdx[19]`）；
- `SampleFieldResolved(f)` 与 `SampleGroupResolved` 不一致 → `SampleFieldFound` 的实现（`OffsetProviderRuntimeXpf` / 桩）没按 idx 返回。

---

## 四、全量回归（第 29 轮收尾实测，15 个脚本全绿）

```
test_1337_simulator.py            PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98          （C++ 251）
test_kernel_struct_accessor.py    198 (C++) + 175     ← 本轮 169 → 175（EXPECT_METHODS 48 → 51）
test_keychain_parser.py           OK
test_sample_offsets.py            118         （C++ 293）
test_sample_struct_groups.py      192         （C++ 295 → 347）  ← 本轮 151 → 192
test_sample_wiring.py             57          （C++ 120）
test_securityd_path.py            80          （C++ 135）
test_status_offsets.py            40 (C++) + 95
test_ucred_stealer_accessor.py    72          （C++ 48）
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 五、踩坑

1. **测试里的「空 off_」写反了**：`KernelStructAccessor(nullptr, &prov)` 第一个参数是 `IKernelMemory* km`、第二个才是 `IOffsetProvider* off`。
   这行我一开始写成 `SampleOffsetForField(0) == 0`（当成 off_ 为空），实际 `off_ == &prov`、桩命中 #12 → 返回 `0x20`，首轮 `fails=1`。
   修正：该行改期望 `== 0x20`（注释「只读 off_（不看 km）」），真正的 `off_ == nullptr` 用 `KernelStructAccessor(&km, nullptr)` 测（返回 0）。
2. **自由函数体提取要另写 helper**：`test_sample_struct_groups.py` 原来的 `func_body()` 正则钉着 `KernelStructAccessor::`
   前缀，而第 29 轮 5 个函数是 `namespace kernel` 里的自由函数（`int SampleFieldCount() { … }` / `const SampleStructGroup* SampleStructGroupForField(…)`）。
   新增 `free_func_body(src, name)`：按行首匹配 `^\s*(?:int|const\s+\w+\*?|void)\s+<name>\s*\(` 再按大括号配平；
   返回 `const SampleStructGroup*` 的签名用 `\w+\*?` 覆盖（`SampleStructGroup` 全 `\w`）。
3. **`kFieldSampleNames[19]` 的解析策略**：块内每行形如 `"off_xxx",  // kXpf…` 或 `nullptr,  // kXpf…（样本无 off_…）`，
   注释里可能出现 `off_` 字样（`（样本无 off_ucred_cr_uid）`）但**不带引号**，所以按行 `^\s*(nullptr|"([^"]+)"),` 取第一个分组，
   不能对整块做 `"(off_\w+)"` 的 findall（否则注释里的名字会被误抓——本项目里注释没有引号，本轮没有踩，但写法上必须按行取）。
4. **`field 3`（#13 `off_proc_p_pid`）在桩里只铺了 4 字节**：`ReadSampleFieldU64(BASE, 3, &fv)` 期望 false（u64 短读）——
   想按 4 字节读 pid 得用 `ReadSampleU32(BASE, SampleIndexForField(3), &d)` 或后续补一个 `ReadSampleFieldU32`。
5. **无同名键的 7 项不产生读请求**：`SampleIndexForField` 返回 −1 → `ReadSampleFieldU64` 在 `idx < 0` 处直接 false，不进 `ReadSampleU64`；
   测试里用连续 4 条 `km.read_calls` 计数断言钉住（`field 5 / 15 / 19 / BASE`）。

---

## 六、后续（下一轮候选）

1. **`ReadSampleFieldU32`**：与 `ReadSampleFieldU64` 对称（桩里 #13 是 4 字节 pid 的现成用例）；顺带 `SampleOffsetForField` 的字段级「按名读」也可加 `ReadSampleFieldNamedU64` 反查 `FieldSampleName`。
2. **`sim --profile` 联动 `metadata` 的 `os_version`**：目前恒 `15.4.1`，第 28 轮已按主版本切三段取值，可让 `--profile 17.4` → `os_version=17.4`，让 sim 侧「版本 ↔ 取值」自洽。
3. **`AcqViewCntrlr` 两处重复赋值抽函数**：`RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块里
   `sampleOffsetHits` / `runtimeResolve` 赋值各出现 2 次（`test_status_offsets.py` 有 `count == 2` 对拍），可抽 `RefreshOffsetSummaryFrom:acc` 后把对拍改成 `count == 1`。
4. **`KernelUcredStealer` 消费 label setter**：第 26 轮两个 `SetLabelSandbox` / `SetLabelAMFI` 尚无调用方，sandbox / AMFI 逃逸路径可接上。
5. **`tests/test_sample_struct_groups.py` 加组内统计对拍**：`sum(SampleStructGroupAt(i)->count) == 80` 已在 C++ 侧有，Python 侧可对 `EXPECT_GROUPS` 逐组比 `count` 与 `len(kIdx)`（已有）之外，再加「按字段映射命中的组去重集合 == {proc, proc_ro, label, task, ipc_port, vm_map, vm_map_entry}（7 组）」。
6. **`status` 输出按结构组解析覆盖**：`SampleGroupResolved` 目前只有测试在用，若 `AcqViewCntrlr` 要展示「按结构组解析覆盖率」，可加 `samplegroups=<组数>/27` 段（需同步 `PROTOCOL.md` §1.3 与 `sim` 的 `offset_status_line`）。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/SampleStructGroups.h` | +11（第 29 轮 5 个桥接函数声明 + 注释） |
| `src/kernel/SampleStructGroups.cpp` | +36（5 个桥接函数实现） |
| `include/kernel/KernelStructAccessor.h` | +8（`SampleOffsetForField` / `ReadSampleFieldU64` / `SampleFieldResolved`） |
| `src/kernel/KernelStructAccessor.cpp` | +24（3 个入口实现） |
| `tests/sample_struct_groups_test.cpp` | +119（295 → **347 断言**） |
| `tests/test_sample_struct_groups.py` | +137 / −10（151 → **192 断言**；+5 函数、+3 KSA 方法、+`EXPECT_FIELD_IDX/GROUP`、+`free_func_body`） |
| `tests/test_kernel_struct_accessor.py` | +6 / −2（169 → **175 断言**；`EXPECT_METHODS` 48 → **51**） |
| `reports/round29_field_sample_bridge.md` | 新增（本文件） |
