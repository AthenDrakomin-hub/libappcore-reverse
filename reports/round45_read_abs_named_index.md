# 第 45 轮：`ReadU64Abs` / `ReadU32Abs` 收口 `ReadAbsAt<T>` + 样本键名转下标收口 `NamedSampleIndex`

> 承接：第 44 轮报告 `reports/round44_read_field_at.md` §六 第 1、2 项 ——
> 「`ReadU64Abs` / `ReadU32Abs` 可评估抽 `ReadAbsAt<T>`」与
> 「`SampleOffsetForName` / `ReadSampleNamedU64` / `ReadSampleNamedU32` 的 `offset_key == nullptr`
> 守卫 + 名字转下标可抽 `NamedIndex(const char*)`」。
> 本轮把两处一起收口，**公开行为与返回值逐项不变**。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 改动文件 | `src/kernel/KernelStructAccessor.cpp`、`tests/test_kernel_struct_accessor.py`（222 → **227**）、`tests/test_sample_struct_groups.py`（218 → **222**） |
| 新增模板 | `template <typename T> inline bool ReadAbsAt(IKernelMemory* km, uint64_t addr, T* out)` |
| 新增骨架 | `inline int NamedSampleIndex(const char* offset_key)`（`nullptr` → -1；否则 `SampleIndexForName(offset_key)`） |
| 改写函数 | `ReadU64Abs` / `ReadU32Abs` → `ReadAbsAt<uint64_t/uint32_t>(km_, addr, out)`；`SampleOffsetForName` / `ReadSampleNamedU64` / `ReadSampleNamedU32` → 直接传 `NamedSampleIndex(offset_key)` |
| 语义 | **零变化**（`addr == 0` / `out == nullptr` / `offset_key == nullptr` 早退等价，见 §三） |
| 公共头文件 | **未改**（`KernelStructAccessor.h` / `SampleStructGroups.h` 均未动） |
| 测试 | 227 + 222 断言全绿；C++ 单测 198 原样通过 |
| 文档 | `PROTOCOL.md` §1.3 第 44 轮段后补第 45 轮说明 |
| 回归 | 15/15 全绿（见 §四） |

---

## 二、改动明细

### 2.1 `ReadAbsAt<T>`（匿名命名空间，紧跟第 44 轮 `WriteFieldAt` 之后）

```cpp
// ---- 第 45 轮：绝对地址读共享骨架（ReadU64Abs / ReadU32Abs 共用）----------
//   addr == 0 / out == nullptr → false（不发读请求）；先读到临时量再回写，
//   读失败时不污染 *out（与原逐函数实现一致）。
template <typename T>
inline bool ReadAbsAt(IKernelMemory* km, uint64_t addr, T* out) {
    if (out == nullptr || addr == 0) return false;
    T v = 0;
    if (!ReadBytes(km, addr, &v, sizeof(v))) return false;
    *out = v;
    return true;
}
```

改前（两函数各 6 行）：
```cpp
bool KernelStructAccessor::ReadU64Abs(uint64_t addr, uint64_t* out) const {
    if (out == nullptr || addr == 0) return false;
    uint64_t v = 0;
    if (!ReadBytes(km_, addr, &v, sizeof(v))) return false;
    *out = v;
    return true;
}
// ReadU32Abs 同构（uint32_t）
```
改后：
```cpp
bool KernelStructAccessor::ReadU64Abs(uint64_t addr, uint64_t* out) const {
    return ReadAbsAt<uint64_t>(km_, addr, out);
}

bool KernelStructAccessor::ReadU32Abs(uint64_t addr, uint32_t* out) const {
    return ReadAbsAt<uint32_t>(km_, addr, out);
}
```

### 2.2 `NamedSampleIndex`（匿名命名空间，紧跟 `ReadAbsAt` 之后）

```cpp
// ---- 第 45 轮：样本偏移键名 → 80 表下标 的统一入口 -------------------------
//   offset_key == nullptr → -1（SampleOffset / ReadSampleU64 / ReadSampleU32 均以 idx<0 早退）；
//   未知名 → SampleIndexForName 自身返回 -1。
inline int NamedSampleIndex(const char* offset_key) {
    if (offset_key == nullptr) return -1;
    return SampleIndexForName(offset_key);
}
```

改前：
```cpp
uint64_t KernelStructAccessor::SampleOffsetForName(const char* offset_key) const {
    if (offset_key == nullptr) return 0;
    return SampleOffset(SampleIndexForName(offset_key));
}
bool KernelStructAccessor::ReadSampleNamedU64(uint64_t base, const char* offset_key, uint64_t* out) const {
    if (offset_key == nullptr) return false;
    return ReadSampleU64(base, SampleIndexForName(offset_key), out);
}
bool KernelStructAccessor::ReadSampleNamedU32(uint64_t base, const char* offset_key, uint32_t* out) const {
    if (offset_key == nullptr) return false;
    return ReadSampleU32(base, SampleIndexForName(offset_key), out);
}
```
改后：
```cpp
uint64_t KernelStructAccessor::SampleOffsetForName(const char* offset_key) const {
    return SampleOffset(NamedSampleIndex(offset_key));
}
bool KernelStructAccessor::ReadSampleNamedU64(uint64_t base, const char* offset_key, uint64_t* out) const {
    return ReadSampleU64(base, NamedSampleIndex(offset_key), out);
}
bool KernelStructAccessor::ReadSampleNamedU32(uint64_t base, const char* offset_key, uint32_t* out) const {
    return ReadSampleU32(base, NamedSampleIndex(offset_key), out);
}
```

---

## 三、语义等价性核对

