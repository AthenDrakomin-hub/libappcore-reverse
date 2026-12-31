# 第 38 轮：`sim --profile` 联动 `metadata` 的 `device_name`

> 承接：第 37 轮报告 `reports/round37_sim_udid.md` §七 第 3 项
> ——「`sim` 的 `metadata` 剩余字段 `device_name` 随 `--profile` 联动：当前恒 `"iPhone"`，可按机型表给
> `"iPhone 11"` / `"iPhone 12 Pro Max"` / `"iPhone 14 Pro"` …（第 34 轮 `DEVICE_PROFILE_TABLE` 注释里带机型名，
> 可单开一张 `DEVICE_NAME_TABLE`）」。
> 至此 `metadata` 的 **7 个设备侧字段**（`product` / `hardware` / `os_version` / `os_build` / `udid` / `serial` /
> `device_name`）全部随 `--profile` 主版本联动，`locale` / `timezone` / `jailbroken_paths` / `exploited` / `sim_root`
> 保持环境常量（与设备型号无关）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新表 | `DEVICE_NAME_TABLE`（主版本 → 机型名，9 档，键集与 `OS_VERSION_TABLE` / `DEVICE_PROFILE_TABLE` / `UDID_SERIAL_TABLE` 一致） |
| 新函数 | `resolve_device_name(profile=None)`（先走 `resolve_offset_profile` 归一，未知主版本回落 `"15"` 档） |
| 默认档 | `None` / `"15"` / 未知 → `"iPhone 12 Pro Max"`（与默认档 `product="iPhone13,4"` 对应） |
| 原恒定值 | `"iPhone"` 已移除（反残留断言锁住） |
| 端到端 | `serve --profile 17.4` → `metadata` 返回 `device_name="iPhone 14 Pro"`（同实例 `product=iPhone15,2` / `hardware=D73AP` / `udid=00008110-0017A2B3C4D5E6FC`） |
| 测试 | `tests/test_1337_simulator.py` +10 条（`profile.dn15/dn17/dn18/dn26/dn_unknown/dn_table/dn_all_shape/dn_all_unique/meta_dn17/meta_dn15` + `profile17.device_name`）；`tests/test_status_offsets.py` 172 → **186 断言**（+14，新增 3g 段） |
| 文档 | `PROTOCOL.md` §1.3 第 37 轮说明段后补第 38 轮 device_name 说明 |
| 回归 | 15/15 全绿（见 §五） |

### `DEVICE_NAME_TABLE` 全表

| 主版本 | `device_name` | 对应 `product`（第 34 轮） | 对应 `udid` 前缀（第 37 轮） |
|---|---|---|---|
| 11 | iPhone 11 | iPhone12,1 | 00008020-… |
| 12 | iPhone 11 Pro | iPhone12,3 | 00008101-… |
| 13 | iPhone 11 Pro Max | iPhone12,5 | 00008101-… |
| 14 | iPhone 12 | iPhone13,2 | 00008101-… |
| **15** | **iPhone 12 Pro Max** | **iPhone13,4（默认档）** | **00008101-001A2B3C4D5E6F70** |
| 16 | iPhone 13 Pro | iPhone14,2 | 00008103-… |
| 17 | iPhone 14 Pro | iPhone15,2 | 00008110-… |
| 18 | iPhone 15 | iPhone15,4 | 00008120-… |
| 26 | iPhone 15 Pro | iPhone16,1 | 00008130-… |

- 机型名全部取自第 34 轮 `DEVICE_PROFILE_TABLE` 的行尾注释（api.appledb.dev 的显示名），与 `product` 一一对应。
- 9 个机型名互不重复（`profile.dn_all_unique` 钉住），前缀统一 `iPhone `。

---

## 二、代码改动

### 2.1 `sim/linux_simulator.py`

`resolve_serial` 之后、`WALLET_PATTERNS` 之前插入：

