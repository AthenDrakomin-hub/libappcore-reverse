# 第 26 轮：`KernelStructAccessor::SetLabelSandbox / SetLabelAMFI` —— label setter 族补齐

> 承接：第 25 轮报告 `reports/round25_sample_struct_groups.md` §七 第 1 项
> ——「`KernelStructAccessor` 的 setter 族仍缺 label 两个 perpolicy 指针的写入口
> （`SetLabelSandbox` / `SetLabelAMFI`，对应 `LabelSandbox() / LabelAMFI()`）」。
> 第 20 轮起 `KernelStructAccessor` 已有 `UcredLabelSandbox` / `UcredLabelAMFI` 两个读入口，
> 以及 `SetUcredUID / SetUcredGID`（20 轮）、`SetUcredGroups`（21 轮）、`SetUcredRUID / SetUcredSVUID`（23 轮）。
> 本轮补上 `cr_label` 两个 perpolicy 指针（`l_perpolicy[0]` sandbox / `l_perpolicy[1]` AMFI）的写入口，
> ucred 的 8 个字段（uid / ruid / svuid / gid / groups / label×2 + 读）读写覆盖闭环。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新增成员 | `KernelStructAccessor::SetLabelSandbox(uint64_t ucred, uint64_t label)` / `SetLabelAMFI(uint64_t ucred, uint64_t label)` |
| 实现语义 | `off_ == nullptr` → false；否则 `WriteU64(ucred, off_->LabelSandbox() / off_->LabelAMFI(), label)`（偏移 0 / base 0 → `WriteU64` 早退不写） |
| 消费入口 | `UcredLabelSandbox` / `UcredLabelAMFI` 的对偶写入口；与 19 字段 `IOffsetProvider::LabelSandbox()/LabelAMFI()`（硬编码表均 `0x78` / `0x80`）对齐 |
| 成员数 | `KernelStructAccessor` 非内联成员 45 → **47** |
| 测试 | `tests/kernel_struct_accessor_test.cpp` 179 → **198 断言**；`tests/test_kernel_struct_accessor.py` 163 → **167 断言**（成员集合 47） |
| 回归 | 全部 15 个测试脚本全绿（见 §四） |

---

## 二、改动明细

### 2.1 `include/kernel/KernelStructAccessor.h`（+4）

```cpp
    // cr_label 的两个 perpolicy 偏移（LabelSandbox / LabelAMFI）
    bool UcredLabelSandbox(uint64_t ucred, uint64_t* out) const;
    bool UcredLabelAMFI(uint64_t ucred, uint64_t* out) const;
    // 第 26 轮：cr_label 两个 perpolicy 指针的写入口（label setter 族补齐；
    //   偏移 0 / base 0 → WriteU64 早退不写）
    bool SetLabelSandbox(uint64_t ucred, uint64_t label) const;
    bool SetLabelAMFI(uint64_t ucred, uint64_t label) const;
```

### 2.2 `src/kernel/KernelStructAccessor.cpp`（+11）

```cpp
// 第 26 轮：cr_label 两个 perpolicy 指针的写入口（偏移 0 → WriteU64 早退，不写）
bool KernelStructAccessor::SetLabelSandbox(uint64_t ucred, uint64_t label) const {
    if (off_ == nullptr) return false;
    return WriteU64(ucred, off_->LabelSandbox(), label);
}

bool KernelStructAccessor::SetLabelAMFI(uint64_t ucred, uint64_t label) const {
    if (off_ == nullptr) return false;
    return WriteU64(ucred, off_->LabelAMFI(), label);
}
```

**语义要点**：
- 用 `WriteU64`（label 指针是 8 字节 `uint64_t`），`off == 0` / `base == 0` / `km == nullptr` 全部早退返回 false，**不下发写请求**。
- 与读入口 `UcredLabelSandbox / UcredLabelAMFI` 对称（同为 `ReadU64(ucred, off_->LabelSandbox()/LabelAMFI(), out)`），故测试用「写 → 读回」闭环校验。

### 2.3 测试更新

**`tests/kernel_struct_accessor_test.cpp`（179 → 198，+19 断言）**：
- 正常表（iOS 15 硬编码表，`LabelSandbox=0x78` / `LabelAMFI=0x80`）：
  - `SetLabelSandbox(UCRED, 0)` / `SetLabelAMFI(UCRED, 0)` → 读回 0（2 + 2 断言）
  - 写非 0：`0x1234000000ULL` / `0x5678000000ULL` → `UcredLabelSandbox` / `UcredLabelAMFI` 读回等于入参（4 断言，防 setter 忽略入参退化）
  - `SetLabelSandbox(0, 1)` / `SetLabelAMFI(0, 1)` → false（base == 0）
  - `KernelStructAccessor(nullptr, nullptr)` 两个 setter → false（off_ == nullptr）
  - 还原 `0xaa00` / `0xbb00` 并读回校验（4 断言，确保后续断言不受污染）
