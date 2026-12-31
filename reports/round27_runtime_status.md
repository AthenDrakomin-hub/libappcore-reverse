# 第 27 轮：`status` / `version` 输出追加 `runtime=<0|1>` —— 把「硬编码表 vs RuntimeXpf 占位表」暴露给训练端

> 承接：第 22 / 24 轮对 `status` / `version` 后缀的两次扩展
> （第 22 轮 `offsets=<usable>/19`、第 24 轮 `sample=<hits>/80`），
> 以及第 26 轮报告 `reports/round26_label_setters.md` §六 第 1 项
> ——「`status` / `version` 输出追加 `runtime=<bool>`（`IOffsetProvider::RequiresRuntimeResolve()`）」。
> 本轮把 IA 侧最后一个未暴露的状态位补齐：当前偏移表是**硬编码表**（iOS 11–16，静态可用）
> 还是 **`OffsetProviderRuntimeXpf` 占位表**（iOS 17/18/26，全 0、需运行时解析）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 协议输出 | `status` → `exploited offsets=19/19 sample=0/80 runtime=0`；`version` → `2.6.1 offsets=19/19 sample=0/80 runtime=0` |
| 语义 | `runtime=0` = 硬编码表（`IOffsetProvider::RequiresRuntimeResolve() == false`）；`runtime=1` = RuntimeXpf 占位表（`== true`） |
| 新增成员 | `KernelStructAccessor::RequiresRuntimeResolve()`（转发 `off_->RequiresRuntimeResolve()`，`off_ == nullptr → false`） |
| 新增属性 | `AcqViewCntrlr_.runtimeResolve`（`NSInteger` 0/1，与 `usableOffsetFields` / `sampleOffsetHits` 并列） |
| 成员数 | `KernelStructAccessor` 非内联成员 47 → **48** |
| 测试 | `tests/status_offsets_test.cpp` 29 → **40 断言**；`tests/test_status_offsets.py` 58 → **71 断言**；`tests/test_kernel_struct_accessor.py` 167 → **169 断言**；`tests/test_1337_simulator.py` 2 条整串同步 |
| 回归 | 15 个测试脚本全绿（见 §四） |

### 1.1 为什么用 `0|1` 而不是 `true|false`

设备侧 `ServerGetOffsetStatus` 三参全是整型（`%ld`），`runtime=` 若用 `%@` 析构一个 `BOOL` 会引入
`[NSString stringWithFormat:]` 的 `NSNumber` 包装，而 `sim/linux_simulator.py` 是纯 Python、
两边对拍要走同一格式串。取 `NSInteger runtimeResolve`（0/1）→ `%ld` 与 sim 的 `%d` 天然同构，
`PROTOCOL.md` 写成 `runtime=<0|1>`，训练端按整数解析即可，不需要处理大小写差异
（`True/False` vs `true/false`）。

---

## 二、改动明细

### 2.1 `include/kernel/KernelStructAccessor.h`（+5）

```cpp
    // 第 27 轮：转发 IOffsetProvider::RequiresRuntimeResolve()（off_ == nullptr → false）。
    //   硬编码表（iOS 11–16）→ false；OffsetProviderRuntimeXpf 占位表（iOS 17/18/26）→ true。
    //   AcqViewCntrlr 的 status / version 输出以 `runtime=<0|1>` 暴露该值。
    bool RequiresRuntimeResolve() const;
```

### 2.2 `src/kernel/KernelStructAccessor.cpp`（+6）

```cpp
// 第 27 轮：转发 IOffsetProvider::RequiresRuntimeResolve()（off_ == nullptr → false）
bool KernelStructAccessor::RequiresRuntimeResolve() const {
    if (off_ == nullptr) return false;
    return off_->RequiresRuntimeResolve();
}
```

与第 22 轮的 `UsableFieldCount()` / 第 24 轮的 `SampleOffsetCount()` 同构：只读 `off_`，**不碰 `memory_`**，
所以 `RefreshOffsetSummary` 里 `KernelStructAccessor acc(nullptr, offsets.get())` 的 nullptr 内存传参依然安全。

验证锚点（`src/kernel/VersionedOffsetProvider.cpp`）：
- `:294` `OffsetProviderRuntimeXpf::RequiresRuntimeResolve() { return true; }`（17/18/26 占位表）；
- `IOffsetProvider.h:54` 默认 `return false;`（iOS 11–16 各硬编码表不覆盖，继承默认 false）。

