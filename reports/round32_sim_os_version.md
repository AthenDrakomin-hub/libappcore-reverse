# 第 32 轮：`sim --profile` 联动 `metadata` 的 `os_version` / `os_build`

> 承接：第 31 轮报告 `reports/round31_group_u32.md` §六 第 1 项
> ——「`sim --profile` 联动 `metadata` 的 `os_version`（`sim/linux_simulator.py:424` 恒 `"15.4.1"`）：
> 第 28 轮已按主版本切三段取值，可让 `--profile 17.4` → `os_version=17.4`」。
> 第 28 轮给 `status` / `version` 装上了 `--profile` 三段取值，但 `metadata` 命令返回的
> 设备元数据仍是写死的 iOS 15.4.1；本轮把 `os_version` / `os_build` 也接到同一张主版本表上，
> 三条取数路径（`metadata` 命令 / `upload` 里的 metadata 采集 / `selftest`）全部透传 `profile`。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新表 | `OS_VERSION_TABLE`（主版本 → `(os_version, os_build)`，9 档：11/12/13/14/15/16/17/18/26） |
| 新函数 | `resolve_os_profile(profile=None)` → `(version, build)`；`resolve_os_version(profile=None)`；`resolve_os_build(profile=None)`（都先走 `resolve_offset_profile` 归一，未知主版本回落 `"15"` 档） |
| 默认档 | `None` / `"15"` / `"15.4.1"` / 未知 → `os_version="15.4.1"`、`os_build="19E258"`（保住 `tests/test_1337_simulator.py:122` 的既有断言） |
| 端到端 | `serve --profile 17.4` → `metadata` 返回 `os_version=17.4`、`os_build=21E219`；同时 `status`/`version` 仍为 `offsets=0/19 sample=0/80 runtime=1` |
| 形参变更 | `collect_metadata(root, profile=None)`；`do_upload(root, upload_base, type_, profile=None)`；`selftest` 里的 metadata 检查带 `os_version`/`os_build` 一致性 |
| 三类透传点 | `_handle` 的 `metadata` 命令（`self.profile`）、`_handle` 的 `upload` 命令（`self.profile`）、`selftest`（形参 `profile`） |
| 文档 | `PROTOCOL.md` §1.3 `--profile` 说明段下补第 32 轮取值说明（含 4 个示例档 + 回落规则 + metadata 字段契约不变） |
| 测试 | `tests/test_1337_simulator.py` +18 条（表驱动 8 条 `profile.os*` + `profile17.metadata`）；`tests/test_status_offsets.py` 95 → **117 断言**（+22：sim 文本 19 条 + PROTOCOL 1 条 + simtest 2 条） |
| 回归 | 15/15 全绿（见 §四） |

### `OS_VERSION_TABLE` 全表

| 主版本 | `os_version` | `os_build` | 与 `offset` 档位的关系 |
|---|---|---|---|
| 11 | 11.4.1 | 15E302 | 硬编码表（`offsets=19/19 runtime=0`） |
| 12 | 12.5.7 | 16H81 | 硬编码表 |
| 13 | 13.7 | 17H35 | 硬编码表 |
| 14 | 14.8.1 | 18B121 | 硬编码表 |
| **15** | **15.4.1** | **19E258** | **默认档**（`DEFAULT_OFFSET_PROFILE = "15"`） |
| 16 | 16.7.10 | 20H350 | 硬编码表 |
| 17 | 17.4 | 21E219 | `OffsetProviderRuntimeXpf` 占位表（`offsets=0/19 runtime=1`） |
| 18 | 18.2 | 22C152 | 同上 |
| 26 | 26.0 | 23A344 | 同上 |

---

## 二、改动明细

### 2.1 `sim/linux_simulator.py`（+46 / −10）

常量区（`offset_status_line` 之后）：

