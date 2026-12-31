# 第 52 轮：`ReadSampleU64/U32` 冗余守卫去除 + `kFieldOffsetGetters[19]` 表长 `static_assert`

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/kernel/KernelStructAccessor.cpp`（`ReadSampleU64` / `ReadSampleU32` 函数体 + `kFieldOffsetGetters` 表之后） |
| 收口对象 ① | `ReadSampleU64` / `ReadSampleU32` 的 `if (out == nullptr || base == 0) return false;`（与 `ReadAtOffset<T>` 内守卫重复） |
| 收口对象 ② | 第 49 轮 `kFieldOffsetGetters[19]` 缺编译期表长约束（`TotalFieldCount() == 19` 无 static_assert 兜底） |
| 语义变化 | 无（守卫判定集合不变：`out == nullptr \|\| off == 0 \|\| base == 0`） |
| 接口变化 | 无（头文件零改动） |
| 测试 | `tests/test_kernel_struct_accessor.py` 237 → **243**（+6），C++ 单测 198 不变 |
| commit | 本轮 commit，见 `git log --oneline -1` |

## 二、改动明细

### 2.1 `ReadSampleU64` / `ReadSampleU32` 改前 / 改后

```cpp
// 改前（第 41 轮起）
bool KernelStructAccessor::ReadSampleU64(uint64_t base, int idx, uint64_t* out) const {
    if (out == nullptr || base == 0) return false;
    return ReadAtOffset<uint64_t>(km_, base, SampleOffset(idx), out);
}
bool KernelStructAccessor::ReadSampleU32(uint64_t base, int idx, uint32_t* out) const {
    if (out == nullptr || base == 0) return false;
    return ReadAtOffset<uint32_t>(km_, base, SampleOffset(idx), out);
}
// 改后（第 52 轮）
bool KernelStructAccessor::ReadSampleU64(uint64_t base, int idx, uint64_t* out) const {
    return ReadAtOffset<uint64_t>(km_, base, SampleOffset(idx), out);
}
bool KernelStructAccessor::ReadSampleU32(uint64_t base, int idx, uint32_t* out) const {
    return ReadAtOffset<uint32_t>(km_, base, SampleOffset(idx), out);
}
```

`ReadAtOffset<T>`（第 41 轮，匿名命名空间）自身守卫：

```cpp
template <typename T>
inline bool ReadAtOffset(IKernelMemory* km, uint64_t base, uint64_t off, T* out) {
    if (out == nullptr || off == 0 || base == 0) return false;
    T v = 0;
    if (!ReadBytes(km, base + off, &v, sizeof(v))) return false;
    *out = v;
    return true;
}
```

### 2.2 `static_assert` 表长约束（`kFieldOffsetGetters` 表之后）

```cpp
// 第 52 轮：表长编译期约束 —— 与 TotalFieldCount() == 19 / IOffsetProvider 19 个
//   偏移 getter 对齐（差 1 项即编译失败，避免表与 19 字段口径漂移）。
static_assert(sizeof(kFieldOffsetGetters) / sizeof(kFieldOffsetGetters[0]) == 19,
              "kFieldOffsetGetters must have 19 entries (IOffsetProvider 19 offset getters)");