### 2.3 `include/server/AcqViewCntrlr.h`（+4）

```objc
// 第 27 轮：IOffsetProvider::RequiresRuntimeResolve() 的布尔镜像（0/1）。
//   0 = 硬编码偏移表（iOS 11–16，静态可用）；1 = OffsetProviderRuntimeXpf 占位表（iOS 17/18/26，需运行时解析）。
//   在 status / version 输出里以 `runtime=<0|1>` 暴露给训练端。
@property (nonatomic, assign) NSInteger runtimeResolve;
```

### 2.4 `src/server/AcqViewCntrlr.mm`（+10 / −5）

**(a) `ServerGetOffsetStatus`** —— 格式串三参 → 四参：

```objc
- (NSString*)ServerGetOffsetStatus {
    return [NSString stringWithFormat:@"offsets=%ld/%d sample=%ld/80 runtime=%ld",
            (long)self.usableOffsetFields,
            kernel::KernelStructAccessor::TotalFieldCount(),
            (long)self.sampleOffsetHits,
            (long)self.runtimeResolve];
}
```

**(b) `RefreshOffsetSummary`** —— 空分支置 0，正常分支取 accessor：

```objc
    if (!offsets) {
        self.usableOffsetFields = 0;
        self.sampleOffsetHits = 0;
        self.runtimeResolve = 0;
        return;
    }
    kernel::KernelStructAccessor acc(nullptr, offsets.get());
    self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
    self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();
    self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;
```

**(c) `Sploit` 的 `if (offsets)` 块** —— 同一句赋值：

```objc
            self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
            self.sampleOffsetHits = (NSInteger)acc.SampleOffsetCount();
            self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;
            NSLog(@"Offset summary: %@", [self ServerGetOffsetStatus]);
```

`self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;` 在 `.mm` 里出现 **2 次**
（`Sploit` + `RefreshOffsetSummary`），与第 24 轮 `sampleOffsetHits` 的 `mm.count(...) == 2` 对拍口径一致。

### 2.5 `sim/linux_simulator.py`（+6 / −2）

```python
# 第 27 轮：IOffsetProvider::RequiresRuntimeResolve() 的布尔镜像（0/1）
#   0 = 硬编码偏移表（iOS 11–16）；1 = OffsetProviderRuntimeXpf 占位表（iOS 17/18/26）
OFFSET_RUNTIME_RESOLVE = 0


def offset_status_line():
    return "offsets=%d/%d sample=%d/%d runtime=%d" % (
        OFFSET_FIELDS_USABLE, OFFSET_FIELDS_TOTAL,
        SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL,
        OFFSET_RUNTIME_RESOLVE)
```

`_handle` 的两处调用（`:639` / `:641`）不动，自动带上 `runtime=0`：
`("exploited " + offset_status_line()).encode()` / `(AGENT_VERSION + " " + offset_status_line()).encode()`。

### 2.6 `PROTOCOL.md` §1.3（+2 / −2）

| 命令 | 返回数据（更新后） |
|---|---|
| `status` | 纯文本 (`exploited` / `not_exploited`) + 空格 + `offsets=<usable>/19` + 空格 + `sample=<hits>/80` + 空格 + `runtime=<0|1>` |
| `version` | 纯文本 (`2.6.1`) + 空格 + `offsets=<usable>/19` + 空格 + `sample=<hits>/80` + 空格 + `runtime=<0|1>` |

### 2.7 测试更新

**`tests/status_offsets_test.cpp`（29 → 40 断言，+11）**：
- `TestOffsetProvider` 加 `bool runtime_resolve = false;` + `RequiresRuntimeResolve() override { return runtime_resolve; }`；
- `OffsetStatusLine(int usable, int sample_hits, int runtime)` 签名三参 → 四参，格式串带 `runtime=%d`（`buf[128]`）；
- 原 6 处调用补第三参 `...RequiresRuntimeResolve() ? 1 : 0`，原 5 条期望串补 ` runtime=0`；
- 新增第 8 段（11 断言）：
  - 默认 `runtime_resolve=false` → `RequiresRuntimeResolve() == false`；`(nullptr,nullptr)` → false；
  - 置 `true` → `RequiresRuntimeResolve() == true`，整串 `offsets=19/19 sample=0/80 runtime=1`；
  - `accWithMem.RequiresRuntimeResolve() == true`（`memory_` 不参与）；
  - `zero=true` + `sample_hits=3` + `runtime_resolve=true` → 三段互相独立：`0/19` + `sample=3/80` + `runtime=1`（整串断言）；
  - 复位后回到 `runtime=0` 整串。

