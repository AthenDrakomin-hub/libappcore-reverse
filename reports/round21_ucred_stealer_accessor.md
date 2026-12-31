# 第 21 轮：KernelUcredStealer 迁到 kernel::KernelStructAccessor（+ SetUcredGroups）

> 承接：第 20 轮报告 `reports/round20_kernel_struct_accessor.md` §八 第 1 项
> ——「让 `KernelUcredStealer` 改用 `kernel::KernelStructAccessor`（替换其手写的
> `offsets->UcredGroups()` 等直读），做既有消费者迁移并保留旧路径可回滚」。
> 本轮把 `KernelUcredStealer` 的 6 个偏移消费点全部改成 accessor 优先路径，
> 并加 `SetUseAccessor(bool)` 回滚开关（false 时走第 20 轮前原样直读）；
> 同时给 `KernelStructAccessor` 补 `SetUcredGroups()`（`PatchGroups` 的写入口）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 改动文件 | `include/permissions/KernelUcredStealer.h`（+10）、`src/permissions/KernelUcredStealer.cpp`（+105 / −10） |
| 回滚开关 | `SetUseAccessor(bool)`（默认 `true`）/ `UseAccessor()`；`false` 走旧直读路径（6 处「旧路径（SetUseAccessor(false) 时回滚使用…）」分支原样保留） |
| 迁移的 6 个函数 | `FindCurrentProc` / `Steal` / `BackupUcred` / `RestoreUcred` / `PatchUID` / `PatchGroups` |
| KernelStructAccessor 新增 | `SetUcredGroups(uint64_t ucred, const uint32_t* groups, int count)`（count 上限 16；偏移 0 不写） |
| 新增测试 | `tests/ucred_stealer_accessor_test.cpp`（**48 断言**）+ `tests/test_ucred_stealer_accessor.py`（**61 断言**） |
| 回归 | 全部既有测试全绿（含 `test_kernel_struct_accessor` 更新到 162 / 149） |

---

## 二、改动明细

### 2.1 开关（`include/permissions/KernelUcredStealer.h`）

```cpp
    // ---- 第 21 轮：偏移消费统一走 kernel::KernelStructAccessor ----------------
    //   true（默认）= 全部经 kernel::KernelStructAccessor（零偏移 = 未解析 → 不发读请求）
    //   false       = 回退到第 20 轮前的直接 km->Read(ptr + offsets->Xxx()) 写法（可回滚）
    void SetUseAccessor(bool on) { use_accessor_ = on; }
    bool UseAccessor() const { return use_accessor_; }
...
private:
    bool use_accessor_;   // 构造初始化 true
```

### 2.2 6 个函数的 accessor 分支

| 函数 | accessor 路径（默认） | 旧路径（`SetUseAccessor(false)`） |
|---|---|---|
| `FindCurrentProc` | `acc.FindProcByPid(allproc, (uint32_t)getpid(), 10000)` | 原 `km->Read<uint32_t>(proc + offsets->ProcPid())` 循环 + `proc == allproc` 断环 |
| `Steal` | `UsableFieldCount() == 0` → 打印 `0 of 19 offsets resolved — refusing 0-offset reads` 并返回；否则 `acc.ProcProcRO(proc,&proc_ro)` → `acc.ProcROUcred(proc_ro,&ucred)` → Backup / PatchUID / PatchGroups | 原 `km->Read<uint64_t>(proc + offsets->ProcProcRO())` / `km->Read<uint64_t>(proc_ro + offsets->ProcROUcred())` |
| `BackupUcred` | `acc.UcredUID / UcredRUID / UcredSVUID / UcredGID`（偏移 0 → 不读，保留 0 备份值） | 原 4 条 `km->Read<uint32_t>(ucred + offsets->UcredXxx())` |
| `RestoreUcred` | `acc.WriteU32(ucred, offsets->UcredUID()/RUID()/SVUID()/GID(), orig_*)`，全部成功打印 `(accessor)`，否则 `restore incomplete` | 原 4 条 `km->Write<uint32_t>(ucred + offsets->UcredXxx(), orig_*)` |
| `PatchUID` | `acc.SetUcredUID(ucred, 0)` + `acc.WriteU32(ucred, offsets->UcredRUID(), 0)` + `acc.WriteU32(ucred, offsets->UcredSVUID(), 0)` + `acc.SetUcredGID(ucred, 0)` | 原 4 条 `km->Write<uint32_t>(ucred + offsets->UcredXxx(), 0)` |
| `PatchGroups` | `acc.SetUcredGroups(ucred, groups, 16)`（count 上限 16，偏移 0 → 跳过） | 原 `km->Write(ucred + offsets->UcredGroups(), groups, sizeof(groups))` |

