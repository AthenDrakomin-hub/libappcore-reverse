# 第 31 轮：`KernelStructAccessor::ReadSampleGroupU32` —— 结构组级 4 字节读入口

> 承接：第 30 轮报告 `reports/round30_field_u32.md` §六 第 1 项
> ——「若某结构组要按组读 4 字节字段（比如 `proc` 组里的 pid），可加
> `ReadSampleGroupU32(base, struct_name, out_values, out_found, max_count)`
> 与 `ReadSampleNamedU32` 对称」。
> 第 25 轮的结构组访问只有 `ReadSampleGroupU64`：对组内 4 字节字段（如 `proc` 组的
> `#13 off_proc_p_pid`，`pid_t` = 4 字节）做 8 字节读会短读失败。
> 第 30 轮已补字段级 `ReadSampleFieldU32`，本轮补**按结构组**的 U32 版本，
> 让「按组批量读」也有 4 字节路径。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新入口 | `KernelStructAccessor::ReadSampleGroupU32(uint64_t base, const char* struct_name, uint32_t* out_values, bool* out_found, int max_count) const` |
| 语义 | 与 `ReadSampleGroupU64` 完全同构：按组表 `indices` 顺序读、`g->count < max_count ? g->count : max_count` 截断、`out_values[i]`/`out_found[i]` 可传 nullptr、返回成功读出的个数；未知组名 / `max_count <= 0` → 0 |
| 实现路径 | `FindSampleStructGroup(struct_name)` → 逐项 `ReadSampleU32(base, g->indices[i], &v)`（`SampleOffset` + `ReadBytes` 兜住 `off_/km_/base==0`） |
| 实测用例 | `proc` 组 8 项 → `#12`（8B 低 4 字节 `0x777000`）+ `#13`（4B = `4242`）成功 → **ok == 2**；`task` 组 4 项 → `#20`（`0xabc000`）→ **ok == 1** |
| 测试 | `tests/sample_struct_groups_test.cpp` 361 → **381 断言**（+20）；`tests/test_sample_struct_groups.py` 196 → **204**（+8）；`tests/test_kernel_struct_accessor.py` 177 → **179**（`EXPECT_METHODS` 52 → **53**；C++ 198 不变） |
| 回归 | 15/15 全绿（见 §四） |

---

## 二、改动明细

### 2.1 `include/kernel/KernelStructAccessor.h`（+7）

```cpp
    int ReadSampleGroupU64(uint64_t base, const char* struct_name,
                           uint64_t* out_values, bool* out_found, int max_count) const;
    // 第 31 轮：把组内字段按 u32 依次读出（4 字节字段用，如 proc 组的 off_proc_p_pid）
    //   语义与 ReadSampleGroupU64 同构：out_values[i] / out_found[i] 可传 nullptr；
    //   返回成功读出的个数（未知组名 / max_count <= 0 → 0）
    int ReadSampleGroupU32(uint64_t base, const char* struct_name,
                           uint32_t* out_values, bool* out_found, int max_count) const;
```

### 2.2 `src/kernel/KernelStructAccessor.cpp`（+18）

