# 第 70 轮：VersionSupport 两处 nullptr 结尾数组计数收口（SupportedDevices / BuildsForVersion → CountStrings）

- 日期：2026-12-31
- 目标文件：`src/kernel/VersionSupport.cpp`（368 → 367 行，新增 7 行 helper，两处各减 4/3 行，净 -1）
- 新增测试：`tests/test_version_support_count.py`（31 断言，全绿）
- 依赖：无新增（沿用 `<cstring>` / `<cstdio>`；C++ 探针直接 `g++` 编译整个 `VersionSupport.cpp`，Linux 上 `#if defined(__APPLE__)` 关掉 sysctl 分支即可整文件编）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `SupportedDevices` | `if (count) { int n = 0; while (kSupportedDevices[n]) n++; *count = n; }` | `if (count) *count = CountStrings(kSupportedDevices);` |
| `BuildsForVersion` 命中分支 | `if (count) { int n = 0; while (kBuildTable[i].builds[n]) n++; *count = n; }` | `if (count) *count = CountStrings(kBuildTable[i].builds);` |
| 新增 | — | `static int CountStrings(const char* const* arr)` |

两处「以 nullptr 结尾的字符串数组 → 数到哨兵」逐行同形（仅数组来源不同：全局 `kSupportedDevices` vs 表项 `kBuildTable[i].builds`），收口后 **全文件 `while (arr[n]) n++;` 只有 helper 内 1 处**。`Catalog()` 的 `while (kCatalog[n].flavor) n++;` 是结构体数组（`FlavorChoice.flavor` 哨兵），**结构不同、未动**。

---

## 二、改动明细

### 2.1 新增 helper（匿名 namespace 内、`SysctlString` 之后，行 155-161）

```cpp
// nullptr 结尾字符串数组计数（SupportedDevices / BuildsForVersion 共用）
static int CountStrings(const char* const* arr) {
    int n = 0;
    while (arr[n]) n++;
    return n;
}
```

- 入参 `const char* const*`：`kSupportedDevices`（`const char* const[]`）与 `kBuildTable[i].builds`（`const char*[8]`，在 const 表里衰减为 `const char* const*`）都能直接匹配。
- 循环体与原两处逐字符相同（`int n = 0; while (arr[n]) n++; return n;`），不做 nullptr 传入判空（调用点恒传数组名，数组本身以 nullptr 哨兵结尾）。

### 2.2 `SupportedDevices` 改写（行 173-176）

```cpp
const char* const* SupportedDevices(int* count) {
    if (count) *count = CountStrings(kSupportedDevices);
    return kSupportedDevices;
}
```

### 2.3 `BuildsForVersion` 改写（行 186-198）

```cpp
const char* const* BuildsForVersion(const char* version, int* count) {
    if (count) *count = 0;
    if (!version) return nullptr;
    for (int i = 0; kBuildTable[i].version; i++) {
        if (strcmp(kBuildTable[i].version, version) == 0) {
            if (count) *count = CountStrings(kBuildTable[i].builds);
            return kBuildTable[i].builds;
        }
    }
    return nullptr;
}
```

- `if (count) *count = 0;` 预置、`if (!version) return nullptr;` 判空、命中 `return kBuildTable[i].builds;` 全部原样保留。

### 2.4 未动：`Catalog`（行 209-216）

```cpp
const FlavorChoice* Catalog(int* count) {
    if (count) {
        int n = 0;
        while (kCatalog[n].flavor) n++;
        *count = n;
    }
    return kCatalog;
}
```

- `kCatalog` 是 `FlavorChoice` 结构体数组（`{flavor, priority, type}`），哨兵是 `.flavor` 字段而非指针本身，与 `CountStrings` 的 `const char* const*` 参数面不匹配，保持原样；已在测试里加「未误用 CountStrings」反向断言。

### 2.5 计数与位置

