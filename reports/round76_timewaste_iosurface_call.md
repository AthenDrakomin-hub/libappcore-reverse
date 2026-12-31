# 第 76 轮：TimeWasteExploit 两处 IOConnectCallMethod 序列收口（tw_iosurface_call）

- 日期：2026-12-31
- 目标文件：`src/exploit/TimeWasteExploit.cpp`（548 → 549 行；新增 helper 10 行（注释 2 + 签名/体 8），两处各 6 行 → 各 1 行（-10），净 +1）
- 新增测试：`tests/test_timewaste_iosurface_call.py`（48 断言，全绿，含 g++ 探针真编译真跑）
- 基线 commit：`34298e0`（第 75 轮）
- 依赖：无新增（该 .cpp 依赖 `<mach/mach.h>` / `<IOKit/IOKitLib.h>`，Linux 不可整体编译 → 源码静态对拍 + 文本重建等价 + git 基线对拍 + 片段探针真编译）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `tw_iosurface_empty_kalloc(size_t size, uint32_t key)` | `input[4]` 装配 + `output[4]`/`out_count=4` + `IOConnectCallMethod(..., EmptyKalloc, input, 2, ...)` + `return kr == KERN_SUCCESS;`（6 行） | `uint64_t input[4] = {size, key, 0, 0};` + `return tw_iosurface_call(kIOSurfaceSelectorEmptyKalloc, input, 2);`（2 行） |
| `tw_iosurface_kmem_alloc_spray(uint64_t buffer, size_t size, size_t count, uint32_t key)` | 同上 6 行（selector KmemAllocSpray / input_count 4） | `uint64_t input[6] = {buffer, size, count, key, 0, 0};` + `return tw_iosurface_call(kIOSurfaceSelectorKmemAllocSpray, input, 4);`（2 行） |
| 新增 | — | `static bool tw_iosurface_call(uint32_t selector, const uint64_t* input, uint32_t input_count)` |

收口后 `output[4] = {0}` 与 `out_count = 4` **各只剩 helper 内 1 处**，`IOConnectCallMethod(` 仅剩 3 处（create / helper / remove_property）。

---

## 二、改动明细

### 2.1 新增 helper（`tw_transpose` 之后、`tw_iosurface_empty_kalloc` 之前，行 212-221）

```cpp
// IOSurface 外部方法调用（output 4 槽）：empty_kalloc 与 kmem_alloc_spray 共用，
// 两处原为逐字同形的 5 行（仅 selector 与 input_count 不同）
static bool tw_iosurface_call(uint32_t selector, const uint64_t* input, uint32_t input_count) {
    uint64_t output[4] = {0};
    uint32_t out_count = 4;
    kern_return_t kr = IOConnectCallMethod(
        g_iosurface_userclient, selector,
        input, input_count, NULL, 0, output, &out_count, NULL, NULL);
    return kr == KERN_SUCCESS;
}
```

- 十参一一对应：`conn=g_iosurface_userclient`、`selector=selector`、`input=input`、`inputCnt=input_count`、`inputStruct=NULL`、`inputStructCnt=0`、`output=output`、`outputCnt=&out_count`、`outputStruct=NULL`、`outputStructCnt=NULL`。
- 两个调用点原来的 `output[4]` 零初始化与 `out_count = 4` 逐字进了 helper；`selector` / `input_count` 作为形参传入。

### 2.2 两处调用点改写

```cpp
static bool tw_iosurface_empty_kalloc(size_t size, uint32_t key) {
    uint64_t input[4] = {size, key, 0, 0};
    return tw_iosurface_call(kIOSurfaceSelectorEmptyKalloc, input, 2);
}

static bool tw_iosurface_kmem_alloc_spray(uint64_t buffer, size_t size,
                                           size_t count, uint32_t key) {
    uint64_t input[6] = {buffer, size, count, key, 0, 0};
    return tw_iosurface_call(kIOSurfaceSelectorKmemAllocSpray, input, 4);
}
```

---

## 三、行为等价性

