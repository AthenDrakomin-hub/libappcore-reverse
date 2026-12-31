# 第 28 轮：`sim/linux_simulator.py` 加 `--profile` —— 按 iOS 主版本切 `offsets=` / `sample=` / `runtime=` 三段取值

> 承接：第 27 轮报告 `reports/round27_runtime_status.md` §六 第 4 项
> ——「`sim/linux_simulator.py` 加一个 `--profile=` 开关按 iOS 版本切换三段的取值
> （11–16 → `runtime=0`，17/18/26 → `runtime=1` 且 `offsets=0/19`）」。
> 前 27 轮里 simulator 的三段取值是**写死的 iOS 15 硬编码表**（19/19、0/80、0），
> 与设备端 `VersionedOffsetProvider::SelectOffsetTable` 的版本分布无法对拍；
> 本轮把 sim 侧改成表驱动，起服务时按 iOS 主版本档输出对应三段值。

---

## 一、结论先行

| 项 | 值 |
|---|---|
| 新接口 | `python3 sim/linux_simulator.py serve|selftest --profile <iOS 主版本>`（如 `17.4` / `iOS 18.2` / `26`） |
| 取值表 | `OFFSET_PROFILE_TABLE`：11–16 → `(19,19,0,80,0)`；17/18/26 → `(0,19,0,80,1)`；缺省 / 未知 → `DEFAULT_OFFSET_PROFILE = "15"` |
| 输出 | `--profile 17.4` → `status` = `exploited offsets=0/19 sample=0/80 runtime=1`；`version` = `2.6.1 offsets=0/19 sample=0/80 runtime=1`；缺省 → `offsets=19/19 sample=0/80 runtime=0` |
| 新增函数 | `resolve_offset_profile(profile=None)` / `offset_profile_values(profile=None)`；`offset_status_line(profile=None)` 加形参 |
| 新增形参 | `SimServer.__init__(..., profile=None)` → `self.profile`；`selftest(root, upload_base=None, profile=None)`；`serve` / `selftest` 子命令各加 `--profile` |
| 文档 | `PROTOCOL.md` §1.3 表格下补「iOS 主版本 → 三段取值」对照表 + `--profile` 说明 |
| 测试 | `tests/test_status_offsets.py` 71 → **95 断言**；`tests/test_1337_simulator.py` 新增 6 条（表驱动 4 条 + 端到端 `--profile 17.4` 2 条）；`tests/status_offsets_test.cpp` 40 断言不变 |
| 回归 | 15 个测试脚本全绿（见 §四） |

---

## 二、改动明细

### 2.1 `sim/linux_simulator.py` 常量区（+27 / −6）

```python
# 第 28 轮：按 iOS 主版本切换 status / version 的三段取值（与 VersionedOffsetProvider 对齐）：
#   11–16     → 硬编码表（19 个字段偏移全非 0）          → offsets=19/19 sample=0/80 runtime=0
#   17/18/26  → OffsetProviderRuntimeXpf 占位表（全 0）   → offsets=0/19  sample=0/80 runtime=1
# 每项 = (usable, total, sample_hits, sample_total, runtime)
OFFSET_PROFILE_TABLE = {}
for _v in ("11", "12", "13", "14", "15", "16"):
    OFFSET_PROFILE_TABLE[_v] = (19, 19, 0, 80, 0)
for _v in ("17", "18", "26"):
    OFFSET_PROFILE_TABLE[_v] = (0, 19, 0, 80, 1)
DEFAULT_OFFSET_PROFILE = "15"


def resolve_offset_profile(profile=None):
    """第 28 轮：profile（如 "17.4" / "17" / "iOS 17.4"）→ 主版本串；空/未知 → 默认 "15"。"""
    if profile is None:
        return DEFAULT_OFFSET_PROFILE
    key = str(profile).strip()
    if key.lower().startswith("ios"):
        key = key[3:].strip()
    major = key.split(".")[0].strip()
    return major if major in OFFSET_PROFILE_TABLE else DEFAULT_OFFSET_PROFILE


def offset_profile_values(profile=None):
    """第 28 轮：按主版本取 (usable, total, sample_hits, sample_total, runtime)。"""
    return OFFSET_PROFILE_TABLE[resolve_offset_profile(profile)]


def offset_status_line(profile=None):
    u, t, sh, st, rt = offset_profile_values(profile)
    return "offsets=%d/%d sample=%d/%d runtime=%d" % (u, t, sh, st, rt)
```

