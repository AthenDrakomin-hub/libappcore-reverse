# 第 98 轮：autorun.mm 一次性闸门收口（ac_claim_once）

- 日期：2026-12-31
- 目标文件：`src/autorun.mm`（95 → 99 行；`git diff --stat`：10 insertions / 6 deletions）
- 新增测试：`tests/test_autorun_claim_once.py`（190 断言，全绿）
- 基线 commit：`28f635d`（第 97 轮）
- 依赖：无新增（Foundation / Security / dlfcn；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static bool ac_claim_once(bool* flag)`（置于三个 `static bool` 声明之后、`// 全局变量 (逆向自 dylib)` 之前） |
| `_ac_schedule_acquisition` | `if (s_scheduled) return;` + `s_scheduled = true;` | `if (!ac_claim_once(&s_scheduled)) return;` |
| `libappcore_do_acquisition` | `if (s_ran) return;` + `s_ran = true;` | `if (!ac_claim_once(&s_ran)) return;` |
| `libappcore_autorun` | `if (s_autorun_started) return;` + `s_autorun_started = true;` | `if (!ac_claim_once(&s_autorun_started)) return;` |

helper 全文：

```objc
// 第 98 轮：3 处「只执行一次」闸门收口（已置位则返回 false 早退，否则置位并返回 true）。
static bool ac_claim_once(bool* flag) {
    if (*flag) return false;
    *flag = true;
    return true;
}
```

收口后剥注释计数：`if (s_scheduled) return;` / `if (s_ran) return;` / `if (s_autorun_started) return;` 各 **1 → 0**、`s_x = true;` 各 **1 → 0**、`s_scheduled` / `s_ran` / `s_autorun_started` 各 **3 → 2**（声明 1 + 调用参数 1）、`ac_claim_once(` **0 → 4**（1 定义 + 3 调用）、`ac_claim_once(&` **0 → 3**、`static bool ` **3 → 4**（三个标志声明 + helper）、`if (!ac_claim_once(` **0 → 3**。

**语义等价关键**：
1. 置位时机不变：原 `if (s_x) return; s_x = true;` 为「先查后置位」，helper 为 `if (*flag) return false; *flag = true; return true;` — 首次调用置位并返回 true，调用方继续执行；已置位返回 false，调用方 `return` 早退；
2. 三个标志 `s_scheduled` / `s_ran` / `s_autorun_started` 声明与初值 `false` 逐个逐字保留，仍是 file-scope `static bool`（非原子，与收口前一致）；
3. 三个入口函数其余语句逐字保留：`_ac_schedule_acquisition` 的 `dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_BACKGROUND, 0), ...)` 与 `libappcore_do_acquisition();`、`libappcore_do_acquisition` 的 `[IOSDeviceInfo IsSupported]` / `AcquisitionNotViable` / `[controller Sploit]` / `[controller RunServer]`、`libappcore_autorun` 的 `dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC), ...)` 与 `_ac_schedule_acquisition();`。

---

## 二、改动明细

### 2.1 新增 helper（三个 `static bool` 声明之后、`// 全局变量 (逆向自 dylib)` 之前）

```objc
static bool s_autorun_started = false;
static bool s_scheduled = false;
static bool s_ran = false;

// 第 98 轮：3 处「只执行一次」闸门收口（已置位则返回 false 早退，否则置位并返回 true）。
static bool ac_claim_once(bool* flag) {
    if (*flag) return false;
    *flag = true;
    return true;
}

// 全局变量 (逆向自 dylib)
```

### 2.2 调用点 1（`_ac_schedule_acquisition`）

```objc
void _ac_schedule_acquisition(void) {
    if (!ac_claim_once(&s_scheduled)) return;

    dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_BACKGROUND, 0), ^{
        libappcore_do_acquisition();
    });
}
```

### 2.3 调用点 2（`libappcore_do_acquisition`）

```objc
void libappcore_do_acquisition(void) {
    if (!ac_claim_once(&s_ran)) return;

    NSLog(@"[libappcore] entry: PID=%d PPID=%d", getpid(), getppid());
```

### 2.4 调用点 3（`libappcore_autorun`）

