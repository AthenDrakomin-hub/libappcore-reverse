# 第 43 轮：`KernelUcredStealer` 的 ucred 4 个 id 字段收口到 `kUcredIdFields` 表 + `BackupUcredIdFields` / `WriteUcredIdFields`

> 承接：第 42 轮报告 `reports/round42_sim_lookup.md` §六 第 1 项 ——
> 「`KernelUcredStealer::BackupUcred` / `RestoreUcred` 的字段搬运循环同构，可评估抽
> `CopyUcredFields(accessor, from, to)`」。
> 本轮把 `BackupUcred` / `RestoreUcred` / `PatchUID` 三处 accessor 分支里各自的 4 行
> getter（`acc.UcredUID/UcredRUID/UcredSVUID/UcredGID`）与 4 行 setter
> （`acc.SetUcredUID/SetUcredRUID/SetUcredSVUID/SetUcredGID`）收口成
> 「字段表 `kUcredIdFields[4]`（get/set 成员函数指针）+ 两个共享骨架
> `BackupUcredIdFields` / `WriteUcredIdFields`」；**公开行为与输出不变**。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 改动文件 | `src/permissions/KernelUcredStealer.cpp`（+57/−14）、`tests/test_ucred_stealer_accessor.py`（+70/−5） |
| 新增结构 | `struct UcredIdField { bool (KernelStructAccessor::*get)(uint64_t, uint32_t*) const; bool (KernelStructAccessor::*set)(uint64_t, uint32_t) const; };` |
| 新增字段表 | `const UcredIdField kUcredIdFields[4]` = `{UcredUID/SetUcredUID, UcredRUID/SetUcredRUID, UcredSVUID/SetUcredSVUID, UcredGID/SetUcredGID}` |
| 新增骨架 | `int BackupUcredIdFields(const KernelStructAccessor&, uint64_t ucred, uint32_t io[4])`；`bool WriteUcredIdFields(const KernelStructAccessor&, uint64_t ucred, const uint32_t in[4])` |
| 调用点 | `BackupUcred` → `BackupUcredIdFields(acc, ucred, ids)`；`RestoreUcred` / `PatchUID` → `WriteUcredIdFields(acc, ucred, ids/zeros)` |
| 语义 | **零变化**（读失败保留原值、写全部尝试、返回成功数 / 全部成功布尔，见 §三） |
| 公共头文件 | **未改**（`KernelUcredStealer.h` 未动） |
| 旧路径 | 保留（`SetUseAccessor(false)` 回滚分支原样） |
| 测试 | `tests/test_ucred_stealer_accessor.py` 128 → **146 断言**（+18；含新断言组 + `free_func_body` 助手）；C++ 单测 89 断言全绿 |
| 文档 | `PROTOCOL.md` §1.3 第 42 轮段后补第 43 轮「实现收口，不改协议输出」说明 |
| 回归 | 15/15 全绿（见 §五） |

---

## 二、改动前后对照

### 2.1 新增共享骨架（`namespace permissions` 内匿名命名空间）

```cpp
namespace {

// ---- 第 43 轮：ucred 4 个 id 字段（cr_uid / cr_ruid / cr_svuid / cr_gid）的共享骨架 ----
struct UcredIdField {
    bool (kernel::KernelStructAccessor::*get)(uint64_t, uint32_t*) const;
    bool (kernel::KernelStructAccessor::*set)(uint64_t, uint32_t) const;
};

const UcredIdField kUcredIdFields[4] = {
    { &kernel::KernelStructAccessor::UcredUID,   &kernel::KernelStructAccessor::SetUcredUID   },
    { &kernel::KernelStructAccessor::UcredRUID,  &kernel::KernelStructAccessor::SetUcredRUID  },
    { &kernel::KernelStructAccessor::UcredSVUID, &kernel::KernelStructAccessor::SetUcredSVUID },
    { &kernel::KernelStructAccessor::UcredGID,   &kernel::KernelStructAccessor::SetUcredGID   },
};

int BackupUcredIdFields(const kernel::KernelStructAccessor& acc, uint64_t ucred, uint32_t io[4]) {
    if (ucred == 0) return 0;
    int n = 0;
    for (int i = 0; i < 4; i++) {
        uint32_t v = 0;
        if ((acc.*(kUcredIdFields[i].get))(ucred, &v)) {
            io[i] = v;
            n++;
        }
    }
    return n;
}

bool WriteUcredIdFields(const kernel::KernelStructAccessor& acc, uint64_t ucred, const uint32_t in[4]) {
    if (ucred == 0) return false;
    bool ok = true;
    for (int i = 0; i < 4; i++) {
        ok = (acc.*(kUcredIdFields[i].set))(ucred, in[i]) && ok;
    }
    return ok;
}

} // namespace
```

