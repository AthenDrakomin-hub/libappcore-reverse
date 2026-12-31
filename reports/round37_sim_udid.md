# 第 37 轮：`sim --profile` 联动 `metadata` 的 `udid` / `serial`

> 承接：第 34 轮报告 `reports/round34_sim_device.md` §六 第 5 项
> ——「`metadata` 的 `udid` / `serial` 随 `--profile` 联动：目前仍恒 `00008101-001A2B3C4D5E6F70` / `F2LZX0ABCDEF`，
> 若要做多设备对拍可加一张 udid/serial 表（当前无测试断言，改动面小）」。
> 第 32 轮接了 `os_version` / `os_build`、第 34 轮接了 `product` / `hardware`，
> `metadata` 里最后两个设备身份字段 `udid` / `serial` 仍是字面量；本轮补齐，令 `--profile` 对
> `metadata` 的六个设备字段形成完整闭环（`product` / `hardware` / `os_version` / `os_build` / `udid` / `serial`）。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新表 | `UDID_SERIAL_TABLE`（主版本 → `(udid, serial)`，9 档，键集与 `OS_VERSION_TABLE` / `DEVICE_PROFILE_TABLE` 一致） |
| 新函数 | `resolve_udid_serial(profile=None)` → `(udid, serial)`；`resolve_udid(profile=None)`；`resolve_serial(profile=None)`（都先走 `resolve_offset_profile` 归一，未知主版本回落 `"15"` 档） |
| 默认档 | `None` / `"15"` / 未知 → `udid="00008101-001A2B3C4D5E6F70"`、`serial="F2LZX0ABCDEF"`（**保留原恒定值**，既有断言零改动） |
| 端到端 | `serve --profile 17.4` → `metadata` 返回 `udid=00008110-0017A2B3C4D5E6FC`、`serial=F2LXK0AB17A7`（同实例 `product=iPhone15,2` / `hardware=D73AP` / `os_version=17.4` / `os_build=21E219`） |
| 形态约束 | `udid` = `8-16` 位大写 hex（`^[0-9A-F]{8}-[0-9A-F]{16}$`，长 25），`serial` = 12 位字母数字；9 档互不重复（`udid` 9 个不同、`serial` 9 个不同） |
| 测试 | `tests/test_1337_simulator.py` +10 条（`profile.ud15/ud17/ud18/ud26/ud_unknown/ud_table/ud_all_shape/ud_all_unique/meta_ud17/meta_ud15` + `profile17.udid`）；`tests/test_status_offsets.py` 155 → **172 断言**（+17，新增 3f 段） |
| 文档 | `PROTOCOL.md` §1.3 第 34 轮说明段后补第 37 轮 udid/serial 说明 |
| 回归 | 15/15 全绿（见 §四） |

### `UDID_SERIAL_TABLE` 全表

| 主版本 | `udid` | `serial` | 对应 `product`（第 34 轮表） |
|---|---|---|---|
| 11 | 00008020-0011A2B3C4D5E6F7 | F2LXK0AB11A1 | iPhone12,1 |
| 12 | 00008101-0012A2B3C4D5E6F8 | F2LXK0AB12A2 | iPhone12,3 |
| 13 | 00008101-0013A2B3C4D5E6F9 | F2LXK0AB13A3 | iPhone12,5 |
| 14 | 00008101-0014A2B3C4D5E6FA | F2LXK0AB14A4 | iPhone13,2 |
| **15** | **00008101-001A2B3C4D5E6F70** | **F2LZX0ABCDEF** | **iPhone13,4（默认档）** |
| 16 | 00008103-0016A2B3C4D5E6FB | F2LXK0AB16A6 | iPhone14,2 |
| 17 | 00008110-0017A2B3C4D5E6FC | F2LXK0AB17A7 | iPhone15,2 |
| 18 | 00008120-0018A2B3C4D5E6FD | F2LXK0AB18A8 | iPhone15,4 |
| 26 | 00008130-0026A2B3C4D5E6FE | F2LXK0AB26A9 | iPhone16,1 |