```objc
__attribute__((constructor))
void libappcore_autorun(void) {
    if (!ac_claim_once(&s_autorun_started)) return;

    NSLog(@"[libappcore] autorun started");
```

### 2.5 未动面（逐字保留）
- `save_uuid_to_keychain`（`kSecClassGenericPassword` + `kSecAttrService: @"device_uuid"` + `SecItemAdd`）；
- `g_agentVersion = @"2.6.1"` / `g_pcbBackupBuffer` / `g_execPathBuffer` / `g_execBasename`；
- `_NSGetExecutablePath` + `strrchr(g_execPathBuffer, '/') + 1`；
- `[IOSDeviceInfo IsSupported]` 失败分支（主队列 post `AcquisitionNotViable` + NSLog + return）；
- `AcqViewCntrlr_` 的 `[controller Sploit]` / `[controller RunServer]`；
- `__attribute__((constructor))` 属性、`dispatch_after` 3 秒延迟；
- `@interface _LibappcoreAutoInit : NSObject` / `@implementation _LibappcoreAutoInit` / `+ (void)load`（双保险调用 `libappcore_autorun();`）。

---

## 三、测试对拍（`tests/test_autorun_claim_once.py`，190 断言）

1. **helper 形态**：签名行 `static bool ac_claim_once(bool* flag) {` 逐字、体内归一化 3 行 `if (*flag) return false;` / `*flag = true;` / `return true;`、定义恰 1 处、file-local static。
2. **位置序**：`#import "acquisition/MetadataServer.h" < s_autorun_started < s_scheduled < s_ran < ac_claim_once < // 全局变量 < NSString* g_agentVersion < void save_uuid_to_keychain < void _ac_schedule_acquisition < void libappcore_do_acquisition < void libappcore_autorun < @interface _LibappcoreAutoInit : NSObject < @implementation _LibappcoreAutoInit < + (void)load`。
3. **调用点**：`    if (!ac_claim_once(&s_scheduled)) return;` / `    if (!ac_claim_once(&s_ran)) return;` / `    if (!ac_claim_once(&s_autorun_started)) return;` 整行（缩进 4）各 1 处；旧 `if (s_x) return;` 与旧 `s_x = true;` 整行各清零；三个入口函数体内分别 `ac_claim_once(&s_x)` 恰 1 处且旧闸门行清零；保留 `dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_BACKGROUND, 0), ^{` / `libappcore_do_acquisition();` / `[IOSDeviceInfo IsSupported]` / `AcquisitionNotViable` / `[controller Sploit];` / `[controller RunServer];` / `dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC),` / `_ac_schedule_acquisition();`；未动面 `__attribute__((constructor))` / `libappcore_autorun();` / `kSecAttrService: @"device_uuid"` / `SecItemAdd(` / `_NSGetExecutablePath` / `strrchr(` 各 1 处。
4. **65 项计数双对拍**（剥注释，基线 `28f635d` vs 当前）：
   - 变化项：`if (s_scheduled) return;` 1→0、`if (s_ran) return;` 1→0、`if (s_autorun_started) return;` 1→0、`s_scheduled = true;` 1→0、`s_ran = true;` 1→0、`s_autorun_started = true;` 1→0、`s_scheduled` 3→2、`s_ran` 3→2、`s_autorun_started` 3→2、`ac_claim_once(` 0→4、`ac_claim_once(&` 0→3、`static bool ac_claim_once(bool* flag)` 0→1、`if (!ac_claim_once(&s_scheduled)) return;` 0→1、`if (!ac_claim_once(&s_ran)) return;` 0→1、`if (!ac_claim_once(&s_autorun_started)) return;` 0→1、`static bool ` 3→4、`static bool ac_claim_once(` 0→1、`ac_claim_once(bool* flag) {` 0→1、`if (*flag) return false;` 0→1、`*flag = true;` 0→1、`return true;` 0→1、`if (!ac_claim_once(` 0→3；
   - 不变项：三个 `static bool s_x = false;` 声明 1→1、`dispatch_async(` 2→2、`dispatch_after(` 1→1、`__attribute__((constructor))` 1→1、`+ (void)load` 1→1、`@interface _LibappcoreAutoInit : NSObject` 1→1、`@implementation _LibappcoreAutoInit` 1→1、`@end` 2→2、`libappcore_do_acquisition` 2→2、`libappcore_autorun` 2→2、`libappcore_do_acquisition();` 1→1、`libappcore_autorun();` 1→1、`save_uuid_to_keychain` 1→1、`SecItemAdd(` 1→1、`kSecClassGenericPassword` 1→1、`device_uuid` 1→1、`[IOSDeviceInfo IsSupported]` 1→1、`AcquisitionNotViable` 1→1、`AcqViewCntrlr_` 2→2、`[controller Sploit]` 1→1、`[controller RunServer]` 1→1、`getpid()` 1→1、`getppid()` 1→1、`_NSGetExecutablePath` 1→1、`strrchr(` 1→1、`g_execPathBuffer` 4→4、`g_execBasename` 2→2、`g_pcbBackupBuffer` 1→1、`g_agentVersion` 1→1、`"2.6.1"` 1→1、`DISPATCH_QUEUE_PRIORITY_BACKGROUND` 1→1、`3 * NSEC_PER_SEC` 1→1、`NSNotificationCenter` 2→2、`defaultCenter` 1→1、`Acquisition is not viable` 1→1、`autorun started` 1→1、`entry: PID=%d PPID=%d` 1→1、`@interface` 1→1、`@implementation` 1→1、`__bridge id` 4→4。
