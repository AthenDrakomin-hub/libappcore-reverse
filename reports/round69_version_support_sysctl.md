# 第 69 轮：VersionSupport 三处 sysctl 字符串读取收口（CurrentVersionString / CurrentBuildString / CurrentDeviceString → SysctlString）

- 日期：2026-12-31
- 目标文件：`src/kernel/VersionSupport.cpp`（359 → 368 行，新增 13 行 helper + 三处各减 1 行，净 +9）
- 新增测试：`tests/test_version_support_sysctl.py`（41 断言，全绿）
- 依赖：`<sys/sysctl.h>`（仅 `__APPLE__`）→ Linux 上可整文件编译（`#if defined(__APPLE__)` 关掉 sysctl 调用），本轮仍沿用「源码静态对拍 + 片段探针真编译真跑」模式（探针 `#define __APPLE__ 1` + `sysctlbyname` 最小 stub，测的是真实 Darwin 分支）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `CurrentVersionString` 第一段 | `size_t size = sizeof(buf) - 1; if (sysctlbyname("kern.osproductversion", buf, &size, nullptr, 0) == 0 && buf[0]) { return buf; }` | `if (SysctlString("kern.osproductversion", buf, sizeof(buf)) && buf[0]) { return buf; }` |
| `CurrentBuildString` | `size_t size = sizeof(buf) - 1; if (sysctlbyname("kern.osversion", buf, &size, nullptr, 0) == 0) { return buf; }` | `if (SysctlString("kern.osversion", buf, sizeof(buf))) { return buf; }` |
| `CurrentDeviceString` | `size_t size = sizeof(buf) - 1; if (sysctlbyname("hw.machine", buf, &size, nullptr, 0) == 0) { return buf; }` | `if (SysctlString("hw.machine", buf, sizeof(buf))) { return buf; }` |
| 新增 | — | `static bool SysctlString(const char* name, char* buf, size_t cap)`（匿名 namespace 内） |

三处「`size = sizeof(buf) - 1` → `sysctlbyname(<key>, buf, &size, nullptr, 0) == 0` → `return buf;`」逐行同形，唯一差异是键名与 `buf[0]` 判据；收口后 **`sysctlbyname(` 在全文件只剩 3 处**（helper 1 + `kern.osrelease` 兜底 1 + `CurrentIsArm64e` 的 `hw.cpusubtype` 1）。

---

## 二、改动明细

### 2.1 新增 helper（匿名 namespace 内、`kEmptyStr` 之后，行 140-154）

```cpp
// 读 sysctl 字符串到 buf（仅 Darwin 可用；非 Darwin 一律 false）
//   CurrentVersionString / CurrentBuildString / CurrentDeviceString 三处共用
static bool SysctlString(const char* name, char* buf, size_t cap) {
#if defined(__APPLE__)
    if (name && buf && cap > 1) {
        size_t size = cap - 1;
        if (sysctlbyname(name, buf, &size, nullptr, 0) == 0) return true;
    }
#else
    (void)name;
    (void)buf;
    (void)cap;
#endif
    return false;
}
```

- `cap - 1` 取自原三处的 `size = sizeof(buf) - 1`（留 1 字节给结尾 NUL，sysctl 写入长度语义不变）。
- `cap > 1` 与 `name && buf` 判空：原三处无判空，但调用点恒传非空字面量键与 `static char buf[64]`；helper 做防御后**只在非法入参时行为更保守（返回 false 不触碰 sysctl）**，合法入参路径完全一致。
- `#else` 分支 `(void)` 三参，非 Darwin 编译无 unused 警告且返回 false（与原 `#if defined(__APPLE__)` 包住整个读取段的语义一致）。

### 2.2 `CurrentVersionString` 改写（行 277-293）

```cpp
const char* CurrentVersionString() {
    static char buf[64] = {0};
    (void)buf;
    if (SysctlString("kern.osproductversion", buf, sizeof(buf)) && buf[0]) {
        return buf;
    }
#if defined(__APPLE__)
    int major = 0;
    size_t sz = sizeof(major);
    if (sysctlbyname("kern.osrelease", &major, &sz, nullptr, 0) == 0 && major > 0) {
        // Darwin 内核版本 → iOS 主版本（粗略映射，仅兜底）
        snprintf(buf, sizeof(buf), "%d.0", major);
        return buf;
    }
#endif
    return kEmptyStr;
}
```

- `buf[0]` 判据保留在 `&&` 右侧（`SysctlString` 失败时短路，不会读未写 buf）。
- `kern.osrelease` 兜底整段原样未动（是 int 型 sysctl，不属于「读字符串」同形面）。

### 2.3 `CurrentBuildString` 改写（行 295-302）

```cpp
const char* CurrentBuildString() {
    static char buf[64] = {0};
    (void)buf;
    if (SysctlString("kern.osversion", buf, sizeof(buf))) {
        return buf;
    }
    return kEmptyStr;
}
```

### 2.4 `CurrentDeviceString` 改写（行 304-311）