```python
# 第 38 轮：metadata 的 device_name 也跟着 --profile 的主版本走
#   取值 = 机型名（与 DEVICE_PROFILE_TABLE 的 product 一一对应）
DEVICE_NAME_TABLE = {
    "11": "iPhone 11",
    "12": "iPhone 11 Pro",
    "13": "iPhone 11 Pro Max",
    "14": "iPhone 12",
    "15": "iPhone 12 Pro Max",   # 默认档
    "16": "iPhone 13 Pro",
    "17": "iPhone 14 Pro",
    "18": "iPhone 15",
    "26": "iPhone 15 Pro",
}


def resolve_device_name(profile=None):
    """第 38 轮：profile → metadata 的 device_name（缺省 "15" → "iPhone 12 Pro Max"）。"""
    return DEVICE_NAME_TABLE[resolve_offset_profile(profile)]
```

`collect_metadata`：

```python
def collect_metadata(root, profile=None):
    os_version, os_build = resolve_os_profile(profile)
    product, hardware = resolve_device_profile(profile)
    udid, serial = resolve_udid_serial(profile)
    device_name = resolve_device_name(profile)              # ← 第 38 轮
    return json.dumps({
        ...
        "device_name": device_name,                         # ← 第 38 轮（原 "iPhone"）
        ...
    }, ensure_ascii=False)
```

### 2.2 `PROTOCOL.md` §1.3

第 37 轮说明段之后新增：

```markdown
> 第 38 轮：`metadata` 的 `device_name` 也按同一 `--profile` 主版本取值（`resolve_device_name` →
> `DEVICE_NAME_TABLE`，与 `DEVICE_PROFILE_TABLE` 的 product 一一对应）：缺省 / `15` → `iPhone 12 Pro Max`；
> `16` → `iPhone 13 Pro`；`17` → `iPhone 14 Pro`；`18` → `iPhone 15`；`26` → `iPhone 15 Pro`；
> 11–14 各一条（见 `DEVICE_NAME_TABLE`）；未知主版本同 `offsets` 表回落 `15` 档。
> 9 档机型名互不重复；原恒定值 `"iPhone"` 已移除。
```

---

## 三、测试改动

### 3.1 `tests/test_1337_simulator.py`（+34 行，表驱动 10 条 + 端到端 1 条）

插在 `profile.meta_ud15` 之后（`# ---- 第 38 轮：metadata 的 device_name 也跟着 --profile 的主版本走 ----`）：

| 断言 | 校验内容 |
|---|---|
| `profile.dn15` | `None` / `"15.4.1"` → `"iPhone 12 Pro Max"` |
| `profile.dn17` | `"17.4"` / `"iOS 17"` → `"iPhone 14 Pro"` |
| `profile.dn18` | `"18.2"` → `"iPhone 15"` |
| `profile.dn26` | `"26"` / `"26.1"` → `"iPhone 15 Pro"` |
| `profile.dn_unknown` | `"99.1"` / `""` → 回落 `"iPhone 12 Pro Max"` |
| `profile.dn_table` | `len == 9`，键集 `== set(OS_VERSION_TABLE) == set(DEVICE_PROFILE_TABLE)` |
| `profile.dn_all_shape` | 每项 `startswith("iPhone ")`、长 5–20、无首尾空白 |
| `profile.dn_all_unique` | 9 个机型名互不重复 |
| `profile.meta_dn17` | `collect_metadata(root, "17.4")` 的 `device_name` 为 `"iPhone 14 Pro"` |
| `profile.meta_dn15` | `collect_metadata(root)` 的 `device_name` 为 `"iPhone 12 Pro Max"` |
| `profile17.device_name` | 端到端 `serve --profile 17.4` 实例发 `metadata` → `device_name="iPhone 14 Pro"` |

### 3.2 `tests/test_status_offsets.py`（172 → **186 断言**，新增 3g 段 14 条）

