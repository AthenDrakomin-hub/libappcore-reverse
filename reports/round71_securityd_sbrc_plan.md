# 第 71 轮：SecuritydFirstPath 两处 SpringBoard RC 未就绪计划收口（SbRcNotReadyPlan）

- 日期：2026-12-31
- 目标文件：`src/permissions/SecuritydFirstPath.cpp`（121 → 125 行；新增 5 行 helper，两处调用点各 4 行 → 1 行，净 +4）
- 新增测试：`tests/test_securityd_sbrc_plan.py`（33 断言，全绿）
- 依赖：无新增（C++ 探针直接 `g++` 编译 `SecuritydFirstPath.cpp` + `VersionSupport.cpp` + 探针 main）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `if (beh.minimal_helper_only)` 分支（iOS 18 / 26） | `if (!st.sb_rc_ready) { return make_plan(SecuritydPhase::kSpringBoardRc, SecuritydBlock::kSbRcNotReady, "securityd copy skipped: SpringBoard RemoteCall not ready", 2399); }` | `if (!st.sb_rc_ready) { return SbRcNotReadyPlan(); }` |
| `if (beh.securityd_first)` 分支（iOS 17） | 同上逐字符同形 | `return SbRcNotReadyPlan();` |
| 新增 | — | `static SecuritydCopyPlan SbRcNotReadyPlan()` |

两处「SpringBoard RemoteCall 未就绪 → 跳过 securityd copy（:2399）」是**逐字符完全相同**的三行 `return make_plan(...)`，收口后全文件样本原串只出现 1 次（在 helper 内），`make_plan(` 调用点从 13 降到 13（1 定义 + 1 helper + 11 调用），判定结果逐字段不变。

---

## 二、改动明细

### 2.1 新增 helper（`make_plan` 定义之后、`PlanForVersion` 之前，行 22-26）

```cpp
// SpringBoard RemoteCall 未就绪（iOS 18 helper-first 与 iOS 17 securityd-first 两条分支共用，:2399）
static SecuritydCopyPlan SbRcNotReadyPlan() {
    return make_plan(SecuritydPhase::kSpringBoardRc, SecuritydBlock::kSbRcNotReady,
                     "securityd copy skipped: SpringBoard RemoteCall not ready", 2399);
}
```

- 文件内 `static`（内部链接，不进 `include/permissions/SecuritydFirstPath.h`），不改变对外 API。
- 返回的 `SecuritydCopyPlan` 四个字段与原来两处 `make_plan(...)` 字面量调用**完全一致**：`next = kSpringBoardRc`、`block = kSbRcNotReady`、`reason = "securityd copy skipped: SpringBoard RemoteCall not ready"`（同一字符串字面量，指针相同）、`evidence_line = 2399`。

### 2.2 调用点 ①：iOS 18 / 26 `minimal_helper_only` 分支（行 63-79）

```cpp
    if (beh.minimal_helper_only) {
        if (!st.helper_failed) {
            return make_plan(SecuritydPhase::kIos18HelperFirst, SecuritydBlock::kNone,
                             "Phase-2: iOS18 minimal helper-only "
                             "(no in-process CopyKeychain)", 2206);
        }
        if (!st.sb_rc_ready) {
            // :2750 SpringBoard RC 在 iOS 18 上要等 IdnWeb helper 失败后才放行
            return SbRcNotReadyPlan();
        }
        // helper 失败 + SB RC 就绪 → MIG-first v1.14（:2774；MIG 失败后跳过 plain 重试 :2800）
        return make_plan(SecuritydPhase::kSecuritydAttach, SecuritydBlock::kNone,
                         "securityd attach: iOS 18 MIG-first v1.14 fast cap %ds", 2774);
    }
```

顺序不变：`if (!st.helper_failed)` → `if (!st.sb_rc_ready)` → `kSecuritydAttach :2774`。

### 2.3 调用点 ②：iOS 17 `securityd_first` 分支（行 81-89）

```cpp
    // iOS 17（securityd_first）
    if (beh.securityd_first) {
        if (!st.sb_rc_ready) {
            return SbRcNotReadyPlan();
        }
        return make_plan(SecuritydPhase::kSecuritydAttach, SecuritydBlock::kNone,
                         "securityd attach v1.4: inject+guard AST propagate+poll (%ds)", 2773);
    }
```

### 2.4 计数与位置表（收口后）

| 计数项 | 值 |
|---|---|
| `make_plan(` | 13（行 12 定义 + 24 helper + 31/36/40/44/49/53/57/68/77/86/91 共 11 调用） |
| `SbRcNotReadyPlan` | 3（行 23 定义 + 74、84 调用） |
| `"securityd copy skipped: SpringBoard RemoteCall not ready"` | 1（行 25） |
| `2399`（去注释后代码） | 1（行 25） |
| `SecuritydPhase::kSpringBoardRc` | 2（行 24 helper + 行 102 `PhaseName` case） |
| `SecuritydBlock::kSbRcNotReady` | 2（行 24 helper + 行 120 `BlockName` case） |
| `kSbRcNotReady` | 2（同上） |
| `} // namespace permissions` | 1（行 125） |
| 位置序 | `make_plan` 定义(12) < `SbRcNotReadyPlan`(23) < `PlanForVersion`(28) |

---

## 三、语义等价性核对