```cpp
const char* CurrentDeviceString() {
    static char buf[64] = {0};
    (void)buf;
    if (SysctlString("hw.machine", buf, sizeof(buf))) {
        return buf;
    }
    return kEmptyStr;
}
```

### 2.5 未改：`CurrentIsArm64e`（行 313-322）

```cpp
bool CurrentIsArm64e() {
#if defined(__APPLE__)
    int subtype = 0;
    size_t sz = sizeof(subtype);
    if (sysctlbyname("hw.cpusubtype", &subtype, &sz, nullptr, 0) == 0) {
        return (subtype & 0xff) == 2;
    }
#endif
    return false;
}
```

读的是 int 而非字符串（`size = sizeof(int)` 而非 `sizeof(buf) - 1`），与 `SysctlString` 语义面不同，不收口。

### 2.6 计数与位置

| 符号 | 计数 | 位置 |
|---|---|---|
| `SysctlString(` | 4 | 行 142 定义 + 行 280 / 298 / 307 三调用 |
| `sysctlbyname(` | 3 | 行 146（helper）+ 行 286（osrelease）+ 行 317（cpusubtype） |
| `size_t size = sizeof(buf) - 1;` | 0 | —（已清零） |
| `static char buf[64] = {0};` | 3 | 行 278 / 296 / 305 |
| `return kEmptyStr;` | 3 | 行 292 / 301 / 310 |
| `(void)buf;` | 3 | 行 279 / 297 / 306 |

位置序：`kEmptyStr`(138) < `SysctlString`(142) < `} // namespace`(156) < … < `CurrentVersionString`(277) < `CurrentBuildString`(295) < `CurrentDeviceString`(304) < `CurrentIsArm64e`(313)。

---

## 三、语义等价性核对

| 项 | 原行为 | 收口后 | 等价性 |
|---|---|---|---|
| 键名 | `kern.osproductversion` / `kern.osversion` / `hw.machine` | 三处字面量原样透传 | 逐字节相同 |
| `oldlenp` 初值 | `size = sizeof(buf) - 1` = 63 | `cap = sizeof(buf)` = 64 → `size = cap - 1` = 63 | 相同 |
| 成功判据 | `sysctlbyname(...) == 0` | `== 0 → return true` | 相同 |
| 失败路径 | 不进 `if`，落到 `kEmptyStr`（或 Version 的 osrelease 兜底） | `SysctlString` 返回 false → 同样短路落兜底 | 相同 |
| `buf[0]` 判据（Version） | `== 0 && buf[0]` | `SysctlString(...) && buf[0]`（短路顺序不变） | 相同 |
| `static buf` 生命周期 | 每函数各一个 `static char buf[64]` | 未动（3 处 `static char buf[64] = {0};` 仍在） | 相同 |
| 非 Darwin 编译 | 三函数整段 `#if` 关掉 → `kEmptyStr` | helper 走 `#else` 返回 false → 同样 `kEmptyStr`；`(void)` 消警告 | 相同 |
| 非法入参（null / cap ≤ 1） | 调用点不会构造出（恒传字面量与 64 字节数组） | helper 返回 false、不调 sysctl | 不可达路径，更保守 |
| `CurrentIsArm64e` | `hw.cpusubtype` int 读取 | 未动 | 相同 |
| 备份 / 导出 XML / 对外协议 | — | 未触及 | 相同 |

---

## 四、测试对拍（`tests/test_version_support_sysctl.py`，41 断言）

1. **静态对拍**（`strip_comments` / `func_body` / `func_full`）
   - 前提：`#include "kernel/VersionSupport.h"`、`namespace kernel {` + `namespace versionsupport {`、`} // namespace versionsupport` / `} // namespace kernel` 收尾（后者在原文 `src` 查，避免 `strip_comments` 剥掉 `} // …`）。
   - helper 形态 7 条：签名、`name && buf && cap > 1`、`size_t size = cap - 1;`、`sysctlbyname(name, buf, &size, nullptr, 0) == 0`、`return true;` + `return false;`、`(void)name; (void)buf; (void)cap;`、`#if defined(__APPLE__)` / `#else` / `#endif`。
   - 三个 getter 正向 4+3+3 条 + 反向各 1-2 条：`SysctlString("kern.osproductversion", buf, sizeof(buf)) && buf[0]`、osrelease 兜底两行、`snprintf(buf, sizeof(buf), "%d.0", major)`、`return kEmptyStr;`；反向 `size_t size = sizeof(buf) - 1;` 清零、Build/Device 体内 `sysctlbyname(` 清零。
   - `CurrentIsArm64e` 2 条未动断言：`sysctlbyname("hw.cpusubtype", &subtype, &sz, nullptr, 0) == 0`、`(subtype & 0xff) == 2`。
   - 计数：`sysctlbyname(` == 3、`SysctlString(` == 4、`size_t size = sizeof(buf) - 1;` == 0、`static char buf[64] = {0};` == 3、`return kEmptyStr;` == 3。
   - 位置序 2 条：`kEmptyStr` < `SysctlString` < `} // namespace`；`} // namespace` < `CurrentVersionString` < `CurrentBuildString` < `CurrentDeviceString` < `CurrentIsArm64e`。
