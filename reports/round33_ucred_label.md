# 第 33 轮：`KernelUcredStealer` 消费 label setter —— `BackupLabel` / `PatchLabel` / `RestoreLabel`

> 承接：第 32 轮报告 `reports/round32_sim_os_version.md` §六 第 2 项
> ——「`KernelUcredStealer` 消费 label setter：第 26 轮 `SetLabelSandbox` / `SetLabelAMFI` 尚无调用方」。
> 第 26 轮给 `KernelStructAccessor` 补齐了 `cr_label` 两个 perpolicy 指针（`l_perpolicy[0]` sandbox /
> `l_perpolicy[1]` AMFI）的写入口 `SetLabelSandbox` / `SetLabelAMFI`（+ 读入口 `UcredLabelSandbox` /
> `UcredLabelAMFI`），但**只有 KernelStructAccessor 自己的单测在调**，`KernelUcredStealer` 侧没有消费方。
> 本轮在 `KernelUcredStealer` 上加 label 的备份 / 写 / 恢复三入口（accessor 路径 + 旧直读回滚路径），
> 把第 26 轮 setter 接进 ucred 窃取流程。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新公开方法 | `BackupLabel(km, ucred, offsets)` / `PatchLabel(km, ucred, offsets, sandbox_label, amfi_label)` / `RestoreLabel(km, ucred, offsets)` |
| 新状态访问器 | `OrigLabelSandbox()` / `OrigLabelAMFI()` / `LabelBacked()`（备份值与「是否备份过」） |
| 新成员 | `uint64_t orig_label_sandbox_;` `uint64_t orig_label_amfi_;` `bool label_backed_;`（构造函数初始化 `0 / 0 / false`） |
| 消费的 setter | `PatchLabel` / `RestoreLabel` 的 accessor 分支调 `acc.SetLabelSandbox(ucred, …)` 与 `acc.SetLabelAMFI(ucred, …)`（第 26 轮 setter 首次有生产调用方） |
| 备份读入口 | `BackupLabel` 的 accessor 分支调 `acc.UcredLabelSandbox(ucred, &sbx)` / `acc.UcredLabelAMFI(ucred, &amfi)`；`label_backed_ = ok_s \|\| ok_a`（两偏移都未解析 → false，不发读） |
| 未备份保护 | `RestoreLabel` 开头 `if (!label_backed_) { printf skip; return; }` —— 未备份不写内存 |
| 回滚路径 | `SetUseAccessor(false)` → 旧直读/直写 `km->Read<uint64_t>(ucred + offsets->LabelSandbox()/LabelAMFI())`、`km->Write<uint64_t>(…)`；回滚注释数 6 → **9** |
| 测试 | `tests/ucred_stealer_accessor_test.cpp` 48 → **75 断言**（新增第 8 / 9 段）；`tests/test_ucred_stealer_accessor.py` 72 → **118 断言**（`FUNCS` 6 → 9，+第 4b 段） |
| 回归 | 15/15 全绿（见 §四） |

### 三条入口语义

| 入口 | accessor 分支（`use_accessor_ == true`，默认） | 旧路径（`SetUseAccessor(false)`） |
|---|---|---|
| `BackupLabel` | `UcredLabelSandbox` / `UcredLabelAMFI` 读 → `orig_label_*_`；`label_backed_ = ok_s \|\| ok_a` | 直接 `km->Read<uint64_t>(ucred + offsets->Label…())`，`label_backed_ = true` |
| `PatchLabel(…, sbx, amfi)` | `SetLabelSandbox(ucred, sbx)` + `SetLabelAMFI(ucred, amfi)` | `km->Write<uint64_t>(ucred + offsets->Label…(), …)` |
| `RestoreLabel` | 先判 `label_backed_`；`SetLabelSandbox(ucred, orig_label_sandbox_)` + `SetLabelAMFI(ucred, orig_label_amfi_)` | 先判 `label_backed_`；`km->Write<uint64_t>(…)` 写回备份 |

---

## 二、改动明细

### 2.1 `include/permissions/KernelUcredStealer.h`（+27）

```cpp
public:
    // ---- 第 33 轮：消费 KernelStructAccessor::SetLabelSandbox / SetLabelAMFI ----
    //   cr_label 的两个 perpolicy 指针（l_perpolicy[0] sandbox / l_perpolicy[1] AMFI）
    //   BackupLabel  : 读两个 label 指针存备份（label_backed_ = 至少读到一个）
    //   PatchLabel   : 把两个指针写成给定值（0 = 无 label；走 SetLabelSandbox / SetLabelAMFI）
    //   RestoreLabel : 写回备份值（未备份 → 跳过不写）
    void BackupLabel(kernel::IKernelMemory* km, uint64_t ucred,
                     kernel::IOffsetProvider* offsets);
    void PatchLabel(kernel::IKernelMemory* km, uint64_t ucred,
                    kernel::IOffsetProvider* offsets,
                    uint64_t sandbox_label, uint64_t amfi_label);
    void RestoreLabel(kernel::IKernelMemory* km, uint64_t ucred,
                      kernel::IOffsetProvider* offsets);
    uint64_t OrigLabelSandbox() const { return orig_label_sandbox_; }
    uint64_t OrigLabelAMFI() const { return orig_label_amfi_; }
    bool LabelBacked() const { return label_backed_; }

private:
    // 第 33 轮：cr_label 两个 perpolicy 指针的备份
    uint64_t orig_label_sandbox_;
    uint64_t orig_label_amfi_;
    bool label_backed_;
```