**`tests/test_status_offsets.py`（58 → 71 断言，+13）**：
- docstring 补第 27 轮；头文件断言 `property ... NSInteger runtimeResolve;` + `第 27 轮`；
- `ServerGetOffsetStatus` 方法体：`@"offsets=%ld/%d sample=%ld/80 runtime=%ld"` 存在、
  `(long)self.runtimeResolve` 存在、旧格式串 `@"offsets=%ld/%d sample=%ld/80"` **不再存在**（反残留）；
- `RefreshOffsetSummary`：`self.runtimeResolve = 0;` 存在、`self.runtimeResolve = acc.RequiresRuntimeResolve() ? 1 : 0;` 存在；
- `.mm` 全文该赋值语句 `count == 2`；
- simulator：`OFFSET_RUNTIME_RESOLVE = 0`、新格式串 `"offsets=%d/%d sample=%d/%d runtime=%d" % (`、
  五项实参（`OFFSET_FIELDS_USABLE, OFFSET_FIELDS_TOTAL,` / `SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL,` / `OFFSET_RUNTIME_RESOLVE)`）、
  旧格式串 `"offsets=%d/%d sample=%d/%d" % (` **不再存在**；
- `tests/test_1337_simulator.py` 两条整串改为 `exploited offsets=19/19 sample=0/80 runtime=0` / `2.6.1 offsets=19/19 sample=0/80 runtime=0`；
- `PROTOCOL.md` 里 `runtime=<0|1>` 出现 `>= 2` 次；
- C++ 单测含 `RequiresRuntimeResolve` 与 `runtime=`，断言数下限 `20 → 40`。

**`tests/test_kernel_struct_accessor.py`（167 → 169 断言）**：
- `EXPECT_METHODS` 加 `RequiresRuntimeResolve`；
- `len(EXPECT_METHODS) == 47` → **`== 48`**；
- 头文件声明 / `.cpp` 实现 `KernelStructAccessor::RequiresRuntimeResolve(` 双向对拍自动覆盖。

**`tests/test_1337_simulator.py`**：两条整串（见上）。

---

## 三、判读（怎么知道成功）

```bash
python3 tests/test_status_offsets.py
# [status_offsets_test] checks=40 fails=0
# [test_status_offsets] checks=71 fails=0

python3 tests/test_kernel_struct_accessor.py
# [kernel_struct_accessor_test] checks=198 fails=0
# [test_kernel_struct_accessor] checks=169 fails=0

python3 tests/test_1337_simulator.py
# RESULT: PASS

# simulator 实跑一眼确认（status / version 两条）：
python3 - <<'EOF'
import socket, subprocess, sys, time
p = subprocess.Popen([sys.executable, "sim/linux_simulator.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.6)
for cmd in (b"status\n", b"version\n"):
    s = socket.create_connection(("127.0.0.1", 1337), timeout=3)
    s.sendall(cmd); print(s.recv(256).decode().strip()); s.close()
p.terminate()
EOF
# exploited offsets=19/19 sample=0/80 runtime=0
# 2.6.1 offsets=19/19 sample=0/80 runtime=0
```

> 注：上面 sim 实跑的端口以 `sim/linux_simulator.py` 的监听端口为准（`test_1337_simulator.py` 用的是 1337）。

---

## 四、全量回归（第 27 轮收尾实测，15 个脚本）

