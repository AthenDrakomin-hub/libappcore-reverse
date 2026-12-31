# 第 30 轮：`KernelStructAccessor::ReadSampleFieldU32` —— 19 字段桥接的 4 字节读入口

> 承接：第 29 轮报告 `reports/round29_field_sample_bridge.md` §六 第 1 项
> ——「`ReadSampleFieldU32`：与 `ReadSampleFieldU64` 对称（桩里 #13 是 4 字节 pid 的现成用例）」。
> 第 29 轮把「19 字段 `XpfOffsetField` 序 → 80 项样本下标」的桥接落成 5 函数 + KSA 3 入口，
> 但字段级读只有 U64 版本：对 4 字节字段（如 `field 3 = kXpfProcPid → off_proc_p_pid`
> = #13，`pid_t` 4 字节）做 8 字节读会短读失败（第 29 轮 C++ 测试里
> `ReadSampleFieldU64(BASE, 3, &fv) == false` 就是这条）。本轮补 U32 入口。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新入口 | `KernelStructAccessor::ReadSampleFieldU32(uint64_t base, int field_index, uint32_t* out) const` |
| 实现路径 | `SampleIndexForField(field_index)` → `idx < 0` 返回 false → `ReadSampleU32(base, idx, out)`（`/` 无同名键 / 越界 / `base==0` / `out==nullptr` / `km_==nullptr` / `off_==nullptr` 均 false） |
| 对称关系 | 与第 29 轮 `ReadSampleFieldU64` 同构，只换 `ReadSampleU64` → `ReadSampleU32` |
| 立即可用的字段 | `field 3 = kXpfProcPid → #13 off_proc_p_pid`（桩里 4 字节 = 4242）；`field 0/12` 的 8 字节值低 4 字节（0x777000 / 0xabc000） |
| 测试 | `tests/sample_struct_groups_test.cpp` 347 → **361 断言**（+14）；`tests/test_sample_struct_groups.py` 192 → **196**（+4）；`tests/test_kernel_struct_accessor.py` 175 → **177**（`EXPECT_METHODS` 51 → **52**；C++ 198 不变） |
| 回归 | 15/15 全绿（见 §四） |

---

## 二、改动明细

### 2.1 `include/kernel/KernelStructAccessor.h`（+2 / −1）

```cpp
    uint64_t SampleOffsetForField(int field_index) const;   // → SampleOffset(SampleIndexForField(field_index))
    bool ReadSampleFieldU64(uint64_t base, int field_index, uint64_t* out) const;
    bool ReadSampleFieldU32(uint64_t base, int field_index, uint32_t* out) const;  // 第 30 轮：4 字节字段（如 proc_p_pid）
    int SampleFieldResolved(int field_index) const;         // 0/1（off_ 的 SampleFieldFound(idx)）
```

### 2.2 `src/kernel/KernelStructAccessor.cpp`（+8）

```cpp
// 第 30 轮：按 19 字段下标读样本 U32（走 ReadSampleU32）；无同名键 → false
//   4 字节字段用（如 field 3 = kXpfProcPid → off_proc_p_pid，8 字节读会短读失败）
bool KernelStructAccessor::ReadSampleFieldU32(uint64_t base, int field_index, uint32_t* out) const {
    int idx = SampleIndexForField(field_index);
    if (idx < 0) return false;
    return ReadSampleU32(base, idx, out);
}
```

`ReadSampleU32` 既有守卫（`:289`）：

```cpp
bool KernelStructAccessor::ReadSampleU32(uint64_t base, int idx, uint32_t* out) const {
    if (out == nullptr || base == 0) return false;
    uint64_t off = SampleOffset(idx);
    if (off == 0) return false;
    uint32_t v = 0;
    if (!ReadBytes(km_, base + off, &v, sizeof(v))) return false;
    *out = v;
    return true;
}
```

即 `ReadBytes(km_, …)` 在 `km_ == nullptr` 时返回 false，`SampleOffset(idx)` 在 `off_ == nullptr` 或未命中时返回 0 → 全部由既有路径兜住，新入口只加 `idx < 0` 守卫（无同名键时不下发读请求）。

### 2.3 `tests/sample_struct_groups_test.cpp`（+18 行，347 → **361 断言**）

