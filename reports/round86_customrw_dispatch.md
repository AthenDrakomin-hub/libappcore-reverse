# 第 86 轮：CustomRWRealDeviceKernelMemory.cpp 回调校验转发块收口（CRWDispatch）

- 日期：2026-12-31
- 目标文件：`src/kernel/CustomRWRealDeviceKernelMemory.cpp`（104 → 112 行；`git diff --stat`：9 insertions / 1 deletion）
- 新增测试：`tests/test_customrw_dispatch.py`（79 断言，全绿）
- 基线 commit：`3b929e2`（第 85 轮）
- 依赖：无新增（C++ / std::function；Linux 无 mach 头 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `template <typename Fn, typename Buf>` + `static ssize_t CRWDispatch(const Fn& fn, uint64_t addr, Buf buf, size_t len)`（置于 `namespace kernel {` 之后、构造函数之前；体内 2 行） |
| `ReadUnsafe`（原行 29-32） | 2 行 `if (!read_fn_ \|\| !buf \|\| len == 0) return -1;` + `return read_fn_(addr, buf, len);` | `return CRWDispatch(read_fn_, addr, buf, len);` |
| `WriteUnsafe`（原行 34-37） | 同形块（`write_fn_` / `const void*`） | `return CRWDispatch(write_fn_, addr, buf, len);` |

收口后剥注释全文件 `if (!read_fn_ \|\| !buf \|\| len == 0) return -1;` **1 → 0**、`if (!write_fn_ \|\| !buf \|\| len == 0) return -1;` **1 → 0**、`return -1;` **4 → 3**；新增 `CRWDispatch(` **3**（1 定义 + 2 调用）。

---

## 二、改动明细

### 2.1 新增 helper（行 12-20，`namespace kernel {` 之后、构造函数之前）

```cpp
// 第 86 轮：ReadUnsafe / WriteUnsafe 两处逐字同形的 2 行回调校验与转发
// （if (!read_fn_ || !buf || len == 0) return -1; / return read_fn_(addr, buf, len);，
//   Write 侧仅把 read_fn_ 换成 write_fn_、buf 换成 const void*）
// → 收口为文件内模板函数 CRWDispatch（读写回调签名仅 const 限定不同，故用 Fn/Buf 两个模板参数）。
template <typename Fn, typename Buf>
static ssize_t CRWDispatch(const Fn& fn, uint64_t addr, Buf buf, size_t len) {
    if (!fn || !buf || len == 0) return -1;
    return fn(addr, buf, len);
}
```

### 2.2 调用点 1（`ReadUnsafe`，行 39-41）

```cpp
ssize_t CustomRWRealDeviceKernelMemory::ReadUnsafe(uint64_t addr, void* buf, size_t len) {
    return CRWDispatch(read_fn_, addr, buf, len);
}
```

### 2.3 调用点 2（`WriteUnsafe`，行 43-45）

```cpp
ssize_t CustomRWRealDeviceKernelMemory::WriteUnsafe(uint64_t addr, const void* buf, size_t len) {
    return CRWDispatch(write_fn_, addr, buf, len);
}
```

### 2.4 计数对照（剥注释后）

| 计数键 | 基线 `3b929e2` | 当前 |
|---|---|---|
| `if (!read_fn_ \|\| !buf \|\| len == 0) return -1;` | 1 | 0 |
| `if (!write_fn_ \|\| !buf \|\| len == 0) return -1;` | 1 | 0 |
| `return read_fn_(addr, buf, len);` | 1 | 0 |
| `return write_fn_(addr, buf, len);` | 1 | 0 |
| `CRWDispatch(` | 0 | 3（1 定义 + 2 调用） |
| `return -1;` | 4 | 3（helper 内 1 + `Read`/`Write` 的 CanRead/CanWrite 早退 2） |
| `if (!fn \|\| !buf \|\| len == 0) return -1;` | 0 | 1 |
| `return fn(addr, buf, len);` | 0 | 1 |
| `template <typename Fn, typename Buf>` | 0 | 1 |
| `static ssize_t CRWDispatch(` | 0 | 1 |
| `return CRWDispatch(read_fn_, addr, buf, len);` | 0 | 1 |
| `return CRWDispatch(write_fn_, addr, buf, len);` | 0 | 1 |
| `read_fn_` | 3 | 2（构造函数初始化 + 调用点） |
| `write_fn_` | 3 | 2 |
| `len == 0` | 2 | 1 |
| `if (!CanRead(addr)) return -1;` | 1 | 1 |
| `if (!CanWrite(addr)) return -1;` | 1 | 1 |
| `return ReadUnsafe(addr, buf, len);` | 1 | 1 |
| `return WriteUnsafe(addr, buf, len);` | 1 | 1 |
| 文件行数 | 104 | 112 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉 helper 段（3 行注释 + template + 函数 + 尾空行），再把两处调用换回基线旧 2 行后，**与基线 `3b929e2` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与两处调用点外零改动。
2. **判定逐项一致**：旧 `if (!read_fn_ || !buf || len == 0) return -1;` ⇔ 新 `if (!fn || !buf || len == 0) return -1;`（`fn` 是形参按常量引用绑定的 `read_fn_` / `write_fn_`；`!std::function` 即空目标判断，与旧写法同义）；`!buf` 与 `len == 0` 逐字保留。
3. **转发一致**：旧 `return read_fn_(addr, buf, len);` ⇔ 新 `return fn(addr, buf, len);`（`const Fn&` 调 `std::function::operator()` 为 const 成员，OK）；`WriteUnsafe` 的 `const void*` 由模板参数 `Buf` 推断为 `const void*`，`WriteFunc = std::function<ssize_t(uint64_t, const void*, size_t)>` 签名匹配。
4. **返回类型一致**：`CRWDispatch` 返回 `ssize_t`，与两方法返回类型一致；失败值仍是 `-1`。
5. **调用时机一致**：两方法体内除转调外无其他语句（各剩 1 行）；`Read` / `Write` 的 CanRead/CanWrite 早退与转调不动。

