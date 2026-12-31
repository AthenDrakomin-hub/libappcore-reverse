# 第 66 轮：SockPortStrategy 两处 mach_vm_read_overwrite 收口（CreateFakePort / ReadViaFakePort → ReadVmBytes）

- 日期：2026-12-31
- 目标文件：`src/exploit/SockPortStrategy.cpp`（429 → 428 行，两处 8 行读调用合并为 1 个 helper）
- 新增测试：`tests/test_sockport_read_vm_bytes.py`（34 断言，全绿）
- 依赖：`<mach/mach.h>` / `<mach/mach_vm.h>` / `<mach/mach_port.h>` / `<CoreFoundation/CoreFoundation.h>` → 库本体只在 macOS/iOS 上可编译，本轮沿用「源码静态对拍 + 片段探针真编译真跑」模式（探针只抽 `ReadVmBytes` 一个 helper，mach 符号全部最小 stub）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `CreateFakePort` 循环内 | `mach_vm_size_t out_size = 0; kern_return_t kr = mach_vm_read_overwrite(ports[i], kernel_addr, 8, (mach_vm_address_t)test, &out_size); if (kr == KERN_SUCCESS && out_size == 8) {` | `uint8_t test[8] = {0}; if (ReadVmBytes(ports[i], kernel_addr, test, 8)) {` |
| `ReadViaFakePort` | `if (fakeport_ == MACH_PORT_NULL) return false;` → `mach_vm_size_t out_size = 0; … mach_vm_read_overwrite(fakeport_, (mach_vm_address_t)addr, (mach_vm_size_t)len, (mach_vm_address_t)buf, &out_size); return kr == KERN_SUCCESS && out_size == len;` | `if (fakeport_ == MACH_PORT_NULL) return false;` → `return ReadVmBytes(fakeport_, addr, buf, len);` |
| 新增 | — | `static bool ReadVmBytes(mach_port_t port, uint64_t addr, void* out, size_t size)` |

两处「`out_size = 0` → `mach_vm_read_overwrite(port, addr, size, out, &out_size)` → `kr == KERN_SUCCESS && out_size == size`」逐行同形（只有 port/addr/size/out 实参不同），收口后 **全文件 `mach_vm_read_overwrite(` 只剩 helper 内 1 处**。

---

## 二、改动明细

### 2.1 新增 helper（`build_fake_port` 之后、`// SockPortStrategy 实现` 分节之前，行 214-227）

```cpp
// 通过给定端口读 size 字节内核内存, 要求 kr == KERN_SUCCESS 且读满（CreateFakePort / ReadViaFakePort 共用）
static bool ReadVmBytes(mach_port_t port, uint64_t addr, void* out, size_t size) {
    mach_vm_size_t out_size = 0;
    kern_return_t kr = mach_vm_read_overwrite(
        port,
        (mach_vm_address_t)addr,
        (mach_vm_size_t)size,
        (mach_vm_address_t)out,
        &out_size);

    return kr == KERN_SUCCESS && out_size == size;
}
```

- `out_size` 初值 0 —— 与原两处一致（`mach_vm_read_overwrite` 若不写出参则保持 0，比较式自然不成立）。
- 返回严格 `==`（不是 `>=`）—— 与原两处（`out_size == 8` / `out_size == len`）一致。

### 2.2 `CreateFakePort` 改写（行 377-379）

```cpp
        // 尝试通过这个端口读取内核内存
        uint8_t test[8] = {0};
        if (ReadVmBytes(ports[i], kernel_addr, test, 8)) {
            // 验证读取的数据是否合理 (内核地址)
            uint64_t val = *(uint64_t*)test;
            if (val > 0xffff000000000000ULL) {
                fake = ports[i];
                printf("[+] Found fake port at index %d\n", i);
                break;
            }
        }
```

- 原 `mach_vm_read_overwrite(ports[i], kernel_addr, 8, (mach_vm_address_t)test, &out_size)` 的 `kernel_addr` 是 `uint64_t`，helper 内部再做 `(mach_vm_address_t)` 转换（同一 64 位无符号类型）—— 实参语义不变。

