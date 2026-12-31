# 第 53 轮：`kIosOffsetTables[]` + `OffsetProviderStatic` 表驱动收口（iOS 12–16 静态偏移表）

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/kernel/VersionedOffsetProvider.cpp`（原 5 个静态偏移表类 + `SelectOffsetTable`）、`include/kernel/VersionedOffsetProvider.h`、`README.md` |
| 收口对象 | `OffsetProvideriOS12` / `13` / `14` / `15` / `16` 五个类 × 19 个单行 getter = **95 个重复定义**（完全同构，仅数值不同） |
| 收口方式 | 单表 `kIosOffsetTables[5]` + 单一类 `OffsetProviderStatic`（取 `const IosOffsetTable&`，19 个 getter 转发 `t_.<field>`）；`SelectOffsetTable` 的 12–16 五个 `case` 改为 `IosTableForMajor()` 查表 |
| 语义变化 | 无（5 个版本 × 19 个偏移逐项照原；`MajorVersion()` / `VersionString()` 返回原值；`KernelTextBase/Allproc/KernelSlide` 仍为 0） |
| 协议输出变化 | 无（`SelectOffsetTable(17/18/26)` 的 `case` 与 `OffsetProviderRuntimeXpf` 分支原样保留） |
| 测试 | `tests/test_version_coverage.py` 57 → **70**（+13），C++ 单测 `version_support_test` 72 不变 |
| commit | 见 `git log --oneline -1` |

## 二、改动明细

### 2.1 改前：五个类各写 19 个 getter（节选 2 个类）

```cpp
class OffsetProvideriOS15 : public IOffsetProvider {
public:
    uint32_t ProcProcRO() const override { return 0x20; }
    uint32_t ProcROUcred() const override { return 0x10; }
    uint32_t ProcROTask() const override { return 0x18; }
    uint32_t ProcPid() const override { return 0x68; }
    uint32_t ProcListNext() const override { return 0x08; }
    uint32_t UcredUID() const override { return 0x18; }
    uint32_t UcredRUID() const override { return 0x1c; }
    uint32_t UcredSVUID() const override { return 0x20; }
    uint32_t UcredGID() const override { return 0x24; }
    uint32_t UcredGroups() const override { return 0x28; }
    uint32_t LabelSandbox() const override { return 0x78; }
    uint32_t LabelAMFI() const override { return 0x80; }
    uint32_t TaskItkSpace() const override { return 0x388; }
    uint32_t TaskVMMap() const override { return 0x28; }
    uint32_t IpcPortKObject() const override { return 0x48; }
    uint32_t IpcPortRights() const override { return 0x18; }
    uint32_t IpcPortNSRequests() const override { return 0x58; }
    uint32_t VMMapHdr() const override { return 0x10; }
    uint32_t VMMapEntryLink() const override { return 0x08; }
    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }
    int MajorVersion() const override { return 15; }
    const char* VersionString() const override { return "iOS 15.x"; }
};
// OffsetProvideriOS16 / 14 / 13 / 12 同构，仅 ProcPid / TaskItkSpace / IpcPortKObject /
// IpcPortNSRequests / ProcProcRO / MajorVersion / VersionString 不同
```

`SelectOffsetTable` 改前：

```cpp
std::unique_ptr<IOffsetProvider> VersionedOffsetProvider::SelectOffsetTable(int major_version) {
    switch (major_version) {
        case 12: return std::make_unique<OffsetProvideriOS12>();
        case 13: return std::make_unique<OffsetProvideriOS13>();
        case 14: return std::make_unique<OffsetProvideriOS14>();
        case 15: return std::make_unique<OffsetProvideriOS15>();
        case 16: return std::make_unique<OffsetProvideriOS16>();
        case 17:
        case 18:
        case 26:
            return std::make_unique<OffsetProviderRuntimeXpf>(major_version);
        default:
            printf("[-] Unsupported iOS version: %d\n", major_version);
            return nullptr;
    }
}
```

### 2.2 改后：单表 + 单一类

```cpp
namespace {

struct IosOffsetTable {
    int major;
    const char* label;
    uint32_t proc_proc_ro;
    uint32_t proc_ro_ucred;
    uint32_t proc_ro_task;
    uint32_t proc_pid;
    uint32_t proc_list_next;
    uint32_t ucred_uid;
    uint32_t ucred_ruid;
    uint32_t ucred_svuid;
    uint32_t ucred_gid;
    uint32_t ucred_groups;
    uint32_t label_sandbox;
    uint32_t label_amfi;
    uint32_t task_itk_space;
    uint32_t task_vmmap;
    uint32_t ipc_port_kobject;
    uint32_t ipc_port_rights;
    uint32_t ipc_port_nsrequests;
    uint32_t vmmap_hdr;
    uint32_t vmmap_entry_link;
};

const IosOffsetTable kIosOffsetTables[] = {
    // iOS 15 偏移表 (基于 Dopamine libjailbreak, A12+)
    {15, "iOS 15.x", 0x20, 0x10, 0x18, 0x68, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28, 0x78, 0x80, 0x388, 0x28, 0x48, 0x18, 0x58, 0x10, 0x08},
    // iOS 16 偏移表 (基于 Dopamine 2, A12+)
    {16, "iOS 16.x", 0x20, 0x10, 0x18, 0x68, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28, 0x78, 0x80, 0x388, 0x28, 0x48, 0x18, 0x58, 0x10, 0x08},
    // iOS 14 偏移表 (基于 Taurine/unc0ver)
    {14, "iOS 14.x", 0x20, 0x10, 0x18, 0x60, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28, 0x78, 0x80, 0x380, 0x28, 0x40, 0x18, 0x50, 0x10, 0x08},
    // iOS 13 偏移表 (基于 checkra1n/unc0ver)
    {13, "iOS 13.x", 0x18, 0x10, 0x18, 0x60, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28, 0x78, 0x80, 0x380, 0x28, 0x40, 0x18, 0x50, 0x10, 0x08},
    // iOS 12 偏移表 (基于 unc0ver/checkra1n)
    {12, "iOS 12.x", 0x18, 0x10, 0x18, 0x60, 0x08,
     0x18, 0x1c, 0x20, 0x24, 0x28, 0x78, 0x80, 0x380, 0x28, 0x40, 0x18, 0x50, 0x10, 0x08},
};

static_assert(sizeof(kIosOffsetTables) / sizeof(kIosOffsetTables[0]) == 5,
              "kIosOffsetTables must have 5 entries (iOS 12/13/14/15/16)");

const IosOffsetTable* IosTableForMajor(int major) {
    for (int i = 0; i < (int)(sizeof(kIosOffsetTables) / sizeof(kIosOffsetTables[0])); i++) {
        if (kIosOffsetTables[i].major == major) return &kIosOffsetTables[i];
    }
    return nullptr;
}

class OffsetProviderStatic : public IOffsetProvider {
public:
    explicit OffsetProviderStatic(const IosOffsetTable& t) : t_(t) {}
    uint32_t ProcProcRO() const override { return t_.proc_proc_ro; }
    uint32_t ProcROUcred() const override { return t_.proc_ro_ucred; }
    uint32_t ProcROTask() const override { return t_.proc_ro_task; }
    uint32_t ProcPid() const override { return t_.proc_pid; }
    uint32_t ProcListNext() const override { return t_.proc_list_next; }
    uint32_t UcredUID() const override { return t_.ucred_uid; }
    uint32_t UcredRUID() const override { return t_.ucred_ruid; }
    uint32_t UcredSVUID() const override { return t_.ucred_svuid; }
    uint32_t UcredGID() const override { return t_.ucred_gid; }
    uint32_t UcredGroups() const override { return t_.ucred_groups; }
    uint32_t LabelSandbox() const override { return t_.label_sandbox; }
    uint32_t LabelAMFI() const override { return t_.label_amfi; }
    uint32_t TaskItkSpace() const override { return t_.task_itk_space; }
    uint32_t TaskVMMap() const override { return t_.task_vmmap; }
    uint32_t IpcPortKObject() const override { return t_.ipc_port_kobject; }
    uint32_t IpcPortRights() const override { return t_.ipc_port_rights; }
    uint32_t IpcPortNSRequests() const override { return t_.ipc_port_nsrequests; }
    uint32_t VMMapHdr() const override { return t_.vmmap_hdr; }
    uint32_t VMMapEntryLink() const override { return t_.vmmap_entry_link; }
    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }
    int MajorVersion() const override { return t_.major; }
    const char* VersionString() const override { return t_.label; }
private:
    const IosOffsetTable& t_;
};

} // namespace
```

`SelectOffsetTable` 改后：

```cpp
std::unique_ptr<IOffsetProvider> VersionedOffsetProvider::SelectOffsetTable(int major_version) {
    // 第 53 轮：12/13/14/15/16 走 kIosOffsetTables[] 表查（原 5 个 switch 分支）
    if (const IosOffsetTable* t = IosTableForMajor(major_version)) {
        return std::make_unique<OffsetProviderStatic>(*t);
    }
    switch (major_version) {
        case 17:
        case 18:
        case 26:
            return std::make_unique<OffsetProviderRuntimeXpf>(major_version);
        default:
            printf("[-] Unsupported iOS version: %d\n", major_version);
            return nullptr;
    }
}
```

头文件（`include/kernel/VersionedOffsetProvider.h`）改前有 5 个前向声明
`class OffsetProvideriOS12;` … `class OffsetProvideriOS16;`，本轮删掉并改为一段说明
（两个实体现在都在 `.cpp` 匿名命名空间内，不导出符号）。`README.md` 版本覆盖表同步。

## 三、语义等价性核对

| 版本 | 字段 | 改前 | 改后 | 等价 |
|---|---|---|---|---|
| 15 | ProcProcRO..VMMapEntryLink（19） | 0x20,0x10,0x18,0x68,0x08,0x18,0x1c,0x20,0x24,0x28,0x78,0x80,0x388,0x28,0x48,0x18,0x58,0x10,0x08 | 表行 15 同序 19 值 | ✓ |
| 16 | 同上 | 与 15 完全一致 | 表行 16 同序 19 值 | ✓ |
| 14 | 同上 | 仅 ProcPid=0x60、TaskItkSpace=0x380、IpcPortKObject=0x40、IpcPortNSRequests=0x50 | 表行 14 同序 19 值 | ✓ |
| 13 | 同上 | 在 14 基础上 ProcProcRO=0x18 | 表行 13 同序 19 值 | ✓ |
| 12 | 同上 | 与 13 完全一致 | 表行 12 同序 19 值 | ✓ |
| 12–16 | KernelTextBase / Allproc / KernelSlide | 0 / 0 / 0 | 0 / 0 / 0 | ✓ |
| 12–16 | MajorVersion() / VersionString() | 12..16 / "iOS 12.x".."iOS 16.x" | t_.major / t_.label | ✓ |
| 17/18/26 | SelectOffsetTable | OffsetProviderRuntimeXpf(major) | 原样保留 | ✓ |
| 其它 | SelectOffsetTable | printf + nullptr | 原样保留（查表未命中即落入 default） | ✓ |

字段顺序核对：`IoOffsetTable` 成员顺序与 `IOffsetProvider.h` 19 个虚函数声明顺序一致
（`ProcProcRO, ProcROUcred, ProcROTask, ProcPid, ProcListNext, UcredUID, UcredRUID,
UcredSVUID, UcredGID, UcredGroups, LabelSandbox, LabelAMFI, TaskItkSpace, TaskVMMap,
IpcPortKObject, IpcPortRights, IpcPortNSRequests, VMMapHdr, VMMapEntryLink`);
`tests/test_version_coverage.py` 以硬编码 oracle 对 5 行 × 19 值逐项比对，并逐个断言
`OffsetProviderStatic` 的 19 个 getter 引用 `t_.<field>`。

## 四、测试对拍

| 测试 | 改前 | 改后 |
|---|---|---|
| `tests/test_version_coverage.py` | checks=57 | **checks=70**（+13） |
| `tests/version_support_test`（C++） | checks=72 fails=0 | checks=72 fails=0 |

新增断言清单：
- `kIosOffsetTables[]` 存在；major 集合 == [12,13,14,15,16]；每行 19 个偏移；
  5 行数值逐项 == oracle（15/16 共用 base15；14 改 4 项；13/12 再改 ProcProcRO）
- `static_assert(sizeof(kIosOffsetTables) / sizeof(kIosOffsetTables[0]) == 5` 存在
- `class OffsetProviderStatic : public IOffsetProvider` 存在；类体 19 个 `t_.<field>` 转发；
  `return t_.major` / `return t_.label` 存在
- `IosTableForMajor(major_version)` 在 `SelectOffsetTable` 中被调用
- 反向断言：`class OffsetProvideriOS1` 不在 `.cpp`；`case 12:`..`case 16:` 不再出现；
  头文件不含 `class OffsetProvideriOS12;` / `class OffsetProvideriOS15;`

## 五、踩坑记录

- 首轮加反向断言 `"OffsetProvideriOS1" not in vop` 时 FAIL：新加的历史注释里写了
  「原 5 个类（OffsetProvideriOS12..16）」。改为只查 `class OffsetProvideriOS1`（类定义），
  注释保留历史说明。教训同第 52 轮：源码级反向断言要避开注释文字。
- `VersionedOffsetProvider.h` 的前向声明删掉不会影响任何编译单元：5 个类全程只在
  `VersionedOffsetProvider.cpp` 内部 `std::make_unique` 使用，测试只按接口
  `std::unique_ptr<IOffsetProvider>` 消费（`tests/kernel_struct_accessor_test.cpp:106-108`
  等），无任何符号引用 `OffsetProvideriOSxx`（仅 2 处 cpp 注释提到「与 OffsetProvideriOS15 一致」，
  保留不动）。

## 六、未改项与遗留

- `OffsetProviderRuntimeXpf::VersionString()` 的 3 分支 `switch`（17/18/26）未动：分支数少，
  且与前缀字符串是整体字面量，表驱动收益低、改动面大。
- `XpfPatchfinder.cpp` / `UserOffsetStore.cpp` / `VersionSupport.cpp` 本轮未动；
  `VersionSupport.cpp` 的表都已是表驱动（`kFlavorRanges` / `kSupportedDevices` /
  `kBuildTable` / `kCatalog`），无可收口的重复 getter。
- `sim/linux_simulator.py` 已全部走 `_lookup()`（第 42 轮），本轮无新增。

## 七、复现命令

```bash
# 单测
python3 tests/test_version_coverage.py

# 全量回归
for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -2; done

# 直接编译验证 C++ 单测
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude \
  tests/status_offsets_test.cpp \
  src/kernel/KernelStructAccessor.cpp src/kernel/SampleStructGroups.cpp \
  src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
  src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
  -ldl -o .slb-scratch/so_test && .slb-scratch/so_test | tail -2
```
