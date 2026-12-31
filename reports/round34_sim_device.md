# 第 34 轮：`sim --profile` 联动 `metadata` 的 `product` / `hardware`

> 承接：第 33 轮报告 `reports/round33_ucred_label.md` §六 第 4 项
> ——「`sim` 的 `metadata` 其余字段随 `--profile` 联动：`product` 与 `hardware` 现在仍是写死的
> `iPhone13,4` / `D74AP`（第 32 轮只做了 `os_version` / `os_build`）」。
> 第 32 轮把 `metadata` 的 `os_version` / `os_build` 接到主版本表上，机型两个字段仍是常量；
> 本轮把 `product` / `hardware` 也接到同一 `--profile` 主版本表，并顺带校正默认档的
> `hardware`（原 `D74AP` 属 `iPhone15,3`，与 `iPhone13,4` 不匹配）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新表 | `DEVICE_PROFILE_TABLE`（主版本 → `(product, hardware)`，9 档，键集与 `OS_VERSION_TABLE` 一致） |
| 新函数 | `resolve_device_profile(profile=None)` → `(product, hardware)`；`resolve_product(profile=None)`；`resolve_hardware(profile=None)`（都先走 `resolve_offset_profile` 归一，未知主版本回落 `"15"` 档） |
| 默认档 | `None` / `"15"` / 未知 → `product="iPhone13,4"`、`hardware="D54pAP"`（**校正**：原 `D74AP` 属 `iPhone15,3` iPhone 14 Pro Max） |
| 端到端 | `serve --profile 17.4` → `metadata` 返回 `product=iPhone15,2`、`hardware=D73AP`（同实例 `os_version=17.4` / `os_build=21E219`） |
| 数据来源 | `hardware` 取 `https://api.appledb.dev/device/<product>.json` 的 `board[0]`；9 个 product 全部在 `VersionSupport.cpp` `kSupportedDevices`（45 机型）范围内 |
| 测试 | `tests/test_1337_simulator.py` +9 条（`profile.dev15/dev17/dev18/dev26/dev_unknown/dev_table/dev_all_products/meta_dev17` + `profile17.device`）；`tests/test_status_offsets.py` 117 → **133 断言**（+16） |
| 文档 | `PROTOCOL.md` §1.3 第 32 轮说明段后补第 34 轮 device 说明（含校正备注） |
| 回归 | 15/15 全绿（见 §四） |

### `DEVICE_PROFILE_TABLE` 全表（`hardware` = api.appledb.dev `board[0]`）

| 主版本 | `product` | `hardware` | 机型名（api.appledb.dev） |
|---|---|---|---|
| 11 | iPhone12,1 | N104AP | iPhone 11 |
| 12 | iPhone12,3 | D421AP | iPhone 11 Pro |
| 13 | iPhone12,5 | D431AP | iPhone 11 Pro Max |
| 14 | iPhone13,2 | D53gAP | iPhone 12 |
| **15** | **iPhone13,4** | **D54pAP** | **iPhone 12 Pro Max（默认档）** |
| 16 | iPhone14,2 | D63AP | iPhone 13 Pro |
| 17 | iPhone15,2 | D73AP | iPhone 14 Pro |
| 18 | iPhone15,4 | D37AP | iPhone 15 |
| 26 | iPhone16,1 | D83AP | iPhone 15 Pro |

---

## 二、改动明细

### 2.1 `sim/linux_simulator.py`（+34 / −2）

常量区接在 `resolve_os_build` 之后：