| 符号 | 计数 | 位置 |
|---|---|---|
| `CountStrings(` | 3 | 行 157 定义 + 行 174（SupportedDevices）/ 行 191（BuildsForVersion） |
| `while (arr[n]) n++;` | 1 | 行 159（helper 内） |
| `while (kSupportedDevices[n]) n++;` | 0 | —（已清零） |
| `while (kBuildTable[i].builds[n]) n++;` | 0 | —（已清零） |
| `while (kCatalog[n].flavor) n++;` | 1 | 行 212（未动） |

位置序：`CountStrings`(157) < `} // namespace`(163) < `SupportedDevices`(173) < `BuildsForVersion`(186) < `Catalog`(209)。

---

## 三、语义等价性核对

| 项 | 原行为 | 收口后 | 等价性 |
|---|---|---|---|
| 计数口径 | `n` 从 0 增到第一个 `nullptr` 元素前 | 同 | 相同 |
| `SupportedDevices(&n)` | n = 无哨兵前缀长度（45） | `CountStrings(kSupportedDevices)` | 相同 |
| `BuildsForVersion(ver, &n)` 命中 | n = 该版本 `builds` 前缀长度（1~4） | `CountStrings(kBuildTable[i].builds)` | 相同 |
| 未命中 / `version==nullptr` | `*count = 0` + 返回 nullptr | `if (count) *count = 0;` 后走同一返回路径 | 相同 |
| `count == nullptr` | 不进 `if (count)` | 同 | 相同 |
| `Catalog` | 结构体数组单独计数 | 未动 | 相同 |
| 表数据（45 机型 / 10 版本 23 build / 5 catalog） | 原样 | 未动 | 相同 |
| 对外协议 / 导出 XML | — | 未触及 | 相同 |

---

## 四、测试对拍（`tests/test_version_support_count.py`，31 断言）

1. **静态对拍**（`strip_comments` / `func_body`）
   - 前提：`#include "kernel/VersionSupport.h"`、`namespace kernel {` + `namespace versionsupport {`。
   - helper 形态 4 条：`int n = 0;`、`while (arr[n]) n++;`、`return n;`、体内无 `nullptr` 判空。
   - `SupportedDevices` 3 条：`if (count) *count = CountStrings(kSupportedDevices);`、`while (` 清零、`return kSupportedDevices;` 保留。
   - `BuildsForVersion` 4 条：`if (count) *count = CountStrings(kBuildTable[i].builds);`、`while (` 清零、`if (count) *count = 0;`、`if (!version) return nullptr;`、`return kBuildTable[i].builds;` 保留。
   - `Catalog` 2 条未动断言：`while (kCatalog[n].flavor) n++;` 仍在、体内无 `CountStrings(`。
   - 计数：`CountStrings(` == 3、两处旧 `while (…[n]) n++;` == 0、`while (kCatalog[n].flavor) n++;` == 1。
   - 位置序 2 条：`CountStrings` < `} // namespace`；`} // namespace` < `SupportedDevices` < `BuildsForVersion` < `Catalog`。
2. **C++ 探针**（`.slb-scratch/version_support_count_probe.cpp` + `src/kernel/VersionSupport.cpp`，`g++ -std=c++17 -O0 -Wall -Wextra` 真编译真跑）
   - 探针直接 `#include "kernel/VersionSupport.h"` + `using namespace kernel::versionsupport;`，不抽片段（Linux 上整文件可编）。
   - 用例：
     1. `SupportedDevices(&n)` → 非空、`n == 45`、第 46 项 `nullptr`、前 45 项全部非空、`SupportedDevices(nullptr)` 不崩、`[0] == "iPhone12,1"`、`[44] == "iPad14,11"`；
     2. `BuildsForVersion` 10 个版本逐项对表：`15.1.1`→1、`15.4.1`→3、`15.7.3`→1、`15.7.6`→1、`15.8.6`→1、`16.3.1`→3、`16.5.1`→3、`16.6.1`→3、`17.3.1`→4、`26.0.1`→3，且每项 `b[expect] == nullptr`；`26.0.1` 内容为 `23B5044l` / `23B5059e` / `23B5064e`；
     3. 未知版本 `"99.0"` → `nullptr` 且 `*count == 0`；`version == nullptr` → `nullptr` 且 `*count == 0`；`count == nullptr` 仍返回列表不崩；
     4. `BuildSupported` 6 条：26.0.1 三个 build 全 true、未知 build false、17.3.1 第 4 个 build true、未知版本 false；
     5. `Catalog(&n)` → 非空、`n == 5`、`c[5].flavor == nullptr`、priority `100..60` 未变。
   - 运行结果：`checks=31 fails=0`（探针输出 `version_support_count_probe OK (fails=0)`）。