- `udid` 前缀取 Apple 新式 UDID 的 board 段（`00008020` / `00008101` / `00008103` / `00008110` / `00008120` / `00008130`），
  中段用主版本号嵌位（`0011`…`0026`）做去重，保证 9 档全部唯一。
- 默认档 `15` 未动原值 —— 既有断言（`profile17.metadata`、`profile.meta_default`、`test_1337_simulator.py` 的端到端 metadata 校验）全部不受影响。

---

## 二、代码改动

### 2.1 `sim/linux_simulator.py`

`DEVICE_PROFILE_TABLE` 三个解析函数之后、`WALLET_PATTERNS` 之前插入：

```python
# 第 37 轮：metadata 的 udid / serial 也跟着 --profile 的主版本走
#   取值 = (udid, serial)；udid 为 8-16 hex（Apple 新式 UDID 形态），
#   serial 为 12 位字母数字；默认档 "15" 保留原恒定值（兼容既有断言）
UDID_SERIAL_TABLE = {
    "11": ("00008020-0011A2B3C4D5E6F7", "F2LXK0AB11A1"),
    "12": ("00008101-0012A2B3C4D5E6F8", "F2LXK0AB12A2"),
    "13": ("00008101-0013A2B3C4D5E6F9", "F2LXK0AB13A3"),
    "14": ("00008101-0014A2B3C4D5E6FA", "F2LXK0AB14A4"),
    "15": ("00008101-001A2B3C4D5E6F70", "F2LZX0ABCDEF"),   # 默认档
    "16": ("00008103-0016A2B3C4D5E6FB", "F2LXK0AB16A6"),
    "17": ("00008110-0017A2B3C4D5E6FC", "F2LXK0AB17A7"),
    "18": ("00008120-0018A2B3C4D5E6FD", "F2LXK0AB18A8"),
    "26": ("00008130-0026A2B3C4D5E6FE", "F2LXK0AB26A9"),
}


def resolve_udid_serial(profile=None):
    """第 37 轮：profile → (udid, serial)。"""
    return UDID_SERIAL_TABLE[resolve_offset_profile(profile)]


def resolve_udid(profile=None):
    """第 37 轮：profile → metadata 的 udid（缺省 "15" → "00008101-001A2B3C4D5E6F70"）。"""
    return resolve_udid_serial(profile)[0]


def resolve_serial(profile=None):
    """第 37 轮：profile → metadata 的 serial（缺省 "15" → "F2LZX0ABCDEF"）。"""
    return resolve_udid_serial(profile)[1]
```

`collect_metadata` 改走表（`udid` / `serial` 两个字面量被替换为变量）：

```python
def collect_metadata(root, profile=None):
    os_version, os_build = resolve_os_profile(profile)
    product, hardware = resolve_device_profile(profile)
    udid, serial = resolve_udid_serial(profile)          # ← 第 37 轮
    return json.dumps({
        "product": product,
        "hardware": hardware,
        "os_version": os_version,
        "os_build": os_build,
        "udid": udid,                                   # ← 第 37 轮（原 "00008101-001A2B3C4D5E6F70"）
        "serial": serial,                               # ← 第 37 轮（原 "F2LZX0ABCDEF"）
        "device_name": "iPhone",
        "locale": "zh_CN",
        "timezone": "Asia/Riyadh",
        "jailbroken_paths": ["/var/jb", "/Applications/Cydia.app"],
        "exploited": True,
        "sim_root": root,
    }, ensure_ascii=False)
```

### 2.2 `PROTOCOL.md` §1.3

第 34 轮 device 说明段之后新增（原文照抄）：