**解析规则**（`resolve_offset_profile`）：
- 去空白 → 小写后以 `ios` 开头则剥掉前缀并去空白 → 按 `.` 切第一段 → 命中表则用，否则落 `DEFAULT_OFFSET_PROFILE="15"`；
- `"17.4"` → `"17"`；`"iOS 18.2"` → `"18"`；`"26"` → `"26"`；`"15.4.1"` → `"15"`；`None` → `"15"`；`"99.1"` → `"15"`（未知版本降级为默认硬编码档，不崩）。

### 2.2 `SimServer`（+3 / −1）

```python
class SimServer:
    def __init__(self, root, port=1337, upload_base=None, host="0.0.0.0", profile=None):
        ...
        # 第 28 轮：iOS 主版本档（None → 默认 15 硬编码表）→ status / version 三段取值
        self.profile = profile
```

`_handle` 的两处：

```python
            if cmd == "status":
                conn.sendall(("exploited " + offset_status_line(self.profile)).encode())
            elif cmd == "version":
                conn.sendall((AGENT_VERSION + " " + offset_status_line(self.profile)).encode())
```

### 2.3 `selftest` / `main()`（+15 / −7）

- `selftest(root, upload_base=None, profile=None)`：原来 `add("status", True, "exploited")` / `add("version", True, AGENT_VERSION)` 是**恒真占位**，本轮改成真检查：

```python
    off_line = offset_status_line(profile)
    add("status", off_line.count("=") == 3 and off_line.endswith(("runtime=0", "runtime=1")),
        "exploited " + off_line)
    add("version", off_line.count("=") == 3, AGENT_VERSION + " " + off_line)
```

- `serve` / `selftest` 两个子命令各加 `--profile`（`default=""`），`main` 里传到 `SimServer(..., args.profile or None)` 与 `selftest(args.root, args.upload_base or None, args.profile or None)`；
- `serve` 启动日志加 `profile=%s`（打印 `resolve_offset_profile(args.profile)` 归一后的主版本）。

### 2.4 `PROTOCOL.md`（+11）

§1.3 表格下新增对照表：

| iOS 主版本 | 偏移源 | `offsets=<usable>/19` | `sample=<hits>/80` | `runtime=<0|1>` |
|---|---|---|---|---|
| 11–16 | 硬编码表（19 个字段偏移全非 0） | `19/19` | `0/80`（无样本 off_* 落盘） | `0` |
| 17 / 18 / 26 | `OffsetProviderRuntimeXpf` 占位表（全 0，待 libxpf patchfinder 填充） | `0/19` | `0/80` | `1` |

并注明 simulator 的 `--profile` 用法（`serve|selftest --profile 17.4` / 缺省 → `15`）。

### 2.5 测试更新

**`tests/test_status_offsets.py`（71 → 95，+24 断言）**：
- 第 27 轮的两条 `offset_status_line()` 调用断言改成带 `self.profile`（`("exploited " + offset_status_line(self.profile)).encode()` / `(AGENT_VERSION + " " + offset_status_line(self.profile)).encode()`）；
- 旧的「无参签名」与「常量直填五项」断言改为**反残留**（`def offset_status_line():` 不在、`OFFSET_FIELDS_USABLE, OFFSET_FIELDS_TOTAL,` / `SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL,` / `OFFSET_RUNTIME_RESOLVE)` 不在）；
- 新增 `3b` 段（19 条）：`OFFSET_PROFILE_TABLE = {}`、`DEFAULT_OFFSET_PROFILE = "15"`、两档 for 循环与两组取值元组、`resolve_offset_profile` / `offset_profile_values` / `offset_status_line(profile=None)` 定义、`u, t, sh, st, rt = offset_profile_values(profile)`、新格式串、
  `serve`/`selftest` 的 `--profile` 参数、`SimServer.__init__(..., profile=None)` 与 `self.profile = profile`、`serve` 传参、`selftest(..., profile=None)` 与 main 传参、
  PROTOCOL 的「iOS 主版本」+「17 / 18 / 26」+「--profile」；
- `test_1337_simulator.py` 断言补 3 条：`--profile 17.4` 的 status / version 整串 + `_L.resolve_offset_profile("17.4") == "17"`。

