# 第 23 轮：`KernelStructAccessor::SetUcredRUID / SetUcredSVUID` —— ucred 写入口族补齐

> 承接：第 22 轮报告 `reports/round22_status_offsets.md` §八 第 2 项
> ——「`KernelUcredStealer::PatchUID` 里 RUID / SVUID 仍走
> `acc.WriteU32(ucred, offsets->UcredRUID(), 0)`（先用 `offsets->` 取偏移再调 `WriteU32`）——
> 给 `KernelStructAccessor` 补 `SetUcredRUID` / `SetUcredSVUID` 两个 setter，统一入口」。
> 本轮补齐 ucred 四个 id 字段（uid / ruid / svuid / gid）的 setter：
> `SetUcredUID`、`SetUcredGID` 是第 20 轮已有，本轮加 `SetUcredRUID` / `SetUcredSVUID`；
> `PatchUID` 与 `RestoreUcred` 的 accessor 分支全部改走 setter，不再外取偏移。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新增成员 | `KernelStructAccessor::SetUcredRUID(uint64_t ucred, uint32_t ruid)` / `SetUcredSVUID(uint64_t ucred, uint32_t svuid)` |
| 实现语义 | `off_ == nullptr` → false；否则 `WriteU32(ucred, off_->UcredRUID() / UcredSVUID(), val)`（偏移 0 / base 0 → `WriteU32` 早退不写） |
| 消费点 | `KernelUcredStealer::PatchUID`（`acc.SetUcredRUID(ucred, 0)` / `acc.SetUcredSVUID(ucred, 0)`）、`RestoreUcred`（4 个 setter 全走） |
| 回滚路径 | `SetUseAccessor(false)` 旧直读路径原样保留（`km->Write<uint32_t>(ucred + offsets->UcredRUID(), …)`） |
| 成员数 | `KernelStructAccessor` 非内联成员 38 → **40** |
| 测试 | `tests/kernel_struct_accessor_test.cpp` 162 → **179 断言**；`tests/test_kernel_struct_accessor.py` 149 → **153 断言**；`tests/test_ucred_stealer_accessor.py` 61 → **72 断言** |
| 回归 | 全部 14 个测试脚本全绿（`test_1337_simulator` PASS / `test_docs_build_protocol` 78 / `test_docs_consistency` 69） |

---

## 二、改动明细

### 2.1 `include/kernel/KernelStructAccessor.h`（+4）

```cpp
    bool SetUcredUID(uint64_t ucred, uint32_t uid) const;
    bool SetUcredGID(uint64_t ucred, uint32_t gid) const;
    // 第 23 轮：cr_ruid / cr_svuid 的写入口（此前 PatchUID / RestoreUcred 走
    //   acc.WriteU32(ucred, offsets->UcredRUID(), …)，仍先把偏移取到外面）
    bool SetUcredRUID(uint64_t ucred, uint32_t ruid) const;
    bool SetUcredSVUID(uint64_t ucred, uint32_t svuid) const;
```

### 2.2 `src/kernel/KernelStructAccessor.cpp`（+11）

```cpp
// 第 23 轮：cr_ruid / cr_svuid 的写入口（偏移 0 → WriteU32 早退，不写）
bool KernelStructAccessor::SetUcredRUID(uint64_t ucred, uint32_t ruid) const {
    if (off_ == nullptr) return false;
    return WriteU32(ucred, off_->UcredRUID(), ruid);
}

bool KernelStructAccessor::SetUcredSVUID(uint64_t ucred, uint32_t svuid) const {
    if (off_ == nullptr) return false;
    return WriteU32(ucred, off_->UcredSVUID(), svuid);
}
```

- 与 `SetUcredUID` / `SetUcredGID` 同构：`off_ == nullptr` 判空 → `WriteU32(ucred, off_->Xxx(), v)`。
- 零偏移 / 零地址守卫复用 `WriteU32` 的 `off == 0 || base == 0` 早退（绝不写 `ucred + 0`）。

### 2.3 `src/permissions/KernelUcredStealer.cpp`（+6 / −6）

**`PatchUID`（accessor 分支）**：