### 2.2 `src/permissions/KernelUcredStealer.cpp`（+100 / −2）

构造函数初始化列表加三项：

```cpp
KernelUcredStealer::KernelUcredStealer()
    : orig_uid_(0), orig_ruid_(0), orig_svuid_(0), orig_gid_(0),
      orig_label_sandbox_(0), orig_label_amfi_(0), label_backed_(false),
      use_accessor_(true) {
    memset(orig_groups_, 0, sizeof(orig_groups_));
}
```

三个新函数（每个都有 `if (use_accessor_)` 分支 + `// 旧路径（SetUseAccessor(false) 时回滚使用）` 注释）：

```cpp
void KernelUcredStealer::BackupLabel(kernel::IKernelMemory* km,
                                      uint64_t ucred,
                                      kernel::IOffsetProvider* offsets) {
    if (!km || !offsets) return;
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
    // 旧路径（SetUseAccessor(false) 时回滚使用）
    orig_label_sandbox_ = km->Read<uint64_t>(ucred + offsets->LabelSandbox());
    orig_label_amfi_ = km->Read<uint64_t>(ucred + offsets->LabelAMFI());
    label_backed_ = true;
    ...
}

void KernelUcredStealer::PatchLabel(kernel::IKernelMemory* km, uint64_t ucred,
                                     kernel::IOffsetProvider* offsets,
                                     uint64_t sandbox_label, uint64_t amfi_label) {
    if (!km || !offsets) return;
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
    // 旧路径（SetUseAccessor(false) 时回滚使用）
    km->Write<uint64_t>(ucred + offsets->LabelSandbox(), sandbox_label);
    km->Write<uint64_t>(ucred + offsets->LabelAMFI(), amfi_label);
    ...
}

void KernelUcredStealer::RestoreLabel(kernel::IKernelMemory* km, uint64_t ucred,
                                       kernel::IOffsetProvider* offsets) {
    if (!km || !offsets) return;
    if (!label_backed_) {
        printf("[-] RestoreLabel: no label backup, skipped\n");
        return;
    }
    if (use_accessor_) {
        kernel::KernelStructAccessor acc(km, offsets);
        bool ok = true;
        ok = acc.SetLabelSandbox(ucred, orig_label_sandbox_) && ok;
        ok = acc.SetLabelAMFI(ucred, orig_label_amfi_) && ok;
        printf(ok ? "[+] label restored (accessor)\n"
                  : "[-] label restore incomplete (accessor: offset unresolved)\n");
        return;
    }
    // 旧路径（SetUseAccessor(false) 时回滚使用）
    km->Write<uint64_t>(ucred + offsets->LabelSandbox(), orig_label_sandbox_);
    km->Write<uint64_t>(ucred + offsets->LabelAMFI(), orig_label_amfi_);
    ...
}
```

### 2.3 `tests/ucred_stealer_accessor_test.cpp`（+100；48 → **75 断言**）

- `MockKernelMemory` 加 `uint64_t GetU64(uint64_t addr) const`（按字节从 `mem` 拼 8 字节）。
- `FakeWorld` 构造函数给 ucred 的 label 字段预置值：
  `km.PutU64(UCRED + 0x78, 0x11110000ULL)`（sandbox）、`km.PutU64(UCRED + 0x80, 0x22220000ULL)`（AMFI）。
- 新增第 8 段（accessor 路径 26 条 `CHECK`）：未备份 `RestoreLabel` 不写 → `BackupLabel` 后 `LabelBacked()==true`、
  `OrigLabelSandbox()==0x11110000ULL`、`OrigLabelAMFI()==0x22220000ULL` → `PatchLabel(0xaaaa0000, 0xbbbb0000)`
  → `GetU64(0x78/0x80)` 对拍 → `RestoreLabel` 写回 `0x11110000/0x22220000` → `PatchLabel(0,0)` 清零 →
  全零偏移（`zero=true`）：`BackupLabel` 后 `read_calls == 0`、`!LabelBacked()`、`PatchLabel`/`RestoreLabel`
  后 `write_calls == 0` 且原值未动 → 空指针（`nullptr, &w.off` / `&w.km, nullptr`）不崩、`!LabelBacked()`。