- 占位表（iOS 17 RuntimeXpf，全 0 偏移）：
  - `!acc17.SetLabelSandbox(UCRED, 0)`、`!acc17.SetLabelAMFI(UCRED, 0)` 且 `km17.write_calls == wbefore`（零写请求守卫）

**`tests/test_kernel_struct_accessor.py`（163 → 167，+4 断言）**：
- `EXPECT_METHODS` 加 `SetLabelSandbox`、`SetLabelAMFI` 两项；
- 成员数断言 `len(EXPECT_METHODS) == 45` → **`== 47`**；
- 头文件声明 / `.cpp` 实现的 `KernelStructAccessor::<name>(` 对拍自动覆盖两个新方法。

---

## 三、判读（怎么知道成功）

```bash
python3 tests/test_kernel_struct_accessor.py
# [kernel_struct_accessor_test] checks=198 fails=0
# [test_kernel_struct_accessor] checks=167 fails=0

grep -n "SetLabelSandbox\|SetLabelAMFI" include/kernel/KernelStructAccessor.h src/kernel/KernelStructAccessor.cpp
# 4 行：.h 2 条声明 + .cpp 2 条实现
```

---

## 四、全量回归（第 26 轮收尾实测，15 个脚本）

```
test_1337_simulator.py            PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          251 (C++) + 98
test_kernel_struct_accessor.py    198 (C++) + 167   ← 本轮 179 → 198 / 163 → 167
test_keychain_parser.py           OK (11 tests)
test_sample_offsets.py            293 (C++) + 118
test_sample_struct_groups.py      151                （含 C++ 295 断言）
test_sample_wiring.py             120 (C++) + 57
test_securityd_path.py            135 (C++) + 80
test_status_offsets.py            29 (C++) + 58
test_ucred_stealer_accessor.py    48 (C++) + 72
test_version_coverage.py          72 (C++) + 20
test_xpf_useroffset.py            151 (C++) + 68
```

---

## 五、踩坑

1. **测试里的 label 初值污染**：`tests/kernel_struct_accessor_test.cpp` 第 3 段开头的
   `CHECK(acc.UcredLabelSandbox(UCRED, &v) && v == 0xaa00);`（`0x78`）与 `0xbb00`（`0x80`）
   是输入夹具；本轮新增 setter 断言里把两个 label 写成 `0` 和 `0x1234000000/0x5678000000` 后，
   若不还原，后续读断言会踩到被改过的值 → 收尾补了 `0xaa00` / `0xbb00` 两条还原 + 读回校验。
2. `WriteU64` 已有「`off == 0 || base == 0` 早退」守卫，所以 `SetLabelSandbox` 只需判 `off_ == nullptr`，
   不必重复判偏移（与 `SetUcredRUID/SetUcredSVUID` 同构）。
3. 本轮只改 `KernelStructAccessor.h/.cpp` 与两份测试，**没有新增 `.h`** →
   `README.md` 头文件计数（45）与 `CMakeLists.txt` 都不用动，`test_docs_consistency.py` / `CMakeLists` 相关断言自动绿。

---

## 六、后续（下一轮候选）

1. `status` / `version` 输出追加 `runtime=<bool>`（`IOffsetProvider::RequiresRuntimeResolve()`），
   把「当前走硬编码表还是 RuntimeXpf 占位表」也暴露给训练端（承接第 22 / 24 轮的 `offsets=` / `sample=` 段）；
2. `SampleStructGroups` 与 19 字段 `IOffsetProvider` 的桥接表（组级解析数 ↔ `FieldSampleName[19]` 的对应关系）；
3. `KernelUcredStealer` 若后续需要 label 写（sandbox / AMFI 逃逸路径），可直接消费本轮两个 setter；
4. `tests/test_sample_struct_groups.py` 可加 `SampleStructGroupAt(i)->count` 的统计对拍。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/KernelStructAccessor.h` | +4（`SetLabelSandbox` / `SetLabelAMFI` 声明 + 第 26 轮注释） |
| `src/kernel/KernelStructAccessor.cpp` | +11（两个 setter 实现） |
| `tests/kernel_struct_accessor_test.cpp` | +28（179 → 198 断言） |
| `tests/test_kernel_struct_accessor.py` | +4 / −1（成员 45 → 47；163 → 167 断言） |
| `reports/round26_label_setters.md` | 新增（本文件） |