### 2.2 三个调用点

`BackupUcred`（改前）：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        uint32_t v = 0;
        if (acc.UcredUID(ucred, &v)) orig_uid_ = v;
        if (acc.UcredRUID(ucred, &v)) orig_ruid_ = v;
        if (acc.UcredSVUID(ucred, &v)) orig_svuid_ = v;
        if (acc.UcredGID(ucred, &v)) orig_gid_ = v;
        printf("[+] Backed up ucred (accessor): uid=%d ruid=%d svuid=%d gid=%d\n",
               orig_uid_, orig_ruid_, orig_svuid_, orig_gid_);
        return;
    }
```
改后：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        uint32_t ids[4] = {orig_uid_, orig_ruid_, orig_svuid_, orig_gid_};
        BackupUcredIdFields(acc, ucred, ids);
        orig_uid_ = ids[0];
        orig_ruid_ = ids[1];
        orig_svuid_ = ids[2];
        orig_gid_ = ids[3];
        printf("[+] Backed up ucred (accessor): uid=%d ruid=%d svuid=%d gid=%d\n",
               orig_uid_, orig_ruid_, orig_svuid_, orig_gid_);
        return;
    }
```

`RestoreUcred`（改前）：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        bool ok = true;
        ok = acc.SetUcredUID(ucred, orig_uid_) && ok;
        ok = acc.SetUcredRUID(ucred, orig_ruid_) && ok;
        ok = acc.SetUcredSVUID(ucred, orig_svuid_) && ok;
        ok = acc.SetUcredGID(ucred, orig_gid_) && ok;
        printf(ok ? "[+] ucred restored (accessor)\n"
                  : "[-] ucred restore incomplete (accessor: offset unresolved)\n");
        return;
    }
```
改后：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        const uint32_t ids[4] = {orig_uid_, orig_ruid_, orig_svuid_, orig_gid_};
        bool ok = WriteUcredIdFields(acc, ucred, ids);
        printf(ok ? "[+] ucred restored (accessor)\n"
                  : "[-] ucred restore incomplete (accessor: offset unresolved)\n");
        return;
    }
```

`PatchUID`（改前）：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        bool ok = true;
        ok = acc.SetUcredUID(ucred, 0) && ok;
        ok = acc.SetUcredRUID(ucred, 0) && ok;
        ok = acc.SetUcredSVUID(ucred, 0) && ok;
        ok = acc.SetUcredGID(ucred, 0) && ok;
        printf(ok ? "[+] UID/GID patched to 0 (accessor)\n"
                  : "[-] UID/GID patch incomplete (accessor: offset unresolved)\n");
        return;
    }
```
改后：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        const uint32_t zeros[4] = {0, 0, 0, 0};
        bool ok = WriteUcredIdFields(acc, ucred, zeros);
        printf(ok ? "[+] UID/GID patched to 0 (accessor)\n"
                  : "[-] UID/GID patch incomplete (accessor: offset unresolved)\n");
        return;
    }
```

---

## 三、语义等价性核对

### 3.1 `BackupUcredIdFields`

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `ucred == 0` | 4 个 getter 各走 `UcredUID(0, &v)` → 内部 `ReadU32(0, off, …)` → `base == 0` 早退 false → 4 个值都不覆盖 | `if (ucred == 0) return 0;` 直接不调 | ✓（外部看不出差异，`orig_*_` 保持原值） |
| 某字段偏移为 0（未解析） | getter 返回 false → 不覆盖 `orig_*_` | `io[i]` 初值 = 原 `orig_*_`，读失败不覆盖 | ✓ |
| 某字段读成功 | 覆盖 `orig_*_ = v` | `io[i] = v` → 拷回 `orig_*_` | ✓ |
| 4 个全成功 / 部分成功 | 逐个 if 互相独立 | 循环逐个 if，独立 | ✓ |
| 返回 | void | `n`（成功个数，调用方未用） | ✓ |

### 3.2 `WriteUcredIdFields`

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `ucred == 0` | 4 个 setter 各走 `SetUcredXxx(0, v)` → 内部 `WriteU32(0, off, v)` → `base == 0` 早退 false → ok=false | `if (ucred == 0) return false;` | ✓（同样返回 false，且都不下发写） |
| 偏移为 0（未解析） | setter 内部 `off == 0` 早退 false → ok=false | 同类 setter 返回 false → ok=false | ✓ |
| 4 个 setter 全失败 | `ok` 最终 false | 同 | ✓ |
| 部分成功 | 每次 `ok = set(...) && ok`（set 先算，ok 在右）→ 4 个 setter 都被调；最终 ok = 全成功才 true | `ok = (acc.*set)(ucred, in[i]) && ok;` 同构 | ✓ |
| 全成功 | true | true | ✓ |