5. **文本重建等价**：删 helper 注释+定义（从 `// 第 98 轮：` 起至 `ac_claim_once` 定义结束）、把 3 处 `if (!ac_claim_once(&s_x)) return;` 换回基线旧 2 行（`if (s_x) return;\n    s_x = true;`）→ 重建文本与 `28f635d` 全文逐字相等。
   - 踩坑：旧字符串替换时不要带尾随 `\n` —— 基线在 `s_x = true;` 之后还保留一个空行，若替换串自带 `\n` 会多出一个空行（首版重建多 3 个 `\n`，difflib 定位到 3 个 `+` 空行），去掉尾部换行后重建逐字相等。
6. **git 基线 / 行数**：`28f635d:src/autorun.mm` 95 行、无 `ac_claim_once`、三个闸门各 1 处；当前 99 行（+6 行 helper -3 行净增）。
7. **Linux g++ 探针（`.slb-scratch/autorun_claim_once_probe.cpp`）**：helper 本体即 C++（`bool*` 形参），直接抽原文编译，`g++ -std=c++11 -O0` 真编译真跑：
   - case1 单 flag：初始 `false` → 首次返回 `true` 且置位 → 二次 `false` → 三次 `false`，`flag` 保持 `true`，stdout `case1 first=1 second=0 third=0 flag=1`；
   - case2 三 flag 独立：`a` / `b` / `c` 各自首次 `true`、二次 `false`，互不影响，stdout `case2 a=1 b=1 c=1`；
   - case3 状态机模拟：三个入口标志各循环调用 3 次，正文计数 `body_sched=1 body_acq=1 body_run=1`（首次执行、后续早退）；
   - case4 与基线 2 行内联参考实现 `ac_claim_once_ref` 逐次返回值与终态对拍：序列 `1,0,0,0` 且 `same=1`，stdout `case4 seq=1000 same=1`；
   - 探针以 `autorun_claim_once_probe OK` 收尾，`checks=190 fails=0`。

跑法：`python3 tests/test_autorun_claim_once.py`。

---

## 四、失败分支与判定

| 现象 | 判定 | 处置 |
|---|---|---|
| 文本重建多出空行（首版 checks=190 fails=1） | 替换串带尾随 `\n`，与原文件的空行叠加 | `OLD_x` 去掉尾部 `\n`，只代回两行正文，空行由原文本保留 |
| `static bool ` 计数 3→4 的期望值错 | 三个标志声明 + helper 共 4 处 | 计数表按剥注释实测写死（3→4） |
| 探针返回值序列不符 | 首次调用必须返回 `true`（闸门通过） | 断言 `r1[0]==true && r1[1..3]==false` 并打印 `seq=1000` |

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_autorun_claim_once.py
git --no-pager diff --stat
git --no-pager diff src/autorun.mm
./.slb-scratch/autorun_claim_once_probe
```
