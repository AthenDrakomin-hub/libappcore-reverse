# 第 40 轮：`ReadSampleGroupU64` / `ReadSampleGroupU32` 共享骨架抽模板 `ReadSampleGroupImpl<T>`

> 承接：第 39 轮提交 `779476d` 之后的自主推进轮次。
> 目标：`src/kernel/KernelStructAccessor.cpp` 中 `ReadSampleGroupU64`（第 30 轮）与 `ReadSampleGroupU32`
> （第 31 轮）两处函数体除元素类型 `uint64_t` / `uint32_t` 与读取函数 `ReadSampleU64` / `ReadSampleU32` 外
> 完全同构（截断 / 判空 / 遍历 / 成功计数四段骨架逐字相同），本轮把公共骨架抽成匿名命名空间模板
> `ReadSampleGroupImpl<T, ReadFn>`，两个成员函数只保留「参数守卫 + 查组 + lambda 转发 + 调模板」。
> **协议输出不变**，属于内部实现收口 + 测试对拍口径修正。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 改动文件 | `src/kernel/KernelStructAccessor.cpp`（+26/−20）、`tests/test_sample_struct_groups.py`（+24/−19） |
| 新增自由函数 | 匿名命名空间 `template <typename T, typename ReadFn> int ReadSampleGroupImpl(const SampleStructGroup* g, int max_count, ReadFn read_fn, T* out_values, bool* out_found)` |
| 调用点 | `KernelStructAccessor::ReadSampleGroupU64` → `ReadSampleGroupImpl<uint64_t>(...)`；`ReadSampleGroupU32` → `ReadSampleGroupImpl<uint32_t>(...)` |
| 语义 | **零变化**：`g == nullptr` / `max_count <= 0` → 0；`n = min(g->count, max_count)`；`out_values[i] = got ? v : 0`；`out_found[i] = got`；`if (got) ok++`；返回 `ok` |
| 公共头文件 | **未改**（`KernelStructAccessor.h` 成员签名不变，54 个成员不变） |
| 测试 | `tests/test_sample_struct_groups.py` 206 → **213 断言**，fails 0；`tests/test_kernel_struct_accessor.py` 181 → 181（不变，全绿） |
| 文档 | `PROTOCOL.md` §1.3 第 39 轮段后补第 40 轮「实现收口，不改协议输出」说明 |
| 回归 | 15/15 全绿（见 §五） |

---

## 二、改动前后对照

### 2.1 改前（两段同构骨架，逐字比对只差类型）