```cpp
// 第 31 轮：把组内字段按 u32 依次读出（与 ReadSampleGroupU64 同构）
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

**与 U64 版逐项对照**（`ReadSampleGroupU64`，第 25 轮）：

| 项 | U64 版 | U32 版（本轮） |
|---|---|---|
| 前置守卫 | `struct_name == nullptr \|\| max_count <= 0 → 0` | 同 |
| 查组 | `FindSampleStructGroup(struct_name)` → nullptr → 0 | 同 |
| 截断 | `g->count < max_count ? g->count : max_count` | 同 |
| 逐项读 | `ReadSampleU64(base, g->indices[i], &v)` | `ReadSampleU32(base, g->indices[i], &v)` |
| 输出 | `out_values[i] = got ? v : 0`；`out_found[i] = got`（均可空） | 同（`uint32_t*`） |
| 返回 | `ok`（成功读出的个数） | 同 |

**说明**：`ReadSampleU32` 内部先 `SampleOffset(idx)`：`off_ == nullptr` / `idx` 越界 / `SampleFieldFound(idx)` 为 false / 偏移为 0 → 返回 0 → `ReadSampleU32` 直接 false（不下发读请求）。
所以「未命中的组内项」不会产生多余的 `ReadBytes` 调用；`km_ == nullptr` 走 `ReadBytes` 返回 false。

### 2.3 `tests/sample_struct_groups_test.cpp`（+20 条断言，361 → **381**）

```cpp
// ---- 9. 第 31 轮：ReadSampleGroupU32（按结构组的 4 字节读）----
// proc 组 8 项：{12,13,14,15,16,17,40,41} → #12(8B, 低4字节 0x777000) + #13(4B=4242) 成功 → ok == 2
uint32_t g32[8] = {0};
bool gf32[8] = {false};
int gok = acc.ReadSampleGroupU32(BASE, "proc", g32, gf32, 8);
CHECK(gok == 2);
CHECK(gf32[0] == true && g32[0] == 0x777000);     // #12 off_proc_p_proc_ro
CHECK(gf32[1] == true && g32[1] == 4242);         // #13 off_proc_p_pid
CHECK(gf32[2] == false && g32[2] == 0);           // #14 未命中
CHECK(gf32[3] == false && gf32[4] == false);
CHECK(gf32[5] == false && gf32[6] == false && gf32[7] == false);
// max_count 截断
uint32_t g1[1] = {0};
bool gf1[1] = {false};
CHECK(acc.ReadSampleGroupU32(BASE, "proc", g1, gf1, 1) == 1);
CHECK(gf1[0] && g1[0] == 0x777000);
uint32_t g2[2] = {0};
bool gf2[2] = {false};
CHECK(acc.ReadSampleGroupU32(BASE, "proc", g2, gf2, 2) == 2);
CHECK(gf2[0] && gf2[1] && g2[1] == 4242);
CHECK(acc.ReadSampleGroupU32(BASE, "proc", g1, gf1, 0) == 0);
CHECK(acc.ReadSampleGroupU32(BASE, "proc", g1, gf1, -3) == 0);
// 未知组名 / nullptr → 0
CHECK(acc.ReadSampleGroupU32(BASE, "no_such_struct", g32, gf32, 8) == 0);
CHECK(acc.ReadSampleGroupU32(BASE, nullptr, g32, gf32, 8) == 0);
// out_values / out_found 可传 nullptr
CHECK(acc.ReadSampleGroupU32(BASE, "proc", nullptr, nullptr, 8) == 2);
// task 组：{20,21,22,43} → #20(8B 低4字节 0xabc000) → ok == 1
uint32_t t32[4] = {0};
bool tf32[4] = {false};
CHECK(acc.ReadSampleGroupU32(BASE, "task", t32, tf32, 4) == 1);
CHECK(tf32[0] && t32[0] == 0xabc000);
CHECK(!tf32[1] && !tf32[2] && !tf32[3]);
// 无内存 / 无 off_ → 0
KernelStructAccessor accNoMem32(nullptr, &prov);
CHECK(accNoMem32.ReadSampleGroupU32(BASE, "proc", g32, gf32, 8) == 0);
CHECK(KernelStructAccessor(&km, nullptr).ReadSampleGroupU32(BASE, "proc", g32, gf32, 8) == 0);
```

（20 条：1 + 6 逐项 + 1 截断1 + 1 截断2 + 2 零/负 + 2 未知/空 + 1 空输出 + 3 task + 2 无内存/无 off + 1 = 共 20 条 CHECK；
其中逐项 6 条里 `gf32[3] && gf32[4]` 与 `gf32[5] && gf32[6] && gf32[7]` 各为 1 条 CHECK。）

### 2.4 `tests/test_sample_struct_groups.py`（196 → **204 断言**，+8）

- `EXPECT_ACC_METHODS` +1：`"ReadSampleGroupU32"` → 循环产生 2 条（头声明 + `.cpp` 实现）；
- 新增 6 条函数体守卫：

```python
    # 第 31 轮：ReadSampleGroupU32（按结构组的 4 字节读，与 ReadSampleGroupU64 同构）
    b = func_body(acc_cpp, "ReadSampleGroupU32")
    check("max_count <= 0" in b, "ReadSampleGroupU32 缺 max_count <= 0 守卫")
    check("FindSampleStructGroup(struct_name)" in b, "ReadSampleGroupU32 未查组")
    check("g->count < max_count ? g->count : max_count" in b,
          "ReadSampleGroupU32 未按 group.count 截断")
    check("ReadSampleU32(base, g->indices[i], &v)" in b,
          "ReadSampleGroupU32 未按组内下标走 ReadSampleU32")
    check("out_values != nullptr" in b and "out_found != nullptr" in b,
          "ReadSampleGroupU32 未给 out_values/out_found 判空（允许传 nullptr）")
    check("ReadSampleGroupU32" in acc_h,
          "KernelStructAccessor.h 缺声明 ReadSampleGroupU32")
