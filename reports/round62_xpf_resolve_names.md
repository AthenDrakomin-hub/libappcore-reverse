# 第 62 轮：XpfPatchfinder 两个解析循环收口（ResolveOffsetSet / ResolveGlobals → ResolveNamesInto）

- 日期：2026-12-31
- 目标文件：`src/kernel/XpfPatchfinder.cpp`（295 → 302 行）
- 新增测试：`tests/test_xpf_patchfinder_refactor.py`（53 断言，全绿）
- 依赖：`<dlfcn.h>` / `dlsym` / `dlopen` → 库本体在 Linux 上可编译，但本轮仍沿用「源码静态对拍 + 片段探针真编译真跑」的测试模式（探针不需要 dlopen，只抽 helper）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `ResolveOffsetSet`（19 项） | 函数体内 11 行循环：取 `kOffsetItemNames[i]` → `if (!name) continue;` → `uint64_t v = 0;` → `ResolveItem(dict, name, &v)` → 写 `out_values[i]` / `out_ok[i]` / `resolved++` → `printf("... resolve_offset_set → %d/%d")` | 空指针守卫 + 两条 `memset` + `return ResolveNamesInto(*this, dict, kOffsetItemNames, (int)kXpfFieldCount, out_values, out_ok, "resolve_offset_set");` |
| `ResolveGlobals`（14 项） | 同上 11 行循环，表换成 `kGlobalItemNames` / `kXpfGlobalCount`，日志串换成 `resolve_globals` | 同形：`return ResolveNamesInto(*this, dict, kGlobalItemNames, (int)kXpfGlobalCount, out_values, out_ok, "resolve_globals");` |
| 新增 | — | `static int ResolveNamesInto(XpfPatchfinder& pf, void* dict, const char* const* names, int count, uint64_t* out_values, bool* out_ok, const char* tag)` |

两处循环体逐行相同（仅表名、长度与日志标签不同），收口后 **全文件 `ResolveItem(dict` 直调只剩 helper 内 1 处**。

---

## 二、改动明细

### 2.1 新增 helper（紧随 `XpfPatchfinder::ResolveItem` 定义之后）

```cpp
// 把 names[0..count) 里非空项逐个用 pf.ResolveItem 解析, 命中则写 out_values[i] / out_ok[i];
// 返回命中数（ResolveOffsetSet 19 项 / ResolveGlobals 14 项共用）
static int ResolveNamesInto(XpfPatchfinder& pf, void* dict,
                            const char* const* names, int count,
                            uint64_t* out_values, bool* out_ok,
                            const char* tag) {
    int resolved = 0;
    for (int i = 0; i < count; i++) {
        const char* name = names[i];
        if (!name) continue;                       // xpf 字典无同名项 → 留给 lara.offset 覆盖
        uint64_t v = 0;
        if (pf.ResolveItem(dict, name, &v)) {
            out_values[i] = v;
            out_ok[i] = true;
            resolved++;
        }
    }
    printf("[*] XpfPatchfinder: %s → %d/%d\n", tag, resolved, count);
    return resolved;
}
```

- 不做 `memset`（清零留在调用点，保证调用方对数组的初始化语义由调用点明示）。
- `count` 传 `(int)kXpfFieldCount` = 19 / `(int)kXpfGlobalCount` = 14（枚举值，`include/kernel/XpfPatchfinder.h`）。

### 2.2 `ResolveOffsetSet` 改写

```cpp
int XpfPatchfinder::ResolveOffsetSet(void* dict, uint64_t* out_values, bool* out_ok) {
    if (!out_values || !out_ok) return 0;
    memset(out_values, 0, sizeof(uint64_t) * kXpfFieldCount);
    memset(out_ok, 0, sizeof(bool) * kXpfFieldCount);
    return ResolveNamesInto(*this, dict, kOffsetItemNames, (int)kXpfFieldCount,
                            out_values, out_ok, "resolve_offset_set");
}
```

### 2.3 `ResolveGlobals` 改写

```cpp
int XpfPatchfinder::ResolveGlobals(void* dict, uint64_t* out_values, bool* out_ok) {
    if (!out_values || !out_ok) return 0;
    memset(out_values, 0, sizeof(uint64_t) * kXpfGlobalCount);
    memset(out_ok, 0, sizeof(bool) * kXpfGlobalCount);
    return ResolveNamesInto(*this, dict, kGlobalItemNames, (int)kXpfGlobalCount,
                            out_values, out_ok, "resolve_globals");
}
```

### 2.4 未改项

- `kOffsetItemNames[19]`（18 项 `nullptr` + 1 项 `"kernelStruct.task.itk_space"`）与 `kGlobalItemNames[14]` 表内容未动。
- `ResolveItem` 成员定义（`if (!handle_ || !fn_item_resolve_ || !dict || !itemName || !outValue) return false;`）未动。
- `StartWithStoredKernelPath` / `StoredKernelPath` / `SupportedByPredicate` 等未动。

---

## 三、语义等价性核对