```cpp
        ok = acc.SetUcredUID(ucred, 0) && ok;   // cr_uid = 0
        ok = acc.SetUcredRUID(ucred, 0) && ok;  // 第 23 轮：cr_ruid = 0（原为 acc.WriteU32 + 外取 UcredRUID）
        ok = acc.SetUcredSVUID(ucred, 0) && ok; // 第 23 轮：cr_svuid = 0（原为 acc.WriteU32 + 外取 UcredSVUID）
        ok = acc.SetUcredGID(ucred, 0) && ok;   // cr_gid = 0
```

**`RestoreUcred`（accessor 分支）**：

```cpp
        ok = acc.SetUcredUID(ucred, orig_uid_) && ok;      // 第 23 轮：统一走 setter
        ok = acc.SetUcredRUID(ucred, orig_ruid_) && ok;
        ok = acc.SetUcredSVUID(ucred, orig_svuid_) && ok;
        ok = acc.SetUcredGID(ucred, orig_gid_) && ok;
```

旧路径（`SetUseAccessor(false)` 时回滚使用）原样保留：

```cpp
    // 旧路径（SetUseAccessor(false) 时回滚使用）
    km->Write<uint32_t>(ucred + offsets->UcredUID(), orig_uid_);
    km->Write<uint32_t>(ucred + offsets->UcredRUID(), orig_ruid_);
    km->Write<uint32_t>(ucred + offsets->UcredSVUID(), orig_svuid_);
    km->Write<uint32_t>(ucred + offsets->UcredGID(), orig_gid_);
```

### 2.4 测试更新

**`tests/kernel_struct_accessor_test.cpp`（+26，162 → 179）**：

```cpp
        // 第 23 轮：SetUcredRUID / SetUcredSVUID（写后读回 0）
        CHECK(acc.SetUcredRUID(UCRED, 0));
        CHECK(acc.SetUcredSVUID(UCRED, 0));
        CHECK(acc.UcredRUID(UCRED, &d) && d == 0);
        CHECK(acc.UcredSVUID(UCRED, &d) && d == 0);
        // 写非 0 值再读回（防退化：setter 不能忽略入参）
        CHECK(acc.SetUcredRUID(UCRED, 777));
        CHECK(acc.SetUcredSVUID(UCRED, 888));
        CHECK(acc.UcredRUID(UCRED, &d) && d == 777);
        CHECK(acc.UcredSVUID(UCRED, &d) && d == 888);
        ...
        CHECK(!acc.SetUcredRUID(0, 1));          // base == 0 → false，不写
        CHECK(!acc.SetUcredSVUID(0, 1));
        {
            KernelStructAccessor accNullOff(nullptr, nullptr);
            CHECK(!accNullOff.SetUcredRUID(UCRED, 1));   // off_ == nullptr → false
            CHECK(!accNullOff.SetUcredSVUID(UCRED, 1));
        }
```

占位表（iOS 17，偏移全 0）段：

```cpp
        // 第 23 轮：占位表（RUID/SVUID 偏移 0）→ setter 返回 false 且不下发写请求
        {
            int wbefore = km17.write_calls;
            CHECK(!acc17.SetUcredRUID(UCRED, 0));
            CHECK(!acc17.SetUcredSVUID(UCRED, 0));
            CHECK(km17.write_calls == wbefore);
        }
```

**`tests/test_kernel_struct_accessor.py`（+2 / −2）**：

- `EXPECT_METHODS` 加 `"SetUcredRUID", "SetUcredSVUID"`（成员 38 → 40）。
- `check(len(EXPECT_METHODS) == 40, …)`。
- 反向校验（`.cpp` 里 `KernelStructAccessor::(\w+)\s*\(` 集合 == `EXPECT_METHODS`）自动覆盖两个新实现。

**`tests/test_ucred_stealer_accessor.py`（+19 / −3）**：

```python
    check("acc.SetUcredRUID(ucred, 0)" in pu, "PatchUID 未走 SetUcredRUID(ucred, 0)")
    check("acc.SetUcredSVUID(ucred, 0)" in pu, "PatchUID 未走 SetUcredSVUID(ucred, 0)")
    check("acc.WriteU32(ucred, offsets->UcredRUID(), 0)" not in pu, ...)
    check("acc.WriteU32(ucred, offsets->UcredSVUID(), 0)" not in pu, ...)
    # RestoreUcred 四个 setter
    check("acc.SetUcredUID(ucred, orig_uid_)" in ru, ...)
    check("acc.SetUcredRUID(ucred, orig_ruid_)" in ru, ...)
    check("acc.SetUcredSVUID(ucred, orig_svuid_)" in ru, ...)
    check("acc.SetUcredGID(ucred, orig_gid_)" in ru, ...)
    for setter in ("SetUcredRUID", "SetUcredSVUID"):
        check(setter in acc_h, ...)
        check(f"KernelStructAccessor::{setter}(" in acc_cpp, ...)
```

