# 第 22 轮：把 `UsableFieldCount()` 接到 `AcqViewCntrlr` 的 `status` / `version` 输出

> 承接：第 21 轮报告 `reports/round21_ucred_stealer_accessor.md` §七 第 2 项
> ——「`UsableFieldCount()` 接到 `AcqViewCntrlr` 的 `status` / `version` 输出（把『已解析偏移项数』
> 暴露给训练端）」。
> 本轮让 `AcqViewCntrlr` 记录 `IOffsetProvider` 19 个字段偏移里已解析（非 0）的项数，
> 并在 `status` / `version` 两条命令的返回文本尾部以 `offsets=<usable>/19` 暴露出来；
> 设备端（`AcqViewCntrlr.mm`）与 Linux 模拟器（`sim/linux_simulator.py`）输出对齐，
> 原 `exploited` / `not_exploited` / `2.6.1` 契约字符串原样保留（前置 token 不变，只追加后缀）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 输出格式 | `status` → `exploited offsets=19/19` / `not_exploited offsets=<n>/19`；`version` → `2.6.1 offsets=<n>/19` |
| 取值来源 | `kernel::KernelStructAccessor::UsableFieldCount()`（19 个偏移里非 0 个数）/ `TotalFieldCount()`（恒 19） |
| 缓存位置 | `AcqViewCntrlr_.usableOffsetFields`（`NSInteger`，默认 0） |
| 刷新时机 | `viewDidLoad`（一次）+ `Sploit` 拿到 `VersionedOffsetProvider::MakeOffsetProvider()` 后（同步一次） |
| 关键安全用法 | `RefreshOffsetSummary` 用 `KernelStructAccessor acc(nullptr, offsets.get())` —— `UsableFieldCount()` 只读 `offset_`，不碰 `memory_`，不动内核内存 |
| 设备端 / 模拟器 | `src/server/AcqViewCntrlr.mm` 与 `sim/linux_simulator.py` 同步（模拟器按 iOS 15 硬编码表：`19/19`） |
| 新增测试 | `tests/status_offsets_test.cpp`（**20 断言**）+ `tests/test_status_offsets.py`（**45 断言**） |
| 回归 | 全部既有测试全绿（14 个脚本，含 `test_1337_simulator` PASS / `test_docs_build_protocol` 78 / `test_docs_consistency` 69） |

---

## 二、改动明细

### 2.1 `include/server/AcqViewCntrlr.h`（+7）

```objc
@property (nonatomic, assign) BOOL deviceExploited;
@property (nonatomic, assign) int serverPort;
// 第 22 轮：IOffsetProvider 19 个字段偏移里已解析（非 0）的项数，
// 由 RefreshOffsetSummary 从 kernel::KernelStructAccessor::UsableFieldCount() 取回，
// 在 status / version 输出里以 `offsets=<usable>/19` 暴露给训练端。
@property (nonatomic, assign) NSInteger usableOffsetFields;

// === 服务器命令处理 ===
- (NSString*)ServerGetDeviceStatus;
- (NSString*)ServerGetAgentVersion;
// 第 22 轮：`offsets=<usable>/19` 偏移解析状态行（status / version 输出后缀）
- (NSString*)ServerGetOffsetStatus;
- (void)RefreshOffsetSummary;
```

### 2.2 `src/server/AcqViewCntrlr.mm`（+41 / −2）

**(a) import**：

```objc
#import "kernel/RealDeviceKernelMemory.h"
#import "kernel/VersionedOffsetProvider.h"
#import "kernel/KernelStructAccessor.h"
```

**(b) `viewDidLoad` 预计算一次**：

```objc
    [self SetVersionText:[NSString stringWithFormat:@"App version: v%@", @"2.6.1"]];
    // 第 22 轮：先算一次偏移解析状态（status / version 的 offsets= 后缀取这个值）
    [self RefreshOffsetSummary];
    [self ShowSpinner:YES];
```

**(c) `Sploit` 里拿到偏移表后同步一次**（`!post.IsRoot() && tfp0 != MACH_PORT_NULL` 分支内）：

```objc
        auto km = std::make_unique<RealDeviceKernelMemory>(tfp0);
        auto offsets = VersionedOffsetProvider::MakeOffsetProvider();

        // 第 22 轮：拿到偏移表后刷新「已解析偏移项数」（status / version 的 offsets= 后缀）
        if (offsets) {
            kernel::KernelStructAccessor acc(km.get(), offsets.get());
            self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
            NSLog(@"Offset summary: %@", [self ServerGetOffsetStatus]);
        }

        if (km && offsets) {
            KernelUcredStealer stealer;
            stealer.Steal(km.get(), offsets.get());
```