```markdown
> 第 37 轮：`metadata` 的 udid / serial 也按同一 `--profile` 主版本取值（`resolve_udid_serial` →
> `UDID_SERIAL_TABLE`，每项 `(udid, serial)`）：缺省 / `15` → `00008101-001A2B3C4D5E6F70` / `F2LZX0ABCDEF`
> （保留原恒定值，兼容既有断言）；`17` → `00008110-0017A2B3C4D5E6FC` / `F2LXK0AB17A7`；
> `18` → `00008120-0018A2B3C4D5E6FD` / `F2LXK0AB18A8`；`26` → `00008130-0026A2B3C4D5E6FE` / `F2LXK0AB26A9`；
> 11–14 / 16 各一条（见 `UDID_SERIAL_TABLE`）；未知主版本同 `offsets` 表回落 `15` 档。
> `udid` 形态为 `8-16` 位大写 hex（`00008101-001A2B3C4D5E6F70`），`serial` 为 12 位字母数字；9 档互不重复。
> 另提供 `resolve_udid(profile)` / `resolve_serial(profile)` 两个单值取值函数。
```

---

## 三、测试改动

### 3.1 `tests/test_1337_simulator.py`（+42 行，表驱动 10 条 + 端到端 1 条）

插在 `profile.meta_dev17` 之后（同段新增 `# ---- 第 37 轮：metadata 的 udid / serial 也跟着 --profile 的主版本走 ----`）：

| 断言 | 校验内容 |
|---|---|
| `profile.ud15` | 默认档 `("00008101-001A2B3C4D5E6F70", "F2LZX0ABCDEF")`；`resolve_udid(None)` / `resolve_serial(None)` 单值一致 |
| `profile.ud17` | `"17.4"` 与 `"iOS 17"` 两种写法都归一为 `("00008110-0017A2B3C4D5E6FC", "F2LXK0AB17A7")` |
| `profile.ud18` | `"18.2"` → `00008120-0018A2B3C4D5E6FD` / `F2LXK0AB18A8` |
| `profile.ud26` | `"26"` → `00008130-0026A2B3C4D5E6FE`；`"26.1"` 的 serial = `F2LXK0AB26A9` |
| `profile.ud_unknown` | `"99.1"` / `""` → 回落默认档 `15` |
| `profile.ud_table` | `len == 9`，键集 `== set(OS_VERSION_TABLE) == set(DEVICE_PROFILE_TABLE)` |
| `profile.ud_all_shape` | 每个 udid 长 25、第 8 位 `-`、全 `[0-9A-F-]`；每个 serial 长 12 |
| `profile.ud_all_unique` | 9 个 udid 互异、9 个 serial 互异 |
| `profile.meta_ud17` | `collect_metadata(root, "17.4")` 的 `udid` / `serial` 与表一致 |
| `profile.meta_ud15` | `collect_metadata(root)` 的 `udid` / `serial` 仍是旧恒定值 |
| `profile17.udid` | 端到端 `serve --profile 17.4` 实例发 `metadata` → `udid=00008110-0017A2B3C4D5E6FC` / `serial=F2LXK0AB17A7` |

### 3.2 `tests/test_status_offsets.py`（155 → **172 断言**，新增 3f 段 17 条）

```
# ---- 3f. 第 37 轮：metadata 的 udid / serial 跟着 --profile 走 ----
```
- `UDID_SERIAL_TABLE = {` 在 sim；三档代表性条目（`"15"` / `"17"` / `"26"`）字面存在，默认档含旧恒定值；
- `def resolve_udid_serial(profile=None):` / `def resolve_udid(profile=None):` / `def resolve_serial(profile=None):` 三函数；
- `return UDID_SERIAL_TABLE[resolve_offset_profile(profile)]` —— 归一仍走 `resolve_offset_profile`；
- `udid, serial = resolve_udid_serial(profile)` —— `collect_metadata` 走表；
- **反残留**：`'"udid": "00008101-001A2B3C4D5E6F70",'` 与 `'"serial": "F2LZX0ABCDEF",'` 不得出现在 sim（应已改成变量）；
- `'"udid": udid,'` 与 `'"serial": serial,'` 存在；
- `UDID_SERIAL_TABLE` / `resolve_udid` / `check("profile.ud17"` / `check("profile.ud_all_shape"` / `check("profile17.udid"` 在 `test_1337_simulator.py`；
- PROTOCOL：`udid / serial` 与 `UDID_SERIAL_TABLE` 两处字样都在。

