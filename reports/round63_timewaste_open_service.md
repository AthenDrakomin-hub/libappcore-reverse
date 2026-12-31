# 第 63 轮：TimeWasteExploit 两个 IOKit 服务初始化收口（tw_init_iosurface / tw_init_ioaccelerator → tw_open_service）

- 日期：2026-12-31
- 目标文件：`src/exploit/TimeWasteExploit.cpp`（549 → 548 行）
- 新增测试：`tests/test_timewaste_open_service.py`（34 断言，全绿）
- 依赖：`<IOKit/IOKitLib.h>` / `IOServiceGetMatchingService` / `IOServiceOpen` / `IOObjectRelease` → 库本体只在 macOS/iOS 上可编译，本轮沿用「源码静态对拍 + 片段探针真编译真跑」的测试模式（探针只抽 `tw_open_service` 一个 helper，IOKit 符号全部最小 stub）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `tw_init_iosurface` | 函数体内 7 行：`IOServiceGetMatchingService(kIOMainPortDefault, IOServiceMatching("IOSurfaceRoot"))` → `if (service == IO_OBJECT_NULL) return false;` → `kern_return_t kr = IOServiceOpen(service, mach_task_self(), 0, &g_iosurface_userclient);` → `IOObjectRelease(service);` → `return kr == KERN_SUCCESS;` | `io_service_t service = IOServiceGetMatchingService(kIOMainPortDefault, IOServiceMatching("IOSurfaceRoot"));` + `return tw_open_service(service, &g_iosurface_userclient);` |
| `tw_init_ioaccelerator` | 同上 7 行 + 中间一段 AGX 回退匹配（`if (service == IO_OBJECT_NULL) service = IOServiceGetMatchingService(kIOMainPortDefault, IOServiceMatching("AGXAccelerator"));`） | 保留 AGX 回退匹配，尾部改 `return tw_open_service(service, &g_ioaccelerator_userclient);` |
| 新增 | — | `static bool tw_open_service(io_service_t service, mach_port_t* client)` |

两处「判空 → `IOServiceOpen` → `IOObjectRelease` → 比 `KERN_SUCCESS`」序列逐行同形（只有 service 来源与输出句柄变量不同），收口后 **全文件 `IOServiceOpen(` 与 `IOObjectRelease(` 各只剩 helper 内 1 处**。

---

## 二、改动明细

### 2.1 新增 helper（`// ==== IOSurface 操作 ====` 分节注释之后，行 113-119）

```cpp
// 打开 IOKit 服务并把句柄写进 *client; 总是释放 service 引用
static bool tw_open_service(io_service_t service, mach_port_t* client) {
    if (service == IO_OBJECT_NULL) return false;

    kern_return_t kr = IOServiceOpen(service, mach_task_self(), 0, client);
    IOObjectRelease(service);
    return kr == KERN_SUCCESS;
}
```

- 不判 `client` 是否为空（与原来两处直接传 `&g_*_userclient` 一致；`IOServiceOpen` 对 `nullptr` 的行为取决于系统调用，helper 不做额外语义）。
- `IOObjectRelease(service)` 在 `kr` 判断之前无条件执行 —— 与原两处「先 open、紧接 release、最后返回 `kr == KERN_SUCCESS`」顺序一致。
- `service == IO_OBJECT_NULL` 的提前返回在 helper 内，所以失败时不调 `IOServiceOpen` 也不调 `IOObjectRelease` —— 与原 `if (service == IO_OBJECT_NULL) return false;` 等价（原实现同样跳过 release）。

### 2.2 `tw_init_iosurface` 改写（行 121-125）

```cpp
static bool tw_init_iosurface() {
    io_service_t service = IOServiceGetMatchingService(
        kIOMainPortDefault, IOServiceMatching("IOSurfaceRoot"));
    return tw_open_service(service, &g_iosurface_userclient);
}
```

