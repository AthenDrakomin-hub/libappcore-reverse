# 第 36 轮：`status` / `version` 追加 `samplegroups=<resolved>/27`

> 承接：第 34 轮报告 `reports/round34_sim_device.md` §六 第 2 项
> ——「`SampleGroupResolved` 进 `status`：`samplegroups=<组数>/27` 段（需同步 `PROTOCOL.md` §1.3 +
> sim 的 `offset_status_line` + `test_1337_simulator.py` 的 status 断言）」。
> 第 25 轮把 80 项样本偏移（`off_*`）按 27 个内核结构分组（`SampleStructGroups`：thread / proc /
> proc_ro / ucred / task / … / label），第 31 轮给出 `ReadSampleGroupU32`，但 **27 组这一层从未暴露到
> `status` / `version` 输出**——外部只能看到 `sample=<hits>/80`（命中项数），看不到「命中分布在多少个结构组里」。
> 本轮在 `KernelStructAccessor` 加 `SampleGroupResolvedCount()`（27 组里「至少有一项命中」的组数），
> 接到 `AcqViewCntrlr` 的 `sampleGroupResolved` 属性 + `ServerGetOffsetStatus` 格式串（`samplegroups=%ld/27`），
> `sim` 的 `offset_status_line` 同步加第 6 段，两档 profile 恒 `0/27`（两档都没样本 `off_*` 落盘）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新方法 | `kernel::KernelStructAccessor::SampleGroupResolvedCount() const`（`include/kernel/KernelStructAccessor.h` / `src/kernel/KernelStructAccessor.cpp`） |
| 语义 | 遍历 `SampleStructGroupAt(0..SampleStructGroupCount()-1)`（恒 27 组），组内任一 `indices[i]` 的 `SampleFieldFound(idx)` 为 true → 该组计 1；`off_ == nullptr` → 0；同组多命中只计 1 次 |
| 属性 | `AcqViewCntrlr.sampleGroupResolved`（`NSInteger`，`include/server/AcqViewCntrlr.h`） |
| 输出段 | `ServerGetOffsetStatus` → `offsets=%ld/%d sample=%ld/80 runtime=%ld samplegroups=%ld/27`（第 4 段追加在 `runtime=` 之后） |
| 赋值点 | `RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块各一处 `self.sampleGroupResolved = (NSInteger)acc.SampleGroupResolvedCount();`；`offsets` 为空时置 0 |
| sim | `SAMPLE_GROUPS_RESOLVED = 0` / `SAMPLE_GROUPS_TOTAL = 27`；`OFFSET_PROFILE_TABLE` 每项 5 元组 → **6 元组** `(usable, total, sample_hits, sample_total, runtime, sample_groups_resolved)`，11–16 档 `(19, 19, 0, 80, 0, 0)`、17/18/26 档 `(0, 19, 0, 80, 1, 0)`；`offset_status_line` 出 `offsets=… sample=… runtime=… samplegroups=<sg>/27`；`selftest` 的 `off_line.count("=") == 4` |
| 测试 | `tests/status_offsets_test.cpp` 40 → **51 断言**（第 9 段 +11）；`tests/test_status_offsets.py` 133 → **155**（第 3e 段 +22）；`tests/test_kernel_struct_accessor.py` 179 → **181**（`EXPECT_METHODS` 53 → 54）；`tests/test_sample_struct_groups.py` 204 → **206**；`tests/test_1337_simulator.py` 期望串带 `samplegroups=0/27` |
| 文档 | `PROTOCOL.md` §1.3：`status` / `version` 行、对照表第 6 列、`--profile` 说明段补第 36 轮段 |
| 回归 | 15/15 全绿（见 §四） |

### 两侧字符串对照（同一行输出）

| 侧 | 整个 status 后缀 |
|---|---|
| C++（`AcqViewCntrlr::ServerGetOffsetStatus`） | `offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27` |
| sim（`offset_status_line("15")`） | `offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27` |
| sim（`offset_status_line("17")`） | `offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27` |
| 完整 status 行（sim，默认档） | `exploited offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27` |
| 完整 version 行（sim，默认档） | `2.6.1 offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27` |

---

## 二、改动明细

### 2.1 `include/kernel/KernelStructAccessor.h`（+4）

在 `SampleGroupResolved` 之后插：

```cpp
    // 该结构组在 80 表里已命中（SampleFieldFound）的项数；未知组名 / off_ == nullptr → 0
    int SampleGroupResolved(const char* struct_name) const;
    // 第 36 轮：27 组里「至少有一项命中」的组数（0..27）。
    //   AcqViewCntrlr 的 status / version 以 `samplegroups=<n>/27` 暴露该值。
    //   off_ == nullptr / 无命中的组不计数 → 0。
    int SampleGroupResolvedCount() const;