- 新增第 9 段（回滚开关）：`SetUseAccessor(false)` 下 `BackupLabel/PatchLabel/RestoreLabel` 走旧直读直写，
  值与 accessor 路径一致；全零偏移下旧路径 `read_calls > 0`（与第 20 轮前行为一致）。

### 2.4 `tests/test_ucred_stealer_accessor.py`（+70；72 → **118 断言**）

- `FUNCS` 6 → **9**（加 `BackupLabel` / `PatchLabel` / `RestoreLabel`）：
  自动覆盖「有 `if (use_accessor_)` 分支 + 构造 `KernelStructAccessor acc(km, offsets)` + 保留旧路径注释」三条循环断言。
- `n_legacy` 6 → **9**（回滚注释数对拍）。
- 新增第 4b 段（42 条）：头文件 3 个声明 + 3 个访问器 + 3 个成员 + 构造函数 3 个初始化；
  `BackupLabel` 走 `acc.UcredLabelSandbox(ucred, &sbx)` / `acc.UcredLabelAMFI(ucred, &amfi)`、
  `label_backed_ = ok_s || ok_a;`、两条旧路径 `km->Read<uint64_t>(ucred + offsets->Label…)`；
  `PatchLabel` 走 `acc.SetLabelSandbox(ucred, sandbox_label)` / `acc.SetLabelAMFI(ucred, amfi_label)` +
  两条旧路径 `km->Write<uint64_t>(…)`；`RestoreLabel` 有 `if (!label_backed_)` 判断 +
  `acc.SetLabelSandbox(ucred, orig_label_sandbox_)` / `acc.SetLabelAMFI(ucred, orig_label_amfi_)` + 旧路径写回；
  `KernelStructAccessor` 的 `SetLabelSandbox` / `SetLabelAMFI` 实现未丢。
- C++ 段：新增 6 条文本守卫（第 33 轮 label 段标记、三个方法调用、`GetU64`、空指针用例）；
  C++ 断言下限 `>= 48` → **`>= 75`**。

---

## 三、判读命令

```bash
# 1. C++ 单测（label 三入口 + 回滚路径）
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/ucred_stealer_accessor_test.cpp \
    src/permissions/KernelUcredStealer.cpp src/permissions/SecuritydFirstPath.cpp \
    src/kernel/KernelStructAccessor.cpp src/kernel/SampleStructGroups.cpp \
    src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
    src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
    -ldl -o .slb-scratch/ucred_stealer_accessor_test
.slb-scratch/ucred_stealer_accessor_test | tail -1
# → [ucred_stealer_accessor_test] checks=75 fails=0

# 2. Python 对拍（源码结构 + 编译运行）
python3 tests/test_ucred_stealer_accessor.py | tail -2
# → [ucred_stealer_accessor_test] checks=75 fails=0
# → [test_ucred_stealer_accessor] checks=118 fails=0

# 3. 关键 grep（确认 setter 已进生产代码，不再只是 KernelStructAccessor 内部用例）
grep -n "SetLabelSandbox\|SetLabelAMFI" src/permissions/KernelUcredStealer.cpp
# → acc.SetLabelSandbox(ucred, sandbox_label) / acc.SetLabelAMFI(ucred, amfi_label)
# → acc.SetLabelSandbox(ucred, orig_label_sandbox_) / acc.SetLabelAMFI(ucred, orig_label_amfi_)
```

判读依据：C++ 输出 `checks=75 fails=0`；Python 输出 `checks=118 fails=0`；
`grep` 能在 `src/permissions/KernelUcredStealer.cpp` 里看到 `SetLabelSandbox` / `SetLabelAMFI` 的调用（第 26 轮 setter 消费方）。

---

## 四、全量回归（15/15 全绿）

| 测试脚本 | 结果 |
|---|---|
| `tests/test_1337_simulator.py` | PASS |
| `tests/test_admin_api_parity.py` | 146/146 |
| `tests/test_docs_build_protocol.py` | 78 |
| `tests/test_docs_consistency.py` | 69 |
| `tests/test_globals_behavior.py` | 98（C++ 251） |
| `tests/test_kernel_struct_accessor.py` | C++ 198 + 179 |
| `tests/test_keychain_parser.py` | OK |
| `tests/test_sample_offsets.py` | 118（C++ 293） |
| `tests/test_sample_struct_groups.py` | 204（C++ 381） |
| `tests/test_sample_wiring.py` | 57（C++ 120） |
| `tests/test_securityd_path.py` | 80（C++ 135） |
| `tests/test_status_offsets.py` | C++ 40 + 117 |
| `tests/test_ucred_stealer_accessor.py` | C++ **75** + **118**（原 48 + 72） |
| `tests/test_version_coverage.py` | 20 |
| `tests/test_xpf_useroffset.py` | 68 |