### 2.3 `tw_init_ioaccelerator` 改写（行 127-136）

```cpp
static bool tw_init_ioaccelerator() {
    io_service_t service = IOServiceGetMatchingService(
        kIOMainPortDefault, IOServiceMatching("IOAccelerator"));
    if (service == IO_OBJECT_NULL) {
        // 尝试其他 GPU 驱动名
        service = IOServiceGetMatchingService(
            kIOMainPortDefault, IOServiceMatching("AGXAccelerator"));
    }
    return tw_open_service(service, &g_ioaccelerator_userclient);
}
```

### 2.4 计数与位置

| 符号 | 计数 | 位置 |
|---|---|---|
| `IOServiceOpen(` | 1 | 行 116（helper 内） |
| `IOObjectRelease(` | 1 | 行 117（helper 内） |
| `tw_open_service(` | 3 | 行 113 定义 + 行 124 / 135 调用 |
| `static mach_port_t g_iosurface_userclient` | — | 行 64 |
| 位置序 | — | `g_iosurface_userclient` < `tw_open_service(` < `tw_init_iosurface()` < `tw_init_ioaccelerator()` |

### 2.5 调用点（未改）

- 行 379：`if (!tw_init_iosurface()) {` （原语初始化段，返回 false 即走失败分支）
- 行 383：`if (!tw_init_ioaccelerator()) {`

---

## 三、语义等价性核对

| 项 | 原行为 | 收口后 | 等价性 |
|---|---|---|---|
| 无匹配服务 | `if (service == IO_OBJECT_NULL) return false;`（不 open、不 release） | helper 首行同判，提前返回 | 相同 |
| `IOServiceOpen` 实参 | `(service, mach_task_self(), 0, &g_iosurface_userclient)` / `&g_ioaccelerator_userclient` | `(service, mach_task_self(), 0, client)`，client 由调用点传对应全局 | 同一个值、同一顺序 |
| `IOObjectRelease` | 无条件紧跟 open | helper 内同样无条件（open 之后） | 相同；open 失败也照样 release，与原实现一致 |
| 返回值 | `return kr == KERN_SUCCESS;` | 同 | 相同 |
| AGX 回退 | 匹配 IOAccelerator 为空则改匹配 AGXAccelerator，再判空 | 保留在 `tw_init_ioaccelerator` 内，判空已并入 helper | 相同（只是判空点从调用点挪进 helper） |
| 输出句柄 | 直接写进 `g_*_userclient` | `IOServiceOpen` 的 `client` 出参就是 `&g_*_userclient` | 相同 |
| 日志 | 无 | 无 | 相同 |

---

## 四、测试对拍（`tests/test_timewaste_open_service.py`，34 断言）

1. **静态对拍**（`strip_comments` / `func_body` / `func_full` 抽函数体）
   - helper 6 条：`if (service == IO_OBJECT_NULL) return false;`、`kern_return_t kr = IOServiceOpen(service, mach_task_self(), 0, client);`、`IOObjectRelease(service);`（计 1）、`return kr == KERN_SUCCESS;`、以及次序断言 `IOServiceOpen(` 在 `IOObjectRelease(` 之前。
   - `tw_init_iosurface` 正向 3 条：`IOServiceMatching("IOSurfaceRoot")`、`tw_open_service(service, &g_iosurface_userclient)`；反向 4 条：函数体内 `IOServiceOpen` / `IOObjectRelease` / `kern_return_t` / `IO_OBJECT_NULL` 均清零。
   - `tw_init_ioaccelerator` 正向 4 条：`IOServiceMatching("IOAccelerator")`、AGX 回退 `IOServiceMatching("AGXAccelerator")`、`tw_open_service(service, &g_ioaccelerator_userclient)`；反向 3 条：函数体内不再出现 `IOServiceOpen` / `IOObjectRelease` / `kern_return_t`。
   - 计数：`IOServiceOpen(` == 1、`IOObjectRelease(` == 1、`tw_open_service(` == 3。
   - 位置序：`static mach_port_t g_iosurface_userclient` < `static bool tw_open_service(` < `static bool tw_init_iosurface()` < `static bool tw_init_ioaccelerator()`。