### 2.3 `ReadViaFakePort` 改写（行 401-405）

```cpp
bool SockPortStrategy::ReadViaFakePort(uint64_t addr, void* buf, size_t len) {
    if (fakeport_ == MACH_PORT_NULL) return false;

    return ReadVmBytes(fakeport_, addr, buf, len);
}
```

### 2.4 计数与位置

| 符号 | 计数 | 位置 |
|---|---|---|
| `mach_vm_read_overwrite(` | 1 | 行 217（helper 内） |
| `ReadVmBytes(` | 3 | 行 215 定义 + 行 379 / 404 调用 |
| `mach_vm_size_t out_size` | 1 | 行 216（helper 内） |
| `kern_return_t kr` | 3 | 行 47 / 82 / 153 其它函数（未动）+ 行 217 helper 内 |

位置序：`static bool build_fake_port(`（行 182）< `static bool ReadVmBytes(`（行 215）< `int SockPortStrategy::CreateFakePort(`（行 355）< `bool SockPortStrategy::ReadViaFakePort(`（行 401）。

---

## 三、语义等价性核对

| 项 | 原行为 | 收口后 | 等价性 |
|---|---|---|---|
| 读取调用 | `mach_vm_read_overwrite(port, addr, size, out, &out_size)` | helper 内同形 | 相同 |
| 地址转换 | 原 CreateFakePort 直接传 `kernel_addr`（未显式转）；原 ReadViaFakePort 显式 `(mach_vm_address_t)addr` | helper 内统一 `(mach_vm_address_t)addr` / `(mach_vm_size_t)size` / `(mach_vm_address_t)out` | `kernel_addr` 是 `uint64_t`，`(mach_vm_address_t)` 为同宽无符号转换，值不变 |
| 成功判据 | `kr == KERN_SUCCESS && out_size == 8` / `out_size == len` | `kr == KERN_SUCCESS && out_size == size` | 相同（调用点分别传 8 / len） |
| `out_size` 初值 | 两处均 `mach_vm_size_t out_size = 0;` | helper 内同 | 相同 |
| `fakeport_` 空判 | `if (fakeport_ == MACH_PORT_NULL) return false;` | 保留在 `ReadViaFakePort` 内（helper 不判 port） | 相同；CreateFakePort 的 `ports[i] == MACH_PORT_NULL` 已在循环首行 `continue` |
| 循环内 val 验证 | `uint64_t val = *(uint64_t*)test; if (val > 0xffff000000000000ULL) { fake = ports[i]; ... break; }` | 保留逐行未动 | 相同 |
| 其余（port_spray / mach_port_destroy / free / printf） | 原样 | 原样 | 相同 |

---

## 四、测试对拍（`tests/test_sockport_read_vm_bytes.py`，34 断言）

1. **静态对拍**（`strip_comments` / `func_body` / `func_full`）
   - 前提：`#include "exploit/SockPortStrategy.h"`、`namespace exploit {`、`} // namespace exploit` 收尾。
   - helper 形态 8 条：`mach_vm_size_t out_size = 0;`、`kern_return_t kr = mach_vm_read_overwrite(`、`port,`、`(mach_vm_address_t)addr,`、`(mach_vm_size_t)size,`、`(mach_vm_address_t)out,`、`&out_size);`、`return kr == KERN_SUCCESS && out_size == size;`。
   - `CreateFakePort`：`if (ReadVmBytes(ports[i], kernel_addr, test, 8)) {`、保留 `uint8_t test[8] = {0};` 与 `uint64_t val = *(uint64_t*)test;`；反向 3 条（`mach_vm_read_overwrite(` / `mach_vm_size_t` / `kern_return_t` 清零）。
   - `ReadViaFakePort`：保留 `if (fakeport_ == MACH_PORT_NULL) return false;`、`return ReadVmBytes(fakeport_, addr, buf, len);`；反向 3 条同。
   - 计数：`mach_vm_read_overwrite(` == 1、`ReadVmBytes(` == 3、`mach_vm_size_t out_size` == 1。
   - 位置序：`build_fake_port` < `ReadVmBytes` < `CreateFakePort` < `ReadViaFakePort`。
