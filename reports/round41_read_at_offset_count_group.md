# 第 41 轮：按偏移读写抽模板 `ReadAtOffset<T>` / `WriteAtOffset<T>` + 组内命中计数抽 `CountResolvedInGroup`

> 承接：第 40 轮报告 `reports/round40_read_sample_group_impl.md` §六 第 1、2 项 ——
> 「`ReadSampleU64` / `ReadSampleU32` 若也同构可再抽一层模板」+
> 「`SampleGroupResolved` 与 `SampleGroupResolvedCount` 的组内命中计数循环同构，可抽自由函数」。
> 本轮两件都做：`ReadU32/ReadU64/ReadSampleU64/ReadSampleU32` 与 `WriteU32/WriteU64` 收口到
> `ReadAtOffset<T>` / `WriteAtOffset<T>`（匿名命名空间模板）；`SampleGroupResolved` /
> `SampleGroupResolvedCount` 的组内命中计数收口到 `CountResolvedInGroup(g, off)`。
> **协议输出不变**，`KernelStructAccessor.h` 未改（54 成员不变）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 改动文件 | `src/kernel/KernelStructAccessor.cpp`（+47/−42）、`tests/test_kernel_struct_accessor.py`（+45/−4）、`tests/test_sample_struct_groups.py`（+17/−2） |
| 新增模板 | `template <typename T> inline bool ReadAtOffset(IKernelMemory* km, uint64_t base, uint64_t off, T* out)` / `WriteAtOffset(IKernelMemory* km, uint64_t base, uint64_t off, T val)` |
| 新增自由函数 | `inline int CountResolvedInGroup(const SampleStructGroup* g, const IOffsetProvider* off)` |
| 收口调用点 | `ReadU32` / `ReadU64` / `ReadSampleU64` / `ReadSampleU32` → `ReadAtOffset<T>`；`WriteU32` / `WriteU64` → `WriteAtOffset<T>`；`SampleGroupResolved` / `SampleGroupResolvedCount` → `CountResolvedInGroup` |
| 语义 | **零变化**（守卫、字节数校验、返回成功数/命中数逐项等价，见 §三） |
| 公共头文件 | **未改**（`KernelStructAccessor.h` 成员签名不变，54 成员不变） |
| 测试 | `test_kernel_struct_accessor.py` 181 → **184 断言**；`test_sample_struct_groups.py` 213 → **218 断言**；均 fails 0 |
| 文档 | `PROTOCOL.md` §1.3 第 40 轮段后补第 41 轮「实现收口，不改协议输出」说明 |
| 回归 | 15/15 全绿（见 §五） |

---

## 二、改动前后对照

### 2.1 按偏移读/写 → `ReadAtOffset<T>` / `WriteAtOffset<T>`

改前（4 个读函数 + 2 个写函数逐字同构，只差类型）：

```cpp
bool KernelStructAccessor::ReadU32(uint64_t base, uint32_t off, uint32_t* out) const {
    if (out == nullptr || off == 0 || base == 0) return false;
    uint32_t v = 0;
    if (!ReadBytes(km_, base + off, &v, sizeof(v))) return false;
    *out = v;
    return true;
}
bool KernelStructAccessor::ReadU64(...)  { /* 同，uint64_t */ }
bool KernelStructAccessor::WriteU32(uint64_t base, uint32_t off, uint32_t val) const {
    if (off == 0 || base == 0) return false;
    return WriteBytes(km_, base + off, &val, sizeof(val));
}
bool KernelStructAccessor::WriteU64(...) { /* 同，uint64_t */ }
bool KernelStructAccessor::ReadSampleU64(uint64_t base, int idx, uint64_t* out) const {
    if (out == nullptr || base == 0) return false;
    uint64_t off = SampleOffset(idx);
    if (off == 0) return false;
    uint64_t v = 0;
    if (!ReadBytes(km_, base + off, &v, sizeof(v))) return false;
    *out = v;
    return true;
}
bool KernelStructAccessor::ReadSampleU32(...) { /* 同，uint32_t */ }
```

改后（匿名命名空间，`ReadBytes` / `WriteBytes` 之后）：

```cpp
// ---- 第 41 轮：按偏移读/写共享骨架（模板）----------------------------------
template <typename T>
inline bool ReadAtOffset(IKernelMemory* km, uint64_t base, uint64_t off, T* out) {
    if (out == nullptr || off == 0 || base == 0) return false;
    T v = 0;
    if (!ReadBytes(km, base + off, &v, sizeof(v))) return false;
    *out = v;
    return true;
}

template <typename T>
inline bool WriteAtOffset(IKernelMemory* km, uint64_t base, uint64_t off, T val) {
    if (off == 0 || base == 0) return false;
    return WriteBytes(km, base + off, &val, sizeof(val));
}
```

6 个成员函数（改后）：

