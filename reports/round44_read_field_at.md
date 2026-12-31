# 第 44 轮：`KernelStructAccessor` 单字段 getter/setter 收口到 `ReadFieldAt` / `WriteFieldAt` 模板

> 承接：第 43 轮报告 `reports/round43_ucred_id_fields.md` §六 第 1 项 ——
> 「`KernelStructAccessor::SampleOffsetForName` / `ReadSampleNamedU64` / `ReadSampleNamedU32` 的
> `offset_key == nullptr` 守卫 + 样本名字下标转发可评估抽 `NamedIndex(const char*)`」。
> 巡检后本轮选了同构度更高、重复行数最多的那一处：
> `KernelStructAccessor` 的 **18 个单字段读 + 6 个单字段写**，原先各自写
> `if (off_ == nullptr) return false; return ReadU32(base, off_->X(), out);`（或 U64 / Write），
> 本轮收口到匿名命名空间两个模板 `ReadFieldAt<T>` / `WriteFieldAt<T>`
> （`uint32_t (IOffsetProvider::*getter)() const` 成员函数指针 + 转发到第 41 轮的
> `ReadAtOffset<T>` / `WriteAtOffset<T>`）。**公开行为、偏移消费顺序、返回值逐项不变**。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 改动文件 | `src/kernel/KernelStructAccessor.cpp`（+44/−48）、`tests/test_kernel_struct_accessor.py`（184 → **222** 断言） |
| 新增模板 | `template <typename T> inline bool ReadFieldAt(IKernelMemory* km, const IOffsetProvider* off, uint64_t base, uint32_t (IOffsetProvider::*getter)() const, T* out)` |
| 新增模板 | `template <typename T> inline bool WriteFieldAt(IKernelMemory* km, const IOffsetProvider* off, uint64_t base, uint32_t (IOffsetProvider::*getter)() const, T val)` |
| 改写函数 | **18 个读** + **6 个写** = 24 个成员函数，函数体由 4 行压到 1 行（`return ReadFieldAt<...>(km_, off_, base, &IOffsetProvider::X, out);`） |
| 未并入 | 数组型 `UcredGroups` / `SetUcredGroups`（走 `ReadBytes` / `WriteBytes` 连续读写）；`ReadU64Abs` / `ReadU32Abs`（走绝对地址 `addr`，无偏移） |
| 语义 | **零变化**（空指针 / 偏移 0 / base 0 早退逐项保持，见 §三） |
| 公共头文件 | **未改**（`KernelStructAccessor.h` / `IOffsetProvider.h` 均未动，ABI 不变） |
| 测试 | `tests/test_kernel_struct_accessor.py` 184 → **222**（+38：新 3b 段）；C++ 单测 198 断言原样全绿 |
| 文档 | `PROTOCOL.md` §1.3 第 43 轮段后补第 44 轮「实现收口，不改协议输出」说明 |
| 回归 | 15/15 全绿（见 §五） |
| 本轮 commit | 见 `git log --oneline -1`（`refactor(round44): ...`） |

---

## 二、改动前后对照

### 2.1 新增共享模板（`namespace kernel` 内匿名命名空间，紧跟第 41 轮 `CountResolvedInGroup` 之后）

```cpp
// ---- 第 44 轮：单字段读/写共享骨架（19 字段 getter / setter 共用）-----------
//   各结构 getter/setter 只差「IOffsetProvider 的哪一个 getter 取偏移 + 元素类型 T」，
//   统一收口成两个模板：
//     ReadFieldAt  : (off_->*getter)() 取偏移 → ReadAtOffset<T>（偏移 0 / base 0 早退）
//     WriteFieldAt : 同构写（WriteAtOffset<T>）
//   off == nullptr / getter == nullptr → false，不触达 km。
template <typename T>
inline bool ReadFieldAt(IKernelMemory* km, const IOffsetProvider* off, uint64_t base,
                        uint32_t (IOffsetProvider::*getter)() const, T* out) {
    if (off == nullptr || getter == nullptr) return false;
    return ReadAtOffset<T>(km, base, (off->*getter)(), out);
}

template <typename T>
inline bool WriteFieldAt(IKernelMemory* km, const IOffsetProvider* off, uint64_t base,
                         uint32_t (IOffsetProvider::*getter)() const, T val) {
    if (off == nullptr || getter == nullptr) return false;
    return WriteAtOffset<T>(km, base, (off->*getter)(), val);
}
```

### 2.2 24 个成员函数改写

改前（统一形态，以 `ProcPid` / `SetUcredUID` 为例）：
```cpp
bool KernelStructAccessor::ProcPid(uint64_t proc, uint32_t* out) const {
    if (off_ == nullptr) return false;
    return ReadU32(proc, off_->ProcPid(), out);
}

bool KernelStructAccessor::SetUcredUID(uint64_t ucred, uint32_t uid) const {
    if (off_ == nullptr) return false;
    return WriteU32(ucred, off_->UcredUID(), uid);
}
```
改后：
```cpp
bool KernelStructAccessor::ProcPid(uint64_t proc, uint32_t* out) const {
    return ReadFieldAt<uint32_t>(km_, off_, proc, &IOffsetProvider::ProcPid, out);
}

bool KernelStructAccessor::SetUcredUID(uint64_t ucred, uint32_t uid) const {
    return WriteFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredUID, uid);
}
```

