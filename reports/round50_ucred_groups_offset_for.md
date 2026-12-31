# 第 50 轮：`UcredGroups` / `SetUcredGroups` 的 cr_groups 守卫收口 `UcredGroupsOffsetFor`

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/kernel/KernelStructAccessor.cpp`（匿名命名空间 + `UcredGroups` / `SetUcredGroups` 两个成员函数体） |
| 收口对象 | 两个函数各自内联的 `off_ == nullptr / count 不在 (0,16] / ucred == 0` 守卫 + `off_->UcredGroups()` 取偏移 |
| 新骨架 | 匿名命名空间 `inline uint32_t UcredGroupsOffsetFor(const IOffsetProvider* off, uint64_t ucred, int count)` |
| 语义变化 | 无（失败 → 0 → 调用方返回 false；成功返回 `off->UcredGroups()`；读/写行为与字节数不变） |
| 接口变化 | 无（头文件零改动） |
| 测试 | `tests/test_kernel_struct_accessor.py` 230 → **237**（+7），C++ 单测未改（198 断言） |
| commit | 本轮 commit，见 `git log --oneline -1` |

## 二、改动明细

### 2.1 新增匿名命名空间守卫（`KernelStructAccessor.cpp`，`kFieldOffsetGetters` 之后）

```cpp
// ---- 第 50 轮：cr_groups 连续读写的公共守卫（UcredGroups / SetUcredGroups 共用）----
//   off == nullptr / count 不在 (0,16] / ucred == 0 → 0（调用方早退 false，不下发读写）；
//   否则返回 off->UcredGroups()（0 = 未解析 → 调用方同样早退 false）。
inline uint32_t UcredGroupsOffsetFor(const IOffsetProvider* off, uint64_t ucred, int count) {
    if (off == nullptr || count <= 0 || count > 16 || ucred == 0) return 0;
    return off->UcredGroups();
}
```

### 2.2 `UcredGroups` 改前 / 改后

```cpp
// 改前
bool KernelStructAccessor::UcredGroups(uint64_t ucred, uint32_t* out, int count) const {
    if (off_ == nullptr || out == nullptr || count <= 0 || count > 16) return false;
    uint32_t off = off_->UcredGroups();
    if (off == 0 || ucred == 0) return false;
    return ReadBytes(km_, ucred + off, out, (size_t)count * sizeof(uint32_t));
}
// 改后（第 50 轮）
bool KernelStructAccessor::UcredGroups(uint64_t ucred, uint32_t* out, int count) const {
    if (out == nullptr) return false;
    uint32_t off = UcredGroupsOffsetFor(off_, ucred, count);
    if (off == 0) return false;
    return ReadBytes(km_, ucred + off, out, (size_t)count * sizeof(uint32_t));
}
```

### 2.3 `SetUcredGroups` 改前 / 改后

```cpp
// 改前
bool KernelStructAccessor::SetUcredGroups(uint64_t ucred, const uint32_t* groups, int count) const {
    if (off_ == nullptr || groups == nullptr || count <= 0 || count > 16) return false;
    uint32_t off = off_->UcredGroups();
    if (off == 0 || ucred == 0) return false;
    return WriteBytes(km_, ucred + off, groups, (size_t)count * sizeof(uint32_t));
}
// 改后（第 50 轮）
bool KernelStructAccessor::SetUcredGroups(uint64_t ucred, const uint32_t* groups, int count) const {
    if (groups == nullptr) return false;
    uint32_t off = UcredGroupsOffsetFor(off_, ucred, count);
    if (off == 0) return false;
    return WriteBytes(km_, ucred + off, groups, (size_t)count * sizeof(uint32_t));
}
```

## 三、语义等价性核对（逐输入）

| 输入 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `out/groups == nullptr` | 首条 `if` 命中 → false | 首条 `if` 命中 → false | ✓ |
| `off_ == nullptr` | false | `UcredGroupsOffsetFor` → 0 → `off == 0` → false | ✓ |
| `count <= 0` | false | `UcredGroupsOffsetFor` → 0 → false | ✓ |
| `count > 16`（17 / 负值） | false | 同上 → false | ✓ |
| `ucred == 0` | `off == 0 || ucred == 0` → false（在取偏移后判） | `UcredGroupsOffsetFor` 内判 → 0 → false（在取偏移前判，`off_->UcredGroups()` 的虚调次数可能少 1 次，纯读无副作用） | ✓ |
| `off_->UcredGroups() == 0`（未解析） | false，不发读写 | `UcredGroupsOffsetFor` 返回 0 → false，不发读写 | ✓ |
| 全通过（`km_` / `ucred` / 偏移非 0，count∈(0,16]） | `ReadBytes` / `WriteBytes`，字节数 `count * 4` | 同 | ✓ |
| `km_ == nullptr` | `ReadBytes` 内判 `km == nullptr` → false | 同（`ReadBytes` / `WriteBytes` 未改） | ✓ |

C++ 单测 `tests/kernel_struct_accessor_test.cpp` 里 `UcredGroups(UCRED, groups, 0/-1/17/nullptr)` 与
`SetUcredGroups(UCRED, nullptr/0/-1/17/0, ...)` 的 12 条失败路径断言未改、仍全绿（checks=198）。

## 四、测试对拍

`tests/test_kernel_struct_accessor.py`：

1. `free_func_body` 正则返回类型补 `uint(?:32|64)_t`（原只有 `uint64_t`，`inline uint32_t` 取不到体）；
2. 原 UcredGroups 守卫段改为：`UcredGroupsOffsetFor` 存在 + `count <= 0 || count > 16` + `ucred == 0` + `off->UcredGroups()` 4 条；
3. `UcredGroups`：`UcredGroupsOffsetFor(off_, ucred, count)` + `out == nullptr` + 反向（体内不得含 `count <= 0`）；
4. `SetUcredGroups`：`UcredGroupsOffsetFor(off_, ucred, count)` + `groups == nullptr` + `WriteBytes(` + 反向（不得含 `count <= 0`）。

局部实测：

```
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
tests/test_sample_struct_groups.py  checks=235 fails=0
tests/test_sample_wiring.py         checks=120/57 fails=0
tests/test_securityd_path.py        checks=135/80 fails=0
tests/test_status_offsets.py        checks=51/210 fails=0
tests/test_ucred_stealer_accessor.py checks=89/167 fails=0
tests/test_version_coverage.py      checks=72/20 fails=0
tests/test_xpf_useroffset.py        checks=151/68 fails=0
```

## 五、未改项与遗留

- `kFieldOffsetGetters[19]` 的 `static_assert(sizeof(...) == 19)` 仍未加（第 49 轮遗留，下一步候选）；
- `KernelUcredStealer.cpp` 的 accessor / legacy 两条分支保持原样（legacy 路径是 `SetUseAccessor(false)` 的回滚对照，不合并）；
- `SampleStructGroups.cpp` 的 `SampleGroupedIndexTotal` / `SampleFieldKeyedCount` 累加循环暂不收口（口径不同）；
- `UcredGroups` / `SetUcredGroups` 仍走 `ReadBytes` / `WriteBytes`（第 44 轮说明的数组型特例，未走 `ReadFieldAt` / `WriteFieldAt`）。

## 六、复现命令

```bash
timeout 300 python3 tests/test_kernel_struct_accessor.py
for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -2; done
git add PROTOCOL.md src/kernel/KernelStructAccessor.cpp tests/test_kernel_struct_accessor.py reports/round50_ucred_groups_offset_for.md
git -c user.name="SLB-Agent" -c user.email="slb@localhost" commit -q -m "refactor(round50): UcredGroups/SetUcredGroups cr_groups 守卫收口 UcredGroupsOffsetFor + tests 237 + PROTOCOL 同步"
```
