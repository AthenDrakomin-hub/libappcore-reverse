# 第 101 轮：kOffsetItemNames[19] 的 libxpf 符号依据逐项核对（18 个 nullptr 项的缺口定性）

- 轮次：第 101 轮（紧接第 100 轮 `bf44e6e`）
- 范围：`src/kernel/XpfPatchfinder.cpp` / `include/kernel/XpfPatchfinder.h` / `tests/`
- 目标：对 `kOffsetItemNames[kXpfFieldCount]`（19 项）里 **18 个 `nullptr`** 逐项核对 `XpfPatchfinder / libxpf` 的导出面（`_xpf_find_*`、`kernelSymbol` / `kernelStruct` / `kernelConstant`），能找回符号或可换算的就接进 `ResolveOffsetSet` 的名字映射；找不到依据的写明原因，**不猜**。

## 一、结论（一句话）

**19 项里只有 1 项（idx 12 `off_task_itk_space`）在 libxpf 里有同义字典项 + 对应 finder 导出；其余 18 项在样本 `libxpf.dylib` 里没有任何符号依据，也没有可换算的同结构字段**——因此 `kOffsetItemNames[19]` **保持 18 个 `nullptr` 原样不动**，把每项的依据 / 缺口以结构化 `OffsetItemSpec[19]`（含 `reason_code` + `reason_text`）落进代码，`ResolveOffsetSet` 未命中时逐项打印原因码（`LogOffsetGaps`），**不新增任何 `xpf_item` 名字**。

→ 第 100 轮的上限结论（iOS 26 运行时可解析出 1/19：`task_itk_space`）**不是接线遗漏，是样本 libxpf 的导出面本身只覆盖 1 项**。

## 二、排查面（可复现命令与计数）

样本：`samples/unpacked/Payload/OPEN.app/Frameworks/libxpf.dylib`（540672 B）。

```bash
# 字典名（kernel* 前缀）总览
strings -a samples/unpacked/Payload/OPEN.app/Frameworks/libxpf.dylib | grep -E '^kernel(Symbol|Struct|Constant|Gadget)\.' | sort -u | wc -l
# → 79（kernelSymbol.* 60 / kernelStruct.* 7 / kernelConstant.* 7 / kernelGadget.* 11）

# kernelStruct.* 全部 7 项
strings -a ...libxpf.dylib | grep -E '^kernelStruct\.' | sort -u
# → kernelStruct.proc.struct_size
# → kernelStruct.task.itk_space
# → kernelStruct.thread.machine_contextData
# → kernelStruct.thread.machine_CpuDatap
# → kernelStruct.thread.machine_kstackptr
# → kernelStruct.thread.recover
# → kernelStruct.vm_map.pmap

# finder 导出
strings -a ...libxpf.dylib | grep '^_xpf_find_' | wc -l          # → 158 行
strings -a ...libxpf.dylib | grep '^_xpf_find_' | sort -u | wc -l # → 76 条
strings -a ...libxpf.dylib | grep -c '^_xpf_find_task_itk_space$' # → 1

# 18 项涉及的结构 / 字段名在 libxpf 里出现次数（全 0）
for k in ucred ipc_port vm_map_entry proc_ro p_pid p_ucred pr_task p_list l_perpolicy; do
  printf '%-14s %s\n' "$k" "$(strings -a ...libxpf.dylib | grep -ci "$k")"
done
# 全部 0
```

判读：`kernelStruct.*` 只有 7 项，其中与 19 字段重叠的只有 `kernelStruct.task.itk_space` 一项。`ucred` / `ipc_port` / `vm_map_entry` / `proc_ro` / `p_pid` / `p_ucred` / `pr_task` / `p_list` / `l_perpolicy` 在 libxpf strings 里 **各 0 次** → 18 项无字典项、无 finder，也就无从「换算」。

## 三、逐项表（19 项 = kXpfFieldCount，与 `XpfOffsetField` 同序）