| 项 | 收口前 | 收口后 |
|---|---|---|
| conn | `g_iosurface_userclient` | 同（helper 内） |
| selector | `kIOSurfaceSelectorEmptyKalloc`（22）/ `KmemAllocSpray`（23） | 由调用点以实参传入，值不变 |
| input / input_count | `input` 局部数组 / `2` 或 `4` | 由调用点传入指针与计数，值不变 |
| output / out_count | `output[4]` 零初始化 + `out_count = 4` | helper 内同一形态（每次调用新建，独立于外部） |
| 返回值 | `kr == KERN_SUCCESS` | helper 内同一表达式 |
| `tw_iosurface_create` | `output[8]` / `out_count = 8` / selector 0 | 完全未动 |
| `tw_iosurface_remove_property` | `input[2]` / 末四参 `NULL, NULL, NULL, NULL` | 完全未动 |

---

## 四、测试覆盖（`tests/test_timewaste_iosurface_call.py`，48 断言）

1. **helper 形态**：签名；`uint64_t output[4] = {0};`、`uint32_t out_count = 4;`、`IOConnectCallMethod(`、`g_iosurface_userclient, selector,`、`input, input_count, NULL, 0, output, &out_count, NULL, NULL);`、`return kr == KERN_SUCCESS;`；恰 1 个 return；体内无 selector 常量、不按 selector 分支。
2. **两个 wrapper**：各自 `input` 装配保留；转调 `tw_iosurface_call(kIOSurfaceSelectorEmptyKalloc, input, 2)` / `tw_iosurface_call(kIOSurfaceSelectorKmemAllocSpray, input, 4)`；体内 `output[4]` / `out_count` / `IOConnectCallMethod` / `KERN_SUCCESS` 全部清零。
3. **计数与未动面**：`tw_iosurface_call(` 3、`IOConnectCallMethod(` 3、`output[4] = {0}` 1、`out_count = 4` 1、EmptyKalloc 2、KmemAllocSpray 2、RemoveProperty 2；`tw_iosurface_create` 的 `output[8]` / `out_count = 8` / `tw_transpose` / `tw_iosurface_remove_property` 保留。
4. **位置序**：enum < `tw_transpose` < `tw_iosurface_call` < `tw_iosurface_empty_kalloc` < `tw_iosurface_kmem_alloc_spray` < `tw_iosurface_remove_property`。
5. **文本重建等价**：helper 体内把 `selector` / `input_count` 换回 `kIOSurfaceSelectorEmptyKalloc` + `2`（或 `KmemAllocSpray` + `4`）后与原始 6 行逐行相等。
6. **git 基线对拍**（`34298e0`）：基线里 `output[4] = {0}` 2 处、`out_count = 4` 2 处、无 `tw_iosurface_call`；当前版本各 1 处。
7. **Linux 探针**（`g++ -std=c++17 -O0 -Wall -Wextra` 真编译真跑）：stub 的 `IOConnectCallMethod` 记录十参；覆盖 —— 成功返回 true、失败返回 false、conn == `g_iosurface_userclient`、selector / inputCnt 透传、input 内容透传、`inputStruct==NULL && inputStructCnt==0`、`outputCnt` 初值 4、`output` 调用前全 0、`outputStruct==NULL && outputStructCnt==NULL`、`empty_kalloc` / `kmem_alloc_spray` 两 wrapper 的 selector 与 input 内容、连续两次调用各自独立清零；探针以 `timewaste_iosurface_call_probe OK` 收尾。

---

## 五、复现命令

```bash
python3 tests/test_timewaste_iosurface_call.py   # [test_timewaste_iosurface_call] checks=48 fails=0
for f in tests/test_*.py; do python3 "$f" >/dev/null || echo "FAIL $f"; done
```

---

## 六、未动面 / 回滚

- 未动：`tw_iosurface_create`、`tw_iosurface_remove_property`、`tw_transpose`、IOSurface selector 枚举值（`CreateSurface=0` / `SetNotify=17` / `EmptyKalloc=22` / `KmemAllocSpray=23` / `RemoveProperty=13`）、调用侧 `tw_iosurface_empty_kalloc(82*1024*1024, huge_key)` 等。
- 回滚：`git revert <本轮 commit>` 即可恢复两处内联 6 行序列。