```

- C++ 断言数下限 `>= 361` → **`>= 381`**；docstring「9 个方法」→「10 个方法（第 25 轮 5 + 第 29 轮 3 + 第 30 轮 1 + 第 31 轮 1）」。

### 2.5 `tests/test_kernel_struct_accessor.py`（177 → **179 断言**）

- `EXPECT_METHODS` +1：`"ReadSampleGroupU32"`（注释「第 31 轮：结构组级 4 字节读」）→ 52 → **53**；
- `len(EXPECT_METHODS) == 52` → **53**；头注释「构造 + 51 个方法，共 52」→「构造 + 52 个方法，共 53」；
- 反向集合对拍自动覆盖新增方法（`.cpp` 里 `KernelStructAccessor::xxx(` 集合 == `EXPECT_METHODS`）。

---

## 三、判读命令

```bash
# 1) C++ 单测（第 31 轮断言在文件末尾第 9 段）
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/sample_struct_groups_test.cpp \
  src/kernel/SampleStructGroups.cpp src/kernel/KernelStructAccessor.cpp \
  src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
  src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
  -ldl -o .slb-scratch/sample_struct_groups_test
./.slb-scratch/sample_struct_groups_test
# [sample_struct_groups_test] checks=381 fails=0

# 2) Python 结构对拍
python3 tests/test_sample_struct_groups.py
# [test_sample_struct_groups] checks=204 fails=0

# 3) KernelStructAccessor 成员集合对拍（53 成员）
python3 tests/test_kernel_struct_accessor.py
# [kernel_struct_accessor_test] checks=198 fails=0
# [test_kernel_struct_accessor] checks=179 fails=0
```

**失败信号**：
- `ReadSampleGroupU32(BASE, "proc", …, 8)` 返回 1 而非 2 → `#13` 的 4 字节读失败（检查 `SampleOffset(13)` 是否为 0x68、`km` 里是否 `PutU32(BASE+0x68, 4242)`）；
- 返回 0 → 组名 `"proc"` 查不到（`FindSampleStructGroup` 表被改）或 `max_count <= 0` 被误传；
- `g32[0] == 0` 而 `gf32[0] == true` → `ReadSampleU32` 的 `out` 写错位置（检查 `ReadSampleU32` 的 `*out = v`）；
- `out_values = nullptr` 时返回 0 → 循环里对 `out_values` 没判空（本轮实现已判空）。

---

## 四、全量回归（第 31 轮收尾实测，15 个脚本全绿）

```
test_1337_simulator.py            PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98          （C++ 251）
test_kernel_struct_accessor.py    198 (C++) + 179     ← 本轮 177 → 179（EXPECT_METHODS 52 → 53）
test_keychain_parser.py           OK
test_sample_offsets.py            118         （C++ 293）
test_sample_struct_groups.py      204         （C++ 361 → 381）  ← 本轮 196 → 204
test_sample_wiring.py             57          （C++ 120）
test_securityd_path.py            80          （C++ 135）
test_status_offsets.py            40 (C++) + 95
test_ucred_stealer_accessor.py    72          （C++ 48）
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 五、踩坑

1. **`proc` 组的 `#13` 是 4 字节、`#12` 是 8 字节**：同一个组内混着不同宽度的字段。
   `ReadSampleGroupU64` 跑 `proc` 组只能命中 `#12`（`#13` 8 字节短读失败）；`ReadSampleGroupU32` 能命中 `#12`（低 4 字节）+ `#13` → `ok == 2`。
   写断言时别把两者混：U64 版 `ok == 1`、U32 版 `ok == 2`。
2. **`0x777000` / `0xabc000` 在 U32 下读到的就是原值**：`PutU64` 写入 `0x777000` 的字节序是小端，
   低 4 字节 = `0x00777000`，`ReadSampleU32` 读 4 字节 = `0x777000`（无截断差异，因为值 < 2^32）。
3. **`out_values` / `out_found` 都传 nullptr 时仍要返回 `ok`**：循环里 `if (out_values != nullptr)` 与 `if (out_found != nullptr)` 分别判空，不能因为传了 nullptr 就提前 return；
   本轮 `CHECK(acc.ReadSampleGroupU32(BASE, "proc", nullptr, nullptr, 8) == 2)` 钉住这条。
4. **`KernelStructAccessor(nullptr, &prov)` 的坑（第 29 轮踩过）**：第一参 `km`、第二参 `off`；
   本轮「无内存」用例用 `(nullptr, &prov)`（`ReadBytes` 返回 false → ok 0），「无 off_」用 `(&km, nullptr)`（`SampleOffset` 0 → ok 0）。
5. **`check(n >= 381)` 与 Python 断言数联动**：C++ 单测新增 20 条 CHECK → 只改 Python 侧下限即可；
   Python 侧加 `EXPECT_ACC_METHODS` 一项会连带 2 条循环 check，所以 Python 断言是 +8（2 循环 + 6 守卫）而不是 +1。

---

## 六、后续（下一轮候选）

1. **`sim --profile` 联动 `metadata` 的 `os_version`**（`sim/linux_simulator.py:424` 恒 `"15.4.1"`）：
   第 28 轮已按主版本切三段取值，可让 `--profile 17.4` → `os_version=17.4`，并同步 `tests/test_1337_simulator.py` 的端到端断言。
2. **`AcqViewCntrlr` 两处重复赋值抽函数**：`RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块里 `sampleOffsetHits` / `runtimeResolve`
   赋值各出现 2 次（`test_status_offsets.py` 有 `count == 2` 对拍），可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`。
3. **`KernelUcredStealer` 消费 label setter**：第 26 轮 `SetLabelSandbox` / `SetLabelAMFI` 尚无调用方。
4. **`SampleGroupResolved` 进 `status`**：若 `AcqViewCntrlr` 要展示「按结构组解析覆盖率」，加 `samplegroups=<组数>/27` 段
   （需同步 `PROTOCOL.md` §1.3 + `sim` 的 `offset_status_line`）。
5. **`ReadSampleGroupU32` 与 `ReadSampleGroupU64` 的共享骨架**：两者循环体只差值类型与 `ReadSampleU64/U32` 的函数名，
   可考虑抽模板 `ReadSampleGroupImpl<T>`（需在头文件里暴露或内联，改动面较大，留待有第二个调用方时再做）。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/KernelStructAccessor.h` | +7（`ReadSampleGroupU32` 声明 + 注释） |
| `src/kernel/KernelStructAccessor.cpp` | +18（`ReadSampleGroupU32` 实现） |
| `tests/sample_struct_groups_test.cpp` | +22（361 → **381 断言**；第 9 段 20 条） |
| `tests/test_sample_struct_groups.py` | +14 / −2（196 → **204 断言**；`EXPECT_ACC_METHODS` +1、守卫 6、下限 381） |
| `tests/test_kernel_struct_accessor.py` | +4 / −2（177 → **179 断言**；`EXPECT_METHODS` 52 → **53**） |
| `reports/round31_group_u32.md` | 新增（本文件） |
