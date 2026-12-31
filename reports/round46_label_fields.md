# 第 46 轮：`KernelUcredStealer` 的 cr_label 2 项指针收口到 `kUcredLabelFields` 表 + `BackupLabelFields` / `WriteLabelFields`

> 承接：第 45 轮报告 `reports/round45_read_abs_named_index.md` §五 第 1 项 ——
> 「`KernelUcredStealer::BackupLabel` / `PatchLabel` / `RestoreLabel` 的 2 项 label 指针
> （`UcredLabelSandbox` / `UcredLabelAMFI` + `SetLabelSandbox` / `SetLabelAMFI`）可并入
> `kUcredIdFields` 式表驱动」。
> 本轮把三处 accessor 分支里各自的 2 行 getter / 2 行 setter 收口成
> 「字段表 `kUcredLabelFields[2]`（get/set 成员函数指针）+ 两个共享骨架
> `BackupLabelFields` / `WriteLabelFields`」；**公开行为与输出不变**。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 改动文件 | `src/permissions/KernelUcredStealer.cpp`（+44/−12）、`tests/test_ucred_stealer_accessor.py`（146 → **167**） |
| 新增结构 | `struct UcredLabelField { bool (KernelStructAccessor::*get)(uint64_t, uint64_t*) const; bool (KernelStructAccessor::*set)(uint64_t, uint64_t) const; };` |
| 新增字段表 | `const UcredLabelField kUcredLabelFields[2]` = `{UcredLabelSandbox/SetLabelSandbox, UcredLabelAMFI/SetLabelAMFI}` |
| 新增骨架 | `int BackupLabelFields(const KernelStructAccessor&, uint64_t ucred, uint64_t io[2])`；`bool WriteLabelFields(const KernelStructAccessor&, uint64_t ucred, const uint64_t in[2])` |
| 调用点 | `BackupLabel` → `BackupLabelFields(acc, ucred, labels)`；`PatchLabel` / `RestoreLabel` → `WriteLabelFields(acc, ucred, labels)` |
| 语义 | **零变化**（读失败保留原值、写全部尝试、`label_backed_ = n > 0` 等价于 `ok_s || ok_a`，见 §三） |
| 公共头文件 | **未改**（`KernelUcredStealer.h` 未动） |
| 旧路径 | 保留（`SetUseAccessor(false)` 回滚分支原样） |
| 测试 | `tests/test_ucred_stealer_accessor.py` 146 → **167** 断言（+21）；C++ 单测 89 断言原样全绿 |
| 文档 | `PROTOCOL.md` §1.3 第 45 轮段后补第 46 轮「实现收口，不改协议输出」说明 |
| 回归 | 15/15 全绿（见 §四） |

---

## 二、改动明细

### 2.1 新增共享骨架（`namespace permissions` 内匿名命名空间，紧跟第 43 轮 `WriteUcredIdFields` 之后）

```cpp
// ---- 第 46 轮：cr_label 两个 perpolicy 指针（sandbox / amfi）的共享骨架 ----
//   BackupLabel / PatchLabel / RestoreLabel 三处 accessor 分支原先各自写 2 行同名
//   getter/setter 调用，本轮收口成「字段表 + 读/写两个循环」：
//     BackupLabelFields : 读 2 个字段到 io[0..1]（读成功才覆盖，失败保留传入原值），返回成功个数
//     WriteLabelFields  : 写 2 个字段 in[0..1]（2 个 setter 全都会尝试写），全部成功才 true
struct UcredLabelField {
    bool (kernel::KernelStructAccessor::*get)(uint64_t, uint64_t*) const;
    bool (kernel::KernelStructAccessor::*set)(uint64_t, uint64_t) const;
};

const UcredLabelField kUcredLabelFields[2] = {
    { &kernel::KernelStructAccessor::UcredLabelSandbox, &kernel::KernelStructAccessor::SetLabelSandbox },
    { &kernel::KernelStructAccessor::UcredLabelAMFI,    &kernel::KernelStructAccessor::SetLabelAMFI    },
};

int BackupLabelFields(const kernel::KernelStructAccessor& acc, uint64_t ucred, uint64_t io[2]) {
    if (ucred == 0) return 0;
    int n = 0;
    for (int i = 0; i < 2; i++) {
        uint64_t v = 0;
        if ((acc.*(kUcredLabelFields[i].get))(ucred, &v)) {
            io[i] = v;
            n++;
        }
    }
    return n;
}

bool WriteLabelFields(const kernel::KernelStructAccessor& acc, uint64_t ucred, const uint64_t in[2]) {
    if (ucred == 0) return false;
    bool ok = true;
    for (int i = 0; i < 2; i++) {
        ok = (acc.*(kUcredLabelFields[i].set))(ucred, in[i]) && ok;
    }
    return ok;
}
```