### 2.3 `KernelStructAccessor::SetUcredGroups`（第 21 轮新增）

```cpp
// cr_groups[0..count) 连续写（count 上限 16，见头文件）
bool KernelStructAccessor::SetUcredGroups(uint64_t ucred, const uint32_t* groups, int count) const {
    if (off_ == nullptr || groups == nullptr || count <= 0 || count > 16) return false;
    uint32_t off = off_->UcredGroups();
    if (off == 0 || ucred == 0) return false;
    return WriteBytes(km_, ucred + off, groups, (size_t)count * sizeof(uint32_t));
}
```

`KernelStructAccessor` 成员数 37 → **38**（Python 对拍脚本 `EXPECT_METHODS` 同步 + `len == 38`）。

### 2.4 行为差异（迁移带来的实质变化）

| 场景 | 第 20 轮前（旧直读） | 第 21 轮（accessor 默认） |
|---|---|---|
| 19 偏移全 0（iOS 17/18/26 未解析） | `km->Read(proc + 0)` 读过 `proc` 头部当 pid / next，读到垃圾值继续遍历；`Steal` 会把 ucred 的 0 偏移处当 uid 写 0 | `FindCurrentProc` 返回 0（`ProcPid()` 偏移 0 → 不读）；`Steal` 打 `0 of 19 offsets resolved` 拒绝；实测 `read_calls == 0` / `write_calls == 0` |
| 只有部分偏移被用户覆盖（`lara.offset.*`） | 未覆盖项 0 偏移照读 | 只读已解析项；未覆盖项 `ReadU32/64` 直接 false |
| `PatchGroups` 写 16 个 uint32 | 直接 `km->Write(ucred + off, groups, 64)` | `SetUcredGroups(ucred, groups, 16)` 带 count 上下界 + 偏移 0 守卫 |

---

## 三、测试

### 3.1 C++ 单测 `tests/ucred_stealer_accessor_test.cpp`（48 断言，7 段）

| 段 | 内容 |
|---|---|
| 1 | 默认 `UseAccessor() == true`；`SetUseAccessor(false/true)` 往返 |
| 2 | `FindCurrentProc`：2 节点 allproc 链（pid 1 → `getpid()`）找到 `0xA0000`；pid 不匹配 → 0；`allproc == 0` → 0；nullptr km / offsets → 0 |
| 3 | 19 偏移全 0（`TestOffsetProvider.zero = true`）：`FindCurrentProc` 返回 0 且 `read_calls == 0`；`Steal` 不写内存（`write_calls == 0`） |
| 4 | `BackupUcred`（501/501/501/20）→ 人为改 1234 → `RestoreUcred` 写回 501；未解析偏移下 Backup/Restore 均不下发读写 |
| 5 | `Steal` 全流程（accessor）：uid/ruid/svuid/gid 全 0 + 16 个 group 全 0 |
| 6 | 回滚开关 `SetUseAccessor(false)`：`FindCurrentProc` 仍找到；`Steal` 仍全 0；旧路径 0 偏移确实会读（`read_calls > 0`） |
| 7 | 一致性：同一 `FakeWorld` 上 `KernelStructAccessor` 的 `UsableFieldCount()==19` / `UcredOfProc(PROCME)==UCRED` / `FindProcByPid(ALLPROC, getpid())==PROCME` |