---

## 三、验证（本轮实测）

```
$ python3 tests/test_kernel_struct_accessor.py
[kernel_struct_accessor_test] checks=179 fails=0
[test_kernel_struct_accessor] checks=153 fails=0

$ python3 tests/test_ucred_stealer_accessor.py
[ucred_stealer_accessor_test] checks=48 fails=0
[test_ucred_stealer_accessor] checks=72 fails=0
```

---

## 四、回归（第 23 轮提交前实跑，14 个脚本全绿）

```
[test_1337_simulator] PASS
[test_admin_api_parity] 146/146
[test_docs_build_protocol] checks=78 fails=0
[test_docs_consistency] checks=69 fails=0
[test_globals_behavior] checks=98 fails=0 (C++ 251/0)
[test_kernel_struct_accessor] checks=153 fails=0 (C++ 179/0)      ← 本轮 +14 / +17
[test_keychain_parser] 11 OK
[test_sample_offsets] checks=118 fails=0 (C++ 293/0)
[test_sample_wiring] checks=57 fails=0 (C++ 120/0)
[test_securityd_path] checks=80 fails=0 (C++ 135/0)
[test_status_offsets] checks=45 fails=0 (C++ 20/0)
[test_ucred_stealer_accessor] checks=72 fails=0 (C++ 48/0)        ← 本轮 +11
[test_version_coverage] checks=20 fails=0 (C++ 72/0)
[test_xpf_useroffset] checks=68 fails=0 (C++ 151/0)
```

---

## 五、踩坑

1. `PatchUID` 里原先写了注释 `// 第 23 轮：cr_ruid = 0（原 acc.WriteU32(ucred, offsets->UcredRUID(), 0)）`，
   导致 `tests/test_ucred_stealer_accessor.py` 的「不得残留外取偏移写法」断言（`"acc.WriteU32(ucred, offsets->UcredRUID(), 0)" not in pu`）
   命中注释文本 → 2 条 FAIL。把注释改成「原为 acc.WriteU32 + 外取 UcredRUID」后绿。
   → 文本级对拍断言会把**注释**也算进去，改注释要避开被禁子串。
2. 本轮 C++ 断言数从 162 涨到 179（+17：setter 写读回 4 + 非 0 值 4 + base==0 2 + off_==nullptr 2 +
   占位表 2 + write_calls 守卫 1 + 其余），Python 侧 149 → 153、61 → 72 由成员集合与反残留断言补齐。

---

## 六、后续（下一轮候选）

1. `ServerGetOffsetStatus` 再带 `sample=<命中数>/80`（`IOffsetProvider::SampleOverrideCount()`），
   把 80 项样本偏移的命中数也一起暴露给训练端（紧接第 22 轮的 `offsets=<usable>/19`）；
2. 80 项里其余 68 项（`off_inpcb_*` / `off_socket_*` / `off_vnode_*` / `off_mount_*` 等）
   按结构分组补 `KernelStructAccessor` 组访问器；
3. `KernelStructAccessor` 的 setter 族仍缺 `SetUcredGroups` 之外的批量写（如 label 两个 perpolicy 指针的写入口）。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/KernelStructAccessor.h` | +4（`SetUcredRUID` / `SetUcredSVUID` 声明 + 第 23 轮注释） |
| `src/kernel/KernelStructAccessor.cpp` | +11（两个 setter 实现） |
| `src/permissions/KernelUcredStealer.cpp` | +6 / −6（`PatchUID` / `RestoreUcred` 改走 setter） |
| `tests/kernel_struct_accessor_test.cpp` | +26（162 → 179 断言） |
| `tests/test_kernel_struct_accessor.py` | +2 / −2（成员 40 + 集合对拍） |
| `tests/test_ucred_stealer_accessor.py` | +19 / −3（setter 断言 + 反残留） |
| `reports/round23_ucred_setters.md` | 新增（本文件） |