`ReadSampleGroupU64`（改前）：
```cpp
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

`ReadSampleGroupU32`（改前）：
```cpp
int KernelStructAccessor::ReadSampleGroupU32(uint64_t base, const char* struct_name,
                                             uint32_t* out_values, bool* out_found,
                                             int max_count) const {
    if (struct_name == nullptr || max_count <= 0) return 0;
    const SampleStructGroup* g = FindSampleStructGroup(struct_name);
    if (g == nullptr) return 0;
    int n = g->count < max_count ? g->count : max_count;
    int ok = 0;
    for (int i = 0; i < n; i++) {
        uint32_t v = 0;
        bool got = ReadSampleU32(base, g->indices[i], &v);
        if (out_values != nullptr) out_values[i] = got ? v : 0;
        if (out_found != nullptr) out_found[i] = got;
        if (got) ok++;
    }
    return ok;
}
```

### 2.2 改后

新增匿名命名空间模板（置于 `SampleGroupResolvedCount()` 之后、`ReadSampleGroupU64` 之前）：
```cpp
// ---- 第 40 轮：ReadSampleGroupU64 / ReadSampleGroupU32 的共享骨架 ----
//   g      = FindSampleStructGroup(struct_name) 的结果（可为 nullptr）
//   read_fn(i, &v) = 读组内第 i 项（调用方传 ReadSampleU64 / ReadSampleU32 的 lambda 包装）
//   out_values[i]  = 读到的值（失败为 0）；out_found[i] = 是否成功（均可传 nullptr）
//   返回成功读出的个数；g == nullptr / max_count <= 0 → 0
namespace {

template <typename T, typename ReadFn>
int ReadSampleGroupImpl(const SampleStructGroup* g, int max_count, ReadFn read_fn,
                        T* out_values, bool* out_found) {
    if (g == nullptr || max_count <= 0) return 0;
    int n = g->count < max_count ? g->count : max_count;
    int ok = 0;
    for (int i = 0; i < n; i++) {
        T v = 0;
        bool got = read_fn(g->indices[i], &v);
        if (out_values != nullptr) out_values[i] = got ? v : 0;
        if (out_found != nullptr) out_found[i] = got;
        if (got) ok++;
    }
    return ok;
}

} // namespace
```

两个成员函数（改后）：
```cpp
// 把组内字段按 u64 依次读出（最多 max_count 项）；返回成功读出的个数
// 第 40 轮：实现走 ReadSampleGroupImpl<uint64_t>（与 ReadSampleGroupU32 共用骨架）
int KernelStructAccessor::ReadSampleGroupU64(uint64_t base, const char* struct_name,
                                             uint64_t* out_values, bool* out_found,
                                             int max_count) const {
    if (struct_name == nullptr || max_count <= 0) return 0;
    const SampleStructGroup* g = FindSampleStructGroup(struct_name);
    return ReadSampleGroupImpl<uint64_t>(g, max_count,
        [this, base](int idx, uint64_t* v) { return ReadSampleU64(base, idx, v); },
        out_values, out_found);
}