```python
# 第 34 轮：metadata 的 product / hardware 也跟着 --profile 的主版本走
#   取值 = (product, hardware)；hardware 取 api.appledb.dev 的 board 值（首项）
#   设备都在 VersionSupport.cpp kSupportedDevices 的 45 个机型范围内
DEVICE_PROFILE_TABLE = {
    "11": ("iPhone12,1", "N104AP"),   # iPhone 11
    "12": ("iPhone12,3", "D421AP"),   # iPhone 11 Pro
    "13": ("iPhone12,5", "D431AP"),   # iPhone 11 Pro Max
    "14": ("iPhone13,2", "D53gAP"),   # iPhone 12
    "15": ("iPhone13,4", "D54pAP"),   # iPhone 12 Pro Max（默认档）
    "16": ("iPhone14,2", "D63AP"),    # iPhone 13 Pro
    "17": ("iPhone15,2", "D73AP"),    # iPhone 14 Pro
    "18": ("iPhone15,4", "D37AP"),    # iPhone 15
    "26": ("iPhone16,1", "D83AP"),    # iPhone 15 Pro
}


def resolve_device_profile(profile=None):
    """第 34 轮：profile → (product, hardware)。"""
    return DEVICE_PROFILE_TABLE[resolve_offset_profile(profile)]


def resolve_product(profile=None):
    """第 34 轮：profile → metadata 的 product（缺省 "15" → "iPhone13,4"）。"""
    return resolve_device_profile(profile)[0]


def resolve_hardware(profile=None):
    """第 34 轮：profile → metadata 的 hardware（缺省 "15" → "D54pAP"）。"""
    return resolve_device_profile(profile)[1]
```

`collect_metadata` 改成走表：

```python
def collect_metadata(root, profile=None):
    os_version, os_build = resolve_os_profile(profile)
    product, hardware = resolve_device_profile(profile)
    return json.dumps({
        "product": product,
        "hardware": hardware,
        "os_version": os_version,
        "os_build": os_build,
        ...
```

### 2.2 `tests/test_1337_simulator.py`（+28）

表驱动（接在第 32 轮 `profile.meta_17` 之后，新增 8 条）：

```python
        # ---- 第 34 轮：metadata 的 product / hardware 也跟着 --profile 的主版本走 ----
        check("profile.dev15", _L.resolve_device_profile(None) == ("iPhone13,4", "D54pAP")
              and _L.resolve_product(None) == "iPhone13,4"
              and _L.resolve_hardware(None) == "D54pAP", ...)
        check("profile.dev17", _L.resolve_device_profile("17.4") == ("iPhone15,2", "D73AP")
              and _L.resolve_device_profile("iOS 17") == ("iPhone15,2", "D73AP"), ...)
        check("profile.dev18", _L.resolve_device_profile("18.2") == ("iPhone15,4", "D37AP"), ...)
        check("profile.dev26", _L.resolve_device_profile("26") == ("iPhone16,1", "D83AP"), ...)
        check("profile.dev_unknown", _L.resolve_device_profile("99.1") == ("iPhone13,4", "D54pAP"), ...)
        check("profile.dev_table", len(_L.DEVICE_PROFILE_TABLE) == 9
              and set(_L.DEVICE_PROFILE_TABLE) == set(_L.OS_VERSION_TABLE), ...)
        check("profile.dev_all_products", all(
            v[0].startswith("iPhone") and v[1].endswith("AP")
            for v in _L.DEVICE_PROFILE_TABLE.values()), ...)
        check("profile.meta_dev17", json.loads(_L.collect_metadata(root, "17.4")).get("product") == "iPhone15,2"
              and json.loads(_L.collect_metadata(root, "17.4")).get("hardware") == "D73AP", ...)
```

端到端 `--profile 17.4` 实例补 1 条（`profile17.metadata` 之后）：

```python
                check("profile17.device", m2.get("product") == "iPhone15,2"
                      and m2.get("hardware") == "D73AP",
                      "product=%s hardware=%s" % (m2.get("product"), m2.get("hardware")))
```

### 2.3 `tests/test_status_offsets.py`（+26；117 → **133 断言**）

新增 `3d` 段（12 条 sim 文本 / 反残留守卫）+ PROTOCOL 2 条 + simtest 2 条：