```

### 2.2 `src/kernel/KernelStructAccessor.cpp`（+23）

插在 `SampleGroupResolved` 之后、`ReadSampleGroupU64` 之前：

```cpp
// 第 36 轮：27 组里「至少有一项命中（SampleFieldFound）」的组数（0..27）
//   口径与 SampleGroupResolved 一致：逐组走 SampleStructGroupAt(i) 的 indices，
//   组内任一 idx 命中即计 1 组；off_ == nullptr → 0。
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
            if (idx >= 0 && idx < 80 && off_->SampleFieldFound(idx)) {
                hit = true;
                break;
            }
        }
        if (hit) n++;
    }
    return n;
}
```

要点：

- **按组去重**：同组多命中只计 1 次（`break`）；`SampleGroupResolved(name)` 返回的是「项数」，本函数返回「组数」——口径不同，注释已写清。
- **不碰 `memory_`**：只用 `off_` 的 `SampleFieldFound`，`KernelStructAccessor(nullptr, offsets.get())` 可算（`RefreshOffsetSummary` 的用法）。
- **越界守卫**：`idx >= 0 && idx < 80` 与 `SampleGroupResolved` 内联写法一致（`SampleFieldFound` 自己也会守 idx，双保险）。
- 依赖 `SampleStructGroups.h` 的 `SampleStructGroupCount()` / `SampleStructGroupAt(i)`（第 25 轮既有，`KernelStructAccessor.cpp` 已 include）。

### 2.3 `include/server/AcqViewCntrlr.h`（+4）

接在 `runtimeResolve` 属性之后：

```objc
// 第 36 轮：27 个样本结构分组（SampleStructGroups）里「至少有一项命中」的组数，
// 由 kernel::KernelStructAccessor::SampleGroupResolvedCount() 取回，
// 在 status / version 输出里以 `samplegroups=<resolved>/27` 暴露给训练端。
@property (nonatomic, assign) NSInteger sampleGroupResolved;
```

### 2.4 `src/server/AcqViewCntrlr.mm`（+17 / −4）

`Sploit` 的 `if (offsets)` 块（:206 附近）：

```cpp
        // 第 22 轮：拿到偏移表后刷新「已解析偏移项数」（status / version 的 offsets= 后缀）
        // 第 24 轮：同时刷新 80 项样本偏移命中数（sample= 段）
        // 第 27 轮：同时刷新 RequiresRuntimeResolve（runtime=<0|1> 段）
        // 第 36 轮：同时刷新 27 个样本结构分组的命中组数（samplegroups=<n>/27 段）
        if (offsets) {
            kernel::KernelStructAccessor acc(km.get(), offsets.get());
            self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
            self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();
            self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;
            self.sampleGroupResolved = (NSInteger)acc.SampleGroupResolvedCount();
            NSLog(@"Offset summary: %@", [self ServerGetOffsetStatus]);
        }
```

`ServerGetOffsetStatus`：

```objc
// 第 36 轮：追加 samplegroups=<resolved>/27（27 个样本结构分组里「至少一项命中」的组数）
// samplegroups 总组数恒 27（SampleStructGroups 的 SampleStructGroupCount）：
//   groups = kernel::KernelStructAccessor::SampleGroupResolvedCount()
- (NSString*)ServerGetOffsetStatus {
    return [NSString stringWithFormat:@"offsets=%ld/%d sample=%ld/80 runtime=%ld samplegroups=%ld/27",
            (long)self.usableOffsetFields,
            kernel::KernelStructAccessor::TotalFieldCount(),
            (long)self.sampleOffsetHits,
            (long)self.runtimeResolve,
            (long)self.sampleGroupResolved];
}
```

`RefreshOffsetSummary`：

```objc
    if (!offsets) {
        self.usableOffsetFields = 0;
        self.sampleOffsetHits = 0;
        self.runtimeResolve = 0;
        self.sampleGroupResolved = 0;
        return;
    }
    kernel::KernelStructAccessor acc(nullptr, offsets.get());
    self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
    self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();
    self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;
    self.sampleGroupResolved = (NSInteger)acc.SampleGroupResolvedCount();