**(d) `status` / `version` 分发处拼后缀**（原 `send` 的 `const char* s = status.UTF8String;` 改为拼一行）：

```objc
        } else if ([cmd isEqualToString:@"status"]) {
            NSString* status = [self ServerGetDeviceStatus];
            // 第 22 轮：附 offsets=<usable>/19（已解析偏移项数 / 总项数），PROTOCOL §1.3
            NSString* line = [NSString stringWithFormat:@"%@ %@",
                              status, [self ServerGetOffsetStatus]];
            const char* s = line.UTF8String;
            send(client, s, strlen(s), 0);
        } else if ([cmd isEqualToString:@"version"]) {
            NSString* ver = [self ServerGetAgentVersion];
            NSString* line = [NSString stringWithFormat:@"%@ %@",
                              ver, [self ServerGetOffsetStatus]];
            const char* s = line.UTF8String;
            send(client, s, strlen(s), 0);
```

**(e) 两个新方法**（`ServerGetDeviceStatus` / `ServerGetAgentVersion` 本体不动）：

```objc
// 第 22 轮：偏移解析状态行 offsets=<usable>/19
// usable = IOffsetProvider 19 个字段偏移里非 0 的项数（kernel::KernelStructAccessor::UsableFieldCount）
// total  = KernelStructAccessor::TotalFieldCount()（恒 19）
- (NSString*)ServerGetOffsetStatus {
    return [NSString stringWithFormat:@"offsets=%ld/%d",
            (long)self.usableOffsetFields,
            kernel::KernelStructAccessor::TotalFieldCount()];
}

// 第 22 轮：按当前版本的 IOffsetProvider 重新统计已解析偏移项数。
// KernelStructAccessor 的 UsableFieldCount() 只读 offset_，不碰 memory_，
// 所以这里传 nullptr 的 IKernelMemory* 是安全的（不读内核内存）。
- (void)RefreshOffsetSummary {
    std::unique_ptr<IOffsetProvider> offsets = VersionedOffsetProvider::MakeOffsetProvider();
    if (!offsets) {
        self.usableOffsetFields = 0;
        return;
    }
    kernel::KernelStructAccessor acc(nullptr, offsets.get());
    self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();
}
```

### 2.3 `sim/linux_simulator.py`（+11 / −2）

```python
AGENT_VERSION = "2.6.1"
# 第 22 轮：status / version 输出后缀 offsets=<usable>/<total>
# 对应 kernel::KernelStructAccessor::UsableFieldCount() / TotalFieldCount()
# 模拟器按 iOS 15 硬编码表：19 个字段偏移全部非 0
OFFSET_FIELDS_USABLE = 19
OFFSET_FIELDS_TOTAL = 19


def offset_status_line():
    return "offsets=%d/%d" % (OFFSET_FIELDS_USABLE, OFFSET_FIELDS_TOTAL)
```

```python
            if cmd == "status":
                conn.sendall(("exploited " + offset_status_line()).encode())
            elif cmd == "version":
                conn.sendall((AGENT_VERSION + " " + offset_status_line()).encode())
```

### 2.4 `PROTOCOL.md` §1.3（+2 / −2）

| 命令 | 参数 | 返回数据 | 说明 |
|------|------|----------|------|
| `status` | 无 | 纯文本 (`exploited` / `not_exploited`) + 空格 + `offsets=<usable>/19` | 设备状态 + 已解析偏移项数 |
| `version` | 无 | 纯文本 (`2.6.1`) + 空格 + `offsets=<usable>/19` | Agent 版本 + 已解析偏移项数 |

### 2.5 `tests/test_1337_simulator.py`（+2 / −2）

```python
        r = send_cmd(port, "status").decode()
        check("status", r == "exploited offsets=19/19", r)

        r = send_cmd(port, "version").decode()
        check("version", r == "2.6.1 offsets=19/19", r)
```

---

## 三、契约变更说明（为什么是「前置 token 不变 + 追加后缀」）

| 原输出 | 新输出 | 兼容性 |
|---|---|---|
| `exploited` | `exploited offsets=19/19` | 首 token 仍是 `exploited`（`startswith`/`split()[0]` 解析不受影响） |
| `not_exploited` | `not_exploited offsets=0/19` | 同上 |
| `2.6.1` | `2.6.1 offsets=19/19` | 首 token 仍是版本号 |