```cpp
// ---- 8. 第 30 轮：ReadSampleFieldU32（字段级 4 字节读）----
uint32_t f32 = 0;
CHECK(acc.ReadSampleFieldU32(BASE, 3, &f32) && f32 == 4242);        // #13 off_proc_p_pid（4 字节）
CHECK(acc.ReadSampleFieldU32(BASE, 0, &f32) && f32 == 0x777000);    // #12 低 4 字节
CHECK(acc.ReadSampleFieldU32(BASE, 12, &f32) && f32 == 0xabc000);   // #20 低 4 字节
CHECK(!acc.ReadSampleFieldU32(BASE, 1, &f32));                      // #42 未命中
CHECK(!acc.ReadSampleFieldU32(BASE, 5, &f32));                      // 无同名键
CHECK(!acc.ReadSampleFieldU32(BASE, -1, &f32));
CHECK(!acc.ReadSampleFieldU32(BASE, 19, &f32));
CHECK(!acc.ReadSampleFieldU32(0, 3, &f32));                         // base == 0
CHECK(!acc.ReadSampleFieldU32(BASE, 3, nullptr));                   // out == nullptr
CHECK(!KernelStructAccessor(nullptr, &prov).ReadSampleFieldU32(BASE, 3, &f32));  // km == nullptr
CHECK(!KernelStructAccessor(&km, nullptr).ReadSampleFieldU32(BASE, 3, &f32));    // off_ == nullptr
// 无同名键 / 越界不产生读请求
int rc32_before = km.read_calls;
CHECK(!acc.ReadSampleFieldU32(BASE, 5, &f32));
CHECK(!acc.ReadSampleFieldU32(BASE, 19, &f32));
CHECK(km.read_calls == rc32_before);
```

（`f32 == 0x777000` / `0xabc000`：`PutU64(BASE+0x20, 0x777000)` 是 8 字节写，低 4 字节正好 `0x00777000`；
`ReadSampleU32` 只读 4 字节 → 得到 `0x777000`。）

### 2.4 `tests/test_sample_struct_groups.py`（192 → **196 断言**）

- `EXPECT_ACC_METHODS` +1：`"ReadSampleFieldU32"`（头文件声明 + `.cpp` 实现两条正向断言自动覆盖）；
- 第 29 轮 3b 段末尾加 2 条函数体守卫：

```python
    # 第 30 轮：ReadSampleFieldU32（字段级 4 字节读）
    b = func_body(acc_cpp, "ReadSampleFieldU32")
    check("SampleIndexForField(field_index)" in b and "idx < 0" in b and
          "ReadSampleU32(base, idx, out)" in b,
          "ReadSampleFieldU32 未走 SampleIndexForField → ReadSampleU32")
    check("ReadSampleFieldU32" in acc_h,
          "KernelStructAccessor.h 缺声明 ReadSampleFieldU32")
```

- C++ 断言数下限 `>= 347` → **`>= 361`**；docstring「8 个方法」→「9 个方法（第 25 轮 5 + 第 29 轮 3 + 第 30 轮 1）」。

### 2.5 `tests/test_kernel_struct_accessor.py`（175 → **177 断言**）

- `EXPECT_METHODS` +1（`"ReadSampleFieldU32"`，注释「第 30 轮：字段级 4 字节读」）→ 51 → **52**；
- `len(EXPECT_METHODS) == 51` → **52**；文件头注释「构造 + 50 个方法，共 51」→「构造 + 51 个方法，共 52」；
- 反向集合对拍（`.cpp` 里 `KernelStructAccessor::xxx(` 集合 == `EXPECT_METHODS`）自动覆盖新增方法。

---

## 三、判读命令

```bash
# 1) C++ 单测（第 30 轮断言在文件末尾第 8 段）
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/sample_struct_groups_test.cpp \
  src/kernel/SampleStructGroups.cpp src/kernel/KernelStructAccessor.cpp \
  src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
  src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
  -ldl -o .slb-scratch/sample_struct_groups_test
./.slb-scratch/sample_struct_groups_test
# [sample_struct_groups_test] checks=361 fails=0

# 2) Python 结构对拍
python3 tests/test_sample_struct_groups.py
# [test_sample_struct_groups] checks=196 fails=0

# 3) KernelStructAccessor 成员集合对拍（52 成员）
python3 tests/test_kernel_struct_accessor.py
# [kernel_struct_accessor_test] checks=198 fails=0
# [test_kernel_struct_accessor] checks=177 fails=0
```

**用 C++ 直接验 4 字节字段**（不进测试框架）：