```
# ---- 3g. 第 38 轮：metadata 的 device_name 跟着 --profile 走 ----
```
- `DEVICE_NAME_TABLE = {` 在 sim；三档代表性条目（`"15"` / `"17"` / `"26"`）字面存在；
- `def resolve_device_name(profile=None):`；`return DEVICE_NAME_TABLE[resolve_offset_profile(profile)]`（归一仍走 `resolve_offset_profile`）；
- `device_name = resolve_device_name(profile)` —— `collect_metadata` 走表；
- **反残留**：`'"device_name": "iPhone",'` 不再出现在 sim；
- `'"device_name": device_name,'` 存在；
- `DEVICE_NAME_TABLE` / `resolve_device_name` / `check("profile.dn17"` / `check("profile.dn_all_unique"` / `check("profile17.device_name"` 在 `test_1337_simulator.py`；
- PROTOCOL：`device_name` 与 `DEVICE_NAME_TABLE` 字样都在。

---

## 四、判读命令

```bash
# 1. 表驱动解析（不起进程）
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L; \
print(L.resolve_device_name(None), '|', L.resolve_device_name('17.4'), '|', L.resolve_device_name('iOS 26'))"
# → iPhone 12 Pro Max | iPhone 14 Pro | iPhone 15 Pro

# 2. 未知主版本 / 空串回落默认档
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L; \
print(L.resolve_device_name('99.1'), '|', L.resolve_device_name(''))"
# → iPhone 12 Pro Max | iPhone 12 Pro Max

# 3. 端到端（--profile 17.4 实例发 metadata）
python3 sim/linux_simulator.py serve --root .slb-scratch/simtest/ios --port 1337 --host 127.0.0.1 --profile 17.4 &
sleep 0.5; printf 'metadata\n' | nc 127.0.0.1 1337 | python3 -m json.tool | \
  grep -E '"device_name"|"product"|"hardware"|"os_version"|"udid"'
# → "device_name": "iPhone 14 Pro",
#   "product": "iPhone15,2",
#   "hardware": "D73AP",
#   "os_version": "17.4",
#   "udid": "00008110-0017A2B3C4D5E6FC",

# 4. 默认档（不带 --profile）
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L, json; \
m=json.loads(L.collect_metadata('.slb-scratch/simtest/ios')); print(m['device_name'], m['product'])"
# → iPhone 12 Pro Max iPhone13,4

# 5. 两个测试脚本
python3 tests/test_1337_simulator.py | tail -6
python3 tests/test_status_offsets.py | tail -2       # → checks=186 fails=0
```

判读依据：`profile17.device_name` 端到端断言 `device_name="iPhone 14 Pro"`；
`test_status_offsets` 出 `checks=186 fails=0`；反残留断言确认 `'"device_name": "iPhone",'` 已不在 `collect_metadata`。

---

## 五、全量回归（15/15 全绿）

| 测试脚本 | 结果 |
|---|---|
| `tests/test_1337_simulator.py` | PASS（含新增 `profile.dn*` 10 条 + `profile17.device_name`） |
| `tests/test_admin_api_parity.py` | 146/146 |
| `tests/test_docs_build_protocol.py` | 78 |
| `tests/test_docs_consistency.py` | 69 |
| `tests/test_globals_behavior.py` | 98（C++ 251） |
| `tests/test_kernel_struct_accessor.py` | 181（C++ 198） |
| `tests/test_keychain_parser.py` | OK |
| `tests/test_sample_offsets.py` | 118（C++ 293） |
| `tests/test_sample_struct_groups.py` | 206（C++ 381） |
| `tests/test_sample_wiring.py` | 57（C++ 120） |
| `tests/test_securityd_path.py` | 80（C++ 135） |
| `tests/test_status_offsets.py` | C++ 51 + **186**（原 172，+14） |
| `tests/test_ucred_stealer_accessor.py` | 128（C++ 89） |
| `tests/test_version_coverage.py` | 20 |
| `tests/test_xpf_useroffset.py` | 68 |

---

## 六、踩坑