```python
    check("DEVICE_PROFILE_TABLE = {" in sim, ...)
    check('"15": ("iPhone13,4", "D54pAP"),' in sim, ...)
    check('"17": ("iPhone15,2", "D73AP"),' in sim, ...)
    check('"26": ("iPhone16,1", "D83AP"),' in sim, ...)
    check("def resolve_device_profile(profile=None):" in sim, ...)
    check("def resolve_product(profile=None):" in sim, ...)
    check("def resolve_hardware(profile=None):" in sim, ...)
    check("return DEVICE_PROFILE_TABLE[resolve_offset_profile(profile)]" in sim, ...)
    check("product, hardware = resolve_device_profile(profile)" in sim, ...)
    check('"product": "iPhone13,4",' not in sim, ...)     # 反残留恒字面量
    check('"hardware": "D74AP",' not in sim, ...)         # 反残留（D74AP 属 iPhone15,3）
    check('"15": ("iPhone13,4", "D54pAP"),' in sim, ...)
    ...
    check("D54pAP" in proto and "iPhone15,2" in proto, ...)
    check('check("profile.dev17"' in simtest, ...)
    check('check("profile17.device"' in simtest, ...)
```

### 2.4 `PROTOCOL.md`（+6）

在 §1.3 第 32 轮 `os_version` 说明段后补：

```markdown
> 第 34 轮：`metadata` 的 `product` / `hardware` 也按同一 `--profile` 主版本取值（`resolve_device_profile` →
> `DEVICE_PROFILE_TABLE`，hardware 取 api.appledb.dev 的 board 首项）：缺省 / `15` → `iPhone13,4` / `D54pAP`；
> `16` → `iPhone14,2` / `D63AP`；`17` → `iPhone15,2` / `D73AP`；`18` → `iPhone15,4` / `D37AP`；
> `26` → `iPhone16,1` / `D83AP`；11–14 各一条（见 `DEVICE_PROFILE_TABLE`）；未知主版本同 `offsets` 表回落 `15` 档。
> 注：默认档 `hardware` 原为 `D74AP`（api.appledb.dev 显示属 `iPhone15,3` iPhone 14 Pro Max），本轮按 iPhone13,4 的 board 校正为 `D54pAP`。
```

---

## 三、判读命令

```bash
# 1. 表驱动解析（不起进程）
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L; \
print(L.resolve_device_profile(None), L.resolve_device_profile('17.4'), L.resolve_device_profile('iOS 26'))"
# → ('iPhone13,4', 'D54pAP') ('iPhone15,2', 'D73AP') ('iPhone16,1', 'D83AP')

# 2. 端到端（--profile 17.4 实例发 metadata）
python3 sim/linux_simulator.py serve --root .slb-scratch/simtest/ios --port 1337 --host 127.0.0.1 --profile 17.4 &
sleep 0.5; printf 'metadata\n' | nc 127.0.0.1 1337 | python3 -m json.tool | \
  grep -E '"product"|"hardware"|"os_version"|"os_build"'
# → "product": "iPhone15,2",  "hardware": "D73AP",  "os_version": "17.4",  "os_build": "21E219"

# 3. 默认档仍然是 iPhone13,4 / D54pAP（不带 --profile）
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L, json; \
m=json.loads(L.collect_metadata('.slb-scratch/simtest/ios')); print(m['product'], m['hardware'], m['os_version'])"
# → iPhone13,4 D54pAP 15.4.1

# 4. 两个测试脚本
python3 tests/test_1337_simulator.py | tail -6
python3 tests/test_status_offsets.py | tail -2       # → checks=133 fails=0
```

判读依据：`profile17.device` 端到端断言 `product=iPhone15,2 hardware=D73AP`；
`test_status_offsets` 出 `checks=133 fails=0`；两条反残留确认 `"product": "iPhone13,4",` 与
`"hardware": "D74AP",` 两个恒定字面量已不存在。

---

## 四、全量回归（15/15 全绿）

| 测试脚本 | 结果 |
|---|---|
| `tests/test_1337_simulator.py` | PASS（含新增 `profile.dev*` 8 条 + `profile17.device`） |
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
| `tests/test_status_offsets.py` | C++ 40 + **133**（原 117，+16） |
| `tests/test_ucred_stealer_accessor.py` | 72→ C++ 75 + 118 |
| `tests/test_version_coverage.py` | 20 |
| `tests/test_xpf_useroffset.py` | 68 |

---

## 五、踩坑