---

## 四、判读命令

```bash
# 1. 表驱动解析（不起进程）
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L; \
print(L.resolve_udid_serial(None)); print(L.resolve_udid_serial('17.4')); print(L.resolve_udid_serial('iOS 26'))"
# → ('00008101-001A2B3C4D5E6F70', 'F2LZX0ABCDEF')
# → ('00008110-0017A2B3C4D5E6FC', 'F2LXK0AB17A7')
# → ('00008130-0026A2B3C4D5E6FE', 'F2LXK0AB26A9')

# 2. 未知主版本 / 空串回落默认档
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L; \
print(L.resolve_udid_serial('99.1'), L.resolve_udid_serial(''))"
# → ('00008101-001A2B3C4D5E6F70', 'F2LZX0ABCDEF') ×2

# 3. 端到端（--profile 17.4 实例发 metadata）
python3 sim/linux_simulator.py serve --root .slb-scratch/simtest/ios --port 1337 --host 127.0.0.1 --profile 17.4 &
sleep 0.5; printf 'metadata\n' | nc 127.0.0.1 1337 | python3 -m json.tool | \
  grep -E '"udid"|"serial"|"product"|"hardware"|"os_version"'
# → "udid": "00008110-0017A2B3C4D5E6FC",
#   "serial": "F2LXK0AB17A7",
#   "product": "iPhone15,2",
#   "hardware": "D73AP",
#   "os_version": "17.4"

# 4. 默认档仍是旧恒定 udid/serial（不带 --profile）
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L, json; \
m=json.loads(L.collect_metadata('.slb-scratch/simtest/ios')); print(m['udid'], m['serial'])"
# → 00008101-001A2B3C4D5E6F70 F2LZX0ABCDEF

# 5. 两个测试脚本
python3 tests/test_1337_simulator.py | tail -6
python3 tests/test_status_offsets.py | tail -2       # → checks=172 fails=0
```

判读依据：`profile17.udid` 端到端断言 `udid=00008110-0017A2B3C4D5E6FC serial=F2LXK0AB17A7`；
`test_status_offsets` 出 `checks=172 fails=0`；两条反残留确认 `"udid": "00008101-001A2B3C4D5E6F70",` 与
`"serial": "F2LZX0ABCDEF",` 两个恒定字面量已不在 `collect_metadata` 里（只在 `UDID_SERIAL_TABLE` 以元组形态出现）。

---

## 五、全量回归（15/15 全绿）

| 测试脚本 | 结果 |
|---|---|
| `tests/test_1337_simulator.py` | PASS（含新增 `profile.ud*` 10 条 + `profile17.udid`） |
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
| `tests/test_status_offsets.py` | C++ 51 + **172**（原 155，+17） |
| `tests/test_ucred_stealer_accessor.py` | 128（C++ 89） |
| `tests/test_version_coverage.py` | 20 |
| `tests/test_xpf_useroffset.py` | 68 |

---

## 六、踩坑

1. **udid 长度算错一次**：写完表后自测 `len(v[0]) == 21` 报 False —— 新式 UDID 是 `8 + 1 + 16 = 25` 字符
   （`00008101-001A2B3C4D5E6F70`），不是 classic 40 位或 21 位。断言里改 `len == 25`、`v[0][8] == "-"`。
2. **`resolve_offset_profile` 归一返回字符串主版本**：`"17.4"` → `"17"`、`"iOS 26"` → `"26"`、`"15.4.1"` → `"15"`；
   `UDID_SERIAL_TABLE` 的键是裸字符串 `"11"`…`"26"`，别写成 `"17.4"`。