```bash
cat > .slb-scratch/field_u32_probe.cpp <<'EOF'
#include "kernel/IKernelMemory.h"
#include "kernel/IOffsetProvider.h"
#include "kernel/KernelStructAccessor.h"
#include "kernel/SampleStructGroups.h"
#include <cstdio>
#include <map>
using namespace kernel;
class Mem : public IKernelMemory {
public:
    std::map<uint64_t, uint8_t> m;
    void PutU32(uint64_t a, uint32_t v) { for (int i = 0; i < 4; i++) m[a+i] = ((uint8_t*)&v)[i]; }
    ssize_t Read(uint64_t a, void* b, size_t l) override {
        for (size_t i = 0; i < l; i++) { auto it = m.find(a+i); if (it == m.end()) return (ssize_t)i; ((uint8_t*)b)[i] = it->second; }
        return (ssize_t)l;
    }
    ssize_t Write(uint64_t, const void*, size_t l) override { return (ssize_t)l; }
    ssize_t ReadUnsafe(uint64_t a, void* b, size_t l) override { return Read(a, b, l); }
    ssize_t WriteUnsafe(uint64_t a, const void* b, size_t l) override { return Write(a, b, l); }
    bool CanRead(uint64_t) const override { return true; }
    bool CanWrite(uint64_t) const override { return true; }
};
class Prov : public IOffsetProvider {
public:
    uint32_t ProcProcRO() const override { return 0; } uint32_t ProcROUcred() const override { return 0; }
    uint32_t ProcROTask() const override { return 0; } uint32_t ProcPid() const override { return 0; }
    uint32_t ProcListNext() const override { return 0; } uint32_t UcredUID() const override { return 0; }
    uint32_t UcredRUID() const override { return 0; } uint32_t UcredSVUID() const override { return 0; }
    uint32_t UcredGID() const override { return 0; } uint32_t UcredGroups() const override { return 0; }
    uint32_t LabelSandbox() const override { return 0; } uint32_t LabelAMFI() const override { return 0; }
    uint32_t TaskItkSpace() const override { return 0; } uint32_t TaskVMMap() const override { return 0; }
    uint32_t IpcPortKObject() const override { return 0; } uint32_t IpcPortRights() const override { return 0; }
    uint32_t IpcPortNSRequests() const override { return 0; } uint32_t VMMapHdr() const override { return 0; }
    uint32_t VMMapEntryLink() const override { return 0; }
    uint64_t KernelTextBase() const override { return 0; } uint64_t Allproc() const override { return 0; }
    uint64_t KernelSlide() const override { return 0; }
    int MajorVersion() const override { return 18; }
    const char* VersionString() const override { return "stub"; }
    int SampleOverrideCount() const override { return 1; }
    uint64_t SampleField(int idx) const override { return idx == 13 ? 0x68 : 0; }
    bool SampleFieldFound(int idx) const override { return idx == 13; }
};
int main() {
    Mem km; Prov p; KernelStructAccessor acc(&km, &p);
    km.PutU32(0xffff000010000000ull + 0x68, 4242);   // #13 off_proc_p_pid
    uint32_t v = 0; uint64_t v64 = 0;
    printf("U32 field3=%d v=%u | U64 field3=%d\n",
           acc.ReadSampleFieldU32(0xffff000010000000ull, 3, &v), v,
           acc.ReadSampleFieldU64(0xffff000010000000ull, 3, &v64));
    printf("U32 field5(no key)=%d\n",
           acc.ReadSampleFieldU32(0xffff000010000000ull, 5, &v));
    return 0;
}
EOF
g++ -std=c++17 -O0 -Iinclude .slb-scratch/field_u32_probe.cpp \
  src/kernel/SampleStructGroups.cpp src/kernel/KernelStructAccessor.cpp \
  src/kernel/XpfPatchfinder.cpp src/kernel/UserOffsetStore.cpp \
  src/kernel/VersionSupport.cpp src/kernel/VersionedOffsetProvider.cpp \
  -ldl -o .slb-scratch/field_u32_probe && ./.slb-scratch/field_u32_probe
# U32 field3=1 v=4242 | U64 field3=0
# U32 field5(no key)=0
```

**失败信号**：
- `U32 field3` 返回 0 → `ReadSampleFieldU32` 的 `idx` 没走到 `ReadSampleU32`（检查 `SampleIndexForField(3)` 是否为 13）；
- `U32 field5` 返回 1 → 无同名键字段被读到了（`SampleIndexForField(5) != -1`，`kFieldSampleNames[5]` 被误填）；
- `ReadSampleFieldU32` 返回 1 但 `v` 不对 → `PutU32` 的地址与 `SampleOffset(13)`（0x68）不一致。

---

## 四、全量回归（第 30 轮收尾实测，15 个脚本全绿）

