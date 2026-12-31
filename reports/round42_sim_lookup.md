# 第 42 轮：`sim/linux_simulator.py` 表驱动取值统一收口到 `_lookup(table, profile)`

> 承接：第 41 轮报告 `reports/round41_read_at_offset_count_group.md` §六 第 1 项 ——
> 「`sim/linux_simulator.py` 的 7 个 `resolve_*` 表驱动函数统一走 `_lookup(table, profile)` 收口
> （第 37/38 轮遗留）」。
> 本轮把 5 个「表 + `resolve_offset_profile` 归一」的取值函数
> （`offset_profile_values` / `resolve_os_profile` / `resolve_device_profile` /
> `resolve_udid_serial` / `resolve_device_name`）统一收口到
> `_lookup(table, profile=None)`；**协议输出不变**（`status` / `version` / `metadata` 逐字节一致）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 改动文件 | `sim/linux_simulator.py`、`tests/test_status_offsets.py`、`PROTOCOL.md`、`reports/round42_sim_lookup.md` |
| 新增函数 | `def _lookup(table, profile=None): return table[resolve_offset_profile(profile)]`（置于 `offset_profile_values` 之前） |
| 收口调用点 | 5 个：`offset_profile_values` → `OFFSET_PROFILE_TABLE`；`resolve_os_profile` → `OS_VERSION_TABLE`；`resolve_device_profile` → `DEVICE_PROFILE_TABLE`；`resolve_udid_serial` → `UDID_SERIAL_TABLE`；`resolve_device_name` → `DEVICE_NAME_TABLE` |
| 行为 | **零变化**：`profile` 归一（`iOS` 前缀剥离 / 取主版本 / 未命中回落 `"15"`）与各表取值不变 |
| 测试 | `tests/test_status_offsets.py` 202 → **210 断言**（改 4 条旧断言 + 新增 3i 段 8 条）；`test_1337_simulator.py` PASS |
| 文档 | `PROTOCOL.md` §1.3 第 41 轮段后补第 42 轮「实现收口，不改协议输出」说明 |
| 回归 | 15/15 全绿（见 §五） |

---

## 二、改动前后对照

### 2.1 新增统一入口

```python
def _lookup(table, profile=None):
    """第 42 轮：表驱动取值统一入口 —— profile 经 resolve_offset_profile 归一到主版本后取 table[主版本]。"""
    return table[resolve_offset_profile(profile)]
```

### 2.2 5 个取值函数

| 函数 | 改前 | 改后 |
|---|---|---|
| `offset_profile_values(profile=None)` | `return OFFSET_PROFILE_TABLE[resolve_offset_profile(profile)]` | `return _lookup(OFFSET_PROFILE_TABLE, profile)` |
| `resolve_os_profile(profile=None)` | `return OS_VERSION_TABLE[resolve_offset_profile(profile)]` | `return _lookup(OS_VERSION_TABLE, profile)` |
| `resolve_device_profile(profile=None)` | `return DEVICE_PROFILE_TABLE[resolve_offset_profile(profile)]` | `return _lookup(DEVICE_PROFILE_TABLE, profile)` |
| `resolve_udid_serial(profile=None)` | `return UDID_SERIAL_TABLE[resolve_offset_profile(profile)]` | `return _lookup(UDID_SERIAL_TABLE, profile)` |
| `resolve_device_name(profile=None)` | `return DEVICE_NAME_TABLE[resolve_offset_profile(profile)]` | `return _lookup(DEVICE_NAME_TABLE, profile)` |

（`resolve_os_version` / `resolve_os_build` / `resolve_product` / `resolve_hardware` /
`resolve_udid` / `resolve_serial` 是对应 tuple 取值函数的 `[0]` / `[1]` 封装，本轮未改。）

---

## 三、语义等价性核对