1. **默认档 `hardware` 的 `D74AP` 与 `iPhone13,4` 不匹配**：api.appledb.dev 查 `iPhone15,3.json` → `board: ["D74AP"]`
   （iPhone 14 Pro Max）；`iPhone13,4.json` → `board: ["D54pAP"]`。本轮按 `collect_metadata` 的 `product` 校正为 `D54pAP`，
   并在 PROTOCOL 里写明校正原因（否则以后有人看 `D74AP` 困惑）。
2. **`hardware` 取 board 首项，别去 `p`**：board 值形如 `D54pAP`（带小写 p），样本原写 `D74AP` 没带 p。
   以 api.appledb.dev 原值为准（不改写），否则对不上数据源。
3. **`DEVICE_PROFILE_TABLE` 的键集要跟 `OS_VERSION_TABLE` 一致**：`check("profile.dev_table", ... set(DEVICE) == set(OS))` 钉住，
   免得两表 9 档对不上（`resolve_offset_profile` 的 `OFFSET_PROFILE_TABLE` 也是同样 9 键）。
4. **`check()` 的 Python 签名**：`test_status_offsets.py` 的 `check(cond, msg)` 只有两个参数；
   本轮第一次写时手误写成 `check("iPhone13,4", "D54pAP" in sim or ..., msg)` → `TypeError: check() takes 2 positional arguments but 3 were given`；
   改成单条件表达式后过。写多条件断言时把 `or/and` 包在一个布尔表达式里，不要传两个位置参数。
5. **`"product": "iPhone13,4",` 的 `not in sim` 反残留**：改成走表后，`collect_metadata` 里只剩 `"product": product,`，
   所以 `"product": "iPhone13,4",` 与 `"hardware": "D74AP",` 两个字面量必须被 `not in sim` 锁住（第 28 / 32 轮同样的坑）。
6. **`profile.dev_all_products` 用的是 `endswith("AP")`**：9 个 board 值都以 `AP` 结尾（`N104AP` / `D421AP` / … / `D83AP`），
   但如果以后加 iPad 机型（board 也可能是 `J…AP`），这个断言仍成立，不用改。

---

## 六、后续（下一轮候选）

1. **`AcqViewCntrlr` 两处重复赋值抽函数**：`RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块里
   `sampleOffsetHits` / `runtimeResolve` 赋值各出现 2 次（`test_status_offsets.py` 有 `count == 2` 对拍），
   可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`。
2. **`SampleGroupResolved` 进 `status`**：`samplegroups=<组数>/27` 段（需同步 `PROTOCOL.md` §1.3 + sim 的 `offset_status_line` +
   `test_1337_simulator.py` 的 status 断言）。
3. **`ReadSampleGroupU32` 与 `ReadSampleGroupU64` 的共享骨架**：可抽模板 `ReadSampleGroupImpl<T>`。
4. **`KernelUcredStealer::Steal` 挂 `PatchLabel` 选项**：第 33 轮的 label 三入口目前是外部显式调用（未进 `Steal` 流程），
   可加 `bool patch_label_` 开关（默认关），开时 `PatchLabel(…, 0, 0)` 清标签。
5. **`metadata` 的 `udid` / `serial` 随 `--profile` 联动**：目前仍恒 `00008101-001A2B3C4D5E6F70` / `F2LZX0ABCDEF`，
   若要做多设备对拍可加一张 udid/serial 表（当前无测试断言，改动面小）。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `sim/linux_simulator.py` | +34 / −2（`DEVICE_PROFILE_TABLE` + 3 个解析函数；`collect_metadata` 走 `resolve_device_profile`） |
| `tests/test_1337_simulator.py` | +28（表驱动 8 条 `profile.dev*` + `profile17.device` 端到端） |
| `tests/test_status_offsets.py` | +26（117 → **133 断言**；sim 文本 12 条 + PROTOCOL 2 条 + simtest 2 条） |
| `PROTOCOL.md` | +6（§1.3 补第 34 轮 device 说明 + 校正备注） |
| `reports/round34_sim_device.md` | 新增（本文件） |