```
test_1337_simulator.py            PASS
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98          （C++ 251）
test_kernel_struct_accessor.py    198 (C++) + 177     ← 本轮 175 → 177（EXPECT_METHODS 51 → 52）
test_keychain_parser.py           OK
test_sample_offsets.py            118         （C++ 293）
test_sample_struct_groups.py      196         （C++ 347 → 361）  ← 本轮 192 → 196
test_sample_wiring.py             57          （C++ 120）
test_securityd_path.py            80          （C++ 135）
test_status_offsets.py            40 (C++) + 95
test_ucred_stealer_accessor.py    72          （C++ 48）
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 五、踩坑

1. **`0x777000` 是 8 字节值，U32 读到的是低 4 字节**：`PutU64(BASE + 0x20, 0x777000)` 写进去的字节序是小端，
   低 4 字节 = `0x00777000`，`ReadSampleU32` 读 4 字节得到 `0x777000`（无高位截断损失，因为值本来就没超过 32 位）。
   若桩里的值是 `0x123456789abcdef0` 之类，U32 断言就要写 `0x9abcdef0`——本轮刻意选了 32 位以内的值，降低误读。
2. **`KernelStructAccessor(nullptr, &prov)` 的坑（第 29 轮已踩，本轮复用记忆）**：第一个参数是 `km`、第二个才是 `off`；
   本轮两条「空路径」断言分别用 `(nullptr, &prov)`（km 空）与 `(&km, nullptr)`（off_ 空），不要写反。
3. **`EXPECT_ACC_METHODS` 是循环断言**：加一条 `"ReadSampleFieldU32"` 会自动产生「头文件声明 + `.cpp` 实现」两条 check，
   所以 Python 断言数是 +4（2 条循环 + 2 条守卫）而不是 +1；C++ 断言是 +14（14 条 CHECK）。
4. **docstring 里的「8 个方法」要同步**：`test_sample_struct_groups.py` 顶部 docstring 列了「第 25 轮 5 个 + 第 29 轮 3 个」，
   本轮加第 30 轮 1 个 → 改成 9 个；不改不会让测试挂，但文档与断言会漂移。
5. **成员数对拍是硬编码**：`test_kernel_struct_accessor.py` 有 `len(EXPECT_METHODS) == 52`，
   加方法必须同时改表与这个数字（反向集合对拍还会自动比对 `.cpp` 里的方法集合，不会漏）。

---

## 六、后续（下一轮候选）

1. **`ReadSampleFieldU32` 接进 `SampleStructGroup` 侧**：目前只有 KSA 的字段级 U32，若某结构组要按组读 4 字节字段
   （比如 `proc` 组里的 pid），可加 `ReadSampleGroupU32(base, struct_name, out_values, out_found, max_count)` 与 `ReadSampleNamedU32` 对称。
2. **`sim --profile` 联动 `metadata` 的 `os_version`**（`sim/linux_simulator.py:424` 恒 `"15.4.1"`）：第 28 轮已按主版本切三段取值，
   可让 `--profile 17.4` → `os_version=17.4`，并同步 `tests/test_1337_simulator.py` 的端到端断言。
3. **`AcqViewCntrlr` 两处重复赋值抽函数**：`RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块里 `sampleOffsetHits` / `runtimeResolve`
   赋值各出现 2 次（`test_status_offsets.py` 有 `count == 2` 对拍），可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`。
4. **`KernelUcredStealer` 消费 label setter**：第 26 轮 `SetLabelSandbox` / `SetLabelAMFI` 尚无调用方。
5. **`SampleGroupResolved` 进 `status`**：若 `AcqViewCntrlr` 要展示「按结构组解析覆盖率」，加 `samplegroups=<组数>/27` 段
   （需同步 `PROTOCOL.md` §1.3 + `sim` 的 `offset_status_line`）。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `include/kernel/KernelStructAccessor.h` | +2 / −1（`ReadSampleFieldU32` 声明） |
| `src/kernel/KernelStructAccessor.cpp` | +8（`ReadSampleFieldU32` 实现） |
| `tests/sample_struct_groups_test.cpp` | +18（347 → **361 断言**；第 8 段 14 条） |
| `tests/test_sample_struct_groups.py` | +8 / −2（192 → **196 断言**；`EXPECT_ACC_METHODS` +1、守卫 2、下限 361） |
| `tests/test_kernel_struct_accessor.py` | +4 / −2（175 → **177 断言**；`EXPECT_METHODS` 51 → **52**） |
| `reports/round30_field_u32.md` | 新增（本文件） |