// 第 31 轮：把组内字段按 u32 依次读出（与 ReadSampleGroupU64 同构）
// 第 40 轮：实现走 ReadSampleGroupImpl<uint32_t>
int KernelStructAccessor::ReadSampleGroupU32(uint64_t base, const char* struct_name,
                                             uint32_t* out_values, bool* out_found,
                                             int max_count) const {
    if (struct_name == nullptr || max_count <= 0) return 0;
    const SampleStructGroup* g = FindSampleStructGroup(struct_name);
    return ReadSampleGroupImpl<uint32_t>(g, max_count,
        [this, base](int idx, uint32_t* v) { return ReadSampleU32(base, idx, v); },
        out_values, out_found);
}
```

---

## 三、语义等价性核对

| 场景 | 改前（U64 / U32 各一份） | 改后（模板共享） | 等价 |
|---|---|---|---|
| `struct_name == nullptr` | 0 | 0（成员函数首行守卫） | ✓ |
| `max_count <= 0` | 0 | 0（成员函数首行守卫） | ✓ |
| `FindSampleStructGroup` 返回 `nullptr` | 0 | 0（`g == nullptr` 在模板内） | ✓ |
| `g->count > max_count` | `n = max_count` | 同 | ✓ |
| `g->count <= max_count` | `n = g->count` | 同 | ✓ |
| `read_fn` 成功 | `out_values[i]=v; out_found[i]=true; ok++` | `out_values[i] = got ? v : 0; out_found[i] = got; if (got) ok++`（`got==true` 时 `v`） | ✓ |
| `read_fn` 失败 | `out_values[i]=0; out_found[i]=false` | `out_values[i] = 0; out_found[i] = false` | ✓ |
| `out_values == nullptr` | 跳过写值 | 同（模板内判空） | ✓ |
| `out_found == nullptr` | 跳过写 found | 同 | ✓ |
| 返回值 | 成功读出的个数 | `ok`（同） | ✓ |

补充：成员函数层仍保留 `struct_name == nullptr || max_count <= 0` 守卫，因此
`FindSampleStructGroup(nullptr)` 不会被调用（模板内 `g == nullptr` 兜的是「查不到组」）。

---

## 四、测试对拍改动

`tests/test_sample_struct_groups.py`（206 → **213** 断言 / fails 0）：

1. `ReadSampleGroupU64` 段（原 6 条旧断言 → 4 条新断言）：
   - 保留 `max_count <= 0` 守卫 / `FindSampleStructGroup(struct_name)` 查组两条；
   - 改为 `ReadSampleGroupImpl<uint64_t>(g, max_count,` 命中；
   - 改为 lambda 内 `ReadSampleU64(base, idx, v)` 命中。
2. 新增 **`ReadSampleGroupImpl` 共享骨架段**（10 条，用 `free_func_body` 截模板函数体）：
   - `free_func_body` 能命中（签名行以 `int ReadSampleGroupImpl(` 开头）；
   - `template <typename T, typename ReadFn>` 在源文件中；
   - `g == nullptr || max_count <= 0` 守卫；
   - `g->count < max_count ? g->count : max_count` 截断；
   - `read_fn(g->indices[i], &v)` 按组内下标转发；
   - `out_values != nullptr` 且 `out_found != nullptr` 判空；
   - `out_values[i] = got ? v : 0;`；
   - `out_found[i] = got;`；
   - `if (got) ok++;` 成功计数。
3. `ReadSampleGroupU32` 段（原 6 条旧断言 → 4 条新断言）：
   - 保留 `max_count <= 0` 守卫 / `FindSampleStructGroup(struct_name)` 查组；
   - 改为 `ReadSampleGroupImpl<uint32_t>(g, max_count,` 命中；
   - 改为 lambda 内 `ReadSampleU32(base, idx, v)` 命中；
   - 保留 `ReadSampleGroupU32` 声明在 `KernelStructAccessor.h`。

`tests/test_kernel_struct_accessor.py`：**未改**（成员函数签名与 54 个 EXPECT_METHODS 集合不变），
重跑结果 198 / 181 断言全绿。

C++ 单测（`tests/sample_struct_groups_test.cpp` 381 断言、`tests/kernel_struct_accessor_test.cpp` 198 断言）
无需改动——本轮不改公开行为，两个测试原样通过即等价性证据。

---

## 五、全量回归（15/15 全绿）

```
$ for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -1; done
test_1337_simulator.py            RESULT: PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98   （C++ 251）
test_kernel_struct_accessor.py    181  （C++ 198）
test_keychain_parser.py           OK
test_sample_offsets.py            118  （C++ 293）
test_sample_struct_groups.py      213  （C++ 381）
test_sample_wiring.py             57   （C++ 120）
test_securityd_path.py            80   （C++ 135）
test_status_offsets.py            202  （C++ 51）
test_ucred_stealer_accessor.py    128  （C++ 89）
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 六、未改项与遗留

- `KernelStructAccessor.h` 未改：`ReadSampleGroupU64`（:111）/ `ReadSampleGroupU32`（:116）签名与注释保持；
  模板只在 `.cpp` 的匿名命名空间内可见（不导出符号，不改 ABI）。
- 不动 `ReadSampleFieldU64` / `ReadSampleFieldU32`（单值读，无遍历骨架可抽）与
  `SampleGroupResolved` / `SampleGroupResolvedCount`（各自独立语义）。
- 下一步候选：
  1. `KernelStructAccessor.cpp` 的 `ReadSampleU64` / `ReadSampleU32` 若也同构（读偏移 + 长度校验），
     可评估再抽一层模板；
  2. `SampleGroupResolved` 与 `SampleGroupResolvedCount` 的「组内命中计数」循环同构，可抽
     `CountResolvedInGroup(g)` 自由函数；
  3. `sim/linux_simulator.py` 的各 `resolve_*` 表驱动函数可统一走 `_lookup(table, profile)` 收口
     （第 37/38 轮遗留）。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse

# 单测对拍
timeout 300 python3 tests/test_sample_struct_groups.py
timeout 300 python3 tests/test_kernel_struct_accessor.py

# 查看改动
git diff HEAD -- src/kernel/KernelStructAccessor.cpp tests/test_sample_struct_groups.py PROTOCOL.md

# 全量回归
for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -1; done
```
