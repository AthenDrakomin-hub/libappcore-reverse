# 第 49 轮：`UsableFieldCount()` 的 19 个 getter 直调收口 `kFieldOffsetGetters[19]` 表驱动

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/kernel/KernelStructAccessor.cpp`（匿名命名空间 `FieldSampleIndex` 之后 + `UsableFieldCount` 函数体） |
| 收口对象 | `UsableFieldCount()` 内联的 19 个 `off_->X()` 直调（`const uint32_t vals[19] = {...}` + 计数循环） |
| 新骨架 | `typedef uint32_t (IOffsetProvider::*FieldOffsetGetter)() const;` + `const FieldOffsetGetter kFieldOffsetGetters[19]` |
| 语义变化 | 无（`off_ == nullptr` → 0；非 0 计数口径不变） |
| 接口变化 | 无（头文件零改动，`UsableFieldCount()` 签名不变） |
| 测试 | `tests/test_kernel_struct_accessor.py` 227 → **230**（+3） |
| 回归 | 全量 15 个 tests/test_*.py 全绿；C++ 单测 `kernel_struct_accessor_test` 198 断言不变、`status_offsets_test` 51 断言不变 |
| 依据 | 第 48 轮报告 §五 遗留项（`UsableFieldCount` 的 19 个 getter 直调） |

## 二、改动明细

### 2.1 新增成员函数指针表（`KernelStructAccessor.cpp` 匿名命名空间，`FieldSampleIndex` 之后）

```cpp
// ---- 第 49 轮：19 字段偏移 getter 表（UsableFieldCount 的 19 项直调收口）----
//   顺序 == IOffsetProvider.h 的 19 个 uint32_t 偏移 getter 声明顺序（== XpfOffsetField 序）：
//     0 ProcProcRO / 1 ProcROUcred / 2 ProcROTask / 3 ProcPid / 4 ProcListNext
//     5 UcredUID / 6 UcredRUID / 7 UcredSVUID / 8 UcredGID / 9 UcredGroups
//     10 LabelSandbox / 11 LabelAMFI / 12 TaskItkSpace / 13 TaskVMMap
//     14 IpcPortKObject / 15 IpcPortRights / 16 IpcPortNSRequests
//     17 VMMapHdr / 18 VMMapEntryLink
typedef uint32_t (IOffsetProvider::*FieldOffsetGetter)() const;
const FieldOffsetGetter kFieldOffsetGetters[19] = {
    &IOffsetProvider::ProcProcRO,        &IOffsetProvider::ProcROUcred,
    &IOffsetProvider::ProcROTask,        &IOffsetProvider::ProcPid,
    &IOffsetProvider::ProcListNext,
    &IOffsetProvider::UcredUID,          &IOffsetProvider::UcredRUID,
    &IOffsetProvider::UcredSVUID,        &IOffsetProvider::UcredGID,
    &IOffsetProvider::UcredGroups,
    &IOffsetProvider::LabelSandbox,      &IOffsetProvider::LabelAMFI,
    &IOffsetProvider::TaskItkSpace,      &IOffsetProvider::TaskVMMap,
    &IOffsetProvider::IpcPortKObject,    &IOffsetProvider::IpcPortRights,
    &IOffsetProvider::IpcPortNSRequests,
    &IOffsetProvider::VMMapHdr,          &IOffsetProvider::VMMapEntryLink,
};
```

### 2.2 `UsableFieldCount()` 改前 / 改后

```cpp
// 改前（第 20 轮起）
int KernelStructAccessor::UsableFieldCount() const {
    if (off_ == nullptr) return 0;
    int n = 0;
    const uint32_t vals[19] = {
        off_->ProcProcRO(), off_->ProcROUcred(), off_->ProcROTask(), off_->ProcPid(),
        off_->ProcListNext(),
        off_->UcredUID(), off_->UcredRUID(), off_->UcredSVUID(), off_->UcredGID(),
        off_->UcredGroups(), off_->LabelSandbox(), off_->LabelAMFI(),
        off_->TaskItkSpace(), off_->TaskVMMap(),
        off_->IpcPortKObject(), off_->IpcPortRights(), off_->IpcPortNSRequests(),
        off_->VMMapHdr(), off_->VMMapEntryLink(),
    };
    for (int i = 0; i < 19; i++) {
        if (vals[i] != 0) n++;
    }
    return n;
}
// 改后（第 49 轮）
int KernelStructAccessor::UsableFieldCount() const {
    if (off_ == nullptr) return 0;
    int n = 0;
    for (int i = 0; i < 19; i++) {
        if ((off_->*(kFieldOffsetGetters[i]))() != 0) n++;
    }
    return n;
}
```

## 三、语义等价性核对

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `off_ == nullptr` | `return 0` | `return 0` | ✓ |
| 硬编码表（iOS 11–16，19 项全非 0） | 19 | 表逐项调 19 个 getter → 19 | ✓ |
| `OffsetProviderRuntimeXpf` 占位表（19 项全 0） | 0 | 0 | ✓ |
| 部分字段为 0（C++ 单测覆盖 17/16/14 三种） | 计数为 17 / 16 / 14 | 同 | ✓ |
| 调用顺序 / 副作用 | 先构造 vals 数组再统一计数（19 次虚调） | 同一 19 次虚调、同一顺序 | ✓ |
| `km_ == nullptr`（RefreshOffsetSummary 的用法） | 只读 `off_` → 仍可用 | 同 | ✓ |

`UsableFieldCount` 仍是 `const` 成员、只读 `off_`、不触碰 `km_`；`status` / `version` 输出
`offsets=<n>/19` 口径不变（`AcqViewCntrlr` 的 `self.usableOffsetFields` 取值路径未动）。

## 四、测试对拍

`tests/test_kernel_struct_accessor.py`：

1. 第 2 段 `OFFSET_GETTERS` 消费断言由 `f"off_->{g}()" in cpp` 改为 `f"&IOffsetProvider::{g}" in cpp`（成员函数取址形）；
2. 原「`vals[19] = {...}` 顺序 == OFFSET_GETTERS」断言改为解析 `kFieldOffsetGetters[19] = {...}` 并断言 19 项顺序 == `OFFSET_GETTERS`（== `IOffsetProvider.h` 声明序）；
3. 新增：`typedef uint32_t (IOffsetProvider::*FieldOffsetGetter)() const;` 存在；函数体含 `(off_->*(kFieldOffsetGetters[i]))() != 0`；
4. 新增反向断言：函数体不含 `vals[19]`、不含 `off_->ProcProcRO()`（不得回退直调）。

局部实测：

```
[kernel_struct_accessor_test] checks=198 fails=0      （C++ 单测，未改）
[test_kernel_struct_accessor] checks=230 fails=0
```

全量回归（15 个 tests/test_*.py，含 C++ 单测重编译运行）：

```
tests/test_1337_simulator.py        RESULT: PASS
tests/test_admin_api_parity.py      通过 146/146
tests/test_docs_build_protocol.py   checks=78  fails=0
tests/test_docs_consistency.py      checks=69  fails=0
tests/test_globals_behavior.py      checks=251/98 fails=0
tests/test_kernel_struct_accessor.py checks=198/230 fails=0
tests/test_keychain_parser.py       Ran 11 tests OK
tests/test_sample_offsets.py        checks=293/118 fails=0
tests/test_sample_struct_groups.py  checks=235 fails=0
tests/test_sample_wiring.py         checks=120/57 fails=0
tests/test_securityd_path.py        checks=135/80 fails=0
tests/test_status_offsets.py        checks=51/210 fails=0
tests/test_ucred_stealer_accessor.py checks=89/167 fails=0
tests/test_version_coverage.py      checks=72/20 fails=0
tests/test_xpf_useroffset.py        checks=151/68 fails=0
```

## 五、未改项与遗留

- `TotalFieldCount()` 仍 `return 19;`（与表长一致，未加 static_assert 约束）；
- `IOffsetProvider` 的 3 个 `uint64_t` 全局（`KernelTextBase` / `Allproc` / `KernelSlide`）不计入「19 字段」，未并入表；
- `AcqViewCntrlr.mm` 的 `ApplyOffsetCountersFromAccessor:` 仍原样消费 `acc->UsableFieldCount()`，无需改动；
- 下一轮候选：① 给 `kFieldOffsetGetters` 加 `static_assert(sizeof(kFieldOffsetGetters) / sizeof(kFieldOffsetGetters[0]) == 19, ...)` 与 `TotalFieldCount() == 19` 对齐；② `SampleStructGroups.cpp` 的 `SampleGroupedIndexTotal` / `SampleFieldKeyedCount` 累加循环口径不同暂不收口；③ `KernelUcredStealer.cpp` 剩余 accessor/legacy 两分支的重复段落巡检。

## 六、复现命令

```bash
timeout 300 python3 tests/test_kernel_struct_accessor.py
for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -2; done
git add PROTOCOL.md src/kernel/KernelStructAccessor.cpp tests/test_kernel_struct_accessor.py reports/round49_field_offset_getters.md
git -c user.name="SLB-Agent" -c user.email="slb@localhost" commit -q -m "refactor(round49): UsableFieldCount 19 getter 直调收口 kFieldOffsetGetters[19] 表驱动 + tests 230 + PROTOCOL 同步"
```