---

## 五、踩坑

1. **`RestoreLabel` 必须先判 `label_backed_`**：否则未做备份时会把 `orig_label_*_` 的初值 0 写进 ucred 的 `cr_label`
   （清空 sandbox / AMFI 标签）。C++ 第 8 段第一条就钉「未备份 → `write_calls == 0` 且原值仍 `0x11110000`」。
2. **`label_backed_` 的口径是「至少读到一个」**：`label_backed_ = ok_s || ok_a;`——
   两个偏移都未解析（iOS 17/18/26 的 `RuntimeXpf` 占位表全 0）→ `label_backed_ = false`，RestoreLabel 自动跳过。
   如果写成 `ok_s && ok_a`，只解析出一个偏移时备份了也不恢复，语义反了。
3. **旧路径 `BackupLabel` 不判偏移是否 0**：与第 20 轮前一致（`SetUseAccessor(false)` 就是回滚到无保护的直读），
   所以 `zero=true` 时旧路径 `read_calls > 0`；这条在 C++ 第 9 段用 `CHECK(w2.km.read_calls > 0)` 钉住，
   别改成「旧路径也早退」——那就不叫回滚了。
4. **结构体的 `GetU64` 要补**：原 `MockKernelMemory` 只有 `GetU32`；label 是指针（8 字节 `uint64_t`），
   直接从 `mem` 拼 8 字节（`for i<8`），否则 `GetU32(0x78)` 只拿到低 4 字节（`0x11110000` 恰好低 4 字节 != 0，
   看着能过但高位断言就丢了）。
5. **Python `FUNCS` 循环断言会连带检查旧路径注释**：`FUNCS` 从 6 提到 9 后，`n_legacy == 6` 的常量必须同步改 9，
   三个新函数的旧路径注释也必须写 `// 旧路径（SetUseAccessor(false) 时回滚使用`（前缀一字不差）。
6. **警告不是错误**：新函数 `printf("%llx", uint64_t)` 在 x86_64 Linux 上会出 `-Wformat` 警告
   （`uint64_t` 是 `unsigned long`，不是 `unsigned long long`）；原文件里 `Steal` 已有同样警告，
   保持风格一致即可，不影响编译（`-Wall -Wextra` 不开 `-Werror`）。
7. **头文件把新增方法放到 `public:` 区**：原类 `PatchUID` / `PatchGroups` 在 `private:` 后，
   本轮新增在 `PatchGroups` 之后插了 `public:` 再声明三入口（`private:` 段恢复给成员）。
   `FUNCS` 循环只按函数名截体，不受访问级别影响；但如果将来把 `PatchUID` 挪到 public 需同步注释。

---

## 六、后续（下一轮候选）

1. **`AcqViewCntrlr` 两处重复赋值抽函数**：`RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块里
   `sampleOffsetHits` / `runtimeResolve` 赋值各出现 2 次（`test_status_offsets.py` 有 `count == 2` 对拍），
   可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`。
2. **`SampleGroupResolved` 进 `status`**：若 `AcqViewCntrlr` 要展示「按结构组解析覆盖率」，加
   `samplegroups=<组数>/27` 段（需同步 `PROTOCOL.md` §1.3 + sim 的 `offset_status_line`）。
3. **`ReadSampleGroupU32` 与 `ReadSampleGroupU64` 的共享骨架**：可抽模板 `ReadSampleGroupImpl<T>`。
4. **`sim` 的 `metadata` 其余字段随 `--profile` 联动**：`product`（如 17 档用 `iPhone15,2`）与 `hardware`
   现在仍是写死的 `iPhone13,4` / `D74AP`（第 32 轮只做了 `os_version` / `os_build`）。
5. **`KernelUcredStealer::Steal` 挂 `PatchLabel` 选项**：目前 label 三入口是外部显式调用（未进 `Steal` 流程），
   可在 `Steal` 里加 `bool patch_label_` 开关（默认关），开时按 `PatchLabel(…, 0, 0)` 清标签（需新增 setter + 测试）。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `include/permissions/KernelUcredStealer.h` | +27（三入口声明 + 三个访问器 + 三个成员） |
| `src/permissions/KernelUcredStealer.cpp` | +100 / −2（三函数实现 + 构造函数初始化两项 label 备份 + `label_backed_`） |
| `tests/ucred_stealer_accessor_test.cpp` | +100（`GetU64` + `FakeWorld` label 预置 + 第 8 / 9 段；48 → **75 断言**） |
| `tests/test_ucred_stealer_accessor.py` | +70（`FUNCS` 6 → 9、`n_legacy` 6 → 9、第 4b 段、C++ 下限 48 → 75；72 → **118 断言**） |
| `reports/round33_ucred_label.md` | 新增（本文件） |