`TestOffsetProvider`：19 偏移值 = iOS 15 硬编码表（0x20/0x10/0x18/0x68/0x08/0x18/0x1c/0x20/0x24/0x28/0x78/0x80/0x388/0x28/0x48/0x18/0x58/0x10/0x08），`Allproc()` 返回 `0x90000`，`zero` 开关把 19 个偏移全置 0。

### 3.2 Python 对拍 `tests/test_ucred_stealer_accessor.py`（61 断言，5 段）

1. 头文件开关：`SetUseAccessor` / `UseAccessor` / `bool use_accessor_;` 存在；构造函数初始化列表含 `use_accessor_(true)`；
2. `#include "kernel/KernelStructAccessor.h"`；6 个函数逐个检查：`if (use_accessor_)` + `kernel::KernelStructAccessor acc(km, offsets)` + `// 旧路径（SetUseAccessor(false) 时回滚使用…）`；
3. 旧直读 8 条模式仍在（`ProcPid` / `ProcListNext` / `ProcProcRO` / `ProcROUcred` / `UcredUID` 读、`RestoreUcred` 写、`PatchUID` 写、`PatchGroups` 写），回滚注释数 == 6；
4. `Steal` 含 `UsableFieldCount() == 0` + `acc.ProcProcRO` + `acc.ProcROUcred`；`PatchGroups` 含 `acc.SetUcredGroups(ucred, groups, 16)`；`BackupUcred` 含 4 个 `acc.UcredXxx`；`PatchUID` 含 `acc.SetUcredUID(ucred, 0)` / `acc.SetUcredGID(ucred, 0)`；`RestoreUcred` 含 `acc.WriteU32(ucred, offsets->UcredUID(), orig_uid_)`；`KernelStructAccessor` 含 `SetUcredGroups`（h + cpp）；
5. 实编译 + 运行 C++ 单测（`checks=48 fails=0`，断言数 ≥ 48）。

### 3.3 连带更新

| 文件 | 改动 |
|---|---|
| `tests/kernel_struct_accessor_test.cpp` | +`SetUcredGroups` 第 3 段写读回 8 条断言 + 第 6 段占位表不写断言（151 → **162**） |
| `tests/test_kernel_struct_accessor.py` | `EXPECT_METHODS` +`SetUcredGroups`，成员数 37 → **38**；`SetUcredGroups` 守卫 4 条（144 → **149**） |
| `tests/test_securityd_path.py` | 编译命令加 `src/kernel/KernelStructAccessor.cpp`（KernelUcredStealer 的新依赖） |
| `tests/test_globals_behavior.py` | 同上 |

---

## 四、验证（本轮实测）

```
$ python3 tests/test_ucred_stealer_accessor.py
[ucred_stealer_accessor_test] checks=48 fails=0
[test_ucred_stealer_accessor] checks=61 fails=0

$ python3 tests/test_kernel_struct_accessor.py
[kernel_struct_accessor_test] checks=162 fails=0
[test_kernel_struct_accessor] checks=149 fails=0
```

全量回归见 §五。

---

## 五、回归（第 21 轮提交前实跑）

| 测试 | 结果 |
|---|---|
| `test_ucred_stealer_accessor` | 61 / 0（C++ 48 / 0） |
| `test_kernel_struct_accessor` | 149 / 0（C++ 162 / 0） |
| `test_sample_wiring` | 57 / 0（C++ 120 / 0） |
| `test_sample_offsets` | 118 / 0（C++ 293 / 0） |
| `test_securityd_path` | 80 / 0（C++ 135 / 0） |
| `test_globals_behavior` | 98 / 0（C++ 251 / 0） |
| `test_xpf_useroffset` | 68 / 0 |
| `test_version_coverage` | 20 / 0 |
| `test_docs_consistency` | 69 / 0 |
| `test_docs_build_protocol` | 78 / 0 |
| `test_admin_api_parity` | 146 / 146 |
| `test_1337_simulator` | PASS |
| `test_keychain_parser` | 11 OK |

