# 第 58 轮：`UserOffsetStore.cpp` 两处收口（`FormatKey` + `LoadOneRaw` / `SaveOneRaw`）

## 一、结论先行

| 项 | 内容 |
|---|---|
| 目标文件 | `src/kernel/UserOffsetStore.cpp`（684 行） |
| 收口对象 ① | `Load` / `Save` / `Remove` 三处重复的 `char full_key[256]; snprintf(full_key, sizeof(full_key), "%s%s", KeyPrefix(), key);` |
| 收口对象 ② | `LoadLaraGlobals`(6) / `LoadExtraGlobals`(4) 共 10 段、`SaveLaraGlobals`(6) / `SaveExtraGlobals`(4) 共 10 段同形重复 |
| 收口方式 | ① `static void FormatKey(const char*, char*, size_t)`；② `static void LoadOneRaw(...)` / `static void SaveOneRaw(...)` |
| 语义变化 | 无（逐项照原；`v` 每次 `0` 初始化、命中计数、has/值与下标对应关系全同） |
| 协议输出变化 | 无 |
| 测试 | 新增 `tests/test_user_offset_store_refactor.py`：**checks=59 fails=0**（含 Linux 真编译真跑） |
| 来源 | 第 55 / 56 / 57 轮报告连续三次遗留「UserOffsetStore.cpp 尚未巡检」 |

## 二、改动明细

### 2.1 `FormatKey` helper（放在 `KeyPrefix()` 之后、`file_get` 之前）