| idx | sample_name（UserOffsetStore::OffsetNames） | xpf_item | xpf_finder | reason_code |
|---|---|---|---|---|
| 0 | off_proc_p_proc_ro | nullptr | nullptr | no-struct-field |
| 1 | off_proc_ro_p_ucred | nullptr | nullptr | no-struct-field |
| 2 | off_proc_ro_pr_task | nullptr | nullptr | no-struct-field |
| 3 | off_proc_p_pid | nullptr | nullptr | no-struct-field |
| 4 | off_proc_p_list_le_next | nullptr | nullptr | no-struct-field |
| 5 | off_ucred_cr_uid | nullptr | nullptr | no-struct-in-xpf |
| 6 | off_ucred_cr_ruid | nullptr | nullptr | no-struct-in-xpf |
| 7 | off_ucred_cr_svuid | nullptr | nullptr | no-struct-in-xpf |
| 8 | off_ucred_cr_gid | nullptr | nullptr | no-struct-in-xpf |
| 9 | off_ucred_cr_groups | nullptr | nullptr | no-struct-in-xpf |
| 10 | off_label_l_perpolicy_sandbox | nullptr | nullptr | symbol-not-offset |
| 11 | off_label_l_perpolicy_amfi | nullptr | nullptr | symbol-not-offset |
| 12 | **off_task_itk_space** | **kernelStruct.task.itk_space** | **_xpf_find_task_itk_space** | **direct** |
| 13 | off_task_map | nullptr | nullptr | sibling-field-only |
| 14 | off_ipc_port_ip_kobject | nullptr | nullptr | no-struct-in-xpf |
| 15 | off_ipc_port_ip_rights | nullptr | nullptr | no-struct-in-xpf |
| 16 | off_ipc_port_ip_nsrequest | nullptr | nullptr | no-struct-in-xpf |
| 17 | off_vm_map_hdr | nullptr | nullptr | sibling-field-only |
| 18 | off_vm_map_entry_links_next | nullptr | nullptr | no-struct-in-xpf |

### 原因码定义与分布

| reason_code | 含义 | 条数 |
|---|---|---|
| direct | libxpf 有同义字典项 + 对应 finder 导出 | 1 |
| no-struct-field | 结构在 libxpf 里有（仅 `kernelStruct.proc.struct_size`），但该**字段**没有任何项 / finder，且 `struct_size` 无法换算字段偏移 | 5 |
| no-struct-in-xpf | 结构名本身在 libxpf strings 出现 0 次（字典名、finder 全无） | 9 |
| symbol-not-offset | libxpf 有相关**函数符号**（`kernelSymbol.mac_label_set` / `proc_apply_sandbox`），但函数符号不是 label 字段偏移 | 2 |
| sibling-field-only | libxpf 只有同结构的**兄弟字段**（`kernelStruct.vm_map.pmap`），不是目标字段，且无换算公式 | 2 |

### 不能换算的理由（关键技术点）

- `kernelStruct.proc.struct_size` 是 `proc` 结构体**大小**（`sizeof`），不是 `p_pid` / `p_proc_ro` / `p_list` 的偏移，无法换算 —— 所以 idx 0/1/2/3/4 属 `no-struct-field`。
- `kernelStruct.vm_map.pmap` 是 `vm_map` 结构内 `pmap` 字段的偏移，不是 `task.map`（idx 13，task 结构里 vm_map 指针的字段）也不是 `vm_map.hdr`（idx 17）——同结构兄弟字段不等于目标字段，且 libxpf 未给出结构布局，不能做「偏移相减 / 累加」换算 → `sibling-field-only`。
- `kernelSymbol.mac_label_set` / `kernelSymbol.proc_apply_sandbox` 是**函数符号**（属于 `kernelSymbol.*` 命名空间），`off_label_l_perpolicy_sandbox/amfi` 要的是 `label` 结构里 `l_perpolicy[]` 数组元素的偏移 → 语义不对等，不是偏移 → `symbol-not-offset`（且 `l_perpolicy` 在 libxpf 0 次）。

## 四、代码改动（不猜，只补「依据」与「缺口」的结构化记录）

### 1. `include/kernel/XpfPatchfinder.h`（147 → 165 行，+18）

在 `OffsetItemNames(int*)` 之后新增：

```cpp
struct OffsetItemSpec {
    const char* sample_name;   // 与 UserOffsetStore::OffsetNames 同序
    const char* xpf_item;      // libxpf 字典项名（无依据 = nullptr），与 OffsetItemNames() 逐项一致
    const char* xpf_finder;    // 对应 _xpf_find_<...> 导出名（无依据 = nullptr）
    const char* reason_code;   // direct | no-struct-field | no-struct-in-xpf | symbol-not-offset | sibling-field-only
    const char* reason_text;   // 中文依据 / 缺口说明
};
static const OffsetItemSpec* OffsetItemSpecs(int* count);   // 19 条
static const char* OffsetItemReasonCode(int idx);           // 越界返回 nullptr
static const char* OffsetItemReasonText(int idx);           // 越界返回 nullptr
```