```python
# 第 32 轮：metadata 的 os_version / os_build 跟着 --profile 的主版本走
#   取值 = (os_version, os_build)；主版本未命中 → resolve_offset_profile 落 "15"（同 offsets 表的默认档）
OS_VERSION_TABLE = {
    "11": ("11.4.1", "15E302"),
    "12": ("12.5.7", "16H81"),
    "13": ("13.7", "17H35"),
    "14": ("14.8.1", "18B121"),
    "15": ("15.4.1", "19E258"),
    "16": ("16.7.10", "20H350"),
    "17": ("17.4", "21E219"),
    "18": ("18.2", "22C152"),
    "26": ("26.0", "23A344"),
}


def resolve_os_profile(profile=None):
    """第 32 轮：profile（如 "17.4" / "iOS 18.2" / "26"）→ (os_version, os_build)。"""
    return OS_VERSION_TABLE[resolve_offset_profile(profile)]


def resolve_os_version(profile=None):
    """第 32 轮：profile → metadata 的 os_version 串（缺省 "15" → "15.4.1"）。"""
    return resolve_os_profile(profile)[0]


def resolve_os_build(profile=None):
    """第 32 轮：profile → metadata 的 os_build 串（缺省 "15" → "19E258"）。"""
    return resolve_os_profile(profile)[1]
```

`collect_metadata`：

```python
def collect_metadata(root, profile=None):
    os_version, os_build = resolve_os_profile(profile)
    return json.dumps({
        "product": "iPhone13,4",
        "hardware": "D74AP",
        "os_version": os_version,
        "os_build": os_build,
        ...  # 其余 10 个字段原样不动
```

`do_upload` 签名 + metadata 采集透传：

```python
def do_upload(root, upload_base, type_, profile=None):
    ...
    if not type_ or type_ == "metadata":
        send("metadata", "metadata.json", collect_metadata(root, profile))
```

`SimServer._handle` 两处（`metadata` 命令 / `upload` 命令）：

```python
            elif cmd == "metadata":
                conn.sendall(collect_metadata(self.root, self.profile).encode())
...
            elif cmd == "upload":
                type_ = self._readline(conn, 2.0) or ""
                conn.sendall(json.dumps(do_upload(self.root, self.upload_base, type_,
                                                         self.profile),
                                        ensure_ascii=False).encode())
```

`selftest` 的 metadata 检查 + upload 透传：

```python
    meta = collect_metadata(root, profile)
    mj = json.loads(meta)
    exp_ver, exp_build = resolve_os_profile(profile)
    add("metadata", mj.get("exploited") is True
        and mj.get("os_version") == exp_ver and mj.get("os_build") == exp_build,
        "os=%s build=%s %d bytes" % (mj.get("os_version"), mj.get("os_build"), len(meta)))
...
    up = do_upload(root, upload_base, "", profile)
```

### 2.2 `tests/test_1337_simulator.py`（+32）

表驱动（接在 `profile.line26` 之后，新增 8 条 `check`）：

```python
        # ---- 第 32 轮：metadata 的 os_version / os_build 跟着 --profile 的主版本走 ----
        check("profile.os15", _L.resolve_os_version(None) == "15.4.1"
              and _L.resolve_os_build(None) == "19E258"
              and _L.resolve_os_version("15.4.1") == "15.4.1", ...)
        check("profile.os17", _L.resolve_os_version("17.4") == "17.4"
              and _L.resolve_os_build("17.4") == "21E219"
              and _L.resolve_os_version("iOS 17") == "17.4", ...)
        check("profile.os18", ...)
        check("profile.os26", _L.resolve_os_version("26") == "26.0" ...)
        check("profile.os_unknown", _L.resolve_os_version("99.1") == "15.4.1" ...)
        check("profile.os_table", len(_L.OS_VERSION_TABLE) == 9
              and set(_L.OS_VERSION_TABLE) == {"11","12","13","14","15","16","17","18","26"}, ...)
        check("profile.meta_default", json.loads(_L.collect_metadata(root)).get("os_version") == "15.4.1", ...)
        check("profile.meta_17", json.loads(_L.collect_metadata(root, "17.4")).get("os_version") == "17.4", ...)
```

端到端 `--profile 17.4` 实例（`profile17.version` 之后补 1 条）：

```python
                r = send_cmd(port2, "metadata")
                m2 = json.loads(r)
                check("profile17.metadata", m2.get("os_version") == "17.4"
                      and m2.get("os_build") == "21E219" and m2.get("exploited") is True,
                      "os=%s build=%s" % (m2.get("os_version"), m2.get("os_build")))
```

### 2.3 `tests/test_status_offsets.py`（+41；95 → **117 断言**）

新增 `3c` 段（sim 源码 19 条文本 / 反残留守卫）：