全表（函数名 → 模板调用 → IOffsetProvider getter）：

| # | 成员函数 | 类型 | 调用 |
|---|---|---|---|
| 1 | `ProcPid` | uint32_t | `ReadFieldAt<uint32_t>(km_, off_, proc, &IOffsetProvider::ProcPid, out)` |
| 2 | `ProcProcRO` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, proc, &IOffsetProvider::ProcProcRO, out)` |
| 3 | `ProcListNext` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, proc, &IOffsetProvider::ProcListNext, out)` |
| 4 | `ProcROUcred` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, proc_ro, &IOffsetProvider::ProcROUcred, out)` |
| 5 | `ProcROTask` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, proc_ro, &IOffsetProvider::ProcROTask, out)` |
| 6 | `UcredUID` | uint32_t | `ReadFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredUID, out)` |
| 7 | `UcredRUID` | uint32_t | `ReadFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredRUID, out)` |
| 8 | `UcredSVUID` | uint32_t | `ReadFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredSVUID, out)` |
| 9 | `UcredGID` | uint32_t | `ReadFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredGID, out)` |
| 10 | `UcredLabelSandbox` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, ucred, &IOffsetProvider::LabelSandbox, out)` |
| 11 | `UcredLabelAMFI` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, ucred, &IOffsetProvider::LabelAMFI, out)` |
| 12 | `TaskItkSpace` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, task, &IOffsetProvider::TaskItkSpace, out)` |
| 13 | `TaskVMMap` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, task, &IOffsetProvider::TaskVMMap, out)` |
| 14 | `IpcPortKObject` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, port, &IOffsetProvider::IpcPortKObject, out)` |
| 15 | `IpcPortRights` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, port, &IOffsetProvider::IpcPortRights, out)` |
| 16 | `IpcPortNSRequests` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, port, &IOffsetProvider::IpcPortNSRequests, out)` |
| 17 | `VMMapHdr` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, vm_map, &IOffsetProvider::VMMapHdr, out)` |
| 18 | `VMMapEntryLink` | uint64_t | `ReadFieldAt<uint64_t>(km_, off_, entry, &IOffsetProvider::VMMapEntryLink, out)` |
| 19 | `SetUcredUID` | uint32_t | `WriteFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredUID, uid)` |
| 20 | `SetUcredGID` | uint32_t | `WriteFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredGID, gid)` |
| 21 | `SetUcredRUID` | uint32_t | `WriteFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredRUID, ruid)` |
| 22 | `SetUcredSVUID` | uint32_t | `WriteFieldAt<uint32_t>(km_, off_, ucred, &IOffsetProvider::UcredSVUID, svuid)` |
| 23 | `SetLabelSandbox` | uint64_t | `WriteFieldAt<uint64_t>(km_, off_, ucred, &IOffsetProvider::LabelSandbox, label)` |
| 24 | `SetLabelAMFI` | uint64_t | `WriteFieldAt<uint64_t>(km_, off_, ucred, &IOffsetProvider::LabelAMFI, label)` |

### 2.3 保留原样的部分

- `UcredGroups` / `SetUcredGroups`（`count <= 0 || count > 16` 守卫 + `ReadBytes/WriteBytes` 连续读写）。
- `ReadU64Abs` / `ReadU32Abs`（绝对地址版本，`addr == 0` 守卫 + `ReadBytes`）。
- `UsableFieldCount()` 的 `vals[19]` 初始化列表（19 个 `off_->X()` 显式列出，顺序 = `IOffsetProvider.h` 声明顺序，测试逐项对拍）。
- 各函数上方的轮次注释（第 23 轮 / 第 26 轮说明）原样保留。

---

## 三、语义等价性核对

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `off_ == nullptr` | 每个 getter/setter 首行 `if (off_ == nullptr) return false;` | `ReadFieldAt` / `WriteFieldAt` 内 `if (off == nullptr || getter == nullptr) return false;` | ✓ |
| `km_ == nullptr` | `ReadAtOffset` → `ReadBytes` 内 `km == nullptr` → false | 同（模板转发到 `ReadAtOffset`） | ✓ |
| 该字段偏移 == 0（未解析） | `ReadU32(base, 0, out)` → `ReadAtOffset` 内 `off == 0` 早退 false | 同 | ✓ |
| `base == 0` | `ReadAtOffset` 内 `base == 0` 早退 false | 同 | ✓ |
| `out == nullptr` | `ReadAtOffset` 内 `out == nullptr` 早退 false | 同 | ✓ |
| 成功 | `*out = v; return true;` | 同 | ✓ |
| getter 被调次数 | 每次调用 1 次 `off_->X()` | 每次调用 1 次 `(off->*getter)()`（同一成员函数） | ✓ |
| 写：偏移 0 / base 0 | `WriteAtOffset` 早退 false，不下发写 | 同 | ✓ |
| 写成功 | `WriteBytes` 校验 `== sizeof(T)` | 同 | ✓ |

