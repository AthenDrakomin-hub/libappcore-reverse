# 第 60 轮：`KernelUcredStealer.cpp` 旧路径偏移读写收口（4 id 字段 + 2 label 字段）

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/permissions/KernelUcredStealer.cpp`（440 → 499 行） |
| 巡检先筛掉的两个候选 | `src/permissions/SecuritydFirstPath.cpp`（121 行，`make_plan` 已收口、无重复段）、`src/exploit/CoreTrustBypass.cpp`（101 行，无重复段） |
| 收口对象 ① | 旧路径（`SetUseAccessor(false)` 回滚用）4 个 ucred id 字段的偏移直调：`BackupUcred` 4 行读、`RestoreUcred` 4 行写、`PatchUID` 4 行写 0 |
| 收口对象 ② | 旧路径 2 个 cr_label 字段的偏移直调：`BackupLabel` 2 行读、`PatchLabel` 2 行写、`RestoreLabel` 2 行写 |
| 收口方式 | ① `struct UcredIdOffsetGetter` + `kUcredIdOffsetGetters[4]` + `ReadUcredIdRaw` / `WriteUcredIdRaw`；② `struct UcredLabelOffsetGetter` + `kUcredLabelOffsetGetters[2]` + `ReadLabelRaw` / `WriteLabelRaw` |
| 语义变化 | 无（字段序 == 第 43 / 46 轮 accessor 字段表；读写顺序、`ucred==0` 不判、值来源、回写位置逐项照原） |
| 协议输出变化 | 无 |
| 测试 | `tests/test_ucred_stealer_accessor.py` 167 → **169**（9 条旧直调断言改 helper 断言，新增 2 条反向断言）；新增 `tests/test_ucred_stealer_raw_paths.py`：**checks=95 fails=0**（含 Linux 探针真编译真跑） |
| 全量回归 | 22 个 `tests/test_*.py` 全部 PASS |
| 来源 | 第 59 轮报告 §六「`src/permissions/SecuritydFirstPath.cpp`（121 行）已读未巡检」「`src/exploit/CoreTrustBypass.cpp`（101 行）已读未巡检」→ 本轮先把这两个读完全（都无收口点），转入 `src/permissions/KernelUcredStealer.cpp` |

## 二、改动明细

### 2.1 ucred id 偏移 getter 表 + 两个 helper（放在 `WriteUcredIdFields` 之后，同一匿名命名空间内）

```cpp
// ---- 第 60 轮：旧路径（SetUseAccessor(false) 回滚用）4 个 id 字段的偏移读写收口 ----
//   字段序 == kUcredIdFields 的 4 项（cr_uid / cr_ruid / cr_svuid / cr_gid）；
//   旧路径 BackupUcred / RestoreUcred / PatchUID 三处原先各自 4 行 km->Read<uint32_t>/Write<uint32_t> 直调，
//   本轮收口成「偏移 getter 表 + 读/写两个循环」（旧路径语义逐项不变：不判 ucred==0、读写顺序同原）
struct UcredIdOffsetGetter {
    uint32_t (kernel::IOffsetProvider::*get)() const;
};

const UcredIdOffsetGetter kUcredIdOffsetGetters[4] = {
    { &kernel::IOffsetProvider::UcredUID   },
    { &kernel::IOffsetProvider::UcredRUID  },
    { &kernel::IOffsetProvider::UcredSVUID },
    { &kernel::IOffsetProvider::UcredGID   },
};

void ReadUcredIdRaw(kernel::IKernelMemory* km, kernel::IOffsetProvider* offsets,
                    uint64_t ucred, uint32_t io[4]) {
    for (int i = 0; i < 4; i++) {
        io[i] = km->Read<uint32_t>(ucred + (offsets->*(kUcredIdOffsetGetters[i].get))());
    }
}

void WriteUcredIdRaw(kernel::IKernelMemory* km, kernel::IOffsetProvider* offsets,
                     uint64_t ucred, const uint32_t in[4]) {
    for (int i = 0; i < 4; i++) {
        km->Write<uint32_t>(ucred + (offsets->*(kUcredIdOffsetGetters[i].get))(), in[i]);
    }
}
```

### 2.2 label 偏移 getter 表 + 两个 helper（放在 `WriteLabelFields` 之后，同一匿名命名空间内）

```cpp
// ---- 第 60 轮：旧路径（SetUseAccessor(false) 回滚用）2 个 label 字段的偏移读写收口 ----
//   字段序 == kUcredLabelFields 的 2 项（sandbox / amfi）；
//   旧路径 BackupLabel / PatchLabel / RestoreLabel 三处原先各自 2 行 km->Read<uint64_t>/Write<uint64_t> 直调，
//   本轮收口成「偏移 getter 表 + 读/写两个循环」（旧路径语义逐项不变）
struct UcredLabelOffsetGetter {
    uint32_t (kernel::IOffsetProvider::*get)() const;
};

