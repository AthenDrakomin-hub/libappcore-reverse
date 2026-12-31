# 第 20 轮：kernel::KernelStructAccessor（IOffsetProvider 19 字段偏移的统一消费入口）

> 承接：第 17 轮报告 `reports/round17_sample_wiring.md` §六 第 1 项
> ——「80 项里剩下的 68 项还没有语义消费方」/「19 字段偏移 vs 0 偏移未解析的判空缺失」。
> 本轮新增 `include/kernel/KernelStructAccessor.h` + `src/kernel/KernelStructAccessor.cpp`
> （37 个成员：构造 + 36 个方法），把 IOffsetProvider 的 19 个偏移访问器（+ 80 项 SampleField）
> 收敛成统一的结构读 / 写 / 遍历入口；偏离 0（未解析）与地址 0 一律早退 false，
> 不下发 0 偏移的读请求。配套 C++ 单测 151 断言 + Python 对拍 144 断言。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新增头文件 | `include/kernel/KernelStructAccessor.h`（95 行） |
| 新增源文件 | `src/kernel/KernelStructAccessor.cpp`（289 行） |
| 公开成员 | 构造 1 + 方法 36，共 37（脚本内 `EXPECT_METHODS` 逐项对拍） |
| 消费的偏移访问器 | IOffsetProvider 19 个 getter **全部**（`off_->Xxx()` 每个都出现） |
| 核心语义 | `offset == 0` → 未解析（iOS 17/18/26 RuntimeXpf 全 0）→ 不发读请求直接 false；`base == 0` / `addr == 0` → false；读回字节数 != 期望长度 → false |
| 新增测试 | `tests/kernel_struct_accessor_test.cpp`（151 断言）+ `tests/test_kernel_struct_accessor.py`（144 断言） |
| CMake | `CMakeLists.txt` SOURCES 收录 `src/kernel/KernelStructAccessor.cpp`（第 20 轮注释） |
| 回归 | 19 轮全部测试仍全绿（见 §五） |

---

## 二、接口清单（`include/kernel/KernelStructAccessor.h`）

### 2.1 构造与基础

| 成员 | 说明 |
|---|---|
| `KernelStructAccessor(IKernelMemory* km, IOffsetProvider* off)` | 只持两个裸指针，不夺所有权 |
| `Valid()` | `km_ != nullptr && off_ != nullptr`（内联） |
| `Memory()` / `Offsets()` | 取回构造时的两个指针（内联） |
| `TotalFieldCount()` | 静态，恒 19（IOffsetProvider 偏移访问器个数） |
| `UsableFieldCount()` | 19 个偏移里非 0 的个数（硬编码表 = 19；RuntimeXpf 未覆盖 = 0） |

### 2.2 原始读写（6 个）

| 方法 | 守卫 | 实现 |
|---|---|---|
| `ReadU32(base, off, out)` | `out==null` / `off==0` / `base==0` → false | `ReadBytes(km, base+off, &v, 4)` |
| `ReadU64(base, off, out)` | 同上 | 8 字节 |
| `WriteU32(base, off, val)` | `off==0` / `base==0` → false | `WriteBytes(..., 4)` |
| `WriteU64(base, off, val)` | 同上 | 8 字节 |
| `ReadU64Abs(addr, out)` | `addr==0` → false | 直接读 addr |
| `ReadU32Abs(addr, out)` | `addr==0` → false | 直接读 addr |

统一辅助（匿名命名空间）：

```cpp
inline bool ReadBytes(IKernelMemory* km, uint64_t addr, void* buf, size_t len) {
    if (km == nullptr || addr == 0) return false;
    return km->Read(addr, buf, len) == (ssize_t)len;   // 短读即失败
}
inline bool WriteBytes(IKernelMemory* km, uint64_t addr, const void* buf, size_t len) {
    if (km == nullptr || addr == 0) return false;
    return km->Write(addr, buf, len) == (ssize_t)len;
}
```

### 2.3 结构体访问器（19 个访问器 → 18 个方法 + 2 个 setter + 2 个组合）