```cpp
bool KernelStructAccessor::ReadU32(uint64_t base, uint32_t off, uint32_t* out) const {
    return ReadAtOffset<uint32_t>(km_, base, off, out);
}
bool KernelStructAccessor::ReadU64(uint64_t base, uint32_t off, uint64_t* out) const {
    return ReadAtOffset<uint64_t>(km_, base, off, out);
}
bool KernelStructAccessor::WriteU32(uint64_t base, uint32_t off, uint32_t val) const {
    return WriteAtOffset<uint32_t>(km_, base, off, val);
}
bool KernelStructAccessor::WriteU64(uint64_t base, uint32_t off, uint64_t val) const {
    return WriteAtOffset<uint64_t>(km_, base, off, val);
}
bool KernelStructAccessor::ReadSampleU64(uint64_t base, int idx, uint64_t* out) const {
    if (out == nullptr || base == 0) return false;
    return ReadAtOffset<uint64_t>(km_, base, SampleOffset(idx), out);
}
bool KernelStructAccessor::ReadSampleU32(uint64_t base, int idx, uint32_t* out) const {
    if (out == nullptr || base == 0) return false;
    return ReadAtOffset<uint32_t>(km_, base, SampleOffset(idx), out);
}
```

注：`ReadSampleU64/U32` 保留 `out == nullptr || base == 0` 前置守卫，保证 `SampleOffset(idx)` 不因
空 out / 零 base 被调用（`SampleOffset(idx) == 0` 时由 `ReadAtOffset` 内的 `off == 0` 兜住）。
`uint32_t off` 传入 `ReadAtOffset` 的 `uint64_t off` 形参为隐式提升，无截断风险。

### 2.2 组内命中计数 → `CountResolvedInGroup`

改前：

```cpp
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
int KernelStructAccessor::SampleGroupResolvedCount() const {
    if (off_ == nullptr) return 0;
    int n = 0;
    const int gn = SampleStructGroupCount();
    for (int g = 0; g < gn; g++) {
        const SampleStructGroup* sg = SampleStructGroupAt(g);
        if (sg == nullptr) continue;
        bool hit = false;
        for (int i = 0; i < sg->count; i++) {
            int idx = sg->indices[i];
            if (idx >= 0 && idx < 80 && off_->SampleFieldFound(idx)) { hit = true; break; }
        }
        if (hit) n++;
    }
    return n;
}
```

改后（新共享骨架）：

```cpp
// ---- 第 41 轮：组内命中计数（SampleGroupResolved / SampleGroupResolvedCount 共用）----
inline int CountResolvedInGroup(const SampleStructGroup* g, const IOffsetProvider* off) {
    if (g == nullptr || off == nullptr) return 0;
    int n = 0;
    for (int i = 0; i < g->count; i++) {
        int idx = g->indices[i];
        if (idx >= 0 && idx < 80 && off->SampleFieldFound(idx)) n++;
    }
    return n;
}
```

```cpp
int KernelStructAccessor::SampleGroupResolved(const char* struct_name) const {
    if (off_ == nullptr || struct_name == nullptr) return 0;
    return CountResolvedInGroup(FindSampleStructGroup(struct_name), off_);
}
int KernelStructAccessor::SampleGroupResolvedCount() const {
    if (off_ == nullptr) return 0;
    int n = 0;
    const int gn = SampleStructGroupCount();
    for (int g = 0; g < gn; g++) {
        if (CountResolvedInGroup(SampleStructGroupAt(g), off_) > 0) n++;
    }
    return n;
}
```

---

## 三、语义等价性核对

### 3.1 `ReadAtOffset<T>` / `WriteAtOffset<T>`

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `out == nullptr` | false | false（模板守卫） | ✓ |
| `off == 0` | false | false（模板守卫） | ✓ |
| `base == 0` | false | false（模板守卫） | ✓ |
| `ReadBytes` 字节数不足 | false，`*out` 不变 | 同 | ✓ |
| 成功 | `*out = v; true` | 同 | ✓ |
| `Write` 守卫 | `off == 0 || base == 0` | 同（模板） | ✓ |
| `Write` 成功判据 | `WriteBytes == len` | 同 | ✓ |
| `ReadSampleU64/U32` 的 `SampleOffset(idx) == 0` | false | 模板 `off == 0` → false | ✓ |
| `ReadSampleU64/U32` 的 `out == nullptr / base == 0` | false（且不调 SampleOffset） | 成员函数首行守卫保留 | ✓ |

### 3.2 `CountResolvedInGroup`

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| 未知组名 `FindSampleStructGroup == nullptr` | 0 | `CountResolvedInGroup(nullptr, off_)` → 0 | ✓ |
| `off_ == nullptr` | 0（两个函数各查一次） | 两个函数首行仍 `if (off_ == nullptr) return 0;`，且骨架再兜 | ✓ |
| `SampleStructGroupAt(g) == nullptr` | `continue`（不计） | `CountResolvedInGroup(nullptr, off_)` → 0 → 不计 | ✓ |
| `idx < 0` / `idx >= 80` | 跳过 | 同（`idx >= 0 && idx < 80`） | ✓ |
| 组内任一项命中 | 计 1 组 / 计 1 项 | `> 0` 计 1 组 / 返回值即项数 | ✓ |
| 组内多项命中 | `SampleGroupResolvedCount` 只计 1 | `> 0` 仍只计 1 | ✓ |

---

## 四、测试对拍改动