const UcredLabelOffsetGetter kUcredLabelOffsetGetters[2] = {
    { &kernel::IOffsetProvider::LabelSandbox },
    { &kernel::IOffsetProvider::LabelAMFI    },
};

void ReadLabelRaw(kernel::IKernelMemory* km, kernel::IOffsetProvider* offsets,
                  uint64_t ucred, uint64_t io[2]) {
    for (int i = 0; i < 2; i++) {
        io[i] = km->Read<uint64_t>(ucred + (offsets->*(kUcredLabelOffsetGetters[i].get))());
    }
}

void WriteLabelRaw(kernel::IKernelMemory* km, kernel::IOffsetProvider* offsets,
                   uint64_t ucred, const uint64_t in[2]) {
    for (int i = 0; i < 2; i++) {
        km->Write<uint64_t>(ucred + (offsets->*(kUcredLabelOffsetGetters[i].get))(), in[i]);
    }
}
```

### 2.3 六个函数的旧路径（改前 / 改后）

| 函数 | 改前 | 改后 |
|---|---|---|
| `BackupUcred` 旧路径 | 4 行 `orig_uid_ = km->Read<uint32_t>(ucred + offsets->UcredUID());` … | `uint32_t ids[4] = {0, 0, 0, 0}; ReadUcredIdRaw(km, offsets, ucred, ids); orig_uid_ = ids[0]; orig_ruid_ = ids[1]; orig_svuid_ = ids[2]; orig_gid_ = ids[3];` |
| `RestoreUcred` 旧路径 | 4 行 `km->Write<uint32_t>(ucred + offsets->UcredUID(), orig_uid_);` … | `const uint32_t ids[4] = {orig_uid_, orig_ruid_, orig_svuid_, orig_gid_}; WriteUcredIdRaw(km, offsets, ucred, ids);` |
| `PatchUID` 旧路径 | 4 行 `km->Write<uint32_t>(ucred + offsets->UcredUID(), 0);` …（带 `// 写入 cr_uid = 0` 等 4 条注释） | `const uint32_t zeros[4] = {0, 0, 0, 0}; WriteUcredIdRaw(km, offsets, ucred, zeros);` |
| `BackupLabel` 旧路径 | 2 行 `orig_label_sandbox_ = km->Read<uint64_t>(ucred + offsets->LabelSandbox());` / `orig_label_amfi_ = …` | `uint64_t labels[2] = {0, 0}; ReadLabelRaw(km, offsets, ucred, labels); orig_label_sandbox_ = labels[0]; orig_label_amfi_ = labels[1];`（`label_backed_ = true;` 保留在后） |
| `PatchLabel` 旧路径 | 2 行 `km->Write<uint64_t>(ucred + offsets->LabelSandbox(), sandbox_label);` / `…LabelAMFI(), amfi_label);` | `const uint64_t labels[2] = {sandbox_label, amfi_label}; WriteLabelRaw(km, offsets, ucred, labels);` |
| `RestoreLabel` 旧路径 | 2 行 `km->Write<uint64_t>(ucred + offsets->LabelSandbox(), orig_label_sandbox_);` / `…LabelAMFI(), orig_label_amfi_);` | `const uint64_t labels[2] = {orig_label_sandbox_, orig_label_amfi_}; WriteLabelRaw(km, offsets, ucred, labels);` |

未改动：
- `FindCurrentProc` 旧路径（`ProcPid` / `ProcListNext` 直读）、`Steal` 旧路径（`ProcProcRO` / `ProcROUcred` 直读）、
  `PatchGroups` 旧路径（`km->Write(ucred + offsets->UcredGroups(), groups, sizeof(groups));`）照原 ——
  这几处字段不是 4 / 2 同形组，本轮不强行并。