| 组 | 方法 | 对应 IOffsetProvider getter |
|---|---|---|
| proc_t | `ProcPid` / `ProcProcRO` / `ProcListNext` | `ProcPid()` 0x68 / `ProcProcRO()` 0x20 / `ProcListNext()` 0x08（iOS 15 表） |
| proc_ro | `ProcROUcred` / `ProcROTask` | `ProcROUcred()` 0x10 / `ProcROTask()` 0x18 |
| ucred | `UcredUID` / `UcredRUID` / `UcredSVUID` / `UcredGID` | 0x18 / 0x1c / 0x20 / 0x24 |
| ucred 写 | `SetUcredUID` / `SetUcredGID` | 写 `UcredUID()` / `UcredGID()` 偏移 |
| ucred 组 | `UcredGroups(ucred, out, count)` | `UcredGroups()` 0x28，连续 `count` 个 u32，**count 上限 16**，`count<=0` 或 `>16` 或 `out==null` → false |
| label | `UcredLabelSandbox` / `UcredLabelAMFI` | `LabelSandbox()` 0x78 / `LabelAMFI()` 0x80（读 u64 指针） |
| task | `TaskItkSpace` / `TaskVMMap` | 0x388 / 0x28 |
| ipc_port | `IpcPortKObject` / `IpcPortRights` / `IpcPortNSRequests` | 0x48 / 0x18 / 0x58 |
| vm_map | `VMMapHdr` / `VMMapEntryLink` | 0x10 / 0x08 |
| 组合 | `UcredOfProc(proc)` | `ProcProcRO(proc)` → `ProcROUcred(proc_ro)`，任一步失败返回 0 |
| 组合 | `TaskOfProc(proc)` | `ProcProcRO(proc)` → `ProcROTask(proc_ro)`，任一步失败返回 0 |

### 2.4 进程链表（2 个）

| 方法 | 语义 |
|---|---|
| `FindProcByPid(allproc, pid, max_walk = 4096)` | 从 `allproc` 沿 `ProcListNext()` 走，最多 `max_walk` 步；`cur==0` / 读 pid 失败 / 读 next 失败 / **自环 `next == cur`** 即停；命中返回 proc 地址，否则 0 |
| `WalkProcPids(allproc, pids, max_count, max_walk = 4096)` | 同链，把 pid 依次写入 `pids`；`written < max_count && i < max_walk` 为循环条件；返回写入个数 |

### 2.5 80 项样本偏移（3 个 + 1 内联）

| 方法 | 语义 |
|---|---|
| `SampleOffset(idx)` | `idx < 0 || idx >= 80` → 0；`SampleFieldFound(idx)` 为假 → 0；否则 `SampleField(idx)` |
| `ReadSampleU64(base, idx, out)` / `ReadSampleU32(...)` | `SampleOffset(idx)` 为 0 → false；否则读 `base + off` |
| `SampleOffsetCount()`（内联） | `off_->SampleOverrideCount()` |

---

## 三、关键实现细节

### 3.1 「偏移 0 = 未解析」的统一守卫
iOS 17 / 18 / 26 的 `OffsetProviderRuntimeXpf` 19 字段默认全 0（等 libxpf patchfinder 填充）。
若不做 0 偏移判空，`Read(base + 0)` 会读到结构体头部字段被当偏移值用 —— 本轮把所有
「读 + 偏移」收敛到 `ReadU32/ReadU64` 两个点，`off == 0` 在唯一入口早退，
**用 `read_calls` 计数器实测**：17/26 占位表下 19 个访问器全返回 false 且 `read_calls == before`（0 请求下发），
`write_calls == 0`（见 C++ 单测段 6）。

### 3.2 `UsableFieldCount()` 的 19 项顺序与 IOffsetProvider.h 声明顺序逐项一致
```cpp
const uint32_t vals[19] = {
    off_->ProcProcRO(), off_->ProcROUcred(), off_->ProcROTask(), off_->ProcPid(),
    off_->ProcListNext(),
    off_->UcredUID(), off_->UcredRUID(), off_->UcredSVUID(), off_->UcredGID(),
    off_->UcredGroups(), off_->LabelSandbox(), off_->LabelAMFI(),
    off_->TaskItkSpace(), off_->TaskVMMap(),
    off_->IpcPortKObject(), off_->IpcPortRights(), off_->IpcPortNSRequests(),
    off_->VMMapHdr(), off_->VMMapEntryLink(),
};
```
Python 测试从 `IOffsetProvider.h` 抽 `virtual uint32_t (\w+)\(\) const = 0;` 的 19 项，
与 `vals[19]` 里 `off_->Xxx()` 的解出顺序**逐项相等**断言（防以后接口重排后静默漏计）。

