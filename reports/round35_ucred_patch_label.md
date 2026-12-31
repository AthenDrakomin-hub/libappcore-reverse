# 第 35 轮：`KernelUcredStealer::Steal` 挂 `patch_label_` 开关（默认关）

> 承接：第 33 轮报告 `reports/round33_ucred_label.md` §六 第 5 项
> ——「`KernelUcredStealer::Steal` 挂 `PatchLabel` 选项：第 33 轮的 label 三入口目前是外部显式调用
> （未进 `Steal` 流程），可加 `bool patch_label_` 开关（默认关），开时 `PatchLabel(…, 0, 0)` 清标签」。
> 第 33 轮把 `BackupLabel` / `PatchLabel` / `RestoreLabel` 三个入口加到 `KernelUcredStealer` 上（accessor 路径 +
> `SetUseAccessor(false)` 旧直读回滚路径），但 `Steal` 主流程（`BackupUcred` → `PatchUID` → `PatchGroups`
> → 打印 `[+] ucred patched`）并不碰 label —— label 要外部显式调。
> 本轮在 `Steal` 的 **accessor 分支** 与 **旧路径分支** 的 `PatchGroups` 之后各挂一个 `if (patch_label_)`
> 门，开时才 `PatchLabel(km, ucred, offsets, 0, 0)`；开关默认 **false**，不改变第 33 轮之前的所有既有行为。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新公开方法 | `SetPatchLabel(bool on)` / `PatchLabelOn() const`（`include/permissions/KernelUcredStealer.h` :59 / :60） |
| 新成员 | `bool patch_label_;`（头文件 `:103`，构造函数初始化列表末尾 `use_accessor_(true), patch_label_(false)`） |
| 默认值 | **false** —— `Steal` 默认不碰 `cr_label`（与第 33 轮之前逐字节一致） |
| 开启后的行为 | `Steal` 在 `PatchGroups` 之后调 `PatchLabel(km, ucred, offsets, 0, 0)` 把 `cr_label` 的 sandbox / AMFI 两个 perpolicy 指针清 0 |
| 两条路径都挂 | accessor 分支（`use_accessor_ == true`，默认）与旧直读分支（`SetUseAccessor(false)`）**各一处** `if (patch_label_)`；两处都带 `printf("[*] KernelUcredStealer: patch_label on — clearing cr_label perpolicy\n")` |
| 早退语义 | 19 偏移全未解析（`zero = true`）时 `Steal` 早退在 `PatchUID` 之前，`patch_label_` 再开也不会写内存（`write_calls == 0`） |
| 未做 | 没有把 `BackupLabel` 自动接进 `Steal`（备份仍需外部显式调 `BackupLabel`；`RestoreLabel` 同理） |
| 测试 | `tests/ucred_stealer_accessor_test.cpp` 75 → **89 断言**（新增第 10 段 +14）；`tests/test_ucred_stealer_accessor.py` 118 → **128 断言**（新增 `4c` 段 +10，C++ 下限 75 → 89） |
| 回归 | 15/15 全绿（见 §四） |

### `Steal` 两个分支的落点（行号按本轮工作区）

| 分支 | 落点 | 上下文 |
|---|---|---|
| accessor（`use_accessor_ == true`） | `src/permissions/KernelUcredStealer.cpp` :145 | `BackupUcred` → `PatchUID` → `PatchGroups` → **`if (patch_label_) { PatchLabel(…, 0, 0); }`** → `printf("[+] ucred patched")` |
| 旧直读（`SetUseAccessor(false)`） | 同文件 :180 | `... PatchGroups(km, ucred, offsets);` → **`// 7. 第 35 轮：开关开启才清 cr_label 两个 perpolicy 指针` + `if (patch_label_) { PatchLabel(…, 0, 0); }`** → `printf("[+] ucred patched")` |

---

## 二、改动明细

### 2.1 `include/permissions/KernelUcredStealer.h`（+9）

插在 `bool UseAccessor() const { return use_accessor_; }` 之后、`private:` 之前：