### 2.2 三个调用点

`BackupLabel`（改前）：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        uint64_t sbx = 0, amfi = 0;
        bool ok_s = acc.UcredLabelSandbox(ucred, &sbx);
        bool ok_a = acc.UcredLabelAMFI(ucred, &amfi);
        if (ok_s) orig_label_sandbox_ = sbx;
        if (ok_a) orig_label_amfi_ = amfi;
        label_backed_ = ok_s || ok_a;
        printf("[+] Backed up label (accessor): sandbox=0x%llx amfi=0x%llx%s\n",
               orig_label_sandbox_, orig_label_amfi_,
               label_backed_ ? "" : " (unresolved, nothing backed)");
        return;
    }
```
改后：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        uint64_t labels[2] = {orig_label_sandbox_, orig_label_amfi_};
        int n = BackupLabelFields(acc, ucred, labels);
        orig_label_sandbox_ = labels[0];
        orig_label_amfi_ = labels[1];
        label_backed_ = n > 0;
        printf("[+] Backed up label (accessor): sandbox=0x%llx amfi=0x%llx%s\n",
               orig_label_sandbox_, orig_label_amfi_,
               label_backed_ ? "" : " (unresolved, nothing backed)");
        return;
    }
```

`PatchLabel`（改前）：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        bool ok = true;
        ok = acc.SetLabelSandbox(ucred, sandbox_label) && ok;
        ok = acc.SetLabelAMFI(ucred, amfi_label) && ok;
        printf(ok ? "[+] label patched (accessor): sandbox=0x%llx amfi=0x%llx\n"
                  : "[-] label patch incomplete (accessor: offset unresolved)\n",
               sandbox_label, amfi_label);
        return;
    }
```
改后：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        const uint64_t labels[2] = {sandbox_label, amfi_label};
        bool ok = WriteLabelFields(acc, ucred, labels);
        printf(ok ? "[+] label patched (accessor): sandbox=0x%llx amfi=0x%llx\n"
                  : "[-] label patch incomplete (accessor: offset unresolved)\n",
               sandbox_label, amfi_label);
        return;
    }
```

`RestoreLabel`（改前）：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        bool ok = true;
        ok = acc.SetLabelSandbox(ucred, orig_label_sandbox_) && ok;
        ok = acc.SetLabelAMFI(ucred, orig_label_amfi_) && ok;
        printf(ok ? "[+] label restored (accessor)\n"
                  : "[-] label restore incomplete (accessor: offset unresolved)\n");
        return;
    }
```
改后：
```cpp
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        const uint64_t labels[2] = {orig_label_sandbox_, orig_label_amfi_};
        bool ok = WriteLabelFields(acc, ucred, labels);
        printf(ok ? "[+] label restored (accessor)\n"
                  : "[-] label restore incomplete (accessor: offset unresolved)\n");
        return;
    }