```

## 三、语义等价性核对

| 输入 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `out == nullptr` | 前置 `if` → false | `ReadAtOffset` 首条 → false | ✓ |
| `base == 0` | 前置 `if` → false | `ReadAtOffset` 首条 → false | ✓ |
| `idx` 越界（<0 / >=80） | `SampleOffset(idx)` = 0 → `off == 0` → false | 同 | ✓ |
| 未命中（`SampleFieldFound == false`） | `SampleOffset` = 0 → false | 同 | ✓ |
| `off_ == nullptr` | `SampleOffset` = 0 → false | 同 | ✓ |
| `km_ == nullptr` | `ReadBytes` 内 `km == nullptr` → false | 同（`ReadBytes` 未改） | ✓ |
| 命中且可读 | 读 `sizeof(T)`，成功回写 `*out` | 同 | ✓ |
| 副作用 / 调用顺序 | 先 out/base 短路（不调 `SampleOffset`） | 先算 `SampleOffset(idx)`（纯 const 读 `off_->SampleFieldFound(idx)`），再进模板 | 无副作用，结果一致 |

C++ 单测 `tests/kernel_struct_accessor_test.cpp` 中 `ReadSampleU64(0, 20, &v)`、`ReadSampleU64(TASK, 20, nullptr)`、
`ReadSampleU32(TASK, 80, &d)`、`ReadSampleU64(PROC, 13, &v)` 短路路径断言未改，checks=198 仍全绿。

静态断言验证：`static_assert` 表达式 `sizeof(kFieldOffsetGetters) / sizeof(kFieldOffsetGetters[0]) == 19`
在编译期求值为真（表声明 19 项）；改任何表项数即编译失败（g++ -std=c++17 -Wall -Wextra 无告警通过）。

## 四、测试对拍

`tests/test_kernel_struct_accessor.py` 新增 **3c 段**（+6 条）：

1. `ReadSampleU64` / `ReadSampleU32` 体含 `ReadAtOffset<uint64_t>(km_, base, SampleOffset(idx), out)` /
   `ReadAtOffset<uint32_t>(...)`（转发未退化）；
2. 反向：两函数体不得含 `out == nullptr` / `base == 0`（冗余守卫不得回退）；
3. `static_assert(sizeof(kFieldOffsetGetters) / sizeof(kFieldOffsetGetters[0]) == 19,` 在 cpp 中；
4. 断言消息 `kFieldOffsetGetters must have 19 entries` 在 cpp 中。

局部实测：

```
[kernel_struct_accessor_test] checks=198 fails=0
[test_kernel_struct_accessor] checks=243 fails=0
```

全量回归（15 个 tests/test_*.py）：

```
tests/test_1337_simulator.py        RESULT: PASS
tests/test_admin_api_parity.py      通过 146/146
tests/test_docs_build_protocol.py   checks=78  fails=0
tests/test_docs_consistency.py      checks=69  fails=0
tests/test_globals_behavior.py      checks=251/98 fails=0
tests/test_kernel_struct_accessor.py checks=198/243 fails=0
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

## 五、踩坑记录

- 首次加 `static_assert` 时，注释里写了 `KernelStructAccessor::TotalFieldCount() == 19`，
  `test_kernel_struct_accessor.py` 的 `func_body(cpp, "TotalFieldCount")` 正则 `KernelStructAccessor::TotalFieldCount\s*\(`
  先命中了注释里的字样 → 取到下一段函数体 → 断言 `TotalFieldCount 应返回 19` FAIL。
  修法：注释改为 `TotalFieldCount() == 19`（去掉 `KernelStructAccessor::` 前缀），断言恢复全绿。
  教训：注释里不要出现 `KernelStructAccessor::<方法名>(` 的字样（会干扰基于正则的函数体截取）。

## 六、未改项与遗留

- `ReadSampleNamedU64 / ReadSampleNamedU32 / ReadSampleFieldU64 / ReadSampleFieldU32` 直接转发
  `ReadSampleU64 / ReadSampleU32`（第 45/47 轮已收口），本轮未动；
- `ReadU32 / ReadU64 / WriteU32 / WriteU64` 的模板转发（第 41 轮）未动；
- `kFieldOffsetGetters[0]` 与 `IOffsetProvider.h` 声明序的一致性仍由 `test_kernel_struct_accessor.py`
  第 2 段解析断言（`used == OFFSET_GETTERS`）保证，无编译期顺序约束；
- `KernelUcredStealer.cpp` accessor / legacy 两分支保持原样。

## 七、复现命令

```bash
timeout 300 python3 tests/test_kernel_struct_accessor.py
for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -2; done
git add PROTOCOL.md src/kernel/KernelStructAccessor.cpp tests/test_kernel_struct_accessor.py reports/round52_readsample_guard_and_static_assert.md
git -c user.name="SLB-Agent" -c user.email="slb@localhost" commit -q -m "refactor(round52): ReadSampleU64/U32 去冗余守卫 + kFieldOffsetGetters 表长 static_assert (tests 243) + PROTOCOL 同步"
```