```cpp
    // ---- 第 35 轮：Steal 流程里的 label 清理开关（默认关）------------------
    //   true  = Steal 在 PatchUID / PatchGroups 之后调 PatchLabel(…, 0, 0) 清 cr_label 两个 perpolicy 指针
    //   false = 不碰 label（默认；label 由外部显式 BackupLabel / PatchLabel / RestoreLabel 处理）
    void SetPatchLabel(bool on) { patch_label_ = on; }
    bool PatchLabelOn() const { return patch_label_; }
```

private 尾部（`use_accessor_` 之后）：

```cpp
    // 第 21 轮：偏移消费路径开关（默认走 KernelStructAccessor）
    bool use_accessor_;

    // 第 35 轮：Steal 里是否顺手清 cr_label（默认 false）
    bool patch_label_;
```

### 2.2 `src/permissions/KernelUcredStealer.cpp`（+12 / −1）

构造函数初始化列表（:34–:37）：

```cpp
KernelUcredStealer::KernelUcredStealer()
    : orig_uid_(0), orig_ruid_(0), orig_svuid_(0), orig_gid_(0),
      orig_label_sandbox_(0), orig_label_amfi_(0), label_backed_(false),
      use_accessor_(true), patch_label_(false) {
    memset(orig_groups_, 0, sizeof(orig_groups_));
}
```

`Steal` 的 accessor 分支（`:142` 附近）：

```cpp
        BackupUcred(km, ucred, offsets);
        PatchUID(km, ucred, offsets);
        PatchGroups(km, ucred, offsets);
        if (patch_label_) {   // 第 35 轮：开关开启才清 cr_label 两个 perpolicy 指针
            printf("[*] KernelUcredStealer: patch_label on — clearing cr_label perpolicy\n");
            PatchLabel(km, ucred, offsets, 0, 0);
        }
        printf("[+] ucred patched: process now has root privileges\n");
        return;
    }
```

`Steal` 的旧路径分支（`:176` 附近）：

```cpp
    // 6. 修改组列表
    PatchGroups(km, ucred, offsets);

    // 7. 第 35 轮：开关开启才清 cr_label 两个 perpolicy 指针
    if (patch_label_) {
        printf("[*] KernelUcredStealer: patch_label on — clearing cr_label perpolicy\n");
        PatchLabel(km, ucred, offsets, 0, 0);
    }

    printf("[+] ucred patched: process now has root privileges\n");
```

要点：

- **两处 `printf` 文本一致**（`patch_label on — clearing cr_label perpolicy`），都走 `PatchLabel` 的 public 入口，
  不直接碰 accessor —— accessor 与旧路径的分流仍由 `PatchLabel` 内部的 `if (use_accessor_)` 决定（第 33 轮代码不动）。
- **开关只控制"清不清"**，不控制"备份不备份"：备份需外部先 `BackupLabel`；`RestoreLabel` 仍以 `label_backed_` 早退。
- 旧路径里编号注释续到 `// 7.`（原 `BackupUcred` 分支注释到 `// 6.`）。
- `printf("%llx", uint64_t)` 的 `-Wformat` 警告为第 33 轮既有风格（`uint64_t` 在 x86_64 Linux 是 `unsigned long`），
  编译不 `-Werror`，不影响。

### 2.3 `tests/ucred_stealer_accessor_test.cpp`（+46；75 → **89 断言**）

新增第 10 段（接在第 9 段回滚开关之后，`printf` 统计行之前）：