| 项 | 原行为 | 收口后 | 等价性 |
|---|---|---|---|
| 空指针守卫 | `if (!out_values || !out_ok) return 0;` | 同，留在调用点 | 相同 |
| 数组清零 | 两条 `memset` 在函数开头 | 同，仍留调用点 | 相同 |
| 跳过空项 | `if (!name) continue;` | helper 内同句 | 相同（19 项表里 18 个 nullptr → 仅 1 次 `ResolveItem` 调用，与原来一致） |
| `ResolveItem` 调用 | `ResolveItem(dict, name, &v)`（隐式 `this`） | `pf.ResolveItem(dict, name, &v)`（`*this` 显式传入） | 同一个成员函数、同一组实参 |
| 写入位置 | 仅在命中时写 `out_values[i]` / `out_ok[i]` | 同（未命中 / nullptr 项不写） | 相同 |
| 计数 | `resolved++` 仅命中时 | 同 | 相同 |
| 日志 | `printf("[*] XpfPatchfinder: resolve_offset_set → %d/%d\n", resolved, (int)kXpfFieldCount);` | `printf("[*] XpfPatchfinder: %s → %d/%d\n", tag, resolved, count);` 且 tag=`"resolve_offset_set"`、count=`(int)kXpfFieldCount` | 输出文本逐字相同 |
| 返回值 | `return resolved;` | 同 | 相同 |

---

## 四、测试对拍（`tests/test_xpf_patchfinder_refactor.py`，53 断言）

1. **静态对拍**
   - 前提：include、namespace、收尾注释。
   - helper 形态 11 条：`int resolved = 0;`、`for (int i = 0; i < count; i++) {`、`const char* name = names[i];`、`if (!name) continue;`、`uint64_t v = 0;`、`if (pf.ResolveItem(dict, name, &v)) {`、`out_values[i] = v;`、`out_ok[i] = true;`、`resolved++;`、printf 带 `%s → %d/%d` + tag/resolved/count、`return resolved;`；反向：helper 内无 `memset`、不出现 `ResolveOffsetSet`/`ResolveGlobals`。
   - `ResolveOffsetSet`：守卫 + 两条 `memset(... kXpfFieldCount)` + `return ResolveNamesInto(*this, dict, kOffsetItemNames, (int)kXpfFieldCount,` + `out_values, out_ok, "resolve_offset_set");`；反向 4 条（`for (int i` / `ResolveItem(dict` / `resolved` / `printf` 清零）。
   - `ResolveGlobals`：同形 7 条（`kGlobalItemNames` / `(int)kXpfGlobalCount` / `"resolve_globals"`）。
   - 表定义 `kOffsetItemNames[kXpfFieldCount]` / `kGlobalItemNames[kXpfGlobalCount]` 仍存在；header 里两个枚举常量存在。
   - 计数：`ResolveNamesInto(` == 3（1 定义 + 2 调用）；`ResolveItem(dict` == 1（helper 内）。
   - 位置：`XpfPatchfinder::ResolveItem(` < `static int ResolveNamesInto(` < `XpfPatchfinder::ResolveOffsetSet(` < `XpfPatchfinder::ResolveGlobals(`。
2. **Linux 探针**（`.slb-scratch/xpf_patchfinder_refactor_probe.cpp`，g++ -std=c++17 真编译真跑）
   - 抽 helper 原文；前置最小 `XpfPatchfinder` stub：`ResolveItem` 记录调用次数 / `last_dict` / `last_name`，只认 `"kernel"` 前缀，命中时 `*outValue = 0x1000 + strlen(itemName)`。
   - 混合表 6 项（未命中 / nullptr / 命中 / 命中 / 未命中 / 命中）：命中数 3、`ResolveItem` 调 5 次（nullptr 项不调）、未命中项 `out_ok`/`out_values` 保持初值（true / 0xDEAD）、命中项值 == `0x1000 + strlen(name)`、`dict` 透传（`last_dict == &fake_dict`）。
   - `count = 0` → 返回 0、`ResolveItem` 调 0 次、out 数组不动。
   - 全 `nullptr` 表 3 项 → 返回 0、`ResolveItem` 调 0 次。
   - 全命中 2 项 → 返回 2、`ResolveItem` 调 2 次、`out_ok` 全 true。
   - stdout 断言：`[*] XpfPatchfinder: resolve_offset_set → 3/6` 与 `[*] XpfPatchfinder: resolve_globals → 2/2` 两行均出现（日志格式与原来逐字一致）。
   - 收尾输出 `xpf_patchfinder_refactor_probe OK`。

---

## 五、踩坑

1. 探针首次编译报 `ResolveNamesInto cannot be used as a function` / `XpfPatchfinder was not declared`：stub 类原先写在 `PROBE` 里（helper 之后）→ 探针拼装改为「头文件 + stub 类 + helper 原文 + main」。
2. 探针断言 `oks[0] == false` 写错：未命中时 helper 不写 `out_ok`，初值是 `true`，应断言「保持初值不动」而不是「变 false」——改为 `oks[0] == true && vals[0] == 0xDEADULL`。

---

## 六、未改项与遗留

- `XpfPatchfinder.cpp` 其余部分（`Load` dlsym 序列、`xpf_dlsym` 降级分支、`SupportedByPredicate` 的谓词循环）均单处，无重复块。
- 全文件 `xpf_dlsym` 6 次调用同形但目标函数名/成员各不同，不作收口。
- 其他候选文件（`DataCollector.cpp` / `FilesystemServer.cpp` / `TimeWasteExploit.cpp` / `SockPortStrategy.cpp`）扫描后留待后续轮次。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_xpf_patchfinder_refactor.py       # checks=53 fails=0
python3 tests/test_globals_behavior.py               # 回归（XpfPatchfinder 14 全局项）
python3 tests/test_xpf_useroffset.py                 # 回归
python3 tests/test_docs_build_protocol.py            # 回归（PROTOCOL 同步）
```

本轮全量回归 24 个脚本全绿（见 commit 前输出）。