2. **Linux 探针**（`.slb-scratch/version_support_sysctl_probe.cpp`，`g++ -std=c++17 -O0 -Wall -Wextra` 真编译真跑）
   - 探针先 include 标准头，再 `#define __APPLE__ 1`，再放 `kEmptyStr` + stub + `func_full` 抽出的 helper 与三个 getter 原文。
   - stub 记录：`g_calls`、`g_last_name`、`g_last_oldp`、`g_last_oldlen_in`；`kern.osrelease` 按 `g_major` 写 int；字符串型按 `g_value` 写入 `min(len, *oldlenp)` 字节。
   - 用例 9 组：
     1. 空串（首次调用 static buf 仍全 0）→ 走 osrelease 兜底 → `"23.0"`，`g_calls == 2`，第 2 次键名 `kern.osrelease`；
     2. 正常 `"17.3.1"` → 返回 `"17.3.1"`，`g_calls == 1`，键名 `kern.osproductversion`，`oldlenp` 初值 63；
     3. osproductversion 失败 + osrelease → `"21.0"`，`g_calls == 2`；
     4. 两级全失败 → `kEmptyStr`（`""`），`g_calls == 2`；
     5. Build `"21E219"` / 失败 → `kEmptyStr`（各 1 次调用，无兜底）；
     6. Device `"iPhone15,2"` / 失败 → `kEmptyStr`（各 1 次调用）；
     7. helper 直调：`cap=64` → `oldlenp` 初值 63、写入 `"18.2"`；`cap=6` → 初值 5、只写 5 字节（`"17.3."`）；
     8. 边界：`cap==1`、`cap==0`、`name==nullptr`、`buf==nullptr` → 均返回 false 且 `g_calls == 0`；
     9. 连续两次（`kern.osproductversion` `"16.5"` / `hw.machine` `"iPhone14,3"`）→ `g_calls == 2`、结果互不干扰。
   - 运行结果：`checks=41 fails=0`（探针输出 `version_support_sysctl_probe OK (fails=0)`）。

---

## 五、踩坑

1. 探针里 `static char buf[64]` 是函数内 static —— 跨用例共享，**「空串走 osrelease 兜底」必须排在最前面**（此时 buf 仍全 0；若先跑过成功用例，buf 残留非空值，`buf[0]` 判据会让它直接命中旧值）。
2. `cap=6` 截断断言别按「写 5 字节且补 NUL」想：stub 只 `memcpy(min(len, *oldlenp))` 不补 NUL，`buf[5]` 靠数组初值 0 收尾 → 结果是 `"17.3."`（5 字符）而不是 `"17.3"`。
3. 探针要在标准头 include **之后** 再 `#define __APPLE__ 1`（避免影响 libstdc++ 头内的 `__APPLE__` 条件分支），且抽取的 helper/getter 不含 `#include <sys/sysctl.h>`，无需伪造系统头。
4. `size_t` 在探针里靠 `<cstddef>` 提供（抽取的 helper 签名用到）；`snprintf` 靠 `<cstdio>`。
5. `CurrentIsArm64e` 也是 `sysctlbyname` 调用点，**计数断言应写 3 而不是 2**（helper + osrelease + cpusubtype）。

---

## 六、未改项与遗留

- `VersionSupport.cpp` 其余部分未动：`ParseVersion` / `CompareVersion` / `VersionInRange` / 4 张表（`kFlavorRanges` / `kSupportedDevices` / `kBuildTable` / `kCatalog`）/ `*Supported` / `*ForVersion` / `FlavorSupported` / `VersionsForFlavor` 的插入排序 / `BehaviorForVersion` / `FlavorSupportedOnCurrentDevice`。
- 可继续收口的次要同形面（下轮候选）：`SupportedDevices` / `BuildsForVersion` / `Catalog` 三处 `if (count) { int n = 0; while (arr[n]…) n++; *count = n; }`（行 167/188/206 附近）。
- 其它候选（未动）：`src/server/AcqViewCntrlr.mm`（`close(client); continue;`×3、`send(client_fd, …)`×3、`keychain::KeychainServer ks;`×2）、`src/lock/DHLockHeartbeat.m`（两处 `NSMutableURLRequest` 构造同形 17 块）、`src/mcm/MCMLease.m`（两处 `switch (cls)` 容器类映射同形 10 块）、`src/sample/NetSession.m`（`CC_SHA256` hex 两处同形）、`src/common/ThreatIndicators.m`（`dispatch_once`×4）、`src/telemetry/*`、`src/upload/SimpleUploader.m`。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_version_support_sysctl.py       # checks=41 fails=0
python3 tests/test_version_coverage.py             # 同一文件的表对拍 + C++ 单测，应仍全绿
grep -n "SysctlString(\|sysctlbyname(\|sizeof(buf) - 1" src/kernel/VersionSupport.cpp
# 预期：142/146 helper、280/298/307 三调用、286 osrelease、317 cpusubtype；无 "sizeof(buf) - 1"
```

本轮全量回归 31 个脚本全绿（见 commit 前输出）。