| 输入 | 收口前 | 收口后 | 一致 |
|---|---|---|---|
| iOS 18 `"18.4"`，helper_failed=false | kIos18HelperFirst / kNone / :2206 | 同 | ✓ |
| iOS 18 `"18.4"`，helper_failed=true，sb_rc_ready=false | kSpringBoardRc / kSbRcNotReady / 原串 / :2399 | 同 | ✓ |
| iOS 18 `"18.4"`，helper_failed=true，sb_rc_ready=true | kSecuritydAttach / kNone / :2774 | 同 | ✓ |
| iOS 26 `"26.0.1"` | 同 18 族三分支 | 同 | ✓ |
| iOS 17 `"17.3.1"`，sb_rc_ready=false | kSpringBoardRc / kSbRcNotReady / 原串 / :2399 | 同，且与 iOS 18 共用同一 `reason` 指针 | ✓ |
| iOS 17 `"17.3.1"`，sb_rc_ready=true | kSecuritydAttach / kNone / :2773 | 同 | ✓ |
| iOS 16 `"16.6.1"` / 15 `"15.8.6"` / nullptr / `""` | kLegacyInProcess / kNone / :2138（不看 sb_rc_ready） | 同 | ✓ |
| 前置阻塞 7 条（exploit :2393 / v_Data :2755 / keychainRemoteSkip :2400 / poisoned :2401 / succeeded :2391 / prepare :2392 / max :2398） | 各自原值 | 同（均优先于版本分支） | ✓ |
| `PhaseName(kSpringBoardRc)` / `BlockName(kSbRcNotReady)` | `"springboard-rc"` / `"sb-rc-not-ready"` | 同 | ✓ |

---

## 四、测试对拍

### 4.1 静态对拍（`tests/test_securityd_sbrc_plan.py`）

1. helper 形态：`func_full(code, "static SecuritydCopyPlan SbRcNotReadyPlan()")` 存在，体内含 `return make_plan(` / `SecuritydPhase::kSpringBoardRc` / `SecuritydBlock::kSbRcNotReady` / 样本原串 / `2399`，`make_plan(` 恰 1 处、`return` 恰 1 处。
2. 调用点：`PlanForVersion` 内 `SbRcNotReadyPlan()` 恰 2 处、`return SbRcNotReadyPlan();` 恰 2 处；`block_after(plan_fn, "if (beh.minimal_helper_only)")` 块内含 `if (!st.helper_failed)`、`if (!st.sb_rc_ready)`、`SbRcNotReadyPlan()`，且顺序 `helper_failed` < `sb_rc_ready` < `kSecuritydAttach`；`block_after(plan_fn, "if (beh.securityd_first)")` 块内含 `if (!st.sb_rc_ready)` < `return SbRcNotReadyPlan();` < `kSecuritydAttach`。
3. 计数与位置：见 §2.4 表（去注释后的 `code` 上计数；原串、`2399` 在注释里出现过，必须 strip 后再数）。
4. 旧测试 `tests/test_securityd_path.py` 的证据行号对拍正则 `"([^"]+)"[\s\n]*,\s*(\d+)\s*\)` 仍能抓到 helper 里的 `("securityd copy skipped: SpringBoard RemoteCall not ready", 2399)` 对（样本第 2399 行正是该串），对拍通过（135 断言 + C++ 79 断言）。

### 4.2 C++ 探针（`g++ -std=c++17 -O0 -Wall -Wextra -Iinclude` 编译 `SecuritydFirstPath.cpp` + `VersionSupport.cpp` + 探针 main）

```
securityd_sbrc_probe OK (fails=0)
[test_securityd_sbrc_plan] checks=33 fails=0
```

探针覆盖：exploit 未就绪基线（17/18 两版本 :2393）；iOS 18 `"18.4"` 三分支（:2206 / :2399 / :2774）；iOS 17 `"17.3.1"` 两分支（:2399 / :2773）；iOS 17 与 iOS 18(helper_failed) 的 `reason` 指针相等；iOS 26 `"26.0.1"` 三分支；iOS 16/15/nullptr/空串 → kLegacyInProcess :2138（sb_rc_ready 两态都测）；前置阻塞 7 条优先级与行号；`attach_attempts = 2 < 3` 时落到 sb-rc-not-ready；`PhaseName` / `BlockName` 两名字。

---

## 五、踩坑

1. `2399` / 原串在注释里也出现过（行 22 的 `:2399`）→ 计数断言必须用 `strip_comments` 后的 `code`，不能用原始 `src`。
2. `SecuritydPhase::kSpringBoardRc` 在代码里是 **2** 处（helper + `PhaseName` 的 case），`SecuritydBlock::kSbRcNotReady` 同理 2 处（helper + `BlockName` case）——不能按「只在 helper 内 1 处」断言。
3. iOS 17 分支块内不含 `kSpringBoardRc` 字面量（走 helper），断言应查 `return SbRcNotReadyPlan();` 的位置序，不是查枚举名。

---

## 六、未改项与遗留

- `include/permissions/SecuritydFirstPath.h` 未动（枚举 / 结构 / 声明原样）。
- `PhaseName` / `BlockName` 两个 switch 未动（10 项 / 8 项）。
- `PlanForVersion` 其余 11 条 `make_plan(...)` 调用未动（各自 reason 与行号不同，不可合）。
- `src/permissions/KernelUcredStealer.cpp` 的 `CopyPlanForVersion` 调用方未动（只消费 `PlanForVersion` 结果）。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_securityd_sbrc_plan.py
python3 tests/test_securityd_path.py
git diff --stat
# 全量回归
for f in tests/test_*.py; do out=$(timeout 180 python3 "$f" 2>&1 | tail -1); rc=$?; echo "$(basename $f) rc=$rc :: $out"; done
```