```cpp
    // ========================================================================
    // 10. 第 35 轮：Steal 的 patch_label_ 开关（默认关）
    // ========================================================================
    {
        const uint64_t U = FakeWorld::UCRED;
        FakeWorld w;
        KernelUcredStealer st;
        CHECK(!st.PatchLabelOn());                       // 默认关
        st.Steal(&w.km, &w.off);
        CHECK(w.km.GetU32(U + 0x18) == 0);              // UID 仍被清零
        CHECK(w.km.GetU64(U + 0x78) == 0x11110000ULL);  // label 未被动过
        CHECK(w.km.GetU64(U + 0x80) == 0x22220000ULL);

        // 开关开启：Steal 之后 label 两个 perpolicy 指针被清零
        FakeWorld w2;
        KernelUcredStealer st2;
        st2.SetPatchLabel(true);
        CHECK(st2.PatchLabelOn());
        st2.Steal(&w2.km, &w2.off);
        CHECK(w2.km.GetU32(U + 0x18) == 0);
        CHECK(w2.km.GetU64(U + 0x78) == 0);
        CHECK(w2.km.GetU64(U + 0x80) == 0);

        // 回滚开关（旧直读路径）下也生效
        FakeWorld w3;
        KernelUcredStealer st3;
        st3.SetUseAccessor(false);
        st3.SetPatchLabel(true);
        st3.Steal(&w3.km, &w3.off);
        CHECK(w3.km.GetU32(U + 0x18) == 0);
        CHECK(w3.km.GetU64(U + 0x78) == 0);
        CHECK(w3.km.GetU64(U + 0x80) == 0);

        // 开关可关回；19 偏移全 0 + 开开关 → Steal 早退、label 不被写
        st2.SetPatchLabel(false);
        CHECK(!st2.PatchLabelOn());
        FakeWorld w4;
        w4.off.zero = true;
        KernelUcredStealer st4;
        st4.SetPatchLabel(true);
        w4.km.write_calls = 0;
        st4.Steal(&w4.km, &w4.off);
        CHECK(w4.km.write_calls == 0);
        CHECK(w4.km.GetU64(U + 0x78) == 0x11110000ULL);
    }
```

断言分解（14 条）：

| # | 断什么 | 为什么 |
|---|---|---|
| 1 | `!st.PatchLabelOn()` | 默认 false（不改既有行为） |
| 2 | `GetU32(U + 0x18) == 0`（默认档 Steal 后） | UID 照旧清零，开关不影响主流程 |
| 3–4 | `GetU64(U + 0x78) == 0x11110000`、`GetU64(U + 0x80) == 0x22220000` | **默认档 label 原样**（第 33 轮 FakeWorld 预置值） |
| 5 | `st2.PatchLabelOn()` | setter 生效 |
| 6–8 | `GetU32(U+0x18)==0`、`GetU64(U+0x78)==0`、`GetU64(U+0x80)==0` | 开开关 → accessor 路径清两个 perpolicy |
| 9–11 | 同上三条，`SetUseAccessor(false)` + `SetPatchLabel(true)` | **旧直读路径也清**（两条分支都挂住） |
| 12 | `!st2.PatchLabelOn()` | 开关可关回（幂等） |
| 13–14 | `w4.km.write_calls == 0`、`GetU64(U+0x78) == 0x11110000` | `zero=true` 时 `Steal` 早退，开关开着也不写内存 |

`FakeWorld` 的 label 预置（第 33 轮加的）在 `UCRED + 0x78 = 0x11110000` / `UCRED + 0x80 = 0x22220000`，
`TestOffsetProvider` 的 `LabelSandbox = 0x78` / `LabelAMFI = 0x80`，两者对上。

### 2.4 `tests/test_ucred_stealer_accessor.py`（+18 / −1；118 → **128 断言**）

新增 `4c` 段（接在 `4b` 段 `RestoreLabel` 旧路径断言之后）：

```python
    # ---- 4c. 第 35 轮：Steal 的 patch_label_ 开关（默认关） ----
    check("void SetPatchLabel(bool on)" in bh, "KernelUcredStealer.h 缺 SetPatchLabel（第 35 轮）")
    check("bool PatchLabelOn() const" in bh, "KernelUcredStealer.h 缺 PatchLabelOn（第 35 轮）")
    check("bool patch_label_;" in bh, "KernelUcredStealer.h 缺 patch_label_ 成员（第 35 轮）")
    check("第 35 轮" in bh, "KernelUcredStealer.h 缺第 35 轮注释")
    check("patch_label_(false)" in m.group(1) if m else False,
          "构造函数未初始化 patch_label_(false)")
    sb35 = func_body(cpp, "Steal")
    check(sb35.count("if (patch_label_)") == 2,
          f"Steal 的 accessor 分支与旧路径应各有一处 if (patch_label_)，实际 {sb35.count('if (patch_label_)')}")
    check(sb35.count("PatchLabel(km, ucred, offsets, 0, 0);") == 2,
          f"Steal 应各有一处 PatchLabel(km, ucred, offsets, 0, 0)，实际 {sb35.count('PatchLabel(km, ucred, offsets, 0, 0);')}")
```