**`tests/test_1337_simulator.py`（+41 行，新增 6 条 check）**：
- 表驱动（不起进程，`sys.path.insert` 后 `import linux_simulator as _L`）：
  - `profile.resolve`：`"17.4"→"17"`、`"iOS 18.2"→"18"`、`"26"→"26"`、`"15.4.1"→"15"`、`None→"15"`、`"99.1"→"15"`；
  - `profile.line15` = `offsets=19/19 sample=0/80 runtime=0`（`16.7`）；
  - `profile.line17` = `offsets=0/19 sample=0/80 runtime=1`（`17`）；
  - `profile.line26` = `offsets=0/19 sample=0/80 runtime=1`（`26.1`）；
- 端到端：另起一个 `serve --profile 17.4` 的第二实例（独立 `free_port()`），
  - `status` == `exploited offsets=0/19 sample=0/80 runtime=1`
  - `version` == `2.6.1 offsets=0/19 sample=0/80 runtime=1`
  - `finally` 里 `terminate()` + `wait(timeout=3)` / `kill()`。

### 2.6 `.gitignore`（+2）

```
# simulator 默认 --root 生成物（python3 sim/linux_simulator.py selftest|serve --init）
simdata/
```

本轮手动跑 `selftest --init`（默认 `--root simdata/ios`）会在仓库根生成 `simdata/`（236K）→ 已删除该目录并加进 `.gitignore`（与 `samples/` / `.slb-scratch/` 同一条「本地样本与临时分析产物」口径；
`tests/test_1337_simulator.py` 自己用的是 `.slb-scratch/simtest/ios`，不受影响）。

---

## 三、判读（怎么知道成功）

```bash
python3 tests/test_status_offsets.py
# [status_offsets_test] checks=40 fails=0
# [test_status_offsets] checks=95 fails=0

python3 tests/test_1337_simulator.py
# [OK ] profile.resolve 17.4→17 iOS18.2→18 26→26 None→15 99.1→15
# [OK ] profile.line15 offsets=19/19 sample=0/80 runtime=0
# [OK ] profile.line17 offsets=0/19 sample=0/80 runtime=1
# [OK ] profile.line26 offsets=0/19 sample=0/80 runtime=1
# [OK ] profile17.status exploited offsets=0/19 sample=0/80 runtime=1
# [OK ] profile17.version 2.6.1 offsets=0/19 sample=0/80 runtime=1
# RESULT: PASS

# selftest 直接看两档（--init 一下重建数据；默认 root=simdata/ios，已 gitignore）：
python3 sim/linux_simulator.py selftest --init | head -2
# [OK ] status       exploited offsets=19/19 sample=0/80 runtime=0
# [OK ] version      2.6.1 offsets=19/19 sample=0/80 runtime=0
python3 sim/linux_simulator.py selftest --profile 17.4 | head -2
# [OK ] status       exploited offsets=0/19 sample=0/80 runtime=1
# [OK ] version      2.6.1 offsets=0/19 sample=0/80 runtime=1

# 表驱动单测（不起 socket）：
python3 - <<'EOF'
import sys; sys.path.insert(0, "sim")
import linux_simulator as L
for p in (None, "15.4.1", "16.7", "17.0", "17.4", "18.2", "26.0", "iOS 17.4", "99.1", "11", "12.5"):
    print("%-10s -> %-4s | %s" % (p, L.resolve_offset_profile(p), L.offset_status_line(p)))
EOF
# None       -> 15   | offsets=19/19 sample=0/80 runtime=0
# 15.4.1     -> 15   | offsets=19/19 sample=0/80 runtime=0
# 16.7       -> 16   | offsets=19/19 sample=0/80 runtime=0
# 17.0       -> 17   | offsets=0/19 sample=0/80 runtime=1
# 17.4       -> 17   | offsets=0/19 sample=0/80 runtime=1
# 18.2       -> 18   | offsets=0/19 sample=0/80 runtime=1
# 26.0       -> 26   | offsets=0/19 sample=0/80 runtime=1
# iOS 17.4   -> 17   | offsets=0/19 sample=0/80 runtime=1
# 99.1       -> 15   | offsets=19/19 sample=0/80 runtime=0
# 11         -> 11   | offsets=19/19 sample=0/80 runtime=0
# 12.5       -> 12   | offsets=19/19 sample=0/80 runtime=0
```

---

## 四、全量回归（第 28 轮收尾实测，15 个脚本）

