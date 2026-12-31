# 第 51 轮：`SampleFieldResolved` 走 `FieldSampleIndex` + 去掉恒假的 `idx >= 80` 守卫

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/kernel/KernelStructAccessor.cpp`（`SampleFieldResolved` 函数体） |
| 收口对象 | 第 47 轮保留未并的最后一个直调 `SampleIndexForField(field_index)` + `idx >= 80` 冗余守卫 |
| 新骨架 | 复用第 47 轮匿名命名空间 `FieldSampleIndex(int field_index)` |
| 语义变化 | 无（`SampleIndexForField` 只返回 -1 或 0..79，`idx >= 80` 恒假） |
| 接口变化 | 无（头文件零改动） |
| 测试 | `tests/test_sample_struct_groups.py` 235 → **237**（+2），`test_kernel_struct_accessor.py` 237 不变，C++ 单测 198 不变 |
| commit | 本轮 commit，见 `git log --oneline -1` |

## 二、改动明细

### 2.1 `SampleFieldResolved` 改前 / 改后

```cpp
// 改前（第 29 轮起）
int KernelStructAccessor::SampleFieldResolved(int field_index) const {
    if (off_ == nullptr) return 0;
    int idx = SampleIndexForField(field_index);
    if (idx < 0 || idx >= 80) return 0;
    return off_->SampleFieldFound(idx) ? 1 : 0;
}
// 改后（第 51 轮）
int KernelStructAccessor::SampleFieldResolved(int field_index) const {
    if (off_ == nullptr) return 0;
    int idx = FieldSampleIndex(field_index);
    if (idx < 0) return 0;
    return off_->SampleFieldFound(idx) ? 1 : 0;
}
```

## 三、语义等价性核对

`SampleIndexForField`（`SampleStructGroups.cpp:167`）的返回值域：

```cpp
int SampleIndexForField(int field_index) {
    if (field_index < 0 || field_index >= 19) return -1;
    const char* key = UserOffsetStore::FieldSampleName(field_index);
    if (key == nullptr) return -1;
    return SampleIndexForName(key);
}
```

`SampleIndexForName` 循环 `for (int i = 0; i < n; i++)`（`n = 80` 项 `off_*` 名字数，由
`UserOffsetStore::SampleOffsetNames(&n)` 返回）→ 命中返回 `i ∈ [0,79]`，未命中返回 `-1`。

| `field_index` | `SampleIndexForField` | 改前 `idx >= 80` | 改后 | 等价 |
|---|---|---|---|---|
| < 0 / >= 19 | -1 | 恒不命中（-1） | `idx < 0` → 0 | ✓ |
| 7 个语义造名字段（5–9,15,16） | -1（`FieldSampleName` = nullptr） | 同上 | → 0 | ✓ |
| 12 个同名键字段（0,1,2,3,4,10,11,12,13,14,17,18） | 12/13/18/20/40/42/43/67/69/71/78/79 之一 | 均 < 80 | 走 `SampleFieldFound(idx)` | ✓ |
| `off_ == nullptr` | 提前返回 0 | 提前返回 0 | 同 | ✓ |

C++ 单测 `tests/sample_struct_groups_test.cpp` 的 `SampleFieldResolved(0/3/12)==1`、`(1)==0`
行为断言未改、仍全绿（sample_struct_groups_test checks=381+ / fails=0）。

## 四、测试对拍

`tests/test_sample_struct_groups.py` 原 `SampleFieldResolved` 段（1 条断言）改为 3 条：

1. `off_ == nullptr` + `idx < 0` + `off_->SampleFieldFound(idx)`（原 `idx < 0 || idx >= 80` 改为 `idx < 0`）；
2. `FieldSampleIndex(field_index)` 在函数体内（第 51 轮走统一入口）；
3. 反向：`SampleIndexForField(` 与 `idx >= 80` 均不得出现在函数体内（不得回退直调 / 保留恒假守卫）。

局部实测：

```
[test_sample_struct_groups] checks=237 fails=0
[kernel_struct_accessor_test] checks=198 fails=0
[test_kernel_struct_accessor] checks=237 fails=0
```

全量回归（15 个 tests/test_*.py）：

```
tests/test_1337_simulator.py        RESULT: PASS
tests/test_admin_api_parity.py      通过 146/146
tests/test_docs_build_protocol.py   checks=78  fails=0
tests/test_docs_consistency.py      checks=69  fails=0
tests/test_globals_behavior.py      checks=251/98 fails=0
tests/test_kernel_struct_accessor.py checks=198/237 fails=0
tests/test_keychain_parser.py       Ran 11 tests OK
tests/test_sample_offsets.py        checks=293/118 fails=0
tests/test_sample_struct_groups.py  checks=237 fails=0
tests/test_sample_wiring.py         checks=120/57 fails=0
tests/test_securityd_path.py        checks=135/80 fails=0
tests/test_status_offsets.py        checks=51/210 fails=0
tests/test_ucred_stealer_accessor.py checks=89/167 fails=0
tests/test_version_coverage.py      checks=72/20 fails=0
tests/test_xpf_useroffset.py        checks=151/68 fails=0
```

## 五、未改项与遗留

- `SampleOffset(int idx)`（80 表越界的 `idx < 0 || idx >= 80` 守卫）保留 —— 它接受的是公共 `int idx` 参数，调用方可能传任意值，越界守卫必要（第 47/51 轮均未动）；
- `kFieldOffsetGetters[19]` 的 `static_assert(sizeof(...) / sizeof(...[0]) == 19, ...)` 仍未加（第 49 轮遗留，候选）；
- `readSampleU64 / ReadSampleU32` 的 `if (out == nullptr || base == 0) return false;` 与 `ReadAtOffset` 内守卫重复，可简化（候选）；
- `KernelUcredStealer.cpp` accessor / legacy 两分支保持原样（legacy 为 `SetUseAccessor(false)` 回滚对照）。

## 六、复现命令

```bash
timeout 300 python3 tests/test_sample_struct_groups.py
timeout 300 python3 tests/test_kernel_struct_accessor.py
for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -2; done
git add PROTOCOL.md src/kernel/KernelStructAccessor.cpp tests/test_sample_struct_groups.py reports/round51_sample_field_resolved.md
git -c user.name="SLB-Agent" -c user.email="slb@localhost" commit -q -m "refactor(round51): SampleFieldResolved 走 FieldSampleIndex + 去恒假 idx>=80 守卫 (tests 237) + PROTOCOL 同步"
```