C++ 源文本守卫（在 `if t and ...` 尾部追加 3 条）：

```python
        check("第 35 轮：Steal 的 patch_label_ 开关" in t, "C++ 单测缺第 35 轮 label 开关段")
        check("st2.SetPatchLabel(true)" in t, "C++ 单测缺 SetPatchLabel(true) 调用")
        check("st.PatchLabelOn()" in t and "!st.PatchLabelOn()" in t, "C++ 单测缺 PatchLabelOn 默认关断言")
```

C++ 断言下限：`check(n_checks >= 75, …)` → **`check(n_checks >= 89, …)`**（与 C++ 实际 89 断言对齐）。

---

## 三、判读命令

```bash
# 1. 两条 Python/C++ 对拍（本轮主验证）
python3 tests/test_ucred_stealer_accessor.py | tail -3
# → [ucred_stealer_accessor_test] checks=89 fails=0
# → [test_ucred_stealer_accessor] checks=128 fails=0

# 2. 只跑 C++ 单测（直接看第 10 段断言）
g++ -std=c++17 -Iinclude -O0 -g \
  tests/ucred_stealer_accessor_test.cpp \
  src/permissions/KernelUcredStealer.cpp \
  src/kernel/KernelStructAccessor.cpp \
  src/kernel/UserOffsetStore.cpp \
  src/kernel/VersionSupport.cpp \
  src/kernel/VersionedOffsetProvider.cpp \
  -ldl -o .slb-scratch/ucred_stealer_accessor_test \
  && .slb-scratch/ucred_stealer_accessor_test
# → [ucred_stealer_accessor_test] checks=89 fails=0

# 3. 开关默认关的文本核对（Steal 内两处 if (patch_label_)）
python3 - <<'PY'
import re, pathlib
cpp = pathlib.Path("src/permissions/KernelUcredStealer.cpp").read_text()
hdr = pathlib.Path("include/permissions/KernelUcredStealer.h").read_text()
m = re.search(r"void KernelUcredStealer::Steal\(.*?\n\}", cpp, re.S)
body = m.group(0)
print("if (patch_label_) count =", body.count("if (patch_label_)"))
print("PatchLabel(...,0,0) count =", body.count("PatchLabel(km, ucred, offsets, 0, 0);"))
print("ctor patch_label_(false) =", "patch_label_(false)" in cpp)
print("SetPatchLabel in hdr =", "void SetPatchLabel(bool on)" in hdr)
PY
# → if (patch_label_) count = 2
# → PatchLabel(...,0,0) count = 2
# → ctor patch_label_(false) = True
# → SetPatchLabel in hdr = True
```

判读依据：C++ 89 断言 0 失败（含默认档 label 不动、开开关 label 清 0、旧路径清 0、`zero=true` 不写内存四组）；
Python 128 断言 0 失败（`if (patch_label_)` 与 `PatchLabel(km, ucred, offsets, 0, 0);` 在 `Steal` 内各出现 2 次）。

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
| `tests/test_status_offsets.py` | C++ 40 + 133 |
| `tests/test_ucred_stealer_accessor.py` | C++ **89**（原 75，+14）+ **128**（原 118，+10） |
| `tests/test_version_coverage.py` | 20 |
| `tests/test_xpf_useroffset.py` | 68 |

---

## 五、踩坑

1. **`n_checks` 下限写成 94 是我算错**：第一次改 Python 断言时把 C++ 下限从 75 写成 94（按"新增 4a+4b+4c 全算进 35 轮"），
   实际 C++ 只有 89 → 跑出 `FAIL  C++ 断言数 89 < 94`。改成 **89**（与 C++ 实际断言数一致，不虚高）。
   改完 `test_ucred_stealer_accessor.py` 出 `checks=128 fails=0`。