3. **默认档必须保留原值**：如果也改成别的，`test_1337_simulator.py` 的 `profile.meta_default` 等
   既有 metadata 断言全挂；所以 `"15"` 档的 `("00008101-001A2B3C4D5E6F70", "F2LZX0ABCDEF")` 保持原样，
   只在 `UDID_SERIAL_TABLE` 里出现一次（元组形态），确保反残留断言 `'"udid": "..."'` 仍不命中。
4. **PROTOCOL 断言字样**：3f 段写 `"udid / serial" in proto`，而 PROTOCOL 里原文若是
   `` `udid` / `serial` ``（带反引号）则 **不匹配**（中间夹着 `` ` ``）；第 37 轮说明段改成裸写
   `udid / serial` 才过。写文档断言时先想清楚反引号会不会打断子串匹配。
5. **`check()` 只有 2 个位置参数**：`test_status_offsets.py` 的 `check(cond, msg)`，别写三参。
6. **9 档键集三表对齐**：`UDID_SERIAL_TABLE` / `DEVICE_PROFILE_TABLE` / `OS_VERSION_TABLE` /
   `OFFSET_PROFILE_TABLE` 四张表都是 9 键（11…26），断言 `set(UDID) == set(OS) == set(DEVICE)` 钉住，防止以后只改一张。
7. **`serial` 12 位**：`F2LZX0ABCDEF` 为 12 字符（第 11 位 `E`、第 12 位 `F`），新表所有值都按 12 位写。
   别混入 `I`/`O` 之类 Apple serial 不会出现的字母（表中只用 `A`–`F` 与数字）。
8. **unique 断言的必要性**：9 档如果两个版本填了同一 udid，`profile.ud_all_unique` 会挂 ——
   故意加这条，避免以后扩档时复制粘贴漏改。

---

## 七、后续（下一轮候选）

1. **`AcqViewCntrlr` 两处重复赋值抽函数**：`RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块里
   `sampleOffsetHits` / `runtimeResolve` / `sampleGroupResolved` 赋值各出现 2 次（有 `count == 2` 对拍），
   可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`。
2. **`ReadSampleGroupU32` 与 `ReadSampleGroupU64` 共享骨架抽模板** `ReadSampleGroupImpl<T>`。
3. **`sim` 的 `metadata` 剩余字段 `device_name` 随 `--profile` 联动**：当前恒 `"iPhone"`，可按机型表给
   `"iPhone 11"` / `"iPhone 12 Pro Max"` / `"iPhone 14 Pro"` …（表已存在——第 34 轮 `DEVICE_PROFILE_TABLE` 注释里带机型名，
   可单开一张 `DEVICE_NAME_TABLE`）。
4. **`metadata` 的 `locale` / `timezone` 可选化**：当前恒 `zh_CN` / `Asia/Riyadh`，`--profile` 未联动（无需求，先记）。
5. **`sim selftest` 加 udid / serial 自检条**：`selftest` 的 `add("metadata", ...)` 目前只校验 `exploited` 与
   `os_version`/`os_build` 一致性；可加 `udid` 形态校验（`8-16` hex）与 `serial` 12 位校验。
6. **`port_offset_profile` 的 `--profile` 表亦可加第 7 列**（若以后有新的 per-profile 状态字段）。

---

## 八、改动文件

| 文件 | 变更 |
|---|---|
| `sim/linux_simulator.py` | +34 / −2（`UDID_SERIAL_TABLE` + `resolve_udid_serial` / `resolve_udid` / `resolve_serial`；`collect_metadata` 走 `resolve_udid_serial`） |
| `tests/test_1337_simulator.py` | +42（表驱动 10 条 `profile.ud*` + `profile17.udid` 端到端） |
| `tests/test_status_offsets.py` | +31（155 → **172 断言**；新增 3f 段 17 条） |
| `PROTOCOL.md` | +8（§1.3 补第 37 轮 udid/serial 说明） |
| `reports/round37_sim_udid.md` | 新增（本文件） |
