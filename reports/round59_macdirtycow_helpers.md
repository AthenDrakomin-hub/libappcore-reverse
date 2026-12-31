# 第 59 轮：`MacDirtyCowPatcher.cpp` 两处收口（`remap_entry` + `release_race_context`）

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/permissions/MacDirtyCowPatcher.cpp`（426 行，改前 433 行） |
| 收口对象 ① | 3 处仅 `mem_entry` / 保护位不同的同形 `vm_map(mach_task_self(), e0, obj_size, 0, VM_FLAGS_FIXED \| VM_FLAGS_OVERWRITE, …, 0, FALSE, prot, prot, VM_INHERIT_DEFAULT)` |
| 收口对象 ② | `OverwriteReadOnlyPage` 里 4 个失败返回点 + 收尾清理的重复释放（`mach_port_deallocate(mem_entry_rw)` / `mach_port_deallocate(mem_entry_ro)` / `vm_deallocate(e5, obj_size)`） |
| 收口方式 | ① `static kern_return_t remap_entry(vm_address_t*, vm_size_t, mach_port_t, vm_prot_t)`；② `static void release_race_context(RaceContext&, vm_address_t e5, bool has_ro, bool has_rw)` |
| 语义变化 | 无（`vm_map` 11 个实参逐项照原；释放顺序固定 rw → ro → e5，与原各点一致；未创建的 port 不 deallocate 同原） |
| 协议输出变化 | 无 |
| 测试 | 新增 `tests/test_macdirtycow_helpers.py`：**checks=77 fails=0**（源码静态对拍 + Linux 探针真编译真跑） |
| 全量回归 | 21 个 `tests/test_*.py` 全部 PASS |
| 来源 | 第 58 轮报告 §六「`src/exploit/MacDirtyCowPatcher.cpp`（433 行）、`src/permissions/*` 尚未巡检」 |

## 二、改动明细

### 2.1 `remap_entry` helper（插在 `struct RaceContext` 之后、`switcheroo_thread` 之前）

```cpp
// 第 59 轮：三处 vm_map 同形调用（仅 mem_entry 与保护位不同）收口
//   switcheroo_thread 的 RW / RO 切换两处 + OverwriteReadOnlyPage 把第二页映为只读目标一处
static kern_return_t remap_entry(vm_address_t* e0, vm_size_t obj_size,
                                 mach_port_t mem_entry, vm_prot_t prot) {
    return vm_map(mach_task_self(),
                  e0,
                  obj_size,
                  0,
                  VM_FLAGS_FIXED | VM_FLAGS_OVERWRITE,
                  mem_entry,
                  0,
                  FALSE,
                  prot,
                  prot,
                  VM_INHERIT_DEFAULT);
}
```

三处调用点（改前 / 改后）：

| 位置 | 改前 | 改后 |
|---|---|---|
| `switcheroo_thread` RW 切换 | 11 行 `vm_map(..., ctx->mem_entry_rw, 0, FALSE, VM_PROT_READ\|VM_PROT_WRITE, VM_PROT_READ\|VM_PROT_WRITE, VM_INHERIT_DEFAULT)` | `kr = remap_entry(&ctx->e0, ctx->obj_size, ctx->mem_entry_rw, VM_PROT_READ \| VM_PROT_WRITE);` |
| `switcheroo_thread` RO 切换 | 11 行 `vm_map(..., ctx->mem_entry_ro, 0, FALSE, VM_PROT_READ, VM_PROT_READ, VM_INHERIT_DEFAULT)` | `kr = remap_entry(&ctx->e0, ctx->obj_size, ctx->mem_entry_ro, VM_PROT_READ);` |
| `OverwriteReadOnlyPage` 第二页只读映射 | 11 行 `vm_map(..., ctx.mem_entry_ro, 0, FALSE, VM_PROT_READ, VM_PROT_READ, VM_INHERIT_DEFAULT)` | `kr = remap_entry(&ctx.e0, ctx.obj_size, ctx.mem_entry_ro, VM_PROT_READ);` |

两处 `printf("[-] switcheroo: vm_map RW/RO failed: %d\n", kr)` 与 `usleep(100)` 全部保留；`ctx.e0 =
e2_fixed + ctx.obj_size;` 的地址计算仍留在调用点。全文件 `vm_map(` 只剩 helper 内 1 处。

### 2.2 `release_race_context` helper（紧跟 `remap_entry` 之后）

```cpp
// 第 59 轮：OverwriteReadOnlyPage 里 4 个失败返回点 + 收尾清理的重复释放收口
//   has_ro / has_rw 标出哪些 port 已成功创建（未创建的不能 deallocate）；
//   释放顺序固定为 rw → ro → e5，与各调用点原顺序一致
static void release_race_context(RaceContext& ctx, vm_address_t e5,
                                 bool has_ro, bool has_rw) {
    if (has_rw) mach_port_deallocate(mach_task_self(), ctx.mem_entry_rw);
    if (has_ro) mach_port_deallocate(mach_task_self(), ctx.mem_entry_ro);
    if (e5) vm_deallocate(mach_task_self(), e5, ctx.obj_size);
}
```

`OverwriteReadOnlyPage` 五处调用点（改前 / 改后）：

| # | 触发点（原 printf） | 改前释放序列 | 改后 |
|---|---|---|---|
| 1 | `[-] make_mem_entry RO failed`（第 190–198 行处） | `vm_deallocate(e5)` | `release_race_context(ctx, e5, false, false);` |
| 2 | `[-] vm_allocate tmp failed`（第 203–206 行处） | `mach_port_deallocate(mem_entry_ro)` + `vm_deallocate(e5)` | `release_race_context(ctx, e5, true, false);` |
| 3 | `[-] make_mem_entry RW failed`（第 213–220 行处） | `vm_deallocate(tmp_addr)` + `mach_port_deallocate(mem_entry_ro)` + `vm_deallocate(e5)` | `vm_deallocate(tmp_addr)` **保留在前** + `release_race_context(ctx, e5, true, false);` |
| 4 | `[-] pthread_create failed`（第 231–232 行处） | `mach_port_deallocate(mem_entry_rw)` + `mach_port_deallocate(mem_entry_ro)` + `vm_deallocate(e5)` | `release_race_context(ctx, e5, true, true);` |
| 5 | 收尾清理（`pthread_join` 之后，第 317 行） | `mach_port_deallocate(mem_entry_rw)` + `mach_port_deallocate(mem_entry_ro)` + `vm_deallocate(e5)` | `release_race_context(ctx, e5, true, true);` |

未收口（原样保留）的释放：
- `vm_deallocate(mach_task_self(), tmp_addr, ctx.obj_size);` × 2（#3 分支 + `mach_make_memory_entry_64` RW
  成功后的第 224 行）
- `vm_deallocate(mach_task_self(), e2, 2 * ctx.obj_size);` × 2（`e2_fixed` 分配失败、`remap_entry` 失败）
- `vm_deallocate(mach_task_self(), e2_fixed, ctx.obj_size);` × 1（竞争循环内）
- `vm_deallocate(mach_task_self(), ctx.e0, ctx.obj_size);` × 1（竞争循环内）
- `pthread_mutex_destroy(&ctx.mtx)` / `dispatch_release(ctx.running_sem)` 保持原位。

全文件 `mach_port_deallocate` 只剩 helper 内 2 处；`vm_deallocate(mach_task_self(), e5` 只剩 helper 内 1 处。

## 三、语义等价性核对

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| 第 1 步 `vm_allocate e5` 失败 | `return false`（`ctx.mem_entry_ro/rw` 均为 0，无从释放） | 未动 | ✓ |
| 第 2 步 RO entry 失败 | 只 `vm_deallocate(e5)` | `release_race_context(ctx, e5, false, false)` → 只 `vm_deallocate(e5)`（`if (e5)` 为真，e5 已分配） | ✓ |
| 第 3 步 `vm_allocate tmp` 失败 | deallocate ro → deallocate e5 | `(true, false)` → deallocate ro → deallocate e5（`ctx.mem_entry_rw` 仍为 0，未被碰） | ✓ |
| RW entry 失败 | `vm_deallocate(tmp_addr)` → deallocate ro → deallocate e5 | 同左（`vm_deallocate(tmp_addr)` 留在原行，随后 helper） | ✓ |
| `pthread_create` 失败 | deallocate rw → deallocate ro → deallocate e5 | `(true, true)` → rw → ro → e5 | ✓ |
| 竞争循环正常结束 | deallocate rw → deallocate ro → deallocate e5 | `(true, true)` → 同序 | ✓ |
| `vm_map` 返回值 | 原样 `kr`（`KERN_SUCCESS` 判断日志用） | `remap_entry` 直接 `return vm_map(...)`，`kr` 语义不变 | ✓ |
| `vm_map` 参数 | `mach_task_self()`, addr 指针, obj_size, mask 0, `FIXED\|OVERWRITE`, mem_entry, offset 0, `FALSE`, cur=prot, max=prot, `VM_INHERIT_DEFAULT` | helper 里逐项相同（探针逐实参断言 11 项） | ✓ |
| `ctx` 归零前提 | `memset(&ctx, 0, sizeof(ctx))` 在第 159 行，`mem_entry_ro/rw` 未创建时为 0 | 同（helper 用 `has_ro/has_rw` 显式屏蔽，不只靠 0 值） | ✓ |

## 四、测试对拍（`tests/test_macdirtycow_helpers.py`，77 断言）

1. **前提**：cpp 存在、仍 include `<mach/mach.h>` / `<dispatch/dispatch.h>`、`RaceContext` 仍定义、
   `mem_entry_ro/rw` 字段仍在、头文件仍声明 `class MacDirtyCowPatcher`。
2. **`remap_entry` 形态**：签名四参数一致；体内直接 `return vm_map(mach_task_self(), …)`；切出 11 个实参逐项断言
   （task / e0 / obj_size / mask 0 / flags `FIXED|OVERWRITE` / mem_entry / offset 0 / `FALSE` / prot / prot /
   `VM_INHERIT_DEFAULT`）；`0,` 后接 `FALSE,`、`prot,` 后接 `prot,` 的两条正则断言行。
3. **`release_race_context` 形态**：三行 `if (has_rw) … mem_entry_rw` / `if (has_ro) … mem_entry_ro` /
   `if (e5) vm_deallocate(mach_task_self(), e5, ctx.obj_size);`；体内三段下标序 `rw < ro < e5`。
4. **计数**：全文件 `vm_map(` == 1、`remap_entry(` == 4（1 定义 + 3 调用）、`release_race_context(` == 6
   （1 定义 + 5 调用）、`mach_port_deallocate(` == 2、`vm_deallocate(mach_task_self(), e5` == 1。
5. **`switcheroo_thread`**：2 处 `remap_entry(`、`vm_map(` 已清零；RW 处 `mem_entry_rw, VM_PROT_READ | VM_PROT_WRITE`、
   RO 处 `mem_entry_ro, VM_PROT_READ`；两条失败日志与 `usleep(100)` 仍在。
6. **`OverwriteReadOnlyPage`**：1 处 `remap_entry(`（`mem_entry_ro, VM_PROT_READ`）、`vm_map(` 清零；
   `ctx.e0 = e2_fixed + ctx.obj_size;` 仍在；5 处 `release_race_context(`——
   `(false,false)` × 1、`(true,false)` × 2、`(true,true)` × 2；三条 printf 的下一行分别是 `(false,false)` /
   `(true,false)` / `(true,true)`（紧邻配对）；RW 失败分支里 `vm_deallocate(tmp_addr)` 仍在 helper 前；
   `tmp_addr` 释放 2 处、`e2` 两页释放 2 处、`e2_fixed` 1 处、`ctx.e0` 1 处；
   反向断言：OverwriteReadOnlyPage 内无 `mach_port_deallocate`、无 `vm_deallocate(…, e5, …)`。
7. **函数完整性与定义序**：`OverwriteFile` / `IsSupported` / `Patch` / `SandboxExtPatcher::Patch` /
   `SandboxExtPatcher::PatchAMFI` 仍在；`remap_entry` < `release_race_context` < `switcheroo_thread` <
   `OverwriteReadOnlyPage` 的定义顺序断言。
8. **Linux 探针**（`.slb-scratch/macdirtycow_helpers_probe.cpp`，`g++ -std=c++17 -O0 -Wall -Wextra`）：
   把 `remap_entry` 与 `release_race_context` 原文抽出，配自写 Mach stub（`vm_map` 记录 11 个实参、
   `mach_port_deallocate` / `vm_deallocate` 记录调用串），真跑：
   - `remap_entry(&addr, 4096, 0x77, VM_PROT_READ)` → `vm_map` 一次，11 个实参逐项命中（含 task 为 `mach_task_self()`、
     `addr == &addr`、`flags == FIXED|OVERWRITE`、`object == 0x77`、`cur/max == READ`）；
   - `remap_entry(&addr, 4096, 0x88, READ|WRITE)` → `object == 0x88`、`cur/max == READ|WRITE`；
   - `release_race_context` 四种组合：`(false,false)` → `vm:e5`；`(true,false)` → `port:ro;vm:e5`；
     `(true,true)` → `port:rw;port:ro;vm:e5`；`(false,true)` → `port:rw;vm:e5`；
   - `e5 == 0` 时不做 `vm_deallocate`（`(true,true)` 仅 2 次 port 释放）；全 false 且 `e5 == 0` → 0 次调用；
   - 输出 `macdirtycow_helpers_probe OK`。
   实测：`[test_macdirtycow_helpers] checks=77 fails=0`。

## 五、踩坑记录

- 探针两条断言首跑 FAIL：源码 `vm_map` 实参缩进为 18 空格，而断言写的是 `"0,\n            FALSE,"`（12 空格）。
  改为正则 `\b0,\s*\n\s*FALSE,` 与 `\bprot,\s*\n\s*prot,` 后通过（不放松实参逐项断言，11 项仍按逗号切出逐项核对）。
- 该 cpp 依赖 `<mach/mach.h>` / `<dispatch/dispatch.h>`，Linux 无法整体编译（与 round54/57 相同处理：源码静态对拍 +
  片段探针）。探针里 `vm_map` 的 `mask` 形参用 `vm_size_t`、`flags` 用 `int`，与 XNU `vm_map` 原型
  （`vm_map_t, vm_address_t*, vm_size_t, vm_size_t, int, mem_object, vm_offset_t, boolean_t, vm_prot_t, vm_prot_t, vm_inherit_t`）
  一致，确保 `remap_entry` 原文无处不适配。
- `release_race_context` 的 `has_ro`/`has_rw` 用显式布尔而非靠 `ctx.mem_entry_*` 是否为 0——因为 Mach port name 0
  是 `MACH_PORT_NULL`，`mach_port_deallocate(0)` 会失败但不应调用；显式 flag 更直白且与调用点一一对应。

## 六、未改项与遗留（下一轮候选）

- `MacDirtyCowPatcher.cpp` 其余未动处：
  - `OverwriteReadOnlyPage` 竞争循环体（`e2` 两页预留 → 第一页可写 → 第二页只读 → `vm_read_overwrite` 非对齐复制
    → 统计 → 清理 318–320 行）逻辑未动。
  - `OverwriteFile` 的按页循环与 `patch_data[4096]` 栈缓冲、`PatchSandboxExtension` / `PatchCodeSigning`（当前为
    stub 打印）未动。
  - `OverwriteReadOnlyPage` 里两处 `vm_deallocate(e2, 2*obj_size)` 与 `vm_deallocate(e2_fixed)` 形态近似，但前者
    2 页后者 1 页，且一处用 `e2` 一处用 `e2_fixed` 地址值（同值），未合并（保留可读性，风险大于收益）。
- `src/permissions/SecuritydFirstPath.cpp`（121 行）已读未巡检，可作下一轮候选。
- `src/exploit/CoreTrustBypass.cpp`（101 行）已读未巡检，可作下一轮候选。

## 七、复现命令

```bash
python3 tests/test_macdirtycow_helpers.py

# 探针单独跑
g++ -std=c++17 -O0 -Wall -Wextra .slb-scratch/macdirtycow_helpers_probe.cpp -o .slb-scratch/macdirtycow_helpers_probe && .slb-scratch/macdirtycow_helpers_probe

# 全量回归（21 个脚本）
for f in tests/test_*.py; do printf "%-42s " "$f"; timeout 300 python3 "$f" >/dev/null 2>&1 && echo PASS || echo FAIL; done
```