- 六个函数各保留 `// 旧路径（SetUseAccessor(false) 时回滚使用` 注释（共 9 处注释总数不变，由
  `test_ucred_stealer_accessor.py` 断言）。
- accessor 分支（`KernelStructAccessor` 的 4 / 2 项字段表 `BackupUcredIdFields` / `WriteUcredIdFields` /
  `BackupLabelFields` / `WriteLabelFields`）未动，`std::string` 无关。

## 三、语义等价性核对

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `BackupUcred` 旧路径读 4 字段 | 依次读到 `orig_uid_/orig_ruid_/orig_svuid_/orig_gid_`（读到啥写啥，含失败） | `ReadUcredIdRaw` 依次读 4 项到 `ids[0..3]` → 再逐项回写（读序、写回序同） | ✓ |
| `RestoreUcred` 旧路径写 4 字段 | 依次写 UcredUID/RUID/SVUID/GID = orig_* | `WriteUcredIdRaw` 4 项同序同值 | ✓ |
| `PatchUID` 旧路径写 4 字段 | 依次写 0 | `WriteUcredIdRaw(…, zeros)` 4 项 0 | ✓ |
| `BackupLabel` 旧路径 | 读 2 项 → `label_backed_ = true` | `ReadLabelRaw` 2 项 → 回写 → `label_backed_ = true`（顺序：先读，再置位） | ✓ |
| `PatchLabel` / `RestoreLabel` 旧路径 | 2 行写 | `WriteLabelRaw` 2 项同序同值 | ✓ |
| `ucred == 0` | 旧路径原样不判（`BackupUcred` 也不判） | helper 内同样**不**判 `ucred == 0`（保持原语义，探针专门断言 "ucred==0 仍照读 4 次"） | ✓ |
| 偏移值 | 从 `offsets->UcredUID()` … 一次取一个偏移 | 由 `kUcredIdOffsetGetters[i].get` 经 `(offsets->*get)()` 取，逐项同值 | ✓ |
| 字段序 | 读序 = 写序 = UID → RUID → SVUID → GID | `kUcredIdOffsetGetters[4]` 序同；与 `kUcredIdFields[4]`（第 43 轮 accessor 表）逐项一致；label 同（sandbox → amfi） | ✓ |

## 四、测试对拍

### 4.1 `tests/test_ucred_stealer_accessor.py`（169 断言，全绿）

- 第 60 轮改动把它原有 9 条断言里指向旧直调文本的 9 条改写：
  - 旧直读列表 3 条（`km->Read<uint32_t>(ucred + offsets->UcredUID())` 等）→ 改为断言
    `ReadUcredIdRaw(km, offsets, ucred, ids)` / `WriteUcredIdRaw(km, offsets, ucred, ids)` /
    `WriteUcredIdRaw(km, offsets, ucred, zeros)` 存在 + 2 条反向断言（ucred 旧直调清零）。
  - `BackupLabel` 2 条 → `ReadLabelRaw(km, offsets, ucred, labels)` + `labels[0..1]` 回写。
  - `PatchLabel` 2 条 → `WriteLabelRaw(km, offsets, ucred, labels)` + `labels[2]` 两处（accessor + 旧路径）。
  - `RestoreLabel` 2 条 → 同形。
- 运行：`[test_ucred_stealer_accessor] checks=169 fails=0`。

### 4.2 `tests/test_ucred_stealer_raw_paths.py`（95 断言，新建）

1. **偏移 getter 表形态与字段序**：`struct UcredIdOffsetGetter` 成员指针类型 `uint32_t
   (kernel::IOffsetProvider::*get)() const`；`kUcredIdOffsetGetters[4]` 抽出的 4 项 ==
   `[UcredUID, UcredRUID, UcredSVUID, UcredGID]`；`kUcredLabelOffsetGetters[2]` == `[LabelSandbox, LabelAMFI]`。
2. **与 accessor 表字段序对拍**：从 `kUcredIdFields[4]` 抽 `KernelStructAccessor::(Ucred\w+),` 序 ==
   offset 表序；从 `kUcredLabelFields[2]` 抽 `(\w+),` 归一（`UcredLabelSandbox`→`LabelSandbox`）后 ==
   offset 表序。