- `ServerGetDeviceStatus` 仍返回字面量 `self.deviceExploited ? @"exploited" : @"not_exploited"`，
  `ServerGetAgentVersion` 仍 `return @"2.6.1";` —— `test_docs_build_protocol.py` 的两条既有断言
  （`@"exploited" : @"not_exploited"` in acq、`ServerGetAgentVersion { return @"2.6.1"`）继续成立。
- 语义：`usable` = 当前版本 `IOffsetProvider` 的 19 个结构偏移里非 0 的个数。
  - iOS 12–16 硬编码表 → 19（全解析）
  - iOS 17 / 18 / 26 的 `OffsetProviderRuntimeXpf` 占位表 → 0（须 libxpf 运行时 resolve）
  - 部分落盘（`lara.offset.off_*`）→ 对应项数（逐项计数，不是全有或全无）
- 训练端据此可判断「这台设备上的偏移表能不能用」：`offsets=0/19` 时 `KernelUcredStealer::Steal`
  会打印 `0 of 19 offsets resolved — refusing 0-offset reads` 并返回，不再盲发 0 偏移读请求。

---

## 四、测试

### 4.1 C++ 单测 `tests/status_offsets_test.cpp`（20 断言，6 段）

| 段 | 内容 |
|---|---|
| 1 | `TotalFieldCount() == 19` |
| 2 | `KernelStructAccessor accNoMem(nullptr, &off)`：`Valid()==false`、`Memory()==nullptr`、`Offsets()==&off`、`UsableFieldCount()==19`、`OffsetStatusLine(19)=="offsets=19/19"` |
| 3 | 占位表（19 项全 0）→ `UsableFieldCount()==0`、`"offsets=0/19"`；复位回 19 |
| 4 | 部分解析：`TaskItkSpace`/`TaskVMMap` 抹 0 → **17**；`IpcPortKObject`/`Rights`/`NSRequests` 抹 0 → **16**；两组都抹 → **14**（逐项计数） |
| 5 | `offsets == nullptr` → 0 不崩、`"offsets=0/19"` |
| 6 | 换一个非空 `IKernelMemory*`（NullMem 桩）→ 计数仍 19，证明 memory_ 不参与 `UsableFieldCount()` |

### 4.2 Python 对拍 `tests/test_status_offsets.py`（45 断言，6 段）

| 段 | 内容 |
|---|---|
| 1 | 头文件 3 个新声明（`usableOffsetFields` / `ServerGetOffsetStatus` / `RefreshOffsetSummary`）+ 第 22 轮注释 |
| 2 | 源文件：import `KernelStructAccessor.h`、`[self RefreshOffsetSummary]`、`self.usableOffsetFields = (NSInteger)acc.UsableFieldCount();`、`ServerGetOffsetStatus` 方法体（`@"offsets=%ld/%d"` / `(long)self.usableOffsetFields` / `kernel::KernelStructAccessor::TotalFieldCount()`）、`RefreshOffsetSummary` 方法体（`MakeOffsetProvider()` / `KernelStructAccessor acc(nullptr, offsets.get())` / `acc.UsableFieldCount()` / 空表置 0 分支）、分发段里 `[self ServerGetOffsetStatus]` 出现 **2 次**（status+version 各一次）+ `@"%@ %@"`、`Sploit` 里 `acc(km.get(), offsets.get())` 与 `Offset summary` 日志、原契约两条不变量 |
| 3 | 模拟器：`OFFSET_FIELDS_USABLE/TOTAL = 19`、`offset_status_line()`、`_handle` 两条拼接 |
| 4 | `test_1337_simulator.py` 两条断言已改为带后缀的完整串 |
| 5 | `PROTOCOL.md`：`status`/`version` 行存在、`offsets=<usable>/19` ≥2 次、`exploited`/`not_exploited`/`2.6.1` 仍写 |
| 6 | 编译 + 运行 `status_offsets_test.cpp`（checks ≥ 20，fails == 0） |

---

## 五、验证（本轮实测）

```
$ g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/status_offsets_test.cpp \
      src/kernel/KernelStructAccessor.cpp src/kernel/XpfPatchfinder.cpp \
      src/kernel/UserOffsetStore.cpp src/kernel/VersionSupport.cpp \
      src/kernel/VersionedOffsetProvider.cpp -ldl -o .slb-scratch/status_offsets_test
$ ./.slb-scratch/status_offsets_test
[status_offsets_test] checks=20 fails=0

$ python3 tests/test_status_offsets.py
[status_offsets_test] checks=20 fails=0
[test_status_offsets] checks=45 fails=0
```

模拟器端到端（`status` / `version` 实际回包）：

