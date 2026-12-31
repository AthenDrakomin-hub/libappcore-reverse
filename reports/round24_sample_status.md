# 第 24 轮：`status` / `version` 追加 `sample=<命中数>/80`

> 承接：第 23 轮报告 `reports/round23_ucred_setters.md` §六 第 1 项
> ——「`ServerGetOffsetStatus` 再带 `sample=<命中数>/80`（`IOffsetProvider::SampleOverrideCount()`），
> 把 80 项样本偏移的命中数也一起暴露给训练端（紧接第 22 轮的 `offsets=<usable>/19`）」。
> 本轮让 `AcqViewCntrlr` 再缓存 `IOffsetProvider::SampleOverrideCount()`（80 项 `off_*` 样本偏移里命中项数），
> 并在 `status` / `version` 返回文本尾部以 `sample=<hits>/80` 暴露；
> 设备端（`src/server/AcqViewCntrlr.mm`）与 Linux 模拟器（`sim/linux_simulator.py`）输出对齐，
> 第 22 轮的 `offsets=<usable>/19` 与更早的 `exploited` / `2.6.1` 前缀原样保留（只追加新后缀）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 输出格式 | `status` → `exploited offsets=19/19 sample=0/80`；`version` → `2.6.1 offsets=19/19 sample=0/80`（模拟器） |
| 格式串 | `@"offsets=%ld/%d sample=%ld/80"`，三参 `(long)self.usableOffsetFields`、`TotalFieldCount()`、`(long)self.sampleOffsetHits` |
| 取值来源 | `kernel::KernelStructAccessor::SampleOffsetCount()` → 内联 `off_ ? off_->SampleOverrideCount() : 0` |
| 缓存位置 | `AcqViewCntrlr_.sampleOffsetHits`（`NSInteger`，默认 0；`@property` 声明于 `include/server/AcqViewCntrlr.h`） |
| 刷新时机 | `viewDidLoad` → `RefreshOffsetSummary`（一次，`acc(nullptr, offsets.get())`）；`Sploit` 拿到 `MakeOffsetProvider()` 后（再刷一次） |
| 安全用法 | `SampleOffsetCount()` 只读 `offset_` 不碰 `memory_`，与 `UsableFieldCount()` 一样可传 `nullptr` 的 `IKernelMemory*` |
| 命名常量（模拟器） | `SAMPLE_OFFSET_HITS = 0`、`SAMPLE_OFFSET_TOTAL = 80`；格式 `"offsets=%d/%d sample=%d/%d"` |
| 新增/更新测试 | `tests/status_offsets_test.cpp` 20 → **29 断言**；`tests/test_status_offsets.py` 45 → **58 断言**；`tests/test_1337_simulator.py` 两条断言同步 |
| 回归 | 全部 14 个测试脚本全绿（`test_1337_simulator` PASS / `test_docs_build_protocol` 78 / `test_docs_consistency` 69 / 其他见 §五） |

---

## 二、改动明细

### 2.1 `include/server/AcqViewCntrlr.h`（+3）

```objc
// 第 22 轮：IOffsetProvider 19 个字段偏移里已解析（非 0）的项数……
@property (nonatomic, assign) NSInteger usableOffsetFields;
// 第 24 轮：80 项样本偏移（lara.offset.off_*）里命中的项数（IOffsetProvider::SampleOverrideCount），
// 在 status / version 输出的 `sample=<hits>/80` 段暴露给训练端。
@property (nonatomic, assign) NSInteger sampleOffsetHits;
```

### 2.2 `src/server/AcqViewCntrlr.mm`（+13 / −4）

**(a) `Sploit` 拿到偏移表后同步刷新（+2 注释 + 1 赋值）**：

```objc
        // 第 22 轮：拿到偏移表后刷新「已解析偏移项数」（status / version 的 offsets= 后缀）
        // 第 24 轮：同时刷新 80 项样本偏移命中数（sample= 段）
        if (offsets) {
            kernel::KernelStructAccessor acc(km.get(), offsets.get());
            self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
            self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();   // ← 新增
            NSLog(@"Offset summary: %@", [self ServerGetOffsetStatus]);
        }
```