```

### 2.5 `sim/linux_simulator.py`（+19 / −12）

常量区（`SAMPLE_OFFSET_TOTAL = 80` 之后）：

```python
# 第 36 轮：27 个样本结构分组（SampleStructGroups）里命中的组数 / 总组数
#   对应 kernel::KernelStructAccessor::SampleGroupResolvedCount() / SampleStructGroupCount()
SAMPLE_GROUPS_RESOLVED = 0
SAMPLE_GROUPS_TOTAL = 27
```

profile 表（5 元组 → 6 元组）：

```python
# 第 36 轮：第 6 项 = samplegroups 的命中组数（两档都没有样本 off_* 落盘 → 恒 0/27）
# 每项 = (usable, total, sample_hits, sample_total, runtime, sample_groups_resolved)
OFFSET_PROFILE_TABLE = {}
for _v in ("11", "12", "13", "14", "15", "16"):
    OFFSET_PROFILE_TABLE[_v] = (19, 19, 0, 80, 0, 0)
for _v in ("17", "18", "26"):
    OFFSET_PROFILE_TABLE[_v] = (0, 19, 0, 80, 1, 0)
```

`offset_status_line`：

```python
def offset_status_line(profile=None):
    u, t, sh, st, rt, sg = offset_profile_values(profile)
    return "offsets=%d/%d sample=%d/%d runtime=%d samplegroups=%d/%d" % (
        u, t, sh, st, rt, sg, SAMPLE_GROUPS_TOTAL)
```

`selftest`：

```python
    # 第 36 轮：四段（offsets / sample / runtime / samplegroups）共 4 个 "="
    add("status", off_line.count("=") == 4 and off_line.endswith(("runtime=0 samplegroups=0/27",
                                                                 "runtime=1 samplegroups=0/27")),
        "exploited " + off_line)
    add("version", off_line.count("=") == 4, AGENT_VERSION + " " + off_line)