```
[OK ] status       exploited offsets=19/19
[OK ] version      2.6.1 offsets=19/19
RESULT: PASS
```

---

## 六、回归（第 22 轮提交前实跑）

```
[test_1337_simulator] PASS
[test_admin_api_parity] 146/146
[test_docs_build_protocol] checks=78 fails=0
[test_docs_consistency] checks=69 fails=0
[test_globals_behavior] checks=98 fails=0 (C++ 251/0)
[test_kernel_struct_accessor] checks=149 fails=0 (C++ 162/0)
[test_keychain_parser] 11 OK
[test_sample_offsets] checks=118 fails=0 (C++ 293/0)
[test_sample_wiring] checks=57 fails=0 (C++ 120/0)
[test_securityd_path] checks=80 fails=0 (C++ 135/0)
[test_status_offsets] checks=45 fails=0 (C++ 20/0)      ← 本轮新增
[test_ucred_stealer_accessor] checks=61 fails=0 (C++ 48/0)
[test_version_coverage] checks=20 fails=0 (C++ 72/0)
[test_xpf_useroffset] checks=68 fails=0 (C++ 151/0)
```

---

## 七、踩坑

1. C++ 单测第一版把「抹 0 的项数」算成 task 3 项、ipc_port 3 项（写 `16` / `13`）——实际
   `IOffsetProvider` 里 task 只有 **2** 项（`TaskItkSpace` / `TaskVMMap`），ipc_port 才是 3 项
   （`IpcPortKObject` / `IpcPortRights` / `IpcPortNSRequests`）→ 实跑 3 条 FAIL 后改成
   **17 / 16 / 14**，复跑 20/0。
2. `test_docs_build_protocol.py` 用正则
   `ServerGetAgentVersion\s*\{\s*return @"([^"]+)"` 锁死「函数体第一句就是 return 字面量」——
   所以后缀**不能**改在 `ServerGetAgentVersion` / `ServerGetDeviceStatus` 本体里拼，
   必须留在分发处 `[NSString stringWithFormat:@"%@ %@" ...]`，原函数保持原样。
3. `AcqViewCntrlr.mm` 是 Objective-C++，Linux 上没有 ObjC 工具链（无 clang / Foundation）→
   该文件的改动只能靠 Python 源码级对拍断言 + 可编译的 `KernelStructAccessor` C++ 单测兜底；
   分发段用正则切 `[cmd isEqualToString:@"status"]` 到 `[cmd isEqualToString:@"upload"]` 之间的片段断言。
4. 模拟器（`sim/linux_simulator.py`）与设备端输出必须同步，否则 `test_1337_simulator.py` 的
   严格相等断言（`r == "exploited"`）会挂 —— 已把两条断言改成带 ` offsets=19/19` 的完整串。

---

## 八、后续（下一轮候选）

1. 80 项里其余 68 项（`off_inpcb_*` / `off_socket_*` / `off_vnode_*` / `off_mount_*` 等）按结构分组补
   `KernelStructAccessor` 组访问器；
2. `KernelUcredStealer::PatchUID` 里 RUID / SVUID 仍走
   `acc.WriteU32(ucred, offsets->UcredRUID(), 0)`（先用 `offsets->` 取偏移再调 `WriteU32`）——
   给 `KernelStructAccessor` 补 `SetUcredRUID` / `SetUcredSVUID` 两个 setter，统一入口；
3. `ServerGetOffsetStatus` 可再带 `sample=<命中数>/80`（`IOffsetProvider::SampleOverrideCount()`），
   把 80 项样本偏移的命中数也一起暴露给训练端。

---

## 九、改动文件

| 文件 | 变更 |
|---|---|
| `include/server/AcqViewCntrlr.h` | +7（`usableOffsetFields` 属性 + `ServerGetOffsetStatus` / `RefreshOffsetSummary` 声明） |
| `src/server/AcqViewCntrlr.mm` | +41 / −2（import + viewDidLoad/Sploit 刷新 + 分发拼接 + 两个新方法） |
| `sim/linux_simulator.py` | +11 / −2（`OFFSET_FIELDS_*` + `offset_status_line()` + `_handle` 两条拼接） |
| `PROTOCOL.md` | +2 / −2（§1.3 status / version 行补 `offsets=<usable>/19`） |
| `tests/test_1337_simulator.py` | +2 / −2（两条断言改成带后缀） |
| `tests/status_offsets_test.cpp` | 新增（20 断言） |
| `tests/test_status_offsets.py` | 新增（45 断言） |
| `reports/round22_status_offsets.md` | 新增（本文件） |
