# 第 48 轮：`SampleStructGroups.cpp` 按 idx 找组的双层循环收口 `GroupContainingIndex`

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/kernel/SampleStructGroups.cpp`（第 13–111 行匿名命名空间 + 第 146 / 175 行两个公开函数） |
| 收口对象 | `SampleStructGroupForName` / `SampleStructGroupForField` 各自内联的「80 表下标 → 所属 27 组」双层循环 |
| 新骨架 | 匿名命名空间 `const SampleStructGroup* GroupContainingIndex(int idx)` |
| 语义变化 | 无（`idx < 0` → nullptr；命中返回组指针；无命中 → nullptr） |
| 接口变化 | 无（两个公开函数签名、返回值、头文件零改动） |
| 测试 | `tests/test_sample_struct_groups.py` 227 → **235**（+8），C++ 单测未改（381 断言） |
| commit | 本轮 commit，见 `git log --oneline -1` |

## 二、改动明细

### 2.1 新增匿名命名空间函数（`SampleStructGroups.cpp`，`kGroupCount` 之后）

```cpp
// ---- 第 48 轮：80 表下标 → 所属组（SampleStructGroupForName / ForField 共用）----
//   idx < 0 → nullptr（SampleIndexForName / SampleIndexForField 的 -1 直接命中此分支）；
//   遍历 27 组，命中 kGroups[g].indices[j] == idx 即返回该组；无 → nullptr。
const SampleStructGroup* GroupContainingIndex(int idx) {
    if (idx < 0) return nullptr;
    for (int g = 0; g < kGroupCount; g++) {
        for (int j = 0; j < kGroups[g].count; j++) {
            if (kGroups[g].indices[j] == idx) return &kGroups[g];
        }
    }
    return nullptr;
}
```

### 2.2 改前 / 改后对照

`SampleStructGroupForName`：

```cpp
// 改前
const SampleStructGroup* SampleStructGroupForName(const char* offset_key) {
    int idx = SampleIndexForName(offset_key);
    if (idx < 0) return nullptr;
    for (int g = 0; g < kGroupCount; g++) {
        for (int j = 0; j < kGroups[g].count; j++) {
            if (kGroups[g].indices[j] == idx) return &kGroups[g];
        }
    }
    return nullptr;
}
// 改后
const SampleStructGroup* SampleStructGroupForName(const char* offset_key) {
    return GroupContainingIndex(SampleIndexForName(offset_key));
}
```

`SampleStructGroupForField`：

```cpp
// 改前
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
// 改后
const SampleStructGroup* SampleStructGroupForField(int field_index) {
    return GroupContainingIndex(SampleIndexForField(field_index));
}
```

## 三、语义等价性核对（逐输入）

| 输入 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `SampleStructGroupForName(nullptr)` | `SampleIndexForName(nullptr)` = -1 → `if (idx < 0) return nullptr` | `GroupContainingIndex(-1)` → `if (idx < 0) return nullptr` | ✓ |
| `SampleStructGroupForName("off_no_such_key")` | -1 → nullptr | `GroupContainingIndex(-1)` → nullptr | ✓ |
| `SampleStructGroupForName(names[i])`（80 项任一） | 遍历 kGroups 找到含 i 的组 | 同一遍历，同一判定式 `kGroups[g].indices[j] == idx` | ✓ |
| `SampleStructGroupForField(-1)` | `SampleIndexForField(-1)` = -1 → nullptr | `GroupContainingIndex(-1)` → nullptr | ✓ |
| `SampleStructGroupForField(19)` | -1 → nullptr | 同上 | ✓ |
| `SampleStructGroupForField(f)`（f∈0..18） | 12 项有同名键 → 组指针；7 项语义造名 → -1 → nullptr | 同 | ✓ |
| 返回组指针相等的等价性 | `&kGroups[g]` 来自同一 `static const SampleStructGroup kGroups[]`，地址一致 | 同（C++ 单测 `SampleStructGroupForField(18) == FindSampleStructGroup("vm_map_entry")` 等 4 条指针相等断言仍成立） | ✓ |

## 四、测试对拍

`tests/test_sample_struct_groups.py` 第 380 行起的自由函数体守卫段改写：

- `SampleStructGroupForField` 断言改为要求 `GroupContainingIndex(SampleIndexForField(field_index))`，并反向断言体里不含 `idx < 0` / `kGroups[g]`；
- 新增 `SampleStructGroupForName` 断言 `GroupContainingIndex(SampleIndexForName(offset_key))` + 同款反向断言；
- 新增 **第 48 轮段** `free_func_body(cpp, "GroupContainingIndex")` 6 条：函数存在 / `if (idx < 0) return nullptr;` / `for (int g = 0; g < kGroupCount; g++)` / `kGroups[g].indices[j] == idx` / `return &kGroups[g];` / `return nullptr;`。

局部实测：

```
[test_sample_struct_groups] checks=235 fails=0
```

全量回归（14 个 tests/test_*.py，含 10 个 C++ 单测编译运行）：

```
tests/test_1337_simulator.py        PASS
tests/test_admin_api_parity.py      通过 146/146
tests/test_docs_build_protocol.py   checks=78  fails=0
tests/test_docs_consistency.py      checks=69  fails=0
tests/test_globals_behavior.py      checks=251/98 fails=0
tests/test_kernel_struct_accessor.py checks=198/227 fails=0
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

- `SampleStructGroupForField` 的 `SampleIndexForField` 越界守卫（`field_index < 0 || field_index >= 19`）仍在 `SampleIndexForField` 内，本轮未动；
- `SampleStructGroupNameForField` 仍走 `SampleStructGroupForField(field_index)` + `g->name`，未改；
- `KernelStructAccessor::SampleFieldResolved` 的 `idx < 0 || idx >= 80` 守卫保留（第 47 轮已说明语义不同）；
- `UsableFieldCount` 的 19 个 getter 直调（第 44 轮 `ReadFieldAt` 之外）仍为内联数组初始化，可作为下一轮候选（表驱动 19 项 getter 指针数组 + 循环）。
- `SampleStructGroups.cpp` 里 `SampleGroupedIndexTotal` / `SampleFieldKeyedCount` 两个累加循环体量小且统计口径不同，暂不收口。

## 六、复现命令

```bash
timeout 300 python3 tests/test_sample_struct_groups.py
for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -3; done
git add PROTOCOL.md src/kernel/SampleStructGroups.cpp tests/test_sample_struct_groups.py reports/round48_group_containing_index.md
git -c user.name="SLB-Agent" -c user.email="slb@localhost" commit -q -m "refactor(round48): SampleStructGroups 按 idx 找组双层循环收口 GroupContainingIndex + tests 235 + PROTOCOL 同步"
```