3. **匿名命名空间**：两张表 + 4 个 helper 的位置都在第一个 `} // namespace` 之前（在原文 `src` 上比位置）。
4. **四个 helper 形态**：`for (int i = 0; i < 4; i++)` / `< 2`；`ReadUcredIdRaw` 体含
   `io[i] = km->Read<uint32_t>(ucred + (offsets->*(kUcredIdOffsetGetters[i].get))());`；`WriteUcredIdRaw`
   同形写；`ReadLabelRaw` / `WriteLabelRaw` 为 `uint64_t` 版；四者均**无** `ucred == 0` 守卫（保持旧路径语义）。
5. **6 个函数旧路径逐项**：`BackupUcred` → `ReadUcredIdRaw` + `uint32_t ids[4] = {0, 0, 0, 0};` +
   4 条回写；`RestoreUcred` → `WriteUcredIdRaw` + `ids[4]` 两处（accessor 与旧路径各一）；
   `PatchUID` → `WriteUcredIdRaw` + `zeros[4]` 两处；`BackupLabel` → `ReadLabelRaw` + `uint64_t labels[2] =
   {0, 0};` + 2 条回写 + `label_backed_ = true;`；`PatchLabel` / `RestoreLabel` → `WriteLabelRaw` +
   `labels[2]` 两处；6 个函数均仍含 `// 旧路径（SetUseAccessor(false) 时回滚使用`（在原文 `src` 上查，因
   `code` 已剥注释）。
6. **反向断言**：把 4 个 helper 原文从 `code` 里刨掉后，剩余部分无 `km->Read<uint32_t>(ucred` /
   `km->Write<uint32_t>(ucred` / `km->Read<uint64_t>(ucred` / `km->Write<uint64_t>(ucred`；
   全文件无 `offsets->UcredUID()` / `UcredRUID()` / `UcredSVUID()` / `UcredGID()` / `LabelSandbox()` /
   `LabelAMFI()`；未收口旧路径仍在（`ProcPid` / `ProcListNext` / `ProcProcRO` / `ProcROUcred` /
   `UcredGroups` 写）。
7. **计数**：`ReadUcredIdRaw(` == 2（1 定义 + 1 调用）、`WriteUcredIdRaw(` == 3（1 定义 + 2 调用）、
   `ReadLabelRaw(` == 2、`WriteLabelRaw(` == 3。
8. **Linux 探针**（`.slb-scratch/ucred_stealer_raw_paths_probe.cpp`，`g++ -std=c++17 -O0 -Wall -Wextra`）：
   - 自写 `kernel::IKernelMemory`（虚 `Read`/`Write` + 模板 `Read<T>`/`Write<T>`）与
     `kernel::IOffsetProvider`（6 个 `virtual uint32_t …() const = 0`）最小 stub；
   - 假 km 记录每次读写的 `(kind, addr, len/val)`，读返回 `addr*3+7` 的低 32 / 64 位；
   - 假 offsets：UID `0x18`、RUID `0x1c`、SVUID `0x20`、GID `0x24`、LabelSandbox `0x78`、LabelAMFI `0x80`；
   - 断言：`ReadUcredIdRaw` 4 次读、地址 `ucred+0x18/0x1c/0x20/0x24`、长度 4、`ids[i]` == 读回值；
     `WriteUcredIdRaw` 4 次写、同地址序、值 == `in[i]`；`zeros` 写全 0；`ReadLabelRaw` 2 次读、地址
     `ucred+0x78/0x80`、长度 8、值回读；`WriteLabelRaw` 2 次写、同地址序、值 == `lab_in[i]`；
     `ucred == 0` 时 `ReadUcredIdRaw` 仍照读 4 次（确认无 `ucred==0` 短路）。
   - 输出 `ucred_stealer_raw_paths_probe OK`。
   实测：`[test_ucred_stealer_raw_paths] checks=95 fails=0`。

### 4.3 全量回归（22 个脚本，全绿）