---

## 五、踩坑

1. 测试脚本里 `f"位置应为 }//namespace < …"` 直接写的单个 `}` → Python f-string 报 `SyntaxError: single '}' is not allowed`；改成不含花括号的中文措辞（`匿名namespace`）。
2. 全局计数 `code.count("int n = 0;")` 会数到 `ParseVersion`（行 40）、`SupportedDevices` 之外的 `int n = 0;`（行 200 `BuildSupported`、行 250 `FlavorSupported` 等）——**共 5 处**，不能断言 == 2；本轮改为不做全局计数断言，改为在 `func_body` 内做形态断言。
3. 写测试时别用 `check(cond, "msg" if False else …)` 这类拼接（会写出「cond 是字符串、msg 是 bool」的错位调用），直接写 `check("…" in hb, "…")`。
4. `Catalog` 的 `while (kCatalog[n].flavor) n++;` 与 `CountStrings` 形似但**元素类型不同**，不能收；已加反向断言防后续误收。

---

## 六、未改项与遗留

- `VersionSupport.cpp` 其余部分未动：`ParseVersion` / `CompareVersion` / `VersionInRange` / 4 张表 / `RangeForFlavor` / `DeviceSupported` / `BuildSupported` / `Catalog` / `FlavorSupported` / `VersionsForFlavor` 插入排序 / `SysctlString` 与三个 getter / `CurrentIsArm64e` / `BehaviorForVersion` / `FlavorSupportedOnCurrentDevice`。
- 其它候选（未动，留后续轮次）：`src/lock/DHLockHeartbeat.m`（两处 `NSMutableURLRequest` 构造同形 4 行×2 + `__weak typeof(self)` / `dataTaskWithRequest:` 骨架 17 块；Linux 无 ObjC 编译器（`cc1obj` 缺失），只能纯静态对拍）、`src/server/AcqViewCntrlr.mm`（`close(client); continue;`×3、`send(client_fd, …)`×3、`keychain::KeychainServer ks;`×2）、`src/sample/NetSession.m`（`CC_SHA256` hex 两处）、`src/mcm/MCMLease.m`（`switch (cls)` 容器类映射两处）、`src/common/ThreatIndicators.m`（`dispatch_once`×4）、`src/keychain/AgentKeyUnwrapper.cpp`（`unwrapped[64]` 初始化两处 246/367、`output/output_count` 两处 119/135）、`src/permissions/SecuritydFirstPath.cpp`（`make_plan(kSpringBoardRc, kSbRcNotReady, …, 2399)` 两处 68/79）、`src/telemetry/*`、`src/upload/SimpleUploader.m`。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_version_support_count.py       # checks=31 fails=0
python3 tests/test_version_coverage.py            # 同文件表对拍 + C++ 单测，应仍全绿
grep -n "CountStrings(\|while (kCatalog\|while (arr" src/kernel/VersionSupport.cpp
# 预期：157 定义 159 while、174/191 两调用、212 Catalog 计数循环
```

本轮全量回归 32 个脚本全绿（见 commit 前输出）。