### 3.3 其它

- 成员函数指针表 `kUcredIdFields` 顺序 = UID / RUID / SVUID / GID，与 `BackupUcred` 原顺序一致（`ids[0..3]` 与 `orig_uid_/orig_ruid_/orig_svuid_/orig_gid_` 对位）。
- 匿名命名空间内的 `UcredIdField` / `kUcredIdFields` 不导出符号（不改 ABI），`KernelUcredStealer.h` 未动。
- 旧路径（`SetUseAccessor(false)`）与 `// 旧路径（SetUseAccessor(false) 时回滚使用` 注释均未改。

---

## 四、测试对拍改动

`tests/test_ucred_stealer_accessor.py`（128 → **146** 断言）：

1. 新增 `free_func_body(src, name)` 助手（匹配 `inline` / `bool` / `int` / `void` / `uint64_t` / `const T*`
   返回值的自由函数，按大括号配平截体）。
2. `BackupUcred` 段：原 4 条 `acc.UcredXXX in bu` 改为
   `BackupUcredIdFields(acc, ucred, ids)` + 4 条 `orig_uid_ = ids[0];` … `orig_gid_ = ids[3];`。
3. `PatchUID` 段：原 4 条 `acc.SetUcredXXX(ucred, 0)` 改为
   `WriteUcredIdFields(acc, ucred, zeros)` + `const uint32_t zeros[4] = {0, 0, 0, 0};`；
   保留 2 条「仍残留 `acc.WriteU32(ucred, offsets->UcredRUID()/SVUID(), 0)`」负断言。
4. `RestoreUcred` 段：原 4 条改为 `WriteUcredIdFields(acc, ucred, ids)` +
   `const uint32_t ids[4] = {orig_uid_, orig_ruid_, orig_svuid_, orig_gid_};`。
5. 新增字段表 + 骨架断言 18 条：
   - `struct UcredIdField {`、`const UcredIdField kUcredIdFields[4] = {`；
   - 4 个 getter `&kernel::KernelStructAccessor::{UcredUID/...},` + 4 个 setter `&kernel::KernelStructAccessor::{SetUcredUID/...}`；
   - `BackupUcredIdFields` 体 5 条：`ucred == 0` 守卫 / `for (int i = 0; i < 4; i++)` /
     `kUcredIdFields[i].get` / `io[i] = v;` / `return n;`；
   - `WriteUcredIdFields` 体 4 条：`ucred == 0` 守卫 / 4 项循环 / `kUcredIdFields[i].set` / `&& ok`。
6. C++ 单测 `tests/ucred_stealer_accessor_test.cpp` **未改**（89 断言原样通过）—— 行为等价证据。

---

## 五、全量回归（15/15 全绿）

```
test_1337_simulator.py            RESULT: PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98   （C++ 251）
test_kernel_struct_accessor.py    184  （C++ 198）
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

- `KernelUcredStealer.h` 未改（无新成员函数；`UcredIdField` / `kUcredIdFields` / 两个骨架都是 `.cpp`
  匿名命名空间内部的实现细节）。
- `BackupLabel` / `PatchLabel` / `RestoreLabel` 的 label 指针搬运未并入本表：label 是 2 项
  `uint64_t`（`LabelSandbox` / `LabelAMFI`）且走另一对 getter/setter（`UcredLabelSandbox` /
  `UcredLabelAMFI` / `SetLabelSandbox` / `SetLabelAMFI`），类型与数量都不同，保持独立更清晰。
- `PatchGroups` 走 `SetUcredGroups(ucred, groups, 16)`，是 16 槽数组写，不属本表。
- 下一步候选：
  1. `KernelStructAccessor::SampleOffsetForName` / `ReadSampleNamedU64` / `ReadSampleNamedU32` 的
     「`offset_key == nullptr` 守卫 + `SampleIndexForName(offset_key)` 转发」可评估抽
     `NamedIndex(const char*)`；
  2. `tests/test_status_offsets.py` 的 3c / 3d / 3f / 3g 四段 profile 断言可表驱动化（减少重复 check 行）；
  3. `KernelStructAccessor` 的 `ReadU64Abs` / `ReadU32Abs` 可评估抽 `ReadAbs<T>` 模板
     （`addr == 0` 守卫 + `ReadBytes(km_, addr, &v, sizeof(v))`）。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse

timeout 300 python3 tests/test_ucred_stealer_accessor.py

git diff HEAD -- src/permissions/KernelUcredStealer.cpp tests/test_ucred_stealer_accessor.py

for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -1; done
```