```
tests/test_1337_simulator.py            RESULT: PASS
tests/test_admin_api_parity.py          146/146
tests/test_docs_build_protocol.py       checks=78 fails=0
tests/test_docs_consistency.py          checks=69 fails=0
tests/test_dopamine_strategies.py       checks=80 fails=0
tests/test_exploit_result_init.py       checks=53 fails=0
tests/test_globals_behavior.py          checks=251 + 98 fails=0
tests/test_kernel_struct_accessor.py    checks=198 + 243 fails=0
tests/test_keychain_parser.py           OK
tests/test_macdirtycow_helpers.py       checks=77 fails=0
tests/test_other_exploit_viable.py      checks=44 fails=0
tests/test_post_exploit_offsets.py      checks=45 fails=0
tests/test_sample_offsets.py            checks=293 + 118 fails=0
tests/test_sample_struct_groups.py      checks=237 fails=0
tests/test_sample_wiring.py             checks=120 + 57 fails=0
tests/test_securityd_path.py            checks=135 + 80 fails=0
tests/test_status_offsets.py            checks=51 + 210 fails=0
tests/test_ucred_stealer_accessor.py    checks=89 + 169 fails=0
tests/test_ucred_stealer_raw_paths.py   checks=95 fails=0   ← 本轮新增
tests/test_user_offset_store_refactor.py checks=59 fails=0
tests/test_version_coverage.py          checks=70 fails=0
tests/test_xpf_useroffset.py            checks=68 fails=0
```

## 五、踩坑记录

- **探针抽到的是「只有函数体」**：第一版用 `func_body`（返回 `{ ... }`）拼探针，编译报
  `expected unqualified-id before '{' token`（4 个花括号块没有函数签名）。改用新加的 `func_full`
  （从 `void ReadUcredIdRaw(` 起截到配对花括号结束，含签名）后通过。
- **`strip_comments` 的连带影响**：反向断言 `// 旧路径（…` 和匿名命名空间结束 `} // namespace` 都在剥注释
  后的 `code` 里消失了；`code` 与 `src` 的下标也不可比（剥注释改了长度）。改为在原文 `src` 上做位置/注释断言，
  位置断言统一用 `src.find`。
- **反向断言误伤 helper 自己**：`km->Read<uint32_t>(ucred` 在 4 个 helper 体内本来就该出现一次，不能整文件
  断言「不存在」。改为先 `func_full` 把 4 个 helper 原文从 `code` 里 `replace` 掉，再检查剩余部分。
- **多余的一条计数断言**（`ReadUcredIdRaw(km, offsets, ucred, ids)` == 2）与后面的 `ReadUcredIdRaw(` == 2 冲突，
  已删——调用点只有 `BackupUcred` 一处（`Read` 侧 1 调用，`Write` 侧 2 调用）。

## 六、未改项与遗留（下一轮候选）

- 本轮巡检掉的两个文件无收口点：`src/permissions/SecuritydFirstPath.cpp`（`make_plan` 已是 1 处收口，
  主函数是 7 段前置阻塞 + 3 段版本分支，每段文案都不同，合并会降低可读性）；
  `src/exploit/CoreTrustBypass.cpp`（`Load` 的 dlopen 循环、`UpdateLoadCommands` 的 dlsym 循环都是单处，
  无重复段可收）。
- `src/permissions/KernelUcredStealer.cpp` 未改项：
  - `FindCurrentProc` / `Steal` / `PatchGroups` 的旧路径直调（字段不同形，见 §2.3「未改动」）。
  - `Steal` 里 4 条行为分支 printf 与 2 段 `if (patch_label_)`（第 225 / 260 行）未合并，两处文本有细微差别
    （注释不同）——合并收益低。
- 其他大文件待巡检（按行数）：`src/acquisition/KeychainServer.cpp`（680）、`src/exploit/TimeWasteExploit.cpp`
  （549）、`src/exploit/SockPortStrategy.cpp`（428）、`src/keychain/AgentKeyUnwrapper.cpp`（422）、
  `src/acquisition/FilesystemServer.cpp`（383）、`src/kernel/XpfPatchfinder.cpp`（295）——
  本轮用 3 行重复块扫描（`KeychainServer` / `FilesystemServer` / `TimeWasteExploit` / `SockPortStrategy` /
  `XpfPatchfinder` 均为 0 处 3 行完全重复），下一轮需用结构相似度或人工读函数列表来选点。

## 七、复现命令

```bash
python3 tests/test_ucred_stealer_raw_paths.py
python3 tests/test_ucred_stealer_accessor.py

# 探针单独跑
g++ -std=c++17 -O0 -Wall -Wextra .slb-scratch/ucred_stealer_raw_paths_probe.cpp -o .slb-scratch/ucred_stealer_raw_paths_probe && .slb-scratch/ucred_stealer_raw_paths_probe

# 全量回归（22 个脚本）
for f in tests/test_*.py; do printf "%-42s " "$f"; timeout 300 python3 "$f" >/dev/null 2>&1 && echo PASS || echo FAIL; done
```