2. **Linux 探针**（`.slb-scratch/timewaste_open_service_probe.cpp`，g++ -std=c++17 真编译真跑）
   - 抽 `tw_open_service` 原文；前置 IOKit 最小 stub：`IO_OBJECT_NULL 0` / `KERN_SUCCESS 0` / `mach_port_t` / `io_service_t` / `kern_return_t` / 全局计数器 `g_open_calls` / `g_release_calls` / `g_last_service` / `g_last_task` / `g_last_type` / `g_out_handle = 0x4242` / `g_open_rc` / `g_order[8]`（1=open，2=release）/ `mach_task_self()` 返回 `0x100` / `IOServiceOpen` / `IOObjectRelease`。
   - ① `service == IO_OBJECT_NULL` → 返回 false、open 0 次、release 0 次、client 不被改（仍 0xDEAD）。
   - ② 正常成功（`g_open_rc = 0`）→ 返回 true；`IOServiceOpen` 实参 `(0x777, 0x100, 0)`；client 被写成 `0x4242`；release 1 次；次序 `1,2`（open 在前）。
   - ③ open 失败（`g_open_rc = 5`）→ 返回 false；open 仍 1 次、**release 仍 1 次**；次序 `1,2`。
   - ④ `client = nullptr` → 返回 true（stub 忽略出参）、service 仍透传 0x999、release 1 次。
   - ⑤ 连续两次调用 → open 2 / release 2、次序 `1,2,1,2`。
   - 收尾打印 `timewaste_open_service_probe OK`。
   - 运行结果：`checks=34 fails=0`。

---

## 五、踩坑

1. 探针里 `client = nullptr` 分支要让 stub 的 `IOServiceOpen` 对 `conn` 空指针不写内存（stub 内先判 `if (conn) *conn = g_out_handle;`），否则段错误。
2. 次序断言用 `g_order[]` 记 1/2 而非依赖调用计数 —— 只记计数无法证明「open 在 release 之前」，必须同时断言 `g_order[0]==1 && g_order[1]==2`。
3. `tw_init_ioaccelerator` 的反向断言不能写「不含 `IO_OBJECT_NULL`」——它保留 AGX 回退的 `if (service == IO_OBJECT_NULL)`；本轮最终断言反向只清 `IOServiceOpen` / `IOObjectRelease` / `kern_return_t`。

---

## 六、未改项与遗留

- `tw_init_iosurface` / `tw_init_ioaccelerator` 之外的 IOKit 调用（`tw_get_ioaccelerator_shmem` 里的 `IOConnectMapMemory` 等）各自单处，无重复块，不动。
- `TimeWasteExploit.cpp` 内 `tw_kernel_read` / `tw_kernel_write` / `tw_rk64` / `tw_rk32` / `tw_wk64` / `tw_wk32` 为不同宽度/方向的读写封装，各单处，不动。
- 其他候选文件（`DataCollector.cpp` 447 / `FilesystemServer.cpp` 383 / `SockPortStrategy.cpp` 428 / `AgentKeyUnwrapper.cpp` 422 / 未巡检的 `.mm`/`.m`/`VersionSupport.cpp` 等）留待后续轮次。
- `AgentKeyUnwrapper.cpp` 行 246 / 367 的 `uint8_t unwrapped[64]` + `size_t unwrapped_len` 暂未选（上下文语义不同，待细看）。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_timewaste_open_service.py        # checks=34 fails=0
grep -n "IOServiceOpen(\|IOObjectRelease(\|tw_open_service(" src/exploit/TimeWasteExploit.cpp
# 预期：116 / 117 / 113,124,135
```

本轮全量回归全绿（见 commit 前输出）。
