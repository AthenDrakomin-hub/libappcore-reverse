# 第 39 轮：`AcqViewCntrlr` 偏移计数 4 项赋值收口到 `ApplyOffsetCountersFromAccessor:`

> 承接：第 38 轮报告 `reports/round38_sim_devicename.md` §七 第 1 项
> ——「`AcqViewCntrlr` 两处重复赋值抽函数：`RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块里
> `usableOffsetFields` / `sampleOffsetHits` / `runtimeResolve` / `sampleGroupResolved` 赋值各出现 2 次
> （有 `count == 2` 对拍），可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`」。
> 本轮把 4 项赋值收口到类扩展方法 `- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc;`，
> 两处调用点改成一行 `[self ApplyOffsetCountersFromAccessor:&acc];`；**协议输出不变**（`status` / `version`
> 四段后缀字段与格式串原样），属于内部重构 + 测试对拍口径修正。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新增 | `AcqViewCntrlr.mm` 类扩展 `@interface AcqViewCntrlr_ ()` + 方法 `- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc;` |
| 收口 | 4 项赋值（`usableOffsetFields` / `sampleOffsetHits` / `runtimeResolve` / `sampleGroupResolved`）全文件仅 1 处（新方法内），原来是 2 处 |
| 调用点 | `Sploit`（`if (offsets)` 块）与 `RefreshOffsetSummary` 各一行 `[self ApplyOffsetCountersFromAccessor:&acc];`（`count == 2` 对拍） |
| 指针化 | 参数用 `kernel::KernelStructAccessor*`（ObjC 方法参数传 C++ 引用在 .mm 可行但跨语言风险高），方法内改 `acc->UsableFieldCount()` 等；加 `if (!acc) return;` 空指针保护 |
| 空偏移分支 | `RefreshOffsetSummary` 的 `offsets == nullptr` 时 4 个属性置 0 的 4 行原样保留 |
| 行为 | **零变化**：`status` 仍 `offsets=%ld/%d sample=%ld/80 runtime=%ld samplegroups=%ld/27`，取值字段一致 |
| 测试 | `tests/test_status_offsets.py` 186 → **202 断言**（+16；含 `func_body` 正则放宽 + 新 3h 段 + count 2→1 改写） |
| 文档 | `PROTOCOL.md` §1.3 第 38 轮段后补第 39 轮「实现收口，不改协议输出」说明 |
| 回归 | 15/15 全绿（见 §五） |

### 改动前后对照

`Sploit`（改前）：
```objc
        if (offsets) {
            kernel::KernelStructAccessor acc(km.get(), offsets.get());
            self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
            self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();
            self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;
            self.sampleGroupResolved = (NSInteger)acc.SampleGroupResolvedCount();
            NSLog(@"Offset summary: %@", [self ServerGetOffsetStatus]);
        }
```
`Sploit`（改后）：
```objc
        if (offsets) {
            kernel::KernelStructAccessor acc(km.get(), offsets.get());
            [self ApplyOffsetCountersFromAccessor:&acc];
            NSLog(@"Offset summary: %@", [self ServerGetOffsetStatus]);
        }
```
`RefreshOffsetSummary`（改前）：
```objc
    kernel::KernelStructAccessor acc(nullptr, offsets.get());
    self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
    self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();
    self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;
    self.sampleGroupResolved = (NSInteger)acc.SampleGroupResolvedCount();
```
`RefreshOffsetSummary`（改后）：
```objc
    kernel::KernelStructAccessor acc(nullptr, offsets.get());
    [self ApplyOffsetCountersFromAccessor:&acc];
```

---

## 二、代码改动

### 2.1 `src/server/AcqViewCntrlr.mm`

`@implementation AcqViewCntrlr_` 之后立刻插入类扩展（`kernel` 命名空间在该文件顶部 `using namespace kernel;` 已生效）：

```objc
// 第 39 轮：类扩展 —— 把偏移计数的 4 项赋值收口到一处
//   Sploit 与 RefreshOffsetSummary 原先各写一份同样的 4 行赋值（usableOffsetFields / sampleOffsetHits /
//   runtimeResolve / sampleGroupResolved），轮次递增时每加一个字段都要改两处；
//   本轮抽成 ApplyOffsetCountersFromAccessor:，两处改为一行调用。
@interface AcqViewCntrlr_ ()
- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc;
@end
```

新方法体（放在 `RefreshOffsetSummary` 之后、`ServerIsCmdSupported:` 之前）：