```cpp
// 第 58 轮：Load / Save / Remove 三处重复的 `snprintf(full_key, sizeof(full_key), "%s%s",
//   KeyPrefix(), key)` 收口。语义逐项不变（调用方均已判 key 非空）。
static void FormatKey(const char* key, char* out, size_t out_size) {
    snprintf(out, out_size, "%s%s", UserOffsetStore::KeyPrefix(), key);
}
```

三处入口（`Load` / `Save` / `Remove`）由：

```cpp
    char full_key[256];
    snprintf(full_key, sizeof(full_key), "%s%s", KeyPrefix(), key);
```

改为：

```cpp
    char full_key[256];
    FormatKey(key, full_key, sizeof(full_key));
```

（三处 `if (!key || !*key)` 守卫均在调用前，`key` 非空前提不变；`out_size` 传 `sizeof(full_key)` 与原先
`sizeof(full_key)` 一致。）

### 2.2 `LoadOneRaw` / `SaveOneRaw` helper（放在 `LoadLaraGlobals` 之前）

```cpp
// 第 58 轮：LoadLaraGlobals / LoadExtraGlobals 共 10 段同形
//   「LoadRaw 一次 → 写 has_* + 值 + 计数」收口；v 在 helper 内每次重建为 0，语义同原 `v = 0;`
static void LoadOneRaw(const char* name, uint64_t* field, bool* has_flag, int* hit) {
    uint64_t v = 0;
    *has_flag = UserOffsetStore::LoadRaw(name, &v, 0);
    *field = v;
    if (*has_flag) (*hit)++;
}

// 第 58 轮：SaveLaraGlobals / SaveExtraGlobals 共 10 段同形
//   「has_* 为真且 SaveRaw 成功 → 计数」收口
static void SaveOneRaw(const char* name, uint64_t value, bool has_flag, int* saved) {
    if (has_flag && UserOffsetStore::SaveRaw(name, value)) (*saved)++;
}
```

### 2.3 4 个全局键函数（改后全文）

```cpp
int UserOffsetStore::LoadLaraGlobals(LaraGlobals* out) {
    if (!out) return 0;
    int hit = 0;

    LoadOneRaw(kLaraGlobalNames[0], &out->kernprocoff, &out->has_kernprocoff, &hit);
    LoadOneRaw(kLaraGlobalNames[1], &out->allprocoff, &out->has_allprocoff, &hit);
    LoadOneRaw(kLaraGlobalNames[2], &out->rootvnodeoff, &out->has_rootvnodeoff, &hit);
    LoadOneRaw(kLaraGlobalNames[3], &out->kernproc_size, &out->has_kernproc_size, &hit);
    LoadOneRaw(kLaraGlobalNames[4], &out->mac_proc_enforce_off, &out->has_mac_proc_enforce_off, &hit);
    LoadOneRaw(kLaraGlobalNames[5], &out->t1sz_boot, &out->has_t1sz_boot, &hit);

    return hit;
}

int UserOffsetStore::SaveLaraGlobals(const LaraGlobals& in) {
    int saved = 0;
    SaveOneRaw(kLaraGlobalNames[0], in.kernprocoff, in.has_kernprocoff, &saved);
    SaveOneRaw(kLaraGlobalNames[1], in.allprocoff, in.has_allprocoff, &saved);
    SaveOneRaw(kLaraGlobalNames[2], in.rootvnodeoff, in.has_rootvnodeoff, &saved);
    SaveOneRaw(kLaraGlobalNames[3], in.kernproc_size, in.has_kernproc_size, &saved);
    SaveOneRaw(kLaraGlobalNames[4], in.mac_proc_enforce_off, in.has_mac_proc_enforce_off, &saved);
    SaveOneRaw(kLaraGlobalNames[5], in.t1sz_boot, in.has_t1sz_boot, &saved);
    return saved;
}

int UserOffsetStore::LoadExtraGlobals(ExtraGlobals* out) {
    if (!out) return 0;
    int hit = 0;

    LoadOneRaw(kExtraGlobalNames[0], &out->t1sz_boot, &out->has_t1sz_boot, &hit);
    LoadOneRaw(kExtraGlobalNames[1], &out->smr_base, &out->has_smr_base, &hit);
    LoadOneRaw(kExtraGlobalNames[2], &out->sizeof_ipc_entry, &out->has_sizeof_ipc_entry, &hit);
    LoadOneRaw(kExtraGlobalNames[3], &out->pac_mask, &out->has_pac_mask, &hit);

    return hit;
}

int UserOffsetStore::SaveExtraGlobals(const ExtraGlobals& in) {
    int saved = 0;
    SaveOneRaw(kExtraGlobalNames[0], in.t1sz_boot, in.has_t1sz_boot, &saved);
    SaveOneRaw(kExtraGlobalNames[1], in.smr_base, in.has_smr_base, &saved);
    SaveOneRaw(kExtraGlobalNames[2], in.sizeof_ipc_entry, in.has_sizeof_ipc_entry, &saved);
    SaveOneRaw(kExtraGlobalNames[3], in.pac_mask, in.has_pac_mask, &saved);
    return saved;
}
```

## 三、语义等价性核对

| 场景 | 改前 | 改后 | 等价 |
|---|---|---|---|
| `Load(key, out, fallback)` | `snprintf(full_key, 256, "%s%s", "lara.offset.", key)` → `LoadRaw` | `FormatKey(key, full_key, 256)` → `LoadRaw`（拼接式相同） | ✓ |
| `LoadLaraGlobals` 某键命中 | `v=0; has_X = LoadRaw(name,&v,0); X = v; if (has_X) hit++;` | `LoadOneRaw(name, &X, &has_X, &hit)` 内部同序 | ✓ |
| 某键未命中 | `LoadRaw` 把 `v` 置 fallback=0 → `X = 0`、`has_X=false` | helper 内 `v` 初值 0，`LoadRaw` 写 fallback=0 → 同 | ✓ |
| `SaveLaraGlobals` 某键 has=false | 不调用 `SaveRaw`，不计数 | `if (has_flag && ...)` 短路，同 | ✓ |
| `SaveX` 返回 `SaveRaw` false | 不计数 | 不计数 | ✓ |
| `out == nullptr` | `return 0` | `return 0`（未动） | ✓ |
| `SaveSampleOffsets` 等其它函数 | 未动 | 未动 | ✓ |

## 四、测试对拍（`tests/test_user_offset_store_refactor.py`，59 断言）

1. **`FormatKey` 形态**：函数体含 `snprintf(out, out_size, "%s%s", UserOffsetStore::KeyPrefix(), key);`；
   定义在 `KeyPrefix()` 之后。
2. **三处入口**：`Load` / `Save` / `Remove` 函数体均含 `FormatKey(key, full_key, sizeof(full_key));`；
   剥注释后体内无 `snprintf(full_key`、无 `KeyPrefix()`；全文件 `snprintf(full_key` == 0；
   `FormatKey(` 计数 == 4（3 调用 + 1 定义）。
3. **`LoadOneRaw` / `SaveOneRaw` 形态**：`LoadOneRaw` 含 `uint64_t v = 0;`、`*has_flag = UserOffsetStore::LoadRaw(name, &v, 0);`、
   `*field = v;`、`if (*has_flag) (*hit)++;`；`SaveOneRaw` 含 `if (has_flag && UserOffsetStore::SaveRaw(name, value)) (*saved)++;`。
4. **4 个全局键函数逐项**：每个函数体内逐项断言 `LoadOneRaw(kXxxGlobalNames[i], &out->f, &out->has_f, &hit);` /
   `SaveOneRaw(kXxxGlobalNames[i], in.f, in.has_f, &saved);`（6+6+4+4 = 20 条）；
   反向断言 4 个函数体内无 `LoadRaw(` / `SaveRaw(` 直调、Load 侧无局部 `uint64_t v = 0;`；
   `LoadOneRaw(` / `SaveOneRaw(` 全文件计数 == 10 + 1。
5. **Linux 真编译真跑探针**（`.slb-scratch/user_offset_store_refactor_probe.cpp` + `src/kernel/UserOffsetStore.cpp`，
   `g++ -std=c++17 -O0 -Wall -Wextra -Iinclude ... -o ...`，无警告要求）：
   - 文件内容校验：`Save("probe_x", 0x1234)` 后文件首行含 `lara.offset.probe_x=0x1234`（FormatKey 前缀拼接正确）；
   - `Load` / `Has` / `Remove` / 删除后 `Load` 回落 fallback；
   - `LaraGlobals` 6 项全 has：`SaveLaraGlobals` 返回 6 → `LoadLaraGlobals` 返回 6 且 6 个值与 has 逐项一致；
   - 部分 has（只设 `allprocoff` + `t1sz_boot`）：`Save` 返回 2、`Load` 返回 2，其余 4 项 has=false 且值为 0；
   - `ExtraGlobals` 4 项全 has：`Save` 返回 4 → `Load` 返回 4 且 4 项逐项一致；
   - `LoadLaraGlobals(nullptr) == 0`、`LoadExtraGlobals(nullptr) == 0`；
   - 输出 `user_offset_store_refactor_probe OK`。
   实测：`[test_user_offset_store_refactor] checks=59 fails=0`。

## 五、踩坑记录

- 本轮首跑即绿（无修正）。注意该 cpp 在 Linux 上可直接编译（`#if defined(__APPLE__)` 分支被跳过），
  所以探针比前几轮（mach 依赖的 cpp）更容易做成"真编译真跑"而非纯源码静态对拍。

## 六、未改项与遗留（下一轮候选）

- `UserOffsetStore.cpp` 里的其它重复段（本轮未动，避免一次改太多）：
  - `file_get` vs `file_get_str`、`file_set` vs `file_set_str`：两对形态相似但行缓冲尺寸（512 vs 1024）
    与值的格式（`0x%llx` vs 原样字符串）不同，收口需带模板/回调，收益/风险比一般。
  - Apple 分支里 `CFStringCreateWithCString` 重复 5 处（只在 `__APPLE__` 编译，Linux 无法验证）。
- `PostExploit.cpp` 其它方法（`KernelRead/Write`、`PatchUcred`、`CalibrateOffsets` 等）仍无测试。
- `src/exploit/MacDirtyCowPatcher.cpp`（433 行）、`src/permissions/*` 尚未巡检。

## 七、复现命令

```bash
python3 tests/test_user_offset_store_refactor.py

# 探针单独跑
g++ -std=c++17 -O0 -Wall -Wextra -Iinclude .slb-scratch/user_offset_store_refactor_probe.cpp src/kernel/UserOffsetStore.cpp -o .slb-scratch/user_offset_store_refactor_probe && .slb-scratch/user_offset_store_refactor_probe

# 全量回归
for f in tests/test_*.py; do echo "=== $f"; timeout 300 python3 "$f" 2>&1 | tail -2; done
```