```python
    check("OS_VERSION_TABLE = {" in sim, ...)
    check('"15": ("15.4.1", "19E258"),' in sim, ...)
    check('"17": ("17.4", "21E219"),' in sim, ...)
    check('"26": ("26.0", "23A344"),' in sim, ...)
    check("def resolve_os_profile(profile=None):" in sim, ...)
    check("def resolve_os_version(profile=None):" in sim, ...)
    check("def resolve_os_build(profile=None):" in sim, ...)
    check("return OS_VERSION_TABLE[resolve_offset_profile(profile)]" in sim, ...)
    check("def collect_metadata(root, profile=None):" in sim, ...)
    check("def collect_metadata(root):" not in sim, ...)              # 反残留
    check("os_version, os_build = resolve_os_profile(profile)" in sim, ...)
    check('"os_version": "15.4.1",' not in sim, ...)                  # 反残留恒字面量
    check('"os_build": "19E258",' not in sim, ...)                    # 反残留恒字面量
    check("def do_upload(root, upload_base, type_, profile=None):" in sim, ...)
    check('send("metadata", "metadata.json", collect_metadata(root, profile))' in sim, ...)
    check("conn.sendall(collect_metadata(self.root, self.profile).encode())" in sim, ...)
    check("do_upload(self.root, self.upload_base, type_," in sim and "self.profile)," in sim, ...)
    check("meta = collect_metadata(root, profile)" in sim, ...)
    check('add("metadata", mj.get("exploited") is True' in sim, ...)
```

PROTOCOL 段 +1 条、simtest 段 +2 条：

```python
    check("os_version" in proto and "17.4" in proto, ...)
    check('_L.resolve_os_version("17.4") == "17.4"' in simtest, ...)
    check('check("profile17.metadata"' in simtest, ...)
```

### 2.4 `PROTOCOL.md`（+7）

`§1.3` 表格下的 `--profile` 说明段之后补：

```markdown
> 第 32 轮：`metadata` 的 `os_version` / `os_build` 也按同一 `--profile` 主版本取值
> （`resolve_os_profile` → `OS_VERSION_TABLE`）：缺省 / `15` → `os_version=15.4.1` + `os_build=19E258`；
> `--profile 17.4` → `os_version=17.4` + `os_build=21E219`；`18` → `18.2` / `22C152`；`26` → `26.0` / `23A344`；
> 11–14 / 16 各有一条（见 `OS_VERSION_TABLE`）；未知主版本同 `offsets` 表回落 `15` 档。
> `metadata` 的 8 个字段契约不变（`product` / `hardware` / `os_version` / `os_build` / `udid` / `serial` /
> `device_name` / `locale` / `timezone` / `jailbroken_paths` / `exploited` / `sim_root`）。
```

---

## 三、判读命令

```bash
# 1. 表驱动解析（不起进程）
python3 -c "import sys; sys.path.insert(0,'sim'); import linux_simulator as L;
print(L.resolve_os_profile(None), L.resolve_os_profile('17.4'), L.resolve_os_profile('iOS 18.2'), L.resolve_os_profile('26.1'), L.resolve_os_profile('99.1'))"
# → ('15.4.1', '19E258') ('17.4', '21E219') ('18.2', '22C152') ('26.0', '23A344') ('15.4.1', '19E258')

# 2. selftest 走 17.4 档（看 metadata 行）
python3 sim/linux_simulator.py selftest --root .slb-scratch/simtest/ios --profile 17.4 | grep -E "metadata|selftest"
# → [OK ] metadata     os=17.4 build=21E219 ... bytes
# → selftest: PASS (12/12)

# 3. 端到端（真起 server，发 metadata 命令）
python3 sim/linux_simulator.py serve --root .slb-scratch/simtest/ios --port 1337 --host 127.0.0.1 --profile 17.4 &
sleep 0.5; printf 'metadata\n' | nc 127.0.0.1 1337 | python3 -m json.tool | grep -E "os_version|os_build"
# → "os_version": "17.4", "os_build": "21E219"

# 4. 两个测试脚本
python3 tests/test_1337_simulator.py | tail -10
python3 tests/test_status_offsets.py | tail -3
```

判读依据：`resolve_os_profile` 返回 `(version, build)` 五元组；`profile17.metadata` 走 `--profile 17.4` 真实例断言
`os_version==17.4 && os_build==21E219 && exploited is True`；`test_status_offsets` 出 `checks=117 fails=0`。

---

## 四、全量回归（15/15 全绿）