### 4.1 `tests/test_kernel_struct_accessor.py`（181 → **184** 断言）

- 新增 `free_func_body(src, name)` 助手（匹配 `inline`/`bool`/`int`/`void`/`uint64_t`/`const T*` 返回值，
  按大括号配平截函数体；`ReadSampleGroupImpl` 同源需求在第 40 轮已由
  `test_sample_struct_groups.py` 的 `free_func_body` 覆盖）。
- 段 3「零偏移 / 零地址 守卫」改写：
  - `ReadU32/ReadU64/WriteU32/WriteU64` 4 条断言从「函数体含 `off == 0 || base == 0`」改为
    「函数体含 `ReadAtOffset<uint32_t>(km_, base, off, out)` / `ReadAtOffset<uint64_t>(...)` /
    `WriteAtOffset<...>(...)` 转发」；
  - 新增 `ReadAtOffset` 模板体断言 4 条：模板存在、`template <typename T>` 声明、
    `out == nullptr || off == 0 || base == 0` 守卫、`ReadBytes(km, base + off, &v, sizeof(v))`；
  - 新增 `WriteAtOffset` 模板体断言 3 条：模板存在、`off == 0 || base == 0` 守卫、
    `WriteBytes(km, base + off, &val, sizeof(val))`。

### 4.2 `tests/test_sample_struct_groups.py`（213 → **218** 断言）

- `free_func_body` 正则放宽：`^\s*(?:inline\s+)?(?:int|bool|const\s+\w+\*?|void)\s+<name>\s*\(`
  （`CountResolvedInGroup` 声明为 `inline int ...`；原正则只匹配 `int|const…|void` 行首）。
- `SampleGroupResolved` 段：原「`idx >= 0 && idx < 80` 在函数体」改为
  「`CountResolvedInGroup(FindSampleStructGroup(struct_name), off_)` 转发」+ 新增
  `CountResolvedInGroup` 骨架 4 条断言（骨架存在 / `g == nullptr || off == nullptr` 守卫 /
  `idx >= 0 && idx < 80 && off->SampleFieldFound(idx)` / `i < g->count` + `g->indices[i]`）。
- 新增 `SampleGroupResolvedCount` 断言 1 条：`CountResolvedInGroup(SampleStructGroupAt(g), off_) > 0`。

### 4.3 未改

- `tests/test_kernel_struct_accessor.py` 的 `EXPECT_METHODS` 54 成员集合不变；
- `tests/kernel_struct_accessor_test.cpp`（198 断言）、`tests/sample_struct_groups_test.cpp`（381 断言）、
  `tests/status_offsets_test.cpp`（51 断言）行为测试原样通过 —— 语义等价证据。

---

## 五、全量回归（15/15 全绿）

```
test_1337_simulator.py            RESULT: PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98   （C++ 251）
test_kernel_struct_accessor.py    184  （C++ 198）
test_keychain_parser.py           OK
test_sample_offsets.py            118  （C++ 293）
test_sample_struct_groups.py      218  （C++ 381）
test_sample_wiring.py             57   （C++ 120）
test_securityd_path.py            80   （C++ 135）
test_status_offsets.py            202  （C++ 51）
test_ucred_stealer_accessor.py    128  （C++ 89）
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 六、未改项与遗留

- `KernelStructAccessor.h` 未改：`ReadU32/ReadU64/WriteU32/WriteU64/ReadSampleU64/ReadSampleU32`
  签名与注释不变；两个模板与 `CountResolvedInGroup` 只在 `.cpp` 匿名命名空间内可见（不导出符号、不改 ABI）。
- `ReadU64Abs` / `ReadU32Abs` 未并入 `ReadAtOffset`：绝对地址读无 `off` 语义，签名是 `base` 直传，
  强行并入会把 `off == 0` 守卫语义套到绝对地址上（`addr == 0` 已各自守卫），故保持独立。
- `SampleGroupResolved` / `SampleGroupResolvedCount` 的 `off_ == nullptr` 首行守卫保留（早于骨架判空，
  与第 36 轮注释口径一致）。
- 下一步候选：
  1. `sim/linux_simulator.py` 的 7 个 `resolve_*` 表驱动函数（`resolve_os_version` / `resolve_os_build` /
     `resolve_product` / `resolve_hardware` / `resolve_udid` / `resolve_serial` / `resolve_device_name`）
     统一走 `_lookup(table, profile)` 收口（第 37/38 轮遗留）；
  2. `KernelStructAccessor::UsableFieldCount` / `TotalFieldCount` 与 `AcqViewCntrlr` 的
     `ApplyOffsetCountersFromAccessor` 仍可继续收口 `SampleGroupResolvedCount` 的组迭代；
  3. `KernelUcredStealer::BackupUcred` / `RestoreUcred` 的字段搬运循环同构，可评估抽
     `CopyUcredFields(accessor, from, to)`。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse

timeout 300 python3 tests/test_kernel_struct_accessor.py
timeout 300 python3 tests/test_sample_struct_groups.py

git diff HEAD -- src/kernel/KernelStructAccessor.cpp tests/test_kernel_struct_accessor.py tests/test_sample_struct_groups.py

for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -1; done
```