### 2. `src/kernel/XpfPatchfinder.cpp`（292 → 385 行，+93）

- `kOffsetItemNames[kXpfFieldCount]` **逐字未动**（仍 18 个 `nullptr` + idx12 `"kernelStruct.task.itk_space"`）。
- 新增 `kOffsetItemSpecs[kXpfFieldCount]`（19 条，字段如上表）+ `static_assert(... == kXpfFieldCount, "kOffsetItemSpecs 必须 19 条（与 XpfOffsetField 同序）")`。
- 新增 `static void LogOffsetGaps(int count, const bool* out_ok)`（独立 helper）：遍历 `i < count && i < kXpfFieldCount`，跳过已命中项；有 `xpf_item` → 打 `offset[%d] %s item '%s' resolve failed`；无 → 打 `offset[%d] %s no xpf symbol → <reason_code> (<reason_text>)`。
- `ResolveNamesInto` 末尾加一行 tag 判别调用：`if (tag && strcmp(tag, "resolve_offset_set") == 0) LogOffsetGaps(count, out_ok);`（`ResolveGlobals` 的 14 项全有名字，不打缺口）。
- `ResolveOffsetSet` **保持第 62 轮口径的干净形态**（空指针守卫 + 两条 memset + 一行 `return ResolveNamesInto(...)`），体内不含 `for (int i` / `printf` / `resolved`（第 62 轮重构测试的硬断言）。
- 新增三个实现：`OffsetItemSpecs` / `OffsetItemReasonCode` / `OffsetItemReasonText`（越界返回 nullptr）。

设计取舍：最初把原因打印的 for/printf 直接写进 `ResolveOffsetSet`，破坏了第 62 轮 `test_xpf_patchfinder_refactor`（硬断言 `ResolveOffsetSet` 体内不得有 `for (int i` / `printf` / `resolved`）；若写进 `ResolveNamesInto` 又会引用 `kXpfFieldCount` / `kOffsetItemSpecs` → 该测试的 Linux 探针（只抽 `ResolveNamesInto` 原文 + 最小 stub 编译）编不过。最终抽成独立 `static void LogOffsetGaps`，`ResolveNamesInto` 只留一行 tag 判别调用；探针侧给该 static helper 补同签名 stub（记录入参供断言）。

### 3. `tests/test_xpf_patchfinder_refactor.py`（53 断言，fails=0）

- 探针新增 `GAP_STUB`（`LogOffsetGaps` 同签名 stub，记录 `g_gap_log_calls / g_gap_log_last_count / g_gap_log_last_ok`），拼在 helper 之前（避免「used before declared」）。
- 探针 case 1 新增 3 条断言：`resolve_offset_set` 时 `LogOffsetGaps` 调 1 次、收到 `count=6`、`out_ok` 里 6 项为 true（case 1 初值全 true，helper 只写命中项）。
- 第 62 轮原有全部断言（helper 形态 / 两个调用点干净转调 / 计数 / 位置序 / 探针 printf）保持不变，全过。

### 4. 新增 `tests/test_round101_xpf_offset_evidence.py`（79 断言 + driver 233 断言，fails=0）

- **静态对拍**（对基线 `bf44e6e`）：
  - 行数基线 `XpfPatchfinder.cpp` 292 → 385、`XpfPatchfinder.h` 147 → 165；
  - `kOffsetItemNames` 与基线**逐字一致**、`nullptr` 18 个 + `"kernelStruct.task.itk_space"` 1 个；
  - `kOffsetItemSpecs` 19 条、sample_name 不重复、`static_assert` 存在、原因码分布 == `{"direct":1,"no-struct-field":5,"no-struct-in-xpf":9,"symbol-not-offset":2,"sibling-field-only":2}`；
  - 仅 1 条有 `xpf_item`（idx12）、仅 1 条有 `xpf_finder`（`_xpf_find_task_itk_space`）、18 条无 `xpf_item` 的 `xpf_finder` 全 `nullptr`；
  - 头文件 3 个 API 声明 + 5 个字段；实现 3 个定义；`LogOffsetGaps` 体内含 `no xpf symbol` / `resolve failed` / `kOffsetItemSpecs[i]`；
  - `ResolveNamesInto` 含 tag 判别 + 调用；`ResolveOffsetSet` 含 `ResolveNamesInto(*this, dict, kOffsetItemNames` 且不含 `for (int i` / `printf`；
  - **libxpf strings 现场证据**：79 字典名、`kernelStruct.*` 恰 7 项（逐项精确比对）、`_xpf_find_*` 158 行 / 唯一 76 条、`_xpf_find_task_itk_space` 存在、9 个关键词计数 0、对照物 `task.itk_space` / `proc.struct_size` 在 79 名里。