| 测试脚本 | 结果 |
|---|---|
| `tests/test_1337_simulator.py` | **PASS**（含新增 `profile.os*` 8 条 + `profile17.metadata`） |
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
| `tests/test_status_offsets.py` | C++ 40 + **117**（原 95，+22） |
| `tests/test_ucred_stealer_accessor.py` | 72（C++ 48） |
| `tests/test_version_coverage.py` | 20 |
| `tests/test_xpf_useroffset.py` | 68 |

---

## 五、踩坑

1. **默认档必须保持 `15.4.1`**：`tests/test_1337_simulator.py:122` 有既有断言
   `meta.get("os_version") == "15.4.1"`（缺省 `serve` 实例）；所以 `resolve_offset_profile(None) == "15"` →
   `OS_VERSION_TABLE["15"] == ("15.4.1", "19E258")`，一个字节都不能变。
2. **`resolve_os_profile` 必须先走 `resolve_offset_profile` 归一**：`--profile "iOS 18.2"` 带前缀、`"17.4"` 带小版本、
   `"99.1"` 未知——全部由 `resolve_offset_profile` 剥前缀/取主版本段/回落 `"15"`；不要另写一套解析，
   否则两边（`offsets` 与 `os_version`）对同一个 `--profile` 可能选出不同档位。
3. **`do_upload` 是三条路径里的隐藏一条**：`upload` 命令里 `send("metadata", "metadata.json", collect_metadata(root))`
   也要带上 profile，否则 `--profile 17.4` 下 `upload` 出去的 metadata 还是 15.4.1，
   而 `metadata` 命令返回的是 17.4 —— 同一台模拟设备两种口径。
4. **反残留字面量改为断言反转**：`"os_version": "15.4.1",` 与 `"os_build": "19E258",` 两行从 `collect_metadata`
   字面量改成 `resolve_os_profile` 取值后，`test_status_offsets.py` 必须用 `not in sim` 锁住，
   避免以后有人又写回恒定值（第 28 轮同样的坑）。
5. **`upload` 分支换行缩进**：`do_upload(self.root, self.upload_base, type_,\n self.profile)` 拆行后，
   文本断言要写成 `"do_upload(self.root, self.upload_base, type_," in sim and "self.profile)," in sim` 两段，
   别按单行 `in` 查（换行处对不上）。
6. **`selftest` 的 `do_upload(root, upload_base, "")` 也要传 profile**：不传的话 `upload` 上传的 metadata 仍是默认档，
   虽然 `uploaded` 计数不变、selftest 会过，但语义上不一致。

---

## 六、后续（下一轮候选）

1. **`AcqViewCntrlr` 两处重复赋值抽函数**：`RefreshOffsetSummary` 与 `Sploit` 的 `if (offsets)` 块里
   `sampleOffsetHits` / `runtimeResolve` 赋值各出现 2 次（`test_status_offsets.py` 有 `count == 2` 对拍），
   可抽 `RefreshOffsetSummaryFrom:acc` 后对拍改 `count == 1`。
2. **`KernelUcredStealer` 消费 label setter**：第 26 轮 `SetLabelSandbox` / `SetLabelAMFI` 尚无调用方。
3. **`SampleGroupResolved` 进 `status`**：若 `AcqViewCntrlr` 要展示「按结构组解析覆盖率」，加
   `samplegroups=<组数>/27` 段（需同步 `PROTOCOL.md` §1.3 + sim 的 `offset_status_line`）。
4. **`ReadSampleGroupU32` 与 `ReadSampleGroupU64` 的共享骨架**：可抽模板 `ReadSampleGroupImpl<T>`。
5. **`sim` 的 `metadata` 其余字段随 `--profile` 联动**：`product`（如 17 档用 `iPhone15,2`）与 `hardware`
   现在仍是写死的 `iPhone13,4` / `D74AP`，可作为下一轮候选（需同步 `test_1337_simulator.py` 的 product 断言）。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `sim/linux_simulator.py` | +46 / −10（`OS_VERSION_TABLE` + 3 个解析函数；`collect_metadata` / `do_upload` 加 `profile` 形参；`_handle` 两处 / `selftest` 透传） |
| `tests/test_1337_simulator.py` | +32（表驱动 8 条 `profile.os*` + `profile17.metadata` 端到端） |
| `tests/test_status_offsets.py` | +41（95 → **117 断言**；sim 文本 19 条 + PROTOCOL 1 条 + simtest 2 条） |
| `PROTOCOL.md` | +7（§1.3 `--profile` 段补第 32 轮 `os_version`/`os_build` 说明） |
| `reports/round32_sim_os_version.md` | 新增（本文件） |