```
test_1337_simulator.py            PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98
test_kernel_struct_accessor.py    198 (C++) + 169   ← 本轮 167 → 169
test_keychain_parser.py           OK
test_sample_offsets.py            118
test_sample_struct_groups.py      151                （含 C++ 295 断言）
test_sample_wiring.py             57
test_securityd_path.py            80
test_status_offsets.py            40 (C++) + 71     ← 本轮 29 → 40 / 58 → 71
test_ucred_stealer_accessor.py    72
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 五、踩坑

1. **旧格式串断言必须反向改**：`test_status_offsets.py` 原来钉着
   `@"offsets=%ld/%d sample=%ld/80"` 与 `"offsets=%d/%d sample=%d/%d" % (` 两条正向断言，
   格式串改成带 `runtime=` 后它们会失败（首轮实测 `fails=3`）。处理方式不是删掉，而是改成
   **反残留断言**（`not in od` / `not in sim`）—— 既让测试过，又钉住「不允许悄悄回退到三参格式」。
2. **`SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL)` 的子串匹配被换行打断**：sim 的实参列表因加第五项变成
   `SAMPLE_OFFSET_TOTAL,\n        OFFSET_RUNTIME_RESOLVE)`，原断言里带右括号的 `SAMPLE_OFFSET_TOTAL)`
   不再命中 → 改成 `SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL,` + 单独的 `OFFSET_RUNTIME_RESOLVE)` 两条。
3. **`buf[96]` 装不下四段**：`offsets=19/19 sample=80/80 runtime=1` 是 38 字符，加上 `%d` 最坏值仍安全，
   但为留余量把 `status_offsets_test.cpp` 的 `OffsetStatusLine` 缓冲改成 `char buf[128]`。
4. **`RequiresRuntimeResolve` 是虚函数，重名会破坏 `EXPECT_METHODS` 反向对拍**：
   `test_kernel_struct_accessor.py` 会把 `.cpp` 里所有 `KernelStructAccessor::xxx(` 抽出来做集合相等，
   所以方法名直接沿用 `RequiresRuntimeResolve`（与接口同名、转发语义），成员表 +1 → 48。
5. **不改 `.h` 新增文件** → `README.md` 头文件计数（45）与 `CMakeLists.txt` 不用动，
   `test_docs_consistency.py` 自动绿。

---

## 六、后续（下一轮候选）

1. `SampleStructGroups` 与 19 字段 `IOffsetProvider` 的桥接表（组级解析数 ↔ `FieldSampleName[19]` 的对应关系），
   让 `status` 能再出一段「按结构组的解析覆盖率」；
2. `tests/test_sample_struct_groups.py` 可加 `SampleStructGroupAt(i)->count` 的统计对拍；
3. `KernelUcredStealer` 若后续需要 label 写（sandbox / AMFI 逃逸路径），可直接消费第 26 轮两个 setter；
4. `status` 输出目前已带 `offsets=` / `sample=` / `runtime=` 三段；若要对拍「App 端解析」
   可在 `sim/linux_simulator.py` 加一个 `--profile=` 开关按 iOS 版本切换三段的取值（11–16 → `runtime=0`，17/18/26 → `runtime=1` 且 `offsets=0/19`）；
5. `AcqViewCntrlr` 的 `ServerGetOffsetStatus` 已有 4 参，`RefreshOffsetSummary` 与 `Sploit` 两处赋值同构 ——
   若第 28 轮再加段，建议抽成 `- (void)RefreshOffsetSummaryFrom:(kernel::KernelStructAccessor&)acc` 消掉重复。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/KernelStructAccessor.h` | +5（`RequiresRuntimeResolve()` 声明 + 第 27 轮注释） |
| `src/kernel/KernelStructAccessor.cpp` | +6（转发实现） |
| `include/server/AcqViewCntrlr.h` | +4（`runtimeResolve` 属性 + 第 27 轮注释） |
| `src/server/AcqViewCntrlr.mm` | +10 / −5（格式串四参 + 两处赋值 + 空分支置 0） |
| `sim/linux_simulator.py` | +6 / −2（`OFFSET_RUNTIME_RESOLVE` 常量 + `offset_status_line` 第五项） |
| `PROTOCOL.md` | +2 / −2（`runtime=<0|1>`） |
| `tests/status_offsets_test.cpp` | +44 / −20（40 断言，第 8 段） |
| `tests/test_status_offsets.py` | +46 / −12（71 断言） |
| `tests/test_kernel_struct_accessor.py` | +4 / −2（成员 47 → 48；169 断言） |
| `tests/test_1337_simulator.py` | +2 / −2（两条整串带 `runtime=0`） |
| `reports/round27_runtime_status.md` | 新增（本文件） |