---

## 六、踩坑

1. `edit_file` 匹配 `BackupUcred` 等大段 old_string 两次失败（对不上行内空格）→ 改用 python 脚本按锚点切尾段整体重写（`BackupUcred` 之后到文件尾）。
2. `PatchUID` / `PatchGroups` 是 `private`，C++ 单测不能直调 → C++ 单测第 4 段改成只测 public 的 `BackupUcred` / `RestoreUcred`（备份 → 改值 → 恢复），`PatchUID` / `PatchGroups` 由第 5 段 `Steal` 全流程覆盖；Python 用源码块文本断言补上这两个函数的 accessor 调用检查。
3. Python 构造初始化列表正则 `:\s*(.*?)\)\s*\{` 把 `use_accessor_(true)` 的右括号吃掉 → 改 `:\s*([^{]*)\{`。
4. `FindCurrentProc` 的回滚注释写成了 `// 旧路径（SetUseAccessor(false) 时回滚使用，第 20 轮前原样保留）`，与其它 5 处的 `// 旧路径（SetUseAccessor(false) 时回滚使用）` 不完全相等 → 测试改成前缀匹配 + 计数用前缀。
5. `KernelUcredStealer.cpp` 新增 `#include "kernel/KernelStructAccessor.h"` 后，`test_securityd_path.py` / `test_globals_behavior.py` 的 g++ 编译命令缺 `src/kernel/KernelStructAccessor.cpp` → 链接失败（报错被截成 warning 误导）→ 两个脚本补源文件。

---

## 七、后续（下一轮候选）

1. 80 项里其余 68 项（`off_inpcb_*` / `off_socket_*` / `off_vnode_*` / `off_mount_*` 等）按结构分组补 `KernelStructAccessor` 组访问器；
2. `UsableFieldCount()` 接到 `AcqViewCntrlr` 的 `status` / `version` 输出（把「已解析偏移项数」暴露给训练端）；
3. `KernelUcredStealer::PatchUID` 里 RUID/SVUID 走的是 `acc.WriteU32(ucred, offsets->UcredRUID(), 0)`（先用 `offsets->` 取偏移再调 `WriteU32`，仍带 0 偏移守卫）——可再给 `KernelStructAccessor` 补 `SetUcredRUID` / `SetUcredSVUID` 两个 setter，统一入口。

---

## 八、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/KernelStructAccessor.h` | +2（`SetUcredGroups` 声明 + 注释） |
| `src/kernel/KernelStructAccessor.cpp` | +8（`SetUcredGroups` 实现） |
| `include/permissions/KernelUcredStealer.h` | +10（`SetUseAccessor` / `UseAccessor` / `use_accessor_` + 第 21 轮注释） |
| `src/permissions/KernelUcredStealer.cpp` | +105 / −10（6 个函数 accessor 分支 + 回滚路径保留 + include） |
| `tests/kernel_struct_accessor_test.cpp` | +23（SetUcredGroups 断言；151 → 162） |
| `tests/test_kernel_struct_accessor.py` | +8 / −3（成员 38 + 守卫） |
| `tests/ucred_stealer_accessor_test.cpp` | 新增（48 断言） |
| `tests/test_ucred_stealer_accessor.py` | 新增（61 断言） |
| `tests/test_securityd_path.py` | +1（编译命令补 `KernelStructAccessor.cpp`） |
| `tests/test_globals_behavior.py` | +1（同上） |
| `reports/round21_ucred_stealer_accessor.md` | 新增（本文件） |