**(b) `ServerGetOffsetStatus` 格式串加 `sample=` 段（+6 / −3）**：

```objc
// 第 22 轮：偏移解析状态行 offsets=<usable>/19
// 第 24 轮：追加 sample=<hits>/80（80 项样本偏移里命中的项数）
// usable = IOffsetProvider 19 个字段偏移里非 0 的项数（kernel::KernelStructAccessor::UsableFieldCount）
// total  = KernelStructAccessor::TotalFieldCount()（恒 19）
// hits   = IOffsetProvider::SampleOverrideCount()（kernel::KernelStructAccessor::SampleOffsetCount）
// sample 总项数恒 80（UserOffsetStore::kSampleOffsetNames 的 80 个 off_* 键）
- (NSString*)ServerGetOffsetStatus {
    return [NSString stringWithFormat:@"offsets=%ld/%d sample=%ld/80",
            (long)self.usableOffsetFields,
            kernel::KernelStructAccessor::TotalFieldCount(),
            (long)self.sampleOffsetHits];
}
```

**(c) `RefreshOffsetSummary` 同步刷新 + 空分支置 0（+4 / −1）**：

```objc
- (void)RefreshOffsetSummary {
    std::unique_ptr<IOffsetProvider> offsets = VersionedOffsetProvider::MakeOffsetProvider();
    if (!offsets) {
        self.usableOffsetFields = 0;
        self.sampleOffsetHits = 0;          // ← 新增
        return;
    }
    kernel::KernelStructAccessor acc(nullptr, offsets.get());
    self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
    self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();   // ← 新增
}
```

全文件 `self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();` 出现 **2 次**（`Sploit` + `RefreshOffsetSummary`），
由 `tests/test_status_offsets.py` 以 `mm.count(...) == 2` 对拍。

### 2.3 `sim/linux_simulator.py`（+11 / −2）

```python
AGENT_VERSION = "2.6.1"
# 第 22 轮：status / version 输出后缀 offsets=<usable>/<total>
# 第 24 轮：追加 sample=<hits>/80（80 项样本偏移命中数）
# 对应 kernel::KernelStructAccessor::UsableFieldCount() / TotalFieldCount() / SampleOffsetCount()
# 模拟器按 iOS 15 硬编码表：19 个字段偏移全部非 0；无样本 off_* 落盘 → 命中 0
OFFSET_FIELDS_USABLE = 19
OFFSET_FIELDS_TOTAL = 19
SAMPLE_OFFSET_HITS = 0
SAMPLE_OFFSET_TOTAL = 80


def offset_status_line():
    return "offsets=%d/%d sample=%d/%d" % (
        OFFSET_FIELDS_USABLE, OFFSET_FIELDS_TOTAL,
        SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL)
```

`_handle` 里的两处拼接口径不动：`("exploited " + offset_status_line()).encode()` /
`(AGENT_VERSION + " " + offset_status_line()).encode()`。

### 2.4 `PROTOCOL.md` §1.3（+2 / −2）

```diff
- | `status` | 无 | 纯文本 (`exploited` / `not_exploited`) + 空格 + `offsets=<usable>/19` | 设备状态 + 已解析偏移项数 |
- | `version` | 无 | 纯文本 (`2.6.1`) + 空格 + `offsets=<usable>/19` | Agent 版本 + 已解析偏移项数 |
+ | `status` | 无 | 纯文本 (`exploited` / `not_exploited`) + 空格 + `offsets=<usable>/19` + 空格 + `sample=<hits>/80` | 设备状态 + 已解析偏移项数 |
+ | `version` | 无 | 纯文本 (`2.6.1`) + 空格 + `offsets=<usable>/19` + 空格 + `sample=<hits>/80` | Agent 版本 + 已解析偏移项数 |
```

（`sample=<hits>/80` 在 PROTOCOL 中出现 2 次，`tests/test_status_offsets.py` 以 `count >= 2` 对拍。）

---

## 三、测试明细