---

## 四、测试覆盖（`tests/test_customrw_dispatch.py`，79 断言）

1. helper 形态：定义唯一；签名 `static ssize_t CRWDispatch(const Fn& fn, uint64_t addr, Buf buf, size_t len)`；`template <typename Fn, typename Buf>` 紧邻 helper 前一行；体内 2 行逐行 == `["if (!fn || !buf || len == 0) return -1;", "return fn(addr, buf, len);"]`；恰 2 个 `return `；恰 1 处 `if (`；含 `!fn` / `!buf` / `len == 0` / `fn(addr, buf, len)`；file-local static。
2. 位置序：`namespace kernel {` < helper < 构造函数 < `Read` < `Write` < `ReadUnsafe` < `WriteUnsafe` < `CanRead` < `CanWrite` < `KallocDataAlloc` < `KmemAllocMultiple`。
3. 两调用点：方法体各只剩 1 行（整行锚定，含缩进 4）：`return CRWDispatch(read_fn_, addr, buf, len);` / `return CRWDispatch(write_fn_, addr, buf, len);`；体内无 `if (`、无 `return -1;`；传 `read_fn_` / `write_fn_`。
4. 20 项计数：基线与当前双对拍（见 2.4 表）。
5. 文本重建等价：删 helper 段 + 两处调用换回旧 2 行 → `rebuilt == base`。
6. git 基线对拍 + 行数：固定 `BASE_COMMIT = "3b929e2"`（不用 HEAD）；基线无 `CRWDispatch`、行数 104 / 当前 112。
7. Linux g++ 探针：抽 helper 原文（补 `template <typename Fn, typename Buf>` 行）+ 真实 `std::function` 读写回调，`g++ -std=c++11 -O0` 真编译真跑，覆盖：
   - read 正常（透传 `len`、回调恰调 1 次、写入 `buf` 可读回 `"READ"`）
   - read 空回调 → `-1` 且回调不被调用（调用计数 0）
   - read 空 buf → `-1`
   - read `len == 0` → `-1`
   - write 正常（透传 `len`、回调恰调 1 次）
   - write 空回调 → `-1` 且不调用
   - write 空 buf → `-1`
   - write `len == 0` → `-1`
   - 回调返回 `-1` / `0` / `4096` 原样透传
   探针以 `customrw_dispatch_probe OK` 收尾。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_customrw_dispatch.py
# → [test_customrw_dispatch] checks=79 fails=0

git diff 3b929e2 -- src/kernel/CustomRWRealDeviceKernelMemory.cpp
# → 9 insertions(+), 1 deletion(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（48 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout 3b929e2 -- src/kernel/CustomRWRealDeviceKernelMemory.cpp PROTOCOL.md
rm -f tests/test_customrw_dispatch.py reports/round86_customrw_dispatch.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `Read` / `Write`（`CanRead` / `CanWrite` 早退 + 转调 `ReadUnsafe` / `WriteUnsafe`）。
- `CanRead`（`addr == 0` / `addr < 0x100000000ULL` 两个低地址判 + `return true;`）、`CanWrite`（转调 `CanRead`）。
- `KallocDataAlloc`（`mach_port_allocate` 失败 printf + `return 0`；`size <= 0x80` 提示 printf + `return (uint64_t)port`；大分配提示两行 printf；`mach_vm_allocate` 失败 → `mach_port_destroy` + `return 0`；成功提示 + `return (uint64_t)addr`）。
- `KmemAllocMultiple`（`!addrs` 早退；`memset(addrs, 0, count * sizeof(uint64_t))`；逐项 `KallocDataAlloc` 统计 `success`；统计 printf）。
- 构造函数（`read_fn_` / `write_fn_` 移动初始化）与析构函数。

**风险**：无协议层改动；自定义读写回调的校验（空回调 / 空 buf / 零长度 → -1）与转发返回值（回调返回值原样透传）逐项不变，tfp0 无关。