- **真跑（fake libxpf + g++ driver，233 断言）**：
  - fake `libxpf.so`（`.slb-scratch/round101_libxpf/`，`gcc -shared -fPIC -O0`）导出 `_xpf_start_with_kernel_path`（仅 `/fake/kernelcache` 返 0）/ `_xpf_construct_offset_dictionary` / `_xpf_item_resolve`（应答 `kernelStruct.task.itk_space`→0x388、`kernelStruct.proc.struct_size`→0x600、`kernelStruct.vm_map.pmap`→0x48、`kernelSymbol.mac_label_set`→0xffff00001234、`kernelSymbol.allproc`→0x123456）/ `_xpf_set_is_supported` / `_xpf_get_error` / `_xpf_stop`；
  - 6 场景：① `OffsetItemSpecs` 19 条与 `UserOffsetStore::OffsetNames` 逐项同名同序 + `xpf_item` 与 `OffsetItemNames()` 逐项一致 + 原因码分布 + 抽样；② 越界 `ReasonCode/Text(-1)/(19)` nullptr；③ 未设 kernelcache_path → 26 表 19 项全 0；④ `Load(LIB)` + `SaveStringRaw("lara.kernelcache_path","/fake/kernelcache")` → `TaskItkSpace()==0x388`，**其余 18 个 getter 全 0**（反误配：fake 应了 struct_size / pmap / mac_label_set，也不会被填进 ProcPid / TaskVMMap / LabelSandbox）；⑤ `ResolveItem` 直调证明那 3 个名字 fake 真应答，但 `ResolveOffsetSet` 仍 `got==1`、18 项 `ok=false && vals==0`；⑥ `ResolveGlobals` 命中 4/14（allproc / proc.struct_size / vm_map.pmap / mac_label_set）。
  - stdout 断言：`resolve_offset_set → 1/19`、`offset[3] off_proc_p_pid no xpf symbol → no-struct-field`、`offset[5] off_ucred_cr_uid no xpf symbol → no-struct-in-xpf`、`offset[10] off_label_l_perpolicy_sandbox no xpf symbol → symbol-not-offset`、`offset[13] off_task_map no xpf symbol → sibling-field-only`、`offset[12]` 不出现在未解析行。

## 五、回归（全 fails=0）

| 测试 | 结果 |
|---|---|
| `tests/test_xpf_patchfinder_refactor.py` | 53 / 0 |
| `tests/test_round101_xpf_offset_evidence.py` | 79 / 0（driver 233 asserts） |
| `tests/test_round100_xpf_runtime_wiring.py` | 78 / 0（driver 40 asserts） |
| `tests/test_version_coverage.py` | 70 / 0（C++ 72） |
| `tests/test_xpf_useroffset.py` | 68 / 0（C++ 151） |
| `tests/test_globals_behavior.py` | 98 / 0（C++ 251） |
| `tests/test_sample_offsets.py` | 118 / 0（C++ 293） |
| `tests/test_status_offsets.py` | 210 / 0（C++ 51） |

## 六、剩余缺口与下一步（不做猜测，留给后续轮次）

1. 18 项在样本 libxpf 里**无符号依据**——要补齐只有两条路：
   - 拿到**别的样本 / 另一版 libxpf**（或 iOS 不同版本的 xpf）看是否有 `ucred` / `ipc_port` / `vm_map_entry` / `proc_ro` / `l_perpolicy` 的字典项或 finder；
   - 从 **kernelcache 本身**（有 `lara.kernelcache_path` 时可以走）用 kernelcache 的 struct 布局 / 符号表反推字段偏移，而不是靠 libxpf 字典。
2. `XpfPatchfinder` 只接 `ResolveOffsetSet`（19 项）；`ResolveGlobals`（14 项）仍未接进 `VersionedOffsetProvider`（第 100 轮 §五 遗留），但 14 项名字在 libxpf 里**全有依据**，这是比 18 个 nullptr 更值得做的一块。
3. `KernelTextBase / Allproc / KernelSlide` 恒 0（第 100 轮 §五）。
4. `RequiresRuntimeResolve()` 仍 `return true`（语义上是「需要运行时解析」，即使已解析完；是否改由「解析成功数 < 19」驱动，留待后续）。
