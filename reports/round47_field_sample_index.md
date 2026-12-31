# 第 47 轮：字段级样本读入口收口到 `FieldSampleIndex`

> 承接：第 46 轮报告 `reports/round46_label_fields.md` §五 第 1 项 ——
> 「`KernelStructAccessor::SampleOffsetForField` / `ReadSampleFieldU64` / `ReadSampleFieldU32` 的
> `SampleIndexForField(field_index)` → `idx < 0` 早退，可抽 `FieldSampleIndex(int)`」。
> 本轮把三处各自的「取下标 + `idx < 0` 早退 + 转发」收口成匿名命名空间
> `int FieldSampleIndex(int field_index)`（直接转 `SampleIndexForField`），**公开行为与返回值不变**。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 改动文件 | `src/kernel/KernelStructAccessor.cpp`（+12/−11）、`tests/test_sample_struct_groups.py`（222 → **227**） |
| 新增骨架 | `inline int FieldSampleIndex(int field_index)`（转 `SampleIndexForField`，越界 / 无同名键 → -1） |
| 改写函数 | `SampleOffsetForField` → `SampleOffset(FieldSampleIndex(field_index))`；`ReadSampleFieldU64` → `ReadSampleU64(base, FieldSampleIndex(field_index), out)`；`ReadSampleFieldU32` → `ReadSampleU32(base, FieldSampleIndex(field_index), out)` |
| 未并入 | `SampleFieldResolved`（守卫是 `idx < 0 \|\| idx >= 80`，语义不同，保留原样） |
| 语义 | **零变化**（`SampleOffset(-1) == 0`；`Read*` 收到 -1 → `SampleOffset(-1) == 0` → `ReadAtOffset` 偏移 0 早退 false） |
| 公共头文件 | **未改**（`KernelStructAccessor.h` / `SampleStructGroups.h` 未动） |
| 测试 | `tests/test_sample_struct_groups.py` 222 → **227**（+5 净）；`test_kernel_struct_accessor.py` 227 未变 |
| 文档 | `PROTOCOL.md` §1.3 第 46 轮段后补第 47 轮说明 |
| 回归 | 15/15 全绿（见 §四） |

---

## 二、改动明细

### 2.1 新增 `FieldSampleIndex`（匿名命名空间，紧跟第 45 轮 `NamedSampleIndex` 之后）

```cpp
// ---- 第 47 轮：19 字段下标 → 80 表下标 的统一入口 ---------------------------
//   SampleIndexForField 自身已对 field_index < 0 / >= 19 / 无同名键 返回 -1；
//   三个字段级入口（SampleOffsetForField / ReadSampleFieldU64 / ReadSampleFieldU32）
//   原先各自写 `int idx = SampleIndexForField(field_index); if (idx < 0) return 0/false;`，
//   本轮收口成直接传 FieldSampleIndex(field_index)：
//     SampleOffset(-1) == 0（idx < 0 守卫）→ SampleOffsetForField 返回 0
//     ReadSampleU64/ReadSampleU32(base, -1, out) → 偏移 0 → ReadAtOffset 早退 false
inline int FieldSampleIndex(int field_index) {
    return SampleIndexForField(field_index);
}
```

### 2.2 三个方法改写

改前：
```cpp
uint64_t KernelStructAccessor::SampleOffsetForField(int field_index) const {
    int idx = SampleIndexForField(field_index);
    if (idx < 0) return 0;
    return SampleOffset(idx);
}

bool KernelStructAccessor::ReadSampleFieldU64(uint64_t base, int field_index, uint64_t* out) const {
    int idx = SampleIndexForField(field_index);
    if (idx < 0) return false;
    return ReadSampleU64(base, idx, out);
}

bool KernelStructAccessor::ReadSampleFieldU32(uint64_t base, int field_index, uint32_t* out) const {
    int idx = SampleIndexForField(field_index);
    if (idx < 0) return false;
    return ReadSampleU32(base, idx, out);
}
```
改后：
```cpp
uint64_t KernelStructAccessor::SampleOffsetForField(int field_index) const {
    return SampleOffset(FieldSampleIndex(field_index));
}

bool KernelStructAccessor::ReadSampleFieldU64(uint64_t base, int field_index, uint64_t* out) const {
    return ReadSampleU64(base, FieldSampleIndex(field_index), out);
}

bool KernelStructAccessor::ReadSampleFieldU32(uint64_t base, int field_index, uint32_t* out) const {
    return ReadSampleU32(base, FieldSampleIndex(field_index), out);
}
```

---