### 3.3 80 项样本表与 19 字段表是「两套断言，同一存储键」
第 17 轮已确认 12 个 `off_*` 键同时是 19 字段的存储键（如 `off_proc_p_pid` → `kXpfProcPid` 0x68）。
所以 `OffsetProviderRuntimeXpf` 落盘 3 个键时：`SampleOffsetCount()==3` **且** `UsableFieldCount()==3`，
`ProcPid()` 也返回用户设的 0x68。C++ 单测第 7 段用 3 个键（#12/#13/#20）实测「同键共读」的两侧同时生效，
并断言未覆盖的 16 字段仍走「偏移 0 不读」（`UcredOfProc(PROC) == 0`）。

---

## 四、测试

### 4.1 C++ 单测 `tests/kernel_struct_accessor_test.cpp`（151 断言，7 段）

| 段 | 内容 | 断点数（约） |
|---|---|---|
| 1 | `TotalFieldCount()==19`；空指针组合 `Valid()` / `SampleOffset` / `ReadU64Abs`；`SelectOffsetTable(15/17/26)` 返回非空；`MajorVersion()` / `RequiresRuntimeResolve()`；`UsableFieldCount()==19`（iOS 15） | 20 |
| 2 | 原始读写：`base==0` / `off==0` / `out==nullptr` / 未写入地址短读；`WriteU32/64` 回读；`ReadU64Abs`/`ReadU32Abs`；`fail_read`/`fail_write` 传播 | 35 |
| 3 | proc_t / proc_ro / ucred / task 全 19 访问器 + `UcredGroups` 越界（0 / -1 / 17 / nullptr）+ `SetUcredUID/GID` 回读 + `UcredOfProc` / `TaskOfProc`（含 0 与未映射地址） | 40 |
| 4 | ipc_port 3 访问器 + vm_map 2 访问器 | 10 |
| 5 | 3 节点链表：`FindProcByPid`（命中 3 个 / 找不到 / allproc=0 / max_walk=0 / 步数不够）；`WalkProcPids`（数量、截断、nullptr、0 起点）；**自环 `P4→P4`**；中途短读停在已读节点 | 17 |
| 6 | iOS 17 / 26 占位表：19 访问器全 false + `read_calls == before`（**0 读请求**）+ `write_calls == 0` + `SampleOffsetCount()==0` | 29 |
| 7 | 落盘 3 个 `off_*` 键 → `SampleOffsetCount()==3`、`SampleOffset(20/13/12)` → `ReadSampleU64/U32` 读回（含 8 字节读 4 字节偏移的短读失败）、越界 -1/80、同键共读 `UsableFieldCount()==3` | 20 |

`MockKernelMemory`：`std::map<uint64_t, uint8_t>` 稀疏内存，未写地址 → 短读（返回已读字节数）；
`fail_read` / `fail_write` 开关；`read_calls` / `write_calls` 计数器（用于证明「0 偏移不下发读」）。

### 4.2 Python 对拍 `tests/test_kernel_struct_accessor.py`（144 断言，6 段）

1. 头 / 源方法集合对拍：`EXPECT_METHODS` 37 项逐个在 `.h` 与 `.cpp` 出现；反向 `KernelStructAccessor::(\w+)\(` 集合 == 期望集合；
2. 19 个 `off_->Xxx()` 全部被消费；`IOffsetProvider.h` 19 getter 声明顺序 == `OFFSET_GETTERS` == `vals[19]` 的顺序；循环上限 19；`TotalFieldCount` 返回 19；
3. 守卫：`ReadU32/ReadU64/WriteU32/WriteU64` 含 `off == 0 || base == 0`；`ReadU64Abs/ReadU32Abs` 含 `addr == 0`；`ReadBytes/WriteBytes` 含 `km == nullptr`、`addr == 0`、`== (ssize_t)len`；`UcredGroups` 有 `count <= 0 || count > 16`；`SampleOffset` 有 `idx < 0 || idx >= 80` 且同时查 `SampleFieldFound` + `SampleField`；两个链表函数有自环守卫与 `max_walk` / `max_count`；
4. 组合链路 `UcredOfProc` / `TaskOfProc` 都经 `ProcProcRO`；
5. `CMakeLists.txt` 收录 + `第 20 轮` 注释；文件存在性；C++ 单测含统计行与两条关键断言；
6. 实际 `g++` 编译 + 运行 C++ 单测（`checks=151 fails=0`，断言数 ≥ 151）。

---

## 五、验证（本轮实测输出）