| 输入 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `None` | `resolve_offset_profile(None)` → `"15"` → `table["15"]` | 同 | ✓ |
| `"17.4"` | `"17"` → `table["17"]` | 同 | ✓ |
| `"iOS 18.2"` | `"18"` | 同 | ✓ |
| `"26"` | `"26"` | 同 | ✓ |
| `"15.4.1"` | `"15"` | 同 | ✓ |
| `"99.1"`（未知主版本） | `"15"`（回落默认档） | 同 | ✓ |
| 表内容 | 5 张表均未改（`OFFSET_PROFILE_TABLE` / `OS_VERSION_TABLE` / `DEVICE_PROFILE_TABLE` / `UDID_SERIAL_TABLE` / `DEVICE_NAME_TABLE`） | 同 | ✓ |
| 返回值类型 | tuple / str | 同 | ✓ |

`_lookup` 定义在 `resolve_offset_profile` 之后、`offset_profile_values` 之前，模块 import 时即可用；
`resolve_offset_profile` 内部读 `OFFSET_PROFILE_TABLE` / `DEFAULT_OFFSET_PROFILE`，同样在调用期解析。

---

## 四、测试对拍改动

`tests/test_status_offsets.py`（202 → **210** 断言）：

1. 4 条旧断言改写（第 32 / 34 / 37 / 38 轮段内）：
   - `return OS_VERSION_TABLE[resolve_offset_profile(profile)]` → `return _lookup(OS_VERSION_TABLE, profile)`；
   - `return DEVICE_PROFILE_TABLE[resolve_offset_profile(profile)]` → `return _lookup(DEVICE_PROFILE_TABLE, profile)`；
   - `return UDID_SERIAL_TABLE[resolve_offset_profile(profile)]` → `return _lookup(UDID_SERIAL_TABLE, profile)`；
   - `return DEVICE_NAME_TABLE[resolve_offset_profile(profile)]` → `return _lookup(DEVICE_NAME_TABLE, profile)`。
2. 新增 **3i 段**（第 39 轮 3h 段之后、PROTOCOL 对照之前）8 条：
   - `def _lookup(table, profile=None):` 存在；
   - `return table[resolve_offset_profile(profile)]` 在 `_lookup` 体内；
   - 5 个函数各自 `return _lookup(<TABLE>, profile)`；
   - `sim.count("_lookup(") >= 6`（定义 1 + 5 个转发）。
3. `tests/test_1337_simulator.py` 未改（表驱动行为断言 + 端到端 `--profile 17.4` 断言原样通过）—— 等价性证据。
4. `tests/test_docs_build_protocol.py` / `test_docs_consistency.py` 未改（PROTOCOL 只补说明段，不动 §1.3 命令表口径）。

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
test_ucred_stealer_accessor.py    128  （C++ 89）
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 六、未改项与遗留

- 5 张表内容未动；`resolve_offset_profile` 未动（唯一归一规则来源）。
- `resolve_os_version` / `resolve_os_build` / `resolve_product` / `resolve_hardware` / `resolve_udid` /
  `resolve_serial` 仅做 tuple 下标取值（`[0]` / `[1]`），无表访问，不需要走 `_lookup`；它们经
  `resolve_*_profile` 间接走 `_lookup`。
- `DEVICE_NAME_TABLE` 与 `DEVICE_PROFILE_TABLE` 的机型名/产品一一对应关系由第 38 轮断言保证（未改）。
- 下一步候选：
  1. `KernelUcredStealer::BackupUcred` / `RestoreUcred` 的字段搬运循环同构，可评估抽
     `CopyUcredFields(accessor, from, to)`；
  2. `KernelStructAccessor::SampleOffsetForName` / `ReadSampleNamedU64` / `ReadSampleNamedU32` 的
     「`offset_key == nullptr` 守卫 + `SampleIndexForName(offset_key)` 转发」可评估抽
     `NamedIndex(const char*)`；
  3. `tests/test_status_offsets.py` 的 3 段 profile 相关断言可表驱动化（减少重复 check 行）。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse

timeout 300 python3 tests/test_status_offsets.py
timeout 300 python3 tests/test_1337_simulator.py

git diff HEAD -- sim/linux_simulator.py tests/test_status_offsets.py PROTOCOL.md

for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -1; done
```