### 3.1 `ReadAbsAt<T>`

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `out == nullptr` | `return false` | 模板内 `if (out == nullptr || addr == 0) return false;` | ✓ |
| `addr == 0` | `return false`（不发读） | 同 | ✓ |
| 读失败（`ReadBytes` 返回 false / 短读） | 返回 false，`*out` 未被改写 | 同（先写临时量 `v`） | ✓ |
| `km_ == nullptr` | `ReadBytes` 内 `km == nullptr` → false | 同 | ✓ |
| 读成功 | `*out = v; return true;` | 同 | ✓ |

### 3.2 `NamedSampleIndex` + 三处转发

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `offset_key == nullptr` | 三个方法各自 `if (offset_key == nullptr) return 0/false;` | `NamedSampleIndex(nullptr) == -1` → `SampleOffset(-1)` 走 `idx < 0` 守卫返回 0；`ReadSampleU64/U32(base, -1, out)` → `SampleOffset(-1) == 0` → `ReadAtOffset` 的 `off == 0` 早退返回 false | ✓ |
| 未知键名 | `SampleIndexForName` 返回 -1 → `SampleOffset(-1) == 0` / `Read*` false | 同（`NamedSampleIndex` 透传 -1） | ✓ |
| 已知键名 | `SampleIndexForName` 返回下标 → 正常读 | 同 | ✓ |
| `SampleOffsetForName` 返回类型 | `uint64_t` 0 | 同 | ✓ |

注：`ReadSampleU64` / `ReadSampleU32` 自身的 `if (out == nullptr || base == 0) return false;` 仍在（第 41 轮原样），
所以 `out == nullptr` / `base == 0` 的早退顺序不变。

---

## 四、测试对拍改动与全量回归

### 4.1 `tests/test_kernel_struct_accessor.py`（222 → **227**，+5）

原「`for fn in ("ReadU64Abs", "ReadU32Abs"): check("addr == 0" in b)`」两条替换为第 45 轮段：
- `ReadU64Abs` 体含 `ReadAbsAt<uint64_t>(km_, addr, out)`、`ReadU32Abs` 体含 `ReadAbsAt<uint32_t>(km_, addr, out)`（2 条）；
- `free_func_body(cpp, "ReadAbsAt")` 非空（1 条）+ 体内 `out == nullptr || addr == 0`、
  `ReadBytes(km, addr, &v, sizeof(v))`、`*out = v;`（3 条）；
- `template <typename T>\ninline bool ReadAbsAt(` 存在（1 条）。
（净 +4：原 2 条 × 1 = 2，新 2 + 1 + 3 + 1 = 7，222 − 2 + 7 = 227。）

### 4.2 `tests/test_sample_struct_groups.py`（218 → **222**，+4）

- `SampleOffsetForName` 断言改为 `SampleOffset(NamedSampleIndex(offset_key))`；
- `ReadSampleNamedU64/U32` 断言改为 `ReadSample{U64,U32}(base, NamedSampleIndex(offset_key), out)`；
- 新增 `NamedSampleIndex` 骨架段：`free_func_body` 非空 + `offset_key == nullptr` 与 `return -1;` +
  `SampleIndexForName(offset_key)`（3 条）；
- 反向：三方法体内不再出现 `offset_key == nullptr`（3 条）。

### 4.3 本轮两文件实测

```
[kernel_struct_accessor_test] checks=198 fails=0
[test_kernel_struct_accessor] checks=227 fails=0
[test_sample_struct_groups] checks=222 fails=0
```

### 4.4 全量回归（15/15 全绿）

```
test_1337_simulator.py            RESULT: PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98   （C++ 251）
test_kernel_struct_accessor.py    227  （C++ 198）  ← 本轮
test_keychain_parser.py           OK
test_sample_offsets.py            118  （C++ 293）
test_sample_struct_groups.py      222  （C++ 381）  ← 本轮
test_sample_wiring.py             57   （C++ 120）
test_securityd_path.py            80   （C++ 135）
test_status_offsets.py            210  （C++ 51）
test_ucred_stealer_accessor.py    146  （C++ 89）
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 五、未改项与遗留

- `KernelStructAccessor.h` / `SampleStructGroups.h` 未改：`ReadAbsAt` / `NamedSampleIndex` 都是 `.cpp` 匿名命名空间
  内的实现细节。
- `SampleIndexForName` 本体（`SampleStructGroups.cpp`）未改：它自身已有 `nullptr` → -1 守卫，`NamedSampleIndex`
  只是在访问器侧提供统一入口（避免三个方法各写一遍守卫）。
- 下一步候选：
  1. `KernelUcredStealer::BackupLabel` / `PatchLabel` / `RestoreLabel` 的 2 项 label 指针
     （`UcredLabelSandbox` / `UcredLabelAMFI` + `SetLabelSandbox` / `SetLabelAMFI`）可并入
     `kUcredIdFields` 式表驱动（第 43 轮 §六 第 2 项）；
  2. `KernelStructAccessor::SampleOffsetForField` / `ReadSampleFieldU64` / `ReadSampleFieldU32`
     的「`SampleIndexForField(field_index)` → `idx < 0` 早退」可抽 `FieldSampleIndex(int)`；
  3. `tests/test_status_offsets.py` 3c / 3d / 3f / 3g 四段可表驱动化。

---

## 六、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse

timeout 300 python3 tests/test_kernel_struct_accessor.py
timeout 300 python3 tests/test_sample_struct_groups.py

git diff HEAD -- src/kernel/KernelStructAccessor.cpp tests/test_kernel_struct_accessor.py tests/test_sample_struct_groups.py

for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -1; done
```