### 3.1 `tests/status_offsets_test.cpp`（20 → 29 断言）

- `TestOffsetProvider` 新增字段 `int sample_hits = 0;` + override `int SampleOverrideCount() const override { return sample_hits; }`。
- 格式化函数改签名：`OffsetStatusLine(int usable, int sample_hits)`，`snprintf(buf, 96, "offsets=%d/%d sample=%d/80", usable, TotalFieldCount(), sample_hits)`。
- 第 2–6 段的期望串全部加 ` sample=0/80`（`offsets=19/19 sample=0/80`、`offsets=0/19 sample=0/80`、`offsets=17/19 sample=0/80`、`offsets=16/19 sample=0/80`、`offsets=14/19` 段保持）。
- 新增第 7 段（+9 断言）：
  - 透传 0 / 5 / 80，`km == nullptr` 也能取到；
  - `OffsetStatusLine(19, 5) == "offsets=19/19 sample=5/80"`、`OffsetStatusLine(19, 80) == "offsets=19/19 sample=80/80"`；
  - `KernelStructAccessor(nullptr, nullptr).SampleOffsetCount() == 0`（不崩）；
  - 非空 `km` 结果一致（`memory_` 不参与）；
  - `off.zero = true`（19 项抹 0）时 `SampleOffsetCount() == 7` 不变 —— 证明 `sample` 段与 19 项解析状态互相独立。

### 3.2 `tests/test_status_offsets.py`（45 → 58 断言）

- docstring 改「第 22 / 24 轮」，标题含 `sample=<hits>/80`。
- `AcqViewCntrlr.h`：断言 `property (nonatomic, assign) NSInteger sampleOffsetHits;` 与「第 24 轮」注释。
- `AcqViewCntrlr.mm`：
  - `self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();` 存在；
  - 计数 `== 2`（`Sploit` + `RefreshOffsetSummary`）；
  - `ServerGetOffsetStatus` 方法体含 `@"offsets=%ld/%d sample=%ld/80"` 与 `(long)self.sampleOffsetHits`；
  - `RefreshOffsetSummary` 含 `self.sampleOffsetHits = 0;` 与 `acc.SampleOffsetCount()`。
- `sim/linux_simulator.py`：`SAMPLE_OFFSET_HITS = 0`、`SAMPLE_OFFSET_TOTAL = 80`、格式串与四项实参。
- `tests/test_1337_simulator.py`：两条完整串断言。
- `PROTOCOL.md`：`sample=<hits>/80` 出现 `>= 2` 次。
- C++ 单测：含 `SampleOverrideCount` 与 `sample=` 字样；并实际编译运行 `.slb-scratch/status_offsets_test`，断言 `checks=29 fails=0`。

### 3.3 `tests/test_1337_simulator.py`

```diff
- r = send_cmd(port, "status").decode()
- check("status", r == "exploited offsets=19/19", r)
+ r == "exploited offsets=19/19 sample=0/80"

- check("version", r == "2.6.1 offsets=19/19", r)
+ r == "2.6.1 offsets=19/19 sample=0/80"
```

---

## 四、判读（怎么知道成功）

```bash
python3 tests/test_status_offsets.py
# [status_offsets_test] checks=29 fails=0        ← C++ 断言 29 条
# [test_status_offsets] checks=58 fails=0        ← Python 断言 58 条

python3 tests/test_1337_simulator.py
# status / version 回包与 "$STATUS_OFFSETS" 一致 → RESULT: PASS

grep -c "sample=<hits>/80" PROTOCOL.md          # → 2
grep -c "self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();" src/server/AcqViewCntrlr.mm   # → 2
grep -n 'sample=%ld/80' src/server/AcqViewCntrlr.mm   # → 1 行（ServerGetOffsetStatus 格式串）
```

---

## 五、全量回归（第 24 轮收尾时实测）