2. **`if (patch_label_)` 与 `PatchLabel(km, ucred, offsets, 0, 0);` 在 `Steal` 内要各出现 2 次**：
   源里新增两条分支都写；如果哪天有人只挂一条，`count == 2` 的断言会立刻 FAIL（双路径必须同挂）。
3. **`Steal` 的早退顺序**：`zero=true` 时 `Steal` 在 `PatchUID` 之前就 `return`，所以"开关开着也不写内存"的断言
   （`write_calls == 0`）成立 —— 不要在 `Steal` 开头加 `PatchLabel` 之类的预写，否则这条断言会翻。
4. **`printf` 文本含 em dash `—`（UTF-8）**：`patch_label on — clearing cr_label perpolicy` 里的 `—` 是 U+2014，
   复制断言时小心别写成 `-`；`test_ucred_stealer_accessor.py` 目前没直接断言这串，但行内 grep 时要注意。
5. **构造函数 `patch_label_(false)` 是 `in m.group(1)` 判断**：`m` 是构造函数初始化列表的正则匹配变量（第 33 轮已有），
   如果 `m` 为 `None` 要短路 `if m else False`，否则 `AttributeError`。
6. **头文件 `bool patch_label_;` 的 `in bh` 判断**：`bh` 是头文件文本，`bool patch_label_;` 带分号才唯一
   （避免与 `patch_label_(false)` 或 `if (patch_label_)` 混淆）。
7. **没动 `use_accessor_` 逻辑**：开关只管"清不清 label"，accessor 与旧路径的分流仍由 `PatchLabel` 内部的
   `if (use_accessor_)` 决定 —— 两条路径断言都过（w2 accessor / w3 旧直读）。

---

## 六、后续（下一轮候选）

1. **`AcqViewCntrlr` 两处重复赋值抽函数**（第 34 轮 §六 第 1 项，仍待做）：`RefreshOffsetSummary` 与 `Sploit` 的
   `if (offsets)` 块里 `sampleOffsetHits` / `runtimeResolve` 赋值各出现 2 次（`test_status_offsets.py` 有 `count == 2` 对拍），
   可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`。
2. **`SampleGroupResolved` 进 `status`**：`samplegroups=<组数>/27` 段（需同步 `PROTOCOL.md` §1.3 + sim 的
   `offset_status_line` + `test_1337_simulator.py` 的 status 断言）。
3. **`ReadSampleGroupU32` 与 `ReadSampleGroupU64` 的共享骨架**：可抽模板 `ReadSampleGroupImpl<T>`。
4. **`metadata` 的 `udid` / `serial` 随 `--profile` 联动**（第 34 轮 §六 第 5 项）：目前仍恒
   `00008101-001A2B3C4D5E6F70` / `F2LZX0ABCDEF`，若要做多设备对拍可加一张 udid/serial 表。
5. **`Steal` 里 `BackupLabel` 联动**：现在只管"清"，若要"可恢复"可在 `Steal` 开开关时顺手 `BackupLabel`
   （需同步 `label_backed_` 断言与第 33 轮 `RestoreLabel` 行为）。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `include/permissions/KernelUcredStealer.h` | +9（`SetPatchLabel` / `PatchLabelOn` / `patch_label_` + 第 35 轮注释块） |
| `src/permissions/KernelUcredStealer.cpp` | +12 / −1（构造函数 `patch_label_(false)`；`Steal` 两分支各一处 `if (patch_label_)` → `PatchLabel(…, 0, 0)`） |
| `tests/ucred_stealer_accessor_test.cpp` | +46（第 10 段 +14 断言；75 → **89**） |
| `tests/test_ucred_stealer_accessor.py` | +18 / −1（`4c` 段 7 条 + C++ 源文本 3 条；C++ 下限 75 → **89**；118 → **128**） |
| `reports/round35_ucred_patch_label.md` | 新增（本文件） |