```
$ g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/kernel_struct_accessor_test.cpp \
    src/kernel/KernelStructAccessor.cpp src/kernel/XpfPatchfinder.cpp \
    src/kernel/UserOffsetStore.cpp src/kernel/VersionSupport.cpp \
    src/kernel/VersionedOffsetProvider.cpp -ldl -o .slb-scratch/kernel_struct_accessor_test
[kernel_struct_accessor_test] checks=151 fails=0

$ python3 tests/test_kernel_struct_accessor.py
[kernel_struct_accessor_test] checks=151 fails=0
[test_kernel_struct_accessor] checks=144 fails=0
```

全量回归（见 §六），19 轮既有测试逐条重跑。

---

## 六、回归（第 20 轮提交前实跑）

| 测试 | 结果 |
|---|---|
| `tests/test_kernel_struct_accessor.py` | 144 / 0 |
| `tests/kernel_struct_accessor_test.cpp` | 151 / 0 |
| `tests/test_sample_wiring.py` | 57 / 0（C++ 120 / 0） |
| `tests/test_sample_offsets.py` | 118 / 0（C++ 293 / 0） |
| `tests/test_securityd_path.py` | 80 / 0（C++ 135 / 0） |
| `tests/test_globals_behavior.py` | 98 / 0（C++ 251 / 0） |
| `tests/test_xpf_useroffset.py` | 68 / 0（C++ 151 / 0） |
| `tests/test_version_coverage.py` | 20 / 0（C++ 72 / 0） |
| `tests/test_docs_consistency.py` | 69 / 0 |
| `tests/test_docs_build_protocol.py` | 78 / 0 |
| `tests/test_admin_api_parity.py` | 146 / 0 |
| `tests/test_1337_simulator.py` | PASS |
| `tests/test_keychain_parser.py` | 11 tests OK |

---

## 七、踩坑

1. 头文件先写好、源文件后写，`TotalFieldCount()` 在 `.cpp` 里实现了但头文件没声明 → 编译前先回头把声明补进 `.h`（96 行 → 加 2 行）。
2. C++ 单测里 `PORT` / `VMAP` / `ENTRY` 定义在第 4 段的大括号内，第 6 段引用报「not declared」→ 把 `PROC/PROC_RO/UCRED/TASK` 与 `PORT/VMAP/ENTRY` 提到 `main()` 顶层、删掉段内重复定义。
3. 第 7 段一度断言 `UsableFieldCount() == 0`（以为 80 项样本表与 19 字段表互不影响）→ 实际第 17 轮映射让 3 个 `off_*` 键同键共读，19 字段表也有 3 项非 0；改成 `== 3` 并补「未覆盖 16 字段仍 0」的断言。
4. Python 脚本里 `len(EXPECT_METHODS) == 36` 写错（实际 37：构造 1 + 方法 36）→ 改 37。
5. `-Wall -Wextra` 会对注释里的续行 `\` 报 `-Wcomment`（从第 17 轮开始的老问题，不影响编译，未动）。

---

## 八、后续（下一轮候选）

1. 让 `KernelUcredStealer` 改用 `kernel::KernelStructAccessor`（替换其手写的 `offsets->UcredGroups()` 等直读，见 `src/permissions/KernelUcredStealer.cpp:181`），做「既有消费者迁移」并保留旧路径可回滚；
2. 把 `SampleField` 里其余 68 项（`off_inpcb_*` / `off_socket_*` / `off_vnode_*` / `off_mount_*` 等）按结构归类，给 `KernelStructAccessor` 补上对应组访问器（本轮只做了 19 字段 + 通用 `ReadSampleU64/U32` 两档）；
3. `UsableFieldCount()` 可用于 `AcqViewCntrlr` 的 `status` / `version` 命令输出（把「偏移已解析项数」暴露给训练端）。

---

## 九、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/KernelStructAccessor.h` | 新增（95 行，37 成员声明 + 语义约定注释） |
| `src/kernel/KernelStructAccessor.cpp` | 新增（289 行） |
| `tests/kernel_struct_accessor_test.cpp` | 新增（414 行，151 断言） |
| `tests/test_kernel_struct_accessor.py` | 新增（233 行，144 断言） |
| `CMakeLists.txt` | +1 行：SOURCES 收录 `src/kernel/KernelStructAccessor.cpp` |
| `reports/round20_kernel_struct_accessor.md` | 新增（本文件） |