```

---

## 三、语义等价性核对

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `ucred == 0`（Backup） | 2 个 getter 各走 `ReadU64(0, off, …)` → `base == 0` 早退 false → 不覆盖 `orig_label_*`，`label_backed_ = false` | `if (ucred == 0) return 0;` → `n = 0` → `label_backed_ = false`，`orig_label_*` 保持原值（`labels` 初值即原值） | ✓ |
| 偏移为 0（未解析） | getter 返回 false → 不覆盖 | `io[i]` 初值 = 原 `orig_label_*`，读失败不覆盖 | ✓ |
| 只 sandbox 读成功 | `label_backed_ = true` | `n = 1` → `n > 0` → true | ✓ |
| 只 amfi 读成功 | 同上 | 同上 | ✓ |
| 两个都成功 | `label_backed_ = true` | `n = 2` → true | ✓ |
| 两个都失败 | `label_backed_ = false` | `n = 0` → false | ✓ |
| 写：`ucred == 0` | 2 个 setter 各走 `WriteU64(0, …)` → `base == 0` 早退 false → ok=false | `if (ucred == 0) return false;` | ✓（同样返回 false，且都不下发写） |
| 写：偏移 0 | setter 内部 `off == 0` 早退 false → ok=false | 同 | ✓ |
| 写：部分成功 | 2 个 setter 都被调；`ok = set(...) && ok`（set 在左先算） | `ok = (acc.*set)(ucred, in[i]) && ok;` 同构 | ✓ |
| 写：全成功 | true | true | ✓ |
| 旧路径 | 原样（`km->Read/Write` + `offsets->LabelSandbox()/LabelAMFI()`） | 未改 | ✓ |

- 表顺序 = sandbox / amfi，与 `orig_label_sandbox_/orig_label_amfi_`（`labels[0]/labels[1]`）对位。
- 匿名命名空间内的 `UcredLabelField` / `kUcredLabelFields` 不导出符号（ABI 不变），`KernelUcredStealer.h` 未动。

---

## 四、测试对拍与全量回归

### 4.1 `tests/test_ucred_stealer_accessor.py`（146 → **167**，+21）

1. `BackupLabel` 段：4 条旧断言（`acc.UcredLabelSandbox(ucred, &sbx)` / `acc.UcredLabelAMFI(ucred, &amfi)` /
   `label_backed_ = ok_s || ok_a;`）改为 4 条新断言
   （`BackupLabelFields(acc, ucred, labels)`、`uint64_t labels[2] = {orig_label_sandbox_, orig_label_amfi_};`、
   `orig_label_sandbox_ = labels[0];` + `orig_label_amfi_ = labels[1];`、`label_backed_ = n > 0;`）；
   旧路径 2 条保留。
2. `PatchLabel` 段：2 条 `acc.SetLabel*` 改为 `WriteLabelFields(acc, ucred, labels)` +
   `const uint64_t labels[2] = {sandbox_label, amfi_label};`；旧路径 2 条保留。
3. `RestoreLabel` 段：2 条 `acc.SetLabel*` 改为 `WriteLabelFields(acc, ucred, labels)` +
   `const uint64_t labels[2] = {orig_label_sandbox_, orig_label_amfi_};`；旧路径 2 条保留。
4. 新增 **4b2 段**（第 46 轮）：`struct UcredLabelField {`、`const UcredLabelField kUcredLabelFields[2] = {`、
   2 个 getter `&kernel::KernelStructAccessor::{UcredLabelSandbox,UcredLabelAMFI},`、
   2 个 setter `&kernel::KernelStructAccessor::{SetLabelSandbox,SetLabelAMFI}`、
   `BackupLabelFields` 体 5 条（`ucred == 0` / `for (int i = 0; i < 2; i++)` / `kUcredLabelFields[i].get` /
   `io[i] = v;` / `return n;`）、
   `WriteLabelFields` 体 4 条（`ucred == 0` / 2 项循环 / `kUcredLabelFields[i].set` / `&& ok`）、
   反向 3 条（三函数体里不得再出现手写 `acc.UcredLabel*` / `acc.SetLabel*`）。
5. C++ 单测 `tests/ucred_stealer_accessor_test.cpp` **未改**（89 断言原样通过）—— 行为等价证据。

### 4.2 本轮两文件实测

```
[ucred_stealer_accessor_test] checks=89 fails=0
[test_ucred_stealer_accessor] checks=167 fails=0
```

### 4.3 全量回归（15/15 全绿）

```
test_1337_simulator.py            RESULT: PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98   （C++ 251）
test_kernel_struct_accessor.py    227  （C++ 198）
test_keychain_parser.py           OK
test_sample_offsets.py            118  （C++ 293）
test_sample_struct_groups.py      222  （C++ 381）
test_sample_wiring.py             57   （C++ 120）
test_securityd_path.py            80   （C++ 135）
test_status_offsets.py            210  （C++ 51）
test_ucred_stealer_accessor.py    167  （C++ 89）  ← 本轮
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 五、未改项与遗留

- `KernelUcredStealer.h` 未改（`UcredLabelField` / `kUcredLabelFields` / 两个骨架都是 `.cpp` 匿名命名空间的实现细节）。
- 旧路径（`SetUseAccessor(false)`）与 `// 旧路径（SetUseAccessor(false) 时回滚使用` 注释均未改。
- `BackupLabel` 的 `ucred == 0` 场景：改后跳过 2 次 getter 调用，但结果完全相同（`label_backed_ = false`，
  `orig_label_*` 不变），外部不可见。
- 下一步候选：
  1. `KernelStructAccessor::SampleOffsetForField` / `ReadSampleFieldU64` / `ReadSampleFieldU32`
     的「`SampleIndexForField(field_index)` → `idx < 0` 早退」可抽 `FieldSampleIndex(int)`；
  2. `tests/test_status_offsets.py` 的 3c / 3d / 3f / 3g 四段 profile 断言可表驱动化；
  3. `KernelUcredStealer::PatchGroups` / `BackupUcred` 旧路径分支的 `km->Read/Write` 与 accessor 分支
     的成对结构可评估抽「双路径选择器」，但涉及公开头文件不动，收益低。

---

## 六、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse

timeout 300 python3 tests/test_ucred_stealer_accessor.py

git diff HEAD -- src/permissions/KernelUcredStealer.cpp tests/test_ucred_stealer_accessor.py

for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -1; done
```
