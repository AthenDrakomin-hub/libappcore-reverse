# 第 85 轮：RealDeviceKernelMemory.cpp kr 失败分支收口（KRResult）

- 日期：2026-12-31
- 目标文件：`src/kernel/RealDeviceKernelMemory.cpp`（77 → 78 行；`git diff --stat`：9 insertions / 8 deletions）
- 新增测试：`tests/test_realkmem_kr_result.py`（79 断言，全绿）
- 基线 commit：`9193234`（第 84 轮）
- 依赖：无新增（C++ / mach_vm；Linux 无 mach 头 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static ssize_t KRResult(kern_return_t kr, ssize_t ok)`（置于 `namespace kernel {` 之后、构造函数之前；体内 1 行三目） |
| `ReadUnsafe`（原行 41-44） | 3 行 `if (kr != KERN_SUCCESS) { return -1; }` + `return (ssize_t)out_size;` | `return KRResult(kr, (ssize_t)out_size);` |
| `WriteUnsafe`（原行 57-60） | 同形块 + `return (ssize_t)len;` | `return KRResult(kr, (ssize_t)len);` |

收口后剥注释全文件 `if (kr != KERN_SUCCESS) {` **2 → 0**、`return -1;` **6 → 4**；新增 `KRResult(` **3**（1 定义 + 2 调用）。

---

## 二、改动明细

### 2.1 新增 helper（行 11-16，`namespace kernel {` 之后、构造函数之前）

```cpp
// 第 85 轮：ReadUnsafe / WriteUnsafe 两处逐字同形的 3 行 kr 失败分支
// （if (kr != KERN_SUCCESS) { return -1; }）
// → 收口为文件内 static 函数 KRResult（成功返回 ok，失败返回 (ssize_t)-1）。
static ssize_t KRResult(kern_return_t kr, ssize_t ok) {
    return kr == KERN_SUCCESS ? ok : (ssize_t)-1;
}
```

### 2.2 调用点 1（`ReadUnsafe`，行 48）

```cpp
    mach_vm_size_t out_size = 0;
    kern_return_t kr = mach_vm_read_overwrite(
        tfp0_,
        (mach_vm_address_t)addr,
        (mach_vm_size_t)len,
        (mach_vm_address_t)buf,
        &out_size
    );

    return KRResult(kr, (ssize_t)out_size);
}
```

### 2.3 调用点 2（`WriteUnsafe`，行 61）

```cpp
    kern_return_t kr = mach_vm_write(
        tfp0_,
        (mach_vm_address_t)addr,
        (vm_offset_t)buf,
        (mach_msg_type_number_t)len
    );

    return KRResult(kr, (ssize_t)len);
}
```

### 2.4 计数对照（剥注释后）

| 计数键 | 基线 `9193234` | 当前 |
|---|---|---|
| `if (kr != KERN_SUCCESS) {` | 2 | 0 |
| `return -1;` | 6 | 4（入口早退 2 + `Read`/`Write` 的 CanRead/CanWrite 早退 2） |
| `KRResult(` | 0 | 3（1 定义 + 2 调用） |
| `return KRResult(kr, (ssize_t)out_size);` | 0 | 1 |
| `return KRResult(kr, (ssize_t)len);` | 0 | 1 |
| `return kr == KERN_SUCCESS ? ok : (ssize_t)-1;` | 0 | 1 |
| `static ssize_t KRResult(kern_return_t kr, ssize_t ok) {` | 0 | 1 |
| `kern_return_t kr = mach_vm_read_overwrite(` | 1 | 1 |
| `kern_return_t kr = mach_vm_write(` | 1 | 1 |
| `if (tfp0_ == MACH_PORT_NULL \|\| buf == nullptr \|\| len == 0) return -1;` | 2 | 2 |
| `mach_vm_read_overwrite(` | 1 | 1 |
| `mach_vm_write(` | 1 | 1 |
| `(ssize_t)out_size` | 1 | 1 |
| `(ssize_t)len` | 1 | 1 |
| `if (!CanRead(addr)) return -1;` | 1 | 1 |
| `if (!CanWrite(addr)) return -1;` | 1 | 1 |
| `return ReadUnsafe(addr, buf, len);` | 1 | 1 |
| `return WriteUnsafe(addr, buf, len);` | 1 | 1 |
| 文件行数 | 77 | 78 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉 helper 段（3 行注释 + 函数 + 尾空行），再把两处调用换回基线旧 4 行后，**与基线 `9193234` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与两处调用点外零改动。
2. **判定逐项一致**：旧 `if (kr != KERN_SUCCESS) { return -1; }` + `return (ssize_t)X;` ⇔ 新 `return kr == KERN_SUCCESS ? X : (ssize_t)-1;`（`kr` 非 0 → -1；`kr == 0` → 原值透传，含 0 / 负值）。
3. **输出类型一致**：旧 `(ssize_t)out_size` / `(ssize_t)len` 的强转仍留在调用点，helper 第二参已是 `ssize_t`。
4. **失败分支的返回码一致**：旧 `return -1;`（int 字面量隐式转 `ssize_t`）⇔ 新 `(ssize_t)-1`。
5. **调用时机一致**：两处都在 mach_vm 调用之后、方法体最后一条语句；入口早退（`tfp0_ == MACH_PORT_NULL || buf == nullptr || len == 0`）不动。

---

## 四、测试覆盖（`tests/test_realkmem_kr_result.py`，79 断言）

1. helper 形态：定义唯一；签名 `static ssize_t KRResult(kern_return_t kr, ssize_t ok)`；体内 1 行 == `return kr == KERN_SUCCESS ? ok : (ssize_t)-1;`；恰 1 个 `return `；无 `if (`；含 `(ssize_t)-1` 与 `kr == KERN_SUCCESS`；file-local static。
2. 位置序：`namespace kernel {` < helper < 构造函数 < `ReadUnsafe` < `WriteUnsafe` < `CanRead` < `CanWrite`。
3. 两调用点：整行 `return KRResult(kr, (ssize_t)out_size);` / `return KRResult(kr, (ssize_t)len);` 各恰 1 处（行级锚定，含缩进 4）；旧 `if (kr != KERN_SUCCESS) {` 清零；体内 `return -1;` 只剩入口早退 1 个；`KRResult(` 只在末行；保留段（`mach_vm_read_overwrite(` / `&out_size` / `mach_vm_write(` / `(vm_offset_t)buf` / `(mach_msg_type_number_t)len` / 入口早退）逐项在；顺序 入口早退 < mach_vm 调用 < KRResult 调用。
4. 18 项计数：基线与当前双对拍（见 2.4 表）。
5. 文本重建等价：删 helper 段 + 两处调用换回旧 4 行 → `rebuilt == base`。
6. git 基线对拍 + 行数：固定 `BASE_COMMIT = "9193234"`（不用 HEAD）；基线无 `KRResult`、行数 77 / 当前 78。
7. Linux g++ 探针：抽 helper 原文 + `kern_return_t` / `KERN_SUCCESS` / `ssize_t` stub，`g++ -std=c++11 -O0` 真编译真跑，8 个用例：`kr=0` 透传 ok 0 / 1 / 4096 / -7；`kr=1`(KERN_FAILURE) / `5`(KERN_INVALID_ARGUMENT) / `14`(KERN_NO_ACCESS) / `-1` → 全部 -1；探针以 `realkmem_kr_result_probe OK` 收尾。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_realkmem_kr_result.py
# → [test_realkmem_kr_result] checks=79 fails=0

git diff 9193234 -- src/kernel/RealDeviceKernelMemory.cpp
# → 9 insertions(+), 8 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（47 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout 9193234 -- src/kernel/RealDeviceKernelMemory.cpp PROTOCOL.md
rm -f tests/test_realkmem_kr_result.py reports/round85_realkmem_kr_result.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `Read` / `Write`（`CanRead` / `CanWrite` 早退 + 转调 `ReadUnsafe` / `WriteUnsafe`）。
- 两处入口早退 `if (tfp0_ == MACH_PORT_NULL || buf == nullptr || len == 0) return -1;`。
- `mach_vm_read_overwrite` 五入参（`tfp0_` / `(mach_vm_address_t)addr` / `(mach_vm_size_t)len` / `(mach_vm_address_t)buf` / `&out_size`）与 `mach_vm_write` 四入参（`tfp0_` / `(mach_vm_address_t)addr` / `(vm_offset_t)buf` / `(mach_msg_type_number_t)len`）。
- `CanRead`（`addr == 0` / `addr < 0x100000000ULL` 两个低地址判 + `return true;`）、`CanWrite`（转调 `CanRead`）。
- 构造函数（`tfp0_` 初始化）与析构函数（不关闭 tfp0）。

**风险**：无协议层改动；内核内存读写返回值（成功字节数 / -1）逐项不变，tfp0 行为不变。