```
test_1337_simulator.py          PASS
test_admin_api_parity.py        146/146
test_docs_build_protocol.py     78
test_docs_consistency.py        69
test_globals_behavior.py        251 (C++) + 98
test_kernel_struct_accessor.py  179 (C++) + 153
test_keychain_parser.py         OK (11 tests)
test_sample_offsets.py          293 (C++) + 118
test_sample_wiring.py           120 (C++) + 57
test_securityd_path.py          135 (C++) + 80
test_status_offsets.py          29 (C++) + 58   ← 本轮 +9 / +13
test_ucred_stealer_accessor.py  48 (C++) + 72
test_version_coverage.py        72 (C++) + 20
test_xpf_useroffset.py          151 (C++) + 68
```

---

## 六、踩坑

1. `ServerGetOffsetStatus` 的格式串改成 `@"offsets=%ld/%d sample=%ld/80"` 后，
   `tests/test_status_offsets.py` 里旧断言 `'@"offsets=%ld/%d"' in od` 仍在改前是绿、改后需要同步成新整串，
   否则 `in` 匹配不到（新串偏移在 `offsets=%ld/%d` 上确实包含前缀，但精确断言要换整串并补 `(long)self.sampleOffsetHits`）。
2. 模拟器 `offset_status_line()` 有四处实参（`OFFSET_FIELDS_USABLE, OFFSET_FIELDS_TOTAL, SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL`），
   Python 测试用两条 `in` 断言拼接校验（`"OFFSET_FIELDS_USABLE, OFFSET_FIELDS_TOTAL," in sim` 与 `"SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL)" in sim`），
   因为必须跨行（格式串用了换行续行）。
3. `sample=` 段与 19 项 `offsets=` 段**语义独立**：`TestOffsetProvider.zero = true` 时 `UsableFieldCount()==0`，
   但 `SampleOverrideCount()` 仍返回 `sample_hits`（C++ 第 7 段专门断言 `Off.zero=true` 时 `== 7`），
   不要写「sample 命中数 ∝ offsets 非零数」的假设。
4. `SampleOffsetCount()` 定义在头文件内联（`return off_ ? off_->SampleOverrideCount() : 0;`），
   所以 `KernelStructAccessor(nullptr, nullptr)` 行为已由第 20 轮头文件守卫覆盖，本轮无需动 `.cpp`。

---

## 七、后续（下一轮候选）

1. 80 项里其余 68 项（`off_inpcb_*` / `off_socket_*` / `off_vnode_*` / `off_mount_*` 等）
   按结构分组补 `KernelStructAccessor` 组访问器（把样本 `off_*` 键真正接到读写路径上，而不只是计数）；
2. `KernelStructAccessor` 的 setter 族仍缺批量写（如 label 两个 perpolicy 指针 `SetLabelSandbox/SetLabelAMFI`）；
3. `status` / `version` 输出可再带 `runtime=<bool>`（`IOffsetProvider::RequiresRuntimeResolve()`），
   把「当前设备走的是硬编码表还是 RuntimeXpf 占位表」也暴露给训练端；
4. `tests/test_docs_consistency.py` 可把 PROTOCOL 的 `sample=<hits>/80` 与 README 的版本表做双向一致性断言。

---

## 八、改动文件

| 文件 | 变更 |
|---|---|
| `include/server/AcqViewCntrlr.h` | +3（`sampleOffsetHits` 属性 + 第 24 轮注释） |
| `src/server/AcqViewCntrlr.mm` | +13 / −4（`ServerGetOffsetStatus` 格式串 + `Sploit` / `RefreshOffsetSummary` 两处赋值 + 空分支置 0） |
| `sim/linux_simulator.py` | +11 / −2（`SAMPLE_OFFSET_HITS/TOTAL` + `offset_status_line()` 四项） |
| `PROTOCOL.md` | +2 / −2（§1.3 `status` / `version` 返回数据加 `sample=<hits>/80`） |
| `tests/status_offsets_test.cpp` | +29 / −10（20 → 29 断言） |
| `tests/test_status_offsets.py` | +25 / −6（45 → 58 断言） |
| `tests/test_1337_simulator.py` | +2 / −2（两条整串断言） |
| `reports/round24_sample_status.md` | 新增（本文件） |