```objc
// 第 39 轮：偏移计数 4 项赋值的唯一收口点（Sploit 与 RefreshOffsetSummary 共用）
//   acc 只读 offset_（UsableFieldCount / SampleOffsetCount / RequiresRuntimeResolve /
//   SampleGroupResolvedCount 都不碰 memory_），传 nullptr 的 IKernelMemory* 也安全。
- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc {
    if (!acc) return;
    self.usableOffsetFields = (NSInteger)acc->UsableFieldCount();
    self.sampleOffsetHits = (NSInteger)acc->SampleOffsetCount();
    self.runtimeResolve = acc->RequiresRuntimeResolve() ? 1 : 0;
    self.sampleGroupResolved = (NSInteger)acc->SampleGroupResolvedCount();
}
```

`RefreshOffsetSummary` 方法体（改后全文，空偏移分支与 `MakeOffsetProvider` 不动）：

```objc
- (void)RefreshOffsetSummary {
    std::unique_ptr<IOffsetProvider> offsets = VersionedOffsetProvider::MakeOffsetProvider();
    if (!offsets) {
        self.usableOffsetFields = 0;
        self.sampleOffsetHits = 0;
        self.runtimeResolve = 0;
        self.sampleGroupResolved = 0;
        return;
    }
    kernel::KernelStructAccessor acc(nullptr, offsets.get());
    [self ApplyOffsetCountersFromAccessor:&acc];
}
```

### 2.2 `PROTOCOL.md` §1.3

第 38 轮说明段之后新增：

```markdown
> 第 39 轮（实现收口，不改协议输出）：`status` / `version` 四段后缀的 4 项取值
> （`usableOffsetFields` / `sampleOffsetHits` / `runtimeResolve` / `sampleGroupResolved`）原先在
> `Sploit` 与 `RefreshOffsetSummary` 各写一份 4 行赋值，本轮抽成 `AcqViewCntrlr` 类扩展方法
> `- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc;`
> （`if (!acc) return;` 空指针保护；取 `acc->UsableFieldCount()` / `acc->SampleOffsetCount()` /
> `acc->RequiresRuntimeResolve() ? 1 : 0` / `acc->SampleGroupResolvedCount()`），两处改为
> `[self ApplyOffsetCountersFromAccessor:&acc];` 一行调用。输出格式串与字段语义不变。
```

---

## 三、测试改动（`tests/test_status_offsets.py`，186 → **202 断言**）

### 3.1 `func_body` 正则放宽（第 39 轮）