## 三、语义等价性核对

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `field_index` 越界（< 0 或 >= 19） | `SampleIndexForField` → -1 → 各函数早退 `0 / false` | `FieldSampleIndex` → -1 → `SampleOffset(-1)` 走 `idx < 0` 守卫返回 0；`ReadSampleU64/U32(base, -1, out)` → `SampleOffset(-1) == 0` → `ReadAtOffset` 的 `off == 0` 早退 false | ✓ |
| 该字段无同名键（7 项语义造名） | `SampleIndexForField` → -1（`FieldSampleName` 返回 nullptr） | 同 | ✓ |
| 有同名键但样本未命中 | `SampleIndexForField` → 下标 → `SampleOffset(idx)` 走 `SampleFieldFound` 判定 → 0；`ReadSampleU64/U32` → `ReadAtOffset` 偏移 0 早退 | 同 | ✓ |
| 命中 | 正常返回偏移 / 读值 | 同 | ✓ |
| `out == nullptr` / `base == 0` | `ReadSampleU64/U32` 自身的 `if (out == nullptr \|\| base == 0) return false;` | 同（该守卫仍在被调函数内，早退顺序不变） | ✓ |

---

## 四、测试对拍与全量回归

### 4.1 `tests/test_sample_struct_groups.py`（222 → **227**，+5 净）

- `SampleOffsetForField` 断言改为 `SampleOffset(FieldSampleIndex(field_index))`（原三条：`SampleIndexForField(field_index)` / `idx < 0` / `SampleOffset(idx)`）；
- `ReadSampleFieldU64` 断言改为 `ReadSampleU64(base, FieldSampleIndex(field_index), out)`；
- `ReadSampleFieldU32` 断言改为 `ReadSampleU32(base, FieldSampleIndex(field_index), out)`；
- `SampleFieldResolved` 原三条断言保留不动；
- 新增第 47 轮段：`free_func_body(acc_cpp, "FieldSampleIndex")` 非空（1 条）+ 体内 `SampleIndexForField(field_index)` 与 `return `（1 条）+ 反向 3 条（三个函数体里不得再出现 `SampleIndexForField(` / `idx < 0`）。

### 4.2 本轮实测

```
[test_sample_struct_groups] checks=227 fails=0
[kernel_struct_accessor_test] checks=198 fails=0
[test_kernel_struct_accessor] checks=227 fails=0
```

### 4.3 全量回归（15/15 全绿）

```
test_1337_simulator.py            RESULT: PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98   （C++ 251）
test_kernel_struct_accessor.py    227  （C++ 198）
test_keychain_parser.py           OK
test_sample_offsets.py            118  （C++ 293）
test_sample_struct_groups.py      227  （C++ 381）  ← 本轮
test_sample_wiring.py             57   （C++ 120）
test_securityd_path.py            80   （C++ 135）
test_status_offsets.py            210  （C++ 51）
test_ucred_stealer_accessor.py    167  （C++ 89）
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 五、未改项与遗留

- `KernelStructAccessor.h` / `SampleStructGroups.h` 未改：`FieldSampleIndex` 是 `.cpp` 匿名命名空间内的实现细节。
- `SampleIndexForField` 本体（`SampleStructGroups.cpp`）未改：它自身已有 `field_index < 0 || field_index >= 19` 与
  `FieldSampleName == nullptr` 的 -1 返回。
- `SampleFieldResolved` 未并入：其守卫是 `idx < 0 || idx >= 80`（多一层上界检查）且返回 `off_->SampleFieldFound(idx)`，
  与三个读入口的早退语义不同。
- 下一步候选：
  1. `tests/test_status_offsets.py` 的 3c / 3d / 3f / 3g 四段 profile 断言可表驱动化（减少重复 check 行）；
  2. `KernelStructAccessor::SampleFieldResolved` 与 `FieldSampleIndex` 的衔接可评估（`idx < 0 || idx >= 80`
     守卫可改 `if (idx < 0) return 0;` + 由 `SampleFieldFound` 越界处理，但会改语义，先不动）；
  3. `KernelStructAccessor::SampleOffsetForField` / `ReadSampleFieldU64` / `ReadSampleFieldU32` 三函数
     结构已与 `NamedSampleIndex` 族一致，`SampleOffsetForName` / `SampleOffsetForField` 可评估合并到一个
     内部 `SampleOffsetByName/Field` 表，但类型不同（const char* vs int），保持现状更清晰。

---

## 六、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse

timeout 300 python3 tests/test_sample_struct_groups.py
timeout 300 python3 tests/test_kernel_struct_accessor.py

git diff HEAD -- src/kernel/KernelStructAccessor.cpp tests/test_sample_struct_groups.py

for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -1; done
```