```
test_1337_simulator.py            PASS（新增 profile 6 条）
test_admin_api_parity.py          146/146
test_docs_build_protocol.py       78
test_docs_consistency.py          69
test_globals_behavior.py          98
test_kernel_struct_accessor.py    198 (C++) + 169
test_keychain_parser.py           OK
test_sample_offsets.py            118
test_sample_struct_groups.py      151                （含 C++ 295 断言）
test_sample_wiring.py             57
test_securityd_path.py            80
test_status_offsets.py            40 (C++) + 95     ← 本轮 71 → 95
test_ucred_stealer_accessor.py    72
test_version_coverage.py          20
test_xpf_useroffset.py            68
```

---

## 五、踩坑

1. **第 27 轮常量「直填式」断言全部要反残留**：`test_status_offsets.py` 原来钉着
   `def offset_status_line():`、`OFFSET_FIELDS_USABLE, OFFSET_FIELDS_TOTAL,`、
   `SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL,`、`OFFSET_RUNTIME_RESOLVE)` 四条。
   改成表驱动后这些子串都消失 → 首轮 `fails=3`。处理方式同第 27 轮：把正向断言改成 `not in` 反残留，
   再补上新形态（`offset_status_line(profile=None)` / `offset_profile_values(profile)` / 新格式串）的正向断言。
2. **`OFFSET_FIELDS_USABLE` 等 5 个旧常量**仍留在文件里作「iOS 15 默认档」的文档锚点（第 22/24/27 轮注释），
   但 `offset_status_line()` 不再引用它们 —— 表驱动后取值一律走 `OFFSET_PROFILE_TABLE`，避免两套来源打架。
3. **`selftest` 的 status/version 原来是恒真占位**（`add("status", True, ...)`）：本轮顺手改成
   `off_line.count("=") == 3 and off_line.endswith(("runtime=0", "runtime=1"))`，
   这样 `selftest --profile 17.4` 真能验出 `offsets=0/19 ... runtime=1`，不是永远 OK。
4. **`simdata/` 被 `--init` 生成后成了未跟踪目录**（默认 `--root simdata/ios`，236K）→ 删目录 + `.gitignore` 加 `simdata/`；
   `tests/test_1337_simulator.py` 用的是 `.slb-scratch/simtest/ios`，不受影响。
5. **端到端第二实例要独立端口**：用 `free_port()` 另开一个 `serve --profile 17.4` 进程（不与主实例 1337 冲突），
   并在 `finally` 里 `terminate()` + `wait(timeout=3)`（超时 `kill()`），不复用主实例的 `proc`。

---

## 六、后续（下一轮候选）

1. `SampleStructGroups` 与 19 字段 `IOffsetProvider` 的桥接表（组级解析数 ↔ `UserOffsetStore::FieldSampleName(19)` 的对应关系；
   12 项有同名键、7 项为语义造名）——让 `status` 可再出一段「按结构组的解析覆盖率」，或在 `KernelStructAccessor` 加 `SampleGroupForField(int field_index)`；
2. `sim/linux_simulator.py` 的 `metadata` 里的 `os_version` 目前恒为 `15.4.1`，可跟着 `--profile` 一起变（如 `--profile 17.4` → `os_version=17.4`），让「三段取值 ↔ 设备版本」在 sim 侧自洽；
3. `sim` 的 `selftest` 可按 `--profile` 把 status/version 期望值写进 `checks` 的 `detail`（已带整串，可再加一列「期望串 == 实际串」的严格相等断言）；
4. `tests/test_sample_struct_groups.py` 可加 `SampleStructGroupAt(i)->count` 的统计对拍；
5. `KernelUcredStealer` 若后续需要 label 写（sandbox / AMFI 逃逸路径），可直接消费第 26 轮两个 setter。

---

## 七、改动文件

| 文件 | 变更 |
|---|---|
| `sim/linux_simulator.py` | +49 / −18（`OFFSET_PROFILE_TABLE` + `resolve_offset_profile` + `offset_profile_values` + `offset_status_line(profile)` + `SimServer(profile)` + `selftest(profile)` + `--profile`） |
| `PROTOCOL.md` | +11（§1.3 iOS 主版本 → 三段取值对照表 + `--profile` 说明） |
| `.gitignore` | +2（`simdata/`） |
| `tests/test_1337_simulator.py` | +41（profile 表驱动 4 条 + 端到端 `--profile 17.4` 2 条） |
| `tests/test_status_offsets.py` | +55 / −11（71 → 95 断言：第 28 轮 3b 段 19 条 + 反残留 3 条 + simtest 3 条） |
| `reports/round28_sim_profile.md` | 新增（本文件） |