无新增分支、无新增全局状态、匿名命名空间内模板不导出符号（ABI 不变）。

---

## 四、测试对拍改动

`tests/test_kernel_struct_accessor.py`（184 → **222** 断言，+38）：

1. 新增 **3b 段**（插在「3. 零偏移 / 零地址 守卫」之后、「4. 组合链路」之前）：
   - `free_func_body(cpp, "ReadFieldAt")` 非空；体含 `off == nullptr || getter == nullptr` 守卫与
     `ReadAtOffset<T>(km, base, (off->*getter)(), out)` 转发（2 条）；
   - `free_func_body(cpp, "WriteFieldAt")` 非空；体含空指针守卫与
     `WriteAtOffset<T>(km, base, (off->*getter)(), val)` 转发（2 条）；
   - 签名（函数体之外）：`cpp.count("uint32_t (IOffsetProvider::*getter)() const") >= 2` +
     `template <typename T>\ninline bool ReadFieldAt(` / `WriteFieldAt(` 各 >= 1（2 条）；
   - `FIELD_GETTERS` 18 项表（函数名 / 基址参数名 / 类型 / getter 名），逐项断言函数体含
     `ReadFieldAt<<t>>(km_, off_, <base>, &IOffsetProvider::<getter>, out)`（18 条）+ 表长 == 18（1 条）；
   - `FIELD_SETTERS` 6 项表（setter 名 / 基址 / 类型 / 值参数名 / getter 名），逐项断言函数体含
     `WriteFieldAt<<t>>(km_, off_, <base>, &IOffsetProvider::<getter>, <val>)`（6 条）+ 表长 == 6（1 条）；
   - 反向断言：24 个转发体里不得再出现手写 `off_->`（2 条）；
   - 数组型 `UcredGroups` / `SetUcredGroups` 仍走 `ReadBytes(km_, ucred + off` / `WriteBytes(km_, ucred + off`（2 条）。
2. 旧断言全部保留（`off_->{g}()` 19 条由 `UsableFieldCount` 的 `vals[19]` 命中；`func_body` 对
   `UcredGroups` / `SetUcredGroups` / `SampleOffset` 等守卫断言不变）。
3. C++ 单测 `tests/kernel_struct_accessor_test.cpp` **未改**（198 断言原样全绿）—— 行为等价证据。

---

## 五、全量回归（15/15 全绿）

```
test_1337_simulator.py            RESULT: PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98   （C++ 251）
test_kernel_struct_accessor.py    222  （C++ 198）  ← 本轮
test_keychain_parser.py           OK
test_sample_offsets.py            118  （C++ 293）
test_sample_struct_groups.py      218  （C++ 381）
test_sample_wiring.py             57   （C++ 120）
test_securityd_path.py            80   （C++ 135）
test_status_offsets.py            210  （C++ 51）
test_ucred_stealer_accessor.py    146  （C++ 89）
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 六、未改项与遗留

- `KernelStructAccessor.h` / `IOffsetProvider.h` 未改：两个模板与 `IOffsetProvider` 成员函数指针都是 `.cpp`
  实现细节，公共签名与 ABI 不变。
- `UcredGroups` / `SetUcredGroups` 未并入：它们是「数组 + 计数上限 16」的连续读写，非单字段。
- `ReadU64Abs` / `ReadU32Abs` 未并入：走绝对地址 `addr`（无偏移、无 `off_`）。
- `UsableFieldCount` 的 `vals[19]` 保留显式 19 项（测试顺序对拍依赖；也已作为 `off_->X()` 字面量的唯一出处）。
- 下一步候选：
  1. `ReadU64Abs` / `ReadU32Abs` 可评估抽 `template <typename T> bool ReadAbsAt(IKernelMemory* km, uint64_t addr, T* out)`；
  2. `SampleOffsetForName` / `ReadSampleNamedU64` / `ReadSampleNamedU32` 的「`offset_key == nullptr` 守卫 +
     名字转下标」可抽 `NamedIndex(const char*)`（第 43 轮遗留候选 1）；
  3. `KernelUcredStealer::PatchLabel` / `BackupLabel` / `RestoreLabel` 的 2 项 label 指针搬运可评估
     并入 `kUcredIdFields` 式的表（第 43 轮 §六 第 2 项，类型为 uint64_t × 2）。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse

timeout 300 python3 tests/test_kernel_struct_accessor.py

git diff HEAD -- src/kernel/KernelStructAccessor.cpp tests/test_kernel_struct_accessor.py

for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -1; done
```