2. **Linux 探针**（`.slb-scratch/sockport_read_vm_bytes_probe.cpp`，g++ -std=c++17 -O0 -Wall -Wextra 真编译真跑）
   - 抽 helper 原文；前置 mach 最小 stub：`mach_port_t` / `mach_vm_address_t` / `mach_vm_size_t` / `kern_return_t` / `KERN_SUCCESS 0` / 记账版 `mach_vm_read_overwrite`（记录 port / addr / size / data 指针；按 `g_write_out_size` 写 `*outsize`（可由 `g_write_out_size_flag` 关掉）；向缓冲区填 `g_fill_byte`；返回 `g_rc`）。
   - ① 成功读满：返回 true、调用 1 次、四实参逐项（port=0x1234 / addr=0xFFFF000012345678 / size=8 / data==buf）、数据落进缓冲（0xAA）。
   - ② `kr != KERN_SUCCESS`：即便 out_size 读满 → false、仍调 1 次。
   - ③ 短读 `out_size == 7 != 8` → false。
   - ④ 超读 `out_size == 9 > 8` → false（严格 `==`）。
   - ⑤ `size == 0` 且 `out_size == 0` → true、size 透传 0。
   - ⑥ out_size 未写（初值 0）→ false。
   - ⑦ 连续两次：调用 2 次、第 2 次四实参独立正确。
   - 运行结果：`checks=34 fails=0`（探针输出 `sockport_read_vm_bytes_probe OK`）。

---

## 五、踩坑

1. 探针 `mach_vm_read_overwrite` stub 里 `(void*)(uintptr_t)data` 要先判 `data != 0 && size < 4096` 再 `memset` —— 避免 size 为超界值时越界写栈缓冲。
2. 探针要能模拟「out_size 未写」分支：给 stub 加 `g_write_out_size_flag`，否则 `*outsize` 永远被写，测不出「初值 0 参与比较」的语义。
3. 原 CreateFakePort 的 `mach_vm_read_overwrite(ports[i], kernel_addr, 8, ...)` 第 2 参没有显式 `(mach_vm_address_t)` 转换，helper 内统一转换后静态断言要盯 `(mach_vm_address_t)addr,` 这一行；不要断言调用点保留裸 `kernel_addr` 类型。
4. `kern_return_t kr` 全文件有 3 处（IOServiceOpen / IOConnectCallAsyncMethod / mach_msg），所以不能断言 `kern_return_t kr` 全文件 == 1；本轮只断言 `mach_vm_size_t out_size` == 1 与 `mach_vm_read_overwrite(` == 1，且 `kern_return_t` 反向清零只针对 CreateFakePort / ReadViaFakePort 两个函数体。

---

## 六、未改项与遗留

- `SockPortStrategy.cpp` 其余函数（`iosurface_open` / `iosurface_close` / `iosurface_trigger_uaf` / `port_spray` / `port_holes` / `leak_kernel_port_addr` / `build_fake_port` / `IsViable` / `DoExploit` / `LeakKernelViaIOSurface` / `StealKernelTaskPort`）未动。
- `SockPortStrategy.cpp` 的 `return false;` / `return true;` / `return 0;` 均为控制流返回值，不属收口面。
- `AgentKeyUnwrapper.cpp` 扫到的 2 处 `uint8_t unwrapped[64] = {0}; size_t unwrapped_len = sizeof(unwrapped);`（行 246 / 367）是局部变量配对，上下文语义不同，未选。
- 其他候选文件（`AgentKeyUnwrapper.cpp` 422 / 未巡检的 `.mm`/`.m` / `VersionSupport.cpp` 359 / `KernelStructAccessor.cpp` 499 / `SampleStructGroups.cpp` 200 等）留待后续轮次。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_sockport_read_vm_bytes.py       # checks=34 fails=0
grep -n "mach_vm_read_overwrite\|ReadVmBytes\|mach_vm_size_t out_size" src/exploit/SockPortStrategy.cpp
# 预期：216(out_size) 217(overwrite) 215,379,404(ReadVmBytes)
```

本轮全量回归 28 个脚本全绿（见 commit 前输出）。