```python
def func_body(src, name):
    """截取 - (…)<name> { … } 的 Objective-C 方法体（按大括号配平）。

    第 39 轮：正则从 `name\\s*\\{` 放宽为 `name[^{;]*\\{` —— 这样带参数的方法
    （如 `- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc {`）
    也能按方法名前缀截到方法体（无参方法行为不变）。
    """
    m = re.search(r"-\s*\([^)]*\)\s*" + re.escape(name) + r"[^{;]*\{", src)
```
（原为 `r"\s*\{"`；带冒号方法名 `ApplyOffsetCountersFromAccessor:` 在旧正则下匹配不到。）

### 3.2 既有断言改写（`acc.` → `acc->`，`count == 2` → `count == 1`）

| 位置 | 改前 | 改后 |
|---|---|---|
| 第 22 轮 usableOffsetFields | `self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();` | `... acc->UsableFieldCount();`（全文件 1 处） |
| 第 24 轮 sampleOffsetHits | `self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();` ×2 | `... acc->SampleOffsetCount();`，`count == 1` 对拍 |
| 第 27 轮 runtimeResolve | `self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;` ×2 | `... acc->RequiresRuntimeResolve() ? 1 : 0;`，`count == 1` 对拍 |
| 第 36 轮 sampleGroupResolved | `self.sampleGroupResolved = (NSInteger)acc.SampleGroupResolvedCount();` ×2 | `... acc->SampleGroupResolvedCount();`，`count == 1` 对拍 |
| `RefreshOffsetSummary` 方法体段 | `check("acc.UsableFieldCount()" in rf)` / `check("acc.SampleOffsetCount()" in rf)` / `check("self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;" in rf)` | 换成 `check("[self ApplyOffsetCountersFromAccessor:&acc];" in rf)`；3 项取值断言移到 `acc_body` 段 |

`RefreshOffsetSummary` 段保留的断言（未动）：`VersionedOffsetProvider::MakeOffsetProvider()`、
`kernel::KernelStructAccessor acc(nullptr, offsets.get())`、`self.usableOffsetFields = 0;`、
`self.sampleOffsetHits = 0;`、`self.runtimeResolve = 0;`。

新增 `acc_body` 段（紧跟 `rf` 段）：
```python
    acc_body = func_body(mm, "ApplyOffsetCountersFromAccessor")
    check(acc_body != "", "找不到 ApplyOffsetCountersFromAccessor: 方法体（第 39 轮）")
    if acc_body:
        check("self.usableOffsetFields = (NSInteger)acc->UsableFieldCount();" in acc_body, ...)
        check("self.sampleOffsetHits = (NSInteger)acc->SampleOffsetCount();" in acc_body, ...)
        check("self.runtimeResolve = acc->RequiresRuntimeResolve() ? 1 : 0;" in acc_body, ...)
        check("self.sampleGroupResolved = (NSInteger)acc->SampleGroupResolvedCount();" in acc_body, ...)
        check("if (!acc) return;" in acc_body, "ApplyOffsetCountersFromAccessor 缺 acc 空指针保护（第 39 轮）")
```

### 3.3 新增 3h 段（第 39 轮，15 条）

```
# ---- 3h. 第 39 轮：AcqViewCntrlr 偏移计数 4 项赋值收口到 ApplyOffsetCountersFromAccessor: ----
```
- `- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc;` 类扩展声明在 mm；
- `@interface AcqViewCntrlr_ ()` 在 mm；
- `mm.count("[self ApplyOffsetCountersFromAccessor:&acc];") == 2`（`Sploit` + `RefreshOffsetSummary`）；
- 4 项赋值**各 `count == 1`**（全文件只有 1 处，均在收口方法内）；
- **反残留**：`acc.UsableFieldCount()` / `acc.SampleOffsetCount()` / `acc.RequiresRuntimeResolve()` /
  `acc.SampleGroupResolvedCount()` 四个点号写法不得再出现在 mm（应全走 `acc->`）；
- `RefreshOffsetCountersFromAccessor` 不得出现（未约定的旧函数名）；
- 注释含 `第 39 轮`。

---

## 四、判读命令

```bash
# 1. 两处调用点（应恰好 2 处）
grep -n "ApplyOffsetCountersFromAccessor" src/server/AcqViewCntrlr.mm
# → 35: - (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc;   (类扩展)
#   213:            [self ApplyOffsetCountersFromAccessor:&acc];                      (Sploit)
#   409:    [self ApplyOffsetCountersFromAccessor:&acc];                               (RefreshOffsetSummary)
#   417: - (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc {  (实现)

# 2. 4 项赋值全文件各 1 处（旧口径是 2 处）
grep -c "self.usableOffsetFields = (NSInteger)acc->UsableFieldCount();"      src/server/AcqViewCntrlr.mm  # → 1
grep -c "self.sampleOffsetHits = (NSInteger)acc->SampleOffsetCount();"       src/server/AcqViewCntrlr.mm  # → 1
grep -c "self.runtimeResolve = acc->RequiresRuntimeResolve() ? 1 : 0;"        src/server/AcqViewCntrlr.mm  # → 1
grep -c "self.sampleGroupResolved = (NSInteger)acc->SampleGroupResolvedCount();" src/server/AcqViewCntrlr.mm  # → 1

# 3. 点号旧写法已无处残留（应 0 命中）
grep -n "acc\.UsableFieldCount()\|acc\.SampleOffsetCount()\|acc\.RequiresRuntimeResolve()\|acc\.SampleGroupResolvedCount()" \
  src/server/AcqViewCntrlr.mm

# 4. 协议输出不变（格式串原样）
grep -n "offsets=%ld/%d sample=%ld/80 runtime=%ld samplegroups=%ld/27" src/server/AcqViewCntrlr.mm

# 5. 测试
python3 tests/test_status_offsets.py | tail -2        # → checks=202 fails=0
python3 tests/test_1337_simulator.py | tail -1        # → RESULT: PASS（status/version 整串断言不受影响）
```

判读依据：两处调用点 `count == 2`、4 项赋值 `count == 1`、四个 `acc.` 旧写法 `0` 命中，代码里共 3 处
`ApplyOffsetCountersFromAccessor` 出现（类扩展声明 + 2 调用点 + 1 实现 = 4 行，见上），
`test_status_offsets` 出 `checks=202 fails=0`。

---

## 五、全量回归（15/15 全绿）

| 测试脚本 | 结果 |
|---|---|
| `tests/test_1337_simulator.py` | PASS |
| `tests/test_admin_api_parity.py` | 146/146 |
| `tests/test_docs_build_protocol.py` | 78 |
| `tests/test_docs_consistency.py` | 69 |
| `tests/test_globals_behavior.py` | 98（C++ 251） |
| `tests/test_kernel_struct_accessor.py` | 181（C++ 198） |
| `tests/test_keychain_parser.py` | OK |
| `tests/test_sample_offsets.py` | 118（C++ 293） |
| `tests/test_sample_struct_groups.py` | 206（C++ 381） |
| `tests/test_sample_wiring.py` | 57（C++ 120） |
| `tests/test_securityd_path.py` | 80（C++ 135） |
| `tests/test_status_offsets.py` | C++ 51 + **202**（原 186，+16） |
| `tests/test_ucred_stealer_accessor.py` | 128（C++ 89） |
| `tests/test_version_coverage.py` | 20 |
| `tests/test_xpf_useroffset.py` | 68 |

---

## 六、踩坑

1. **`func_body` 匹配不到带冒号的 ObjC 方法名**：原正则 `name\s*\{` 要求方法名后紧接 `{`；
   `- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc {` 的名字后是 `:`。
   本轮把正则改成 `name[^{;]*\{`（不能含 `{`/`;`，只跨到签名结束的第一个 `{`），
   无参方法行为不变（`\s*` 被 `[^{;]*` 吸收）。
2. **ObjC 方法参数类型选指针不用引用**：`.mm` 里 `kernel::KernelStructAccessor&` 作为 ObjC 方法参数
   理论上 clang 支持，但类扩展里写 `kernel::KernelStructAccessor&` 还要处理命名空间可见性；
   选 `kernel::KernelStructAccessor*` + 调用点 `&acc` 最稳（`if (!acc) return;` 顺手补上）。
3. **类扩展放 `@implementation` 之后不合法**：`@interface AcqViewCntrlr_ ()` 必须在
   `@implementation AcqViewCntrlr_` **之前**（我给的是紧随 `@implementation` 行后、`#pragma mark` 前；
   ObjC 语法允许 `@interface` 在 `@implementation` 之后的同一文件里出现吗——**不允许交叉**，
   所以必须把它写在 `@implementation` 之前）。本轮实际写在 `@implementation AcqViewCntrlr_` 之上。
4. **`acc.` → `acc->` 改完得扫反残留**：测试里 4 个 `acc.xxx()` 的 in mm 断言会同时挂两处
   （断言本身 + 残留检测），逐条改成 `acc->` 后 3h 的反残留断言 `acc.UsableFieldCount() not in mm` 才成立。
5. **`count == 2` 的口径要全量替换**：3 处（sampleOffsetHits / runtimeResolve / sampleGroupResolved）
   + usableOffsetFields（原来只有 `in mm` 一条）——漏一处就红。
6. **新增断言里别写 `RefreshOffsetCountersFromAccessor not in mm` 这种自造名反检查**（容易误伤文档）：
   本轮只检查 mm，不查 PROTOCOL（PROTOCOL 里写的是正确名 `ApplyOffsetCountersFromAccessor`）。
7. **协议输出零改动是硬约束**：本轮不改 `ServerGetOffsetStatus` 格式串、不改 status/version 分发段；
   改完要跑 `test_1337_simulator.py`（整串 status/version 期望）+ `test_status_offsets.py`（格式串断言）双保险。

---

## 七、后续（下一轮候选）

1. **`ReadSampleGroupU32` 与 `ReadSampleGroupU64` 共享骨架抽模板** `ReadSampleGroupImpl<T>`
   （`KernelStructAccessor.cpp`：两个函数体目前几乎逐行相同，仅元素宽度不同）。
2. **`sim selftest` 加六字段一致性自检**（product / hardware / os_version / os_build / udid / serial / device_name 全对表）。
3. **`--profile 26` 端到端实例**：第 32 轮至今端到端 serve 只起过 `--profile 17.4` 一档，可加 26 档对拍。
4. **`device_name` 反查**：`find_profile_by_device_name` / `find_profile_by_product` 小工具函数。
5. **`ApplyOffsetCountersFromAccessor` 入头文件**：目前声明在 .mm 的类扩展里；若其它 .mm 也要用可提到 .h。
6. **`status` 附 `device=` 段**：把 `--profile` 的 `device_name` 也透到 status 后缀（需同步 sim / PROTOCOL / 测试）。
7. **`metadata` 的 `locale` / `timezone` 可选化**：当前恒 `zh_CN` / `Asia/Riyadh`（无需求，先记）。

---

## 八、改动文件

| 文件 | 变更 |
|---|---|
| `src/server/AcqViewCntrlr.mm` | +27 / −9（类扩展 + `ApplyOffsetCountersFromAccessor:` 实现 + 两处调用点改一行） |
| `tests/test_status_offsets.py` | +65 / −22（186 → **202 断言**；`func_body` 正则放宽 + `acc_body` 段 + 3h 段 + count 2→1） |
| `PROTOCOL.md` | +8（§1.3 补第 39 轮实现收口说明） |
| `reports/round39_apply_offset_counters.md` | 新增（本文件） |