```

### 2.6 `tests/status_offsets_test.cpp`（+50 / −16；40 → **51 断言**）

- `TestOffsetProvider` 加 `bool found[80] = {false};` + `bool SampleFieldFound(int idx) const override { return idx >= 0 && idx < 80 && found[idx]; }`（第 36 轮样本命中用；此前只覆盖 `SampleOverrideCount`）。
- `OffsetStatusLine(usable, sample_hits, runtime, sample_groups = 0)`：格式串改成
  `"offsets=%d/%d sample=%d/80 runtime=%d samplegroups=%d/%d"`（第 4 参默认 0，旧 10 处断言只补尾部 ` samplegroups=0/27`）。
- 新增第 9 段（第 36 轮，11 条）：

| # | 断言 | 验证什么 |
|---|---|---|
| 1 | `SampleGroupResolvedCount() == 0` | 无命中 → 0 |
| 2 | `KernelStructAccessor(nullptr, nullptr).SampleGroupResolvedCount() == 0` | `off_ == nullptr` 不崩 |
| 3 | 只 `found[13]`（proc 组）→ `1` | 单组命中 |
| 4 | 再 `found[42]`（proc_ro 组）→ `2` | 跨组累加 |
| 5 | 再 `found[12]`（仍在 proc 组）→ 仍 `2` | **按组去重** |
| 6 | 80 项全命中 → `27` | 27 组全覆盖 |
| 7–9 | `off.zero = true`（19 项全 0）+ `found[0]` → `UsableFieldCount() == 0` 且组数 == 1 | 与 `usable` 互相独立 |
| 10 | 清 `found` → `0` | 可反复 |
| 11 | `OffsetStatusLine(19, 0, 0, 5)` == `…samplegroups=5/27`；`OffsetStatusLine(0, 80, 1, 27)` == `offsets=0/19 sample=80/80 runtime=1 samplegroups=27/27` | 整串格式 |

### 2.7 `tests/test_status_offsets.py`（+68 / −6；133 → **155 断言**）

- 旧串同步：`@"offsets=%ld/%d sample=%ld/80 runtime=%ld"` → 带 ` samplegroups=%ld/27`（2 处）；
  `@"…runtime=%d" % (` → `…samplegroups=%d/%d" % (`；`u, t, sh, st, rt = …` → `u, t, sh, st, rt, sg = …`；
  `OFFSET_PROFILE_TABLE[_v] = (19, 19, 0, 80, 0)` → `(19, 19, 0, 80, 0, 0)`（两档同改）；
  simtest 的 4 条期望串 → 带 ` samplegroups=0/27`。
- 新增 `3e` 段（第 36 轮，22 条）：`SAMPLE_GROUPS_TOTAL = 27`、`SAMPLE_GROUPS_RESOLVED = 0`、
  `property (nonatomic, assign) NSInteger sampleGroupResolved;`、
  `self.sampleGroupResolved = (NSInteger)acc.SampleGroupResolvedCount();`（`mm.count == 2`，Sploit + Refresh 各一处）、
  `self.sampleGroupResolved = 0;`（空偏移分支）、`samplegroups=%ld/27"` in `ServerGetOffsetStatus` 方法体、
  `(long)self.sampleGroupResolved`、`int SampleGroupResolvedCount() const;` in 头、实现 in cpp、
  `SampleStructGroupCount()` / `SampleStructGroupAt(` 被用到、`EXPECT_METHODS` 同步、
  新格式串 in sim、`samplegroups=0/27` in sim、`off_line.count("=") == 4` in sim、
  `samplegroups=<resolved>/27` in PROTOCOL（`count >= 2`）、simtest 4 条期望串、
  `SampleGroupResolvedCount` in `status_offsets_test.cpp`。

### 2.8 `tests/test_kernel_struct_accessor.py`（+3 / −1；179 → **181 断言**）

- `EXPECT_METHODS` 加 `"SampleGroupResolvedCount"`（第 36 轮注释），`len(EXPECT_METHODS) == 53` → **54**。

### 2.9 `tests/test_sample_struct_groups.py`（+2；204 → **206 断言**）

- `EXPECT_ACC_METHODS` 尾部加 `"SampleGroupResolvedCount"`（第 36 轮）。

### 2.10 `tests/test_1337_simulator.py`（+7 / −7）

7 处整串期望补 ` samplegroups=0/27`：`status` / `version` / `profile.line15` / `profile.line17` /
`profile.line26` / `profile17.status` / `profile17.version`。

### 2.11 `PROTOCOL.md`（+21 / −7）

- §1.3 `status` / `version` 两行：数据列尾补 `+ 空格 + `samplegroups=<resolved>/27``，说明列尾补「样本结构分组命中组数」。
- 对照表改「后缀四段」并加第 6 列 `samplegroups=<resolved>/27`：11–16 档 `0/27`、17/18/26 档 `0/27`。
- `--profile` 说明段：两行示例整串带 `samplegroups=0/27`；新增第 36 轮说明段（27 组 = `SampleStructGroups` 的
  thread / proc / proc_ro / ucred / task / … / label；`samplegroups` 取 `SampleGroupResolvedCount()`；
  `OFFSET_PROFILE_TABLE` 5 元组 → 6 元组）。

---

## 三、判读命令

```bash
# 1. sim 侧整串（不起进程）
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L; \
print(L.offset_status_line(None)); print(L.offset_status_line('17.4')); print(L.offset_profile_values('15'))"
# → offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27
# → offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27
# → (19, 19, 0, 80, 0, 0)

# 2. sim selftest 端到端
python3 sim/linux_simulator.py selftest --root .slb-scratch/simtest/ios 2>&1 | tail -5
# → OK  status / OK  version（detail 带 samplegroups=0/27）

# 3. C++ 单测（第 9 段 11 条断言）
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/status_offsets_test.cpp \
  src/kernel/KernelStructAccessor.cpp src/kernel/SampleStructGroups.cpp \
  src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
  src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
  -ldl -o .slb-scratch/status_offsets_test && .slb-scratch/status_offsets_test
# → [status_offsets_test] checks=51 fails=0

# 4. 四个相关测试
python3 tests/test_status_offsets.py | tail -2       # → checks=155 fails=0
python3 tests/test_1337_simulator.py | tail -1       # → RESULT: PASS
python3 tests/test_kernel_struct_accessor.py | tail -1  # → checks=181 fails=0
python3 tests/test_sample_struct_groups.py | tail -1    # → checks=206 fails=0

# 5. 两组反向守卫（按组去重 + 与 usable 独立）的 C++ 断言位置
grep -n "SampleGroupResolvedCount" tests/status_offsets_test.cpp
```

判读依据：`offset_status_line` 两个 profile 的整串均以 `samplegroups=0/27` 收尾；
C++ `checks=51 fails=0`（含 `found[13]` → 1、`found[42]` → 2、`found[12]` → 仍 2 的按组去重断言）；
Python `checks=155 fails=0`。

---

## 四、全量回归（15/15 全绿）

| 测试脚本 | 结果 |
|---|---|
| `tests/test_1337_simulator.py` | PASS（7 处整串期望带 `samplegroups=0/27`） |
| `tests/test_admin_api_parity.py` | 146/146 |
| `tests/test_docs_build_protocol.py` | 78 |
| `tests/test_docs_consistency.py` | 69 |
| `tests/test_globals_behavior.py` | 98（C++ 251） |
| `tests/test_kernel_struct_accessor.py` | C++ 198 + **181**（原 179，+2） |
| `tests/test_keychain_parser.py` | OK |
| `tests/test_sample_offsets.py` | 118（C++ 293） |
| `tests/test_sample_struct_groups.py` | **206**（原 204，+2） |
| `tests/test_sample_wiring.py` | 57（C++ 120） |
| `tests/test_securityd_path.py` | 80（C++ 135） |
| `tests/test_status_offsets.py` | C++ **51**（原 40，+11）+ **155**（原 133，+22） |
| `tests/test_ucred_stealer_accessor.py` | C++ 89 + 128 |
| `tests/test_version_coverage.py` | 20 |
| `tests/test_xpf_useroffset.py` | 68 |

---

## 五、踩坑

1. **`OFFSET_PROFILE_TABLE` 是 6 元组后，旧断言 `"OFFSET_PROFILE_TABLE[_v] = (19, 19, 0, 80, 0)" in sim` 会失效**：
   必须同步改 `test_status_offsets.py` 的两条（加第 6 项 `, 0`），否则 3b 段红。本轮已改，并把 msg 写成 `(19, 19, 0, 80, 0, 0)`。
2. **`offset_status_line` 的格式串跨两行**：`"…" % (` 换行后是 `u, t, sh, st, rt, sg, SAMPLE_GROUPS_TOTAL)`，
   所以整串断言要拆成两段 `and`：`'"…" % (' in sim and "u, t, sh, st, rt, sg, SAMPLE_GROUPS_TOTAL)" in sim`。
3. **`ServerGetOffsetStatus` 的断言串不能写 `%@ samplegroups=%ld/27"`**：方法是 `stringWithFormat:` 里单一格式串，
   前面不是 `%@`（`%@` 只在 status/version 分发处拼接）；写成 `'samplegroups=%ld/27"' in od` 才对（本轮第一次写成 `%@` 红了）。
4. **`SampleGroupResolvedCount` 是「组数」不是「项数」**：`SampleGroupResolved(name)` 返回组内命中项数；
   新函数按组 `break` 去重。C++ 第 9 段专门用 `found[13]`（proc）+`found[42]`（proc_ro）→ 2、再 `found[12]`（proc）→ 仍 2 钉住。
5. **`test_status_offsets.py` 里没有 `acc_h` / `acc_cpp` / `acc_test_py` 变量**：本轮第一次直接引用 → NameError；
   改成内联 `read("include/kernel/KernelStructAccessor.h")` 等（该文件的 `read(p)` 是模块级函数）。
6. **C++ `status_offsets_test.cpp` 的 `TestOffsetProvider` 原来没实现 `SampleFieldFound`**（默认 false）：
   新段要测组数，必须先加 `found[80]` 数组 + override，否则所有组数恒 0（除 0→0 的断言外全红）。
7. **`OffsetStatusLine` 加第 4 参默认 0**：旧 10 处调用不用改，但断言串要补 ` samplegroups=0/27`（8+2 处）——
   忘了补旧串会因整串比对失败而红。
8. **`selftest` 的 `off_line.count("=") == 3` 要改 4**：`samplegroups=` 是第 4 个 `=`；同时 `endswith` 元组改成
   `("runtime=0 samplegroups=0/27", "runtime=1 samplegroups=0/27")`。
9. **`EXPECT_METHODS` 是精确集合对拍**（`impl == set(EXPECT_METHODS)`）：新增 `.cpp` 方法必须同步加入表，
   并改 `len(EXPECT_METHODS) == 53` → `54`，否则两边都红。

---

## 六、后续（下一轮候选）

1. **`AcqViewCntrlr` 两处重复赋值抽函数**（第 34 轮 §六 第 1 项，仍待做）：`RefreshOffsetSummary` 与 `Sploit` 的
   `if (offsets)` 块里 `sampleOffsetHits` / `runtimeResolve` / `sampleGroupResolved` 赋值各出现 2 次
   （`test_status_offsets.py` 有 `count == 2` 对拍），可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`。
2. **`ReadSampleGroupU32` 与 `ReadSampleGroupU64` 的共享骨架**：可抽模板 `ReadSampleGroupImpl<T>`。
3. **`metadata` 的 `udid` / `serial` 随 `--profile` 联动**（第 34 轮 §六 第 5 项）：目前仍恒
   `00008101-001A2B3C4D5E6F70` / `F2LZX0ABCDEF`，若要做多设备对拍可加一张 udid/serial 表。
4. **`Steal` 里 `BackupLabel` 联动**（第 35 轮 §六 第 5 项）：现在只管「清」，若要「可恢复」可在 `Steal` 开开关时顺手 `BackupLabel`。
5. **`samplegroups` 的「全组解析」口径对比**：现在是「至少一项命中 → 计 1 组」；可再加 `SampleGroupFullyResolvedCount()`
   （组内全部 idx 命中才计 1）做对照，看 80 项样本落盘后两组数差多少。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/KernelStructAccessor.h` | +4（`SampleGroupResolvedCount()` 声明 + 第 36 轮注释） |
| `src/kernel/KernelStructAccessor.cpp` | +23（`SampleGroupResolvedCount()` 实现：按组去重、`off_ == nullptr` → 0） |
| `include/server/AcqViewCntrlr.h` | +4（`sampleGroupResolved` 属性 + 第 36 轮注释） |
| `src/server/AcqViewCntrlr.mm` | +17 / −4（格式串加 `samplegroups=%ld/27`；`Sploit` + `RefreshOffsetSummary` 各一处赋值；空偏移分支置 0） |
| `sim/linux_simulator.py` | +19 / −12（`SAMPLE_GROUPS_*` 常量；profile 表 6 元组；`offset_status_line` 第 4 段；`selftest` `=` 计数 4） |
| `tests/status_offsets_test.cpp` | +50 / −16（`found[80]` + `SampleFieldFound`；`OffsetStatusLine` 第 4 参；第 9 段 11 条；40 → **51**） |
| `tests/test_status_offsets.py` | +68 / −6（旧串同步 + `3e` 段 22 条；133 → **155**） |
| `tests/test_kernel_struct_accessor.py` | +3 / −1（`EXPECT_METHODS` 53 → **54**；179 → **181**） |
| `tests/test_sample_struct_groups.py` | +2（`EXPECT_ACC_METHODS` 加名；204 → **206**） |
| `tests/test_1337_simulator.py` | +7 / −7（7 处整串期望带 `samplegroups=0/27`） |
| `PROTOCOL.md` | +21 / −7（`status` / `version` 行；对照表第 6 列；`--profile` 段第 36 轮说明） |
| `reports/round36_samplegroups.md` | 新增（本文件） |