1. **默认档 `device_name` 不能留 `"iPhone"`**：若保留空泛值，9 档表就失去意义（第 34 轮同型坑）。
   默认档按 `product=iPhone13,4` 给 `"iPhone 12 Pro Max"`；这同时把 PROTOCOL 里「原恒定值 `"iPhone"` 已移除」落成事实。
2. **改 `device_name` 不会炸既有断言**：`grep device_name tests/` 上一轮为 0 命中，只有 sim 与 PROTOCOL 的契约句，
   所以默认档换值只影响新加的 `profile.meta_dn15`。改前先 grep 确认，不要凭感觉。
3. **`DEVICE_NAME_TABLE` 的缩进与注释**：断言 `'"15": "iPhone 12 Pro Max",   # 默认档'` 依赖「逗号 + 三个空格 + 注释」的原样文本，
   格式化时别把它改成制表符或改注释措辞。
4. **`dn_all_shape` 的 `strip() == v`**：防止某档写成 `"iPhone 14 Pro "`（尾部空格）——这类脏值在 JSON 里看不出来，
   但端到端对拍会挂。
5. **`check()` 只有 2 个位置参数**：同第 34 / 37 轮，别写三参。
6. **PROTOCOL 断言用裸串 `device_name`**：3g 段用 `"device_name" in proto`，不带反引号也能匹配（子串）。
   与 37 轮 `udid / serial` 不同——那里中间有空格被反引号切开才需要去反引号；单标识符不存在这个问题。
7. **四张表键集对齐**：`DEVICE_NAME_TABLE` / `UDID_SERIAL_TABLE` / `DEVICE_PROFILE_TABLE` / `OS_VERSION_TABLE`
   都是 9 键（11…26），断言里 `set(...) == set(OS_VERSION_TABLE)` 钉住，防止以后扩档只改一张。
8. **`device_name` 是「显示名」不是「型号标识」**：型号标识在 `product`（`iPhone15,2`），显示名在 `device_name`
   （`iPhone 14 Pro`），两者不要混用（第 34 轮已有 `product` 表，本轮只是按同一主版本补显示名）。

---

## 七、后续（下一轮候选）

1. **`AcqViewCntrlr` 两处重复赋值抽函数**：`RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块里
   `sampleOffsetHits` / `runtimeResolve` / `sampleGroupResolved` 赋值各出现 2 次（有 `count == 2` 对拍），
   可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`。
2. **`ReadSampleGroupU32` 与 `ReadSampleGroupU64` 共享骨架抽模板** `ReadSampleGroupImpl<T>`。
3. **`sim selftest` 加 udid / serial / device_name 自检条**：`selftest` 的 `add("metadata", ...)` 目前只校验
   `exploited` 与 `os_version` / `os_build` 一致性；可扩成六字段一致性（product / hardware / os_version /
   os_build / udid / serial / device_name 全对表）。
4. **`metadata` 的 `locale` / `timezone` 可选化**：当前恒 `zh_CN` / `Asia/Riyadh`，`--profile` 未联动（无需求，先记）。
5. **`device_name` 反查**：`resolve_offset_profile` 只认主版本；若要按 `device_name` 反查 profile 可加 `find_profile_by_device_name`。
6. **`profile17` 端到端只覆盖 17.4 一档**：可加 `--profile 26` 实例做第二档端到端（第 32 轮至今只有 17.4 起过 serve）。

---

## 八、改动文件

| 文件 | 变更 |
|---|---|
| `sim/linux_simulator.py` | +22 / −1（`DEVICE_NAME_TABLE` + `resolve_device_name`；`collect_metadata` 走表） |
| `tests/test_1337_simulator.py` | +34（表驱动 10 条 `profile.dn*` + `profile17.device_name` 端到端） |
| `tests/test_status_offsets.py` | +25（172 → **186 断言**；新增 3g 段 14 条） |
| `PROTOCOL.md` | +6（§1.3 补第 38 轮 device_name 说明） |
| `reports/round38_sim_devicename.md` | 新增（本文件） |
