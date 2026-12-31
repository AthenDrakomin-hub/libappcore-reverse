# 第 61 轮：KeychainServer.cpp 三组收口（表清单 / 版本查询 / data blob 固定布局）

- 日期：2026-12-31
- 目标文件：`src/acquisition/KeychainServer.cpp`（680 → 725 行）
- 新增测试：`tests/test_keychain_server_refactor.py`（87 断言，全绿）
- 依赖：`<sqlite3.h>` / `<CommonCrypto/CommonCrypto.h>` / `<libkern/OSByteOrder.h>` → Linux 上无法整文件编译，沿用「源码静态对拍 + 片段探针真编译真跑」的测试模式

---

## 一、结论先行

| 组 | 收口前（重复写法） | 收口后（新增符号） | 调用点 |
|---|---|---|---|
| A 表清单 | `ExportKeychainToXML` 1 处 + `GetKeychainDbItemsCount` 1 处各写一遍 `const char* tables[] = {"genp","inet","cert","keys",nullptr};` | `static const char* const kKeychainTables[]` | 2 处 `for` 循环遍历 |
| B 版本查询 | `GetKeychainDBVersion` 里两段同样的「prepare → step(ROW) → column_int → finalize → `<=3/? : <=9/? : V11`」 | `QueryKeychainVersionValue(db, sql, &ver)` + `KeychainVersionFromValue(ver)` | 2 处查询（主查询 + 回退查询） |
| C 固定布局解析 | `DecryptBlobV5Plus` 三处同样的「`[8..11]` keyclass / `[12..15]` wrapped_len（大端）→ `wrapped_key = data+16` → `iv = +wrapped_len` → `tag = iv+16` → `ciphertext = tag+16` → `ciphertext_len = 尾部剩余`」 | `struct BlobFixedLayout` + `LayoutAfterWrappedKey(...)` + `ParseFixedBlobLayout(...)` | `LayoutAfterWrappedKey` 1 处 + `ParseFixedBlobLayout` 2 处 |

语义上 **逐分支等价**（下方 §三 有逐项核对）；对外协议/解密结果不变；本轮只改 `KeychainServer.cpp` 的匿名命名空间与 3 个函数体。

---

## 二、改动明细

### 2.1 A 组：表清单

枚举 `kKeychainBlobV4..V8` 之后新增：

```cpp
// 钥匙串导出/计数用的表清单 (nullptr 结尾)
static const char* const kKeychainTables[] = {"genp", "inet", "cert", "keys", nullptr};
```

- `ExportKeychainToXML()` 第 5 步：
  - 前：`const char* tables[] = {"genp","inet","cert","keys",nullptr};` + `ExportTableToXMLString(db, tables[i], aks_ready)`
  - 后：`for (int i = 0; kKeychainTables[i]; i++) result += ExportTableToXMLString(db, kKeychainTables[i], aks_ready);`
- `GetKeychainDbItemsCount(sqlite3* db)`：
  - 前：局部 `tables[]` + `"SELECT COUNT(*) FROM " + std::string(tables[i]) + ";"`
  - 后：`"SELECT COUNT(*) FROM " + std::string(kKeychainTables[i]) + ";"`
- 全文件 `const char* tables[]` 已清零（`kKeychainTables[` 计数 5 = 1 定义 + 2 for 条件 + 2 表名取用）。

### 2.2 B 组：版本查询

`aes_key_unwrap` 之后（`KeychainServer::KeychainServer()` 之前）新增：

```cpp
// 执行一条取单个整数版本的查询; 有行则写 *out_ver 返回 true
static bool QueryKeychainVersionValue(sqlite3* db, const char* sql, int* out_ver) {
    if (!db || !sql || !out_ver) return false;
    sqlite3_stmt* stmt = nullptr;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, nullptr) != SQLITE_OK) return false;
    bool found = false;
    if (sqlite3_step(stmt) == SQLITE_ROW) {
        *out_ver = sqlite3_column_int(stmt, 0);
        found = true;
    }
    sqlite3_finalize(stmt);
    return found;
}

// tversion 整数值 -> KeychainVersion 枚举
static KeychainVersion KeychainVersionFromValue(int ver) {
    if (ver <= 3) return kKeychainV3;
    if (ver <= 9) return kKeychainV9;
    return kKeychainV11;
}
```

`GetKeychainDBVersion` 改写为：

```cpp
KeychainVersion KeychainServer::GetKeychainDBVersion(sqlite3* db) {
    if (!db) return kKeychainV11;

    int ver = 0;
    if (QueryKeychainVersionValue(db, "SELECT value FROM tversion WHERE key='version';", &ver)) {
        return KeychainVersionFromValue(ver);
    }

    // 回退: 查询 tversion 表
    if (QueryKeychainVersionValue(db, "SELECT version FROM tversion;", &ver)) {
        return KeychainVersionFromValue(ver);
    }

    return kKeychainV11;
}
```

函数体内 `sqlite3_prepare_v2` / `sqlite3_step` / `sqlite3_finalize` / `sqlite3_column_int` / `ver <= 3` / `ver <= 9` 均已清零（测试有反向断言）。

### 2.3 C 组：data blob 固定布局解析

`parse_keychain_blob_v7` 之后（`aes_key_unwrap` 之前）新增：

```cpp
// data blob 固定布局 (版本 5/6 及版本 7/8 回退时使用):
//   [0..3] version, [4..7] 保留, [8..11] keyclass, [12..15] wrapped_key_length,
//   [16..] wrapped_key, 其后 iv(16) / tag(16) / ciphertext
struct BlobFixedLayout {
    uint32_t keyclass;
    const uint8_t* wrapped_key;
    size_t wrapped_len;
    const uint8_t* iv;
    const uint8_t* tag;
    const uint8_t* ciphertext;
    size_t ciphertext_len;
};

// 已知 wrapped_key 起点时, 按固定尾布局算出 iv / tag / ciphertext / ciphertext_len
static void LayoutAfterWrappedKey(const uint8_t* wrapped_key, size_t wrapped_len,
                                  const uint8_t* data, size_t len,
                                  BlobFixedLayout* out) {
    out->keyclass = 0;
    out->wrapped_key = wrapped_key;
    out->wrapped_len = wrapped_len;
    out->iv = wrapped_key + wrapped_len;
    out->tag = out->iv + 16;
    out->ciphertext = out->tag + 16;
    out->ciphertext_len = 0;
    if (out->ciphertext <= data + len) {
        out->ciphertext_len = (size_t)((data + len) - out->ciphertext);
    }
}

// 解析 data blob 的固定头布局, 失败返回 false (长度不足或 wrapped_len 非法)
static bool ParseFixedBlobLayout(const uint8_t* data, size_t len, BlobFixedLayout* out) {
    if (!data || !out || len < 88) return false;
    uint32_t keyclass = (data[8] << 24) | (data[9] << 16) | (data[10] << 8) | data[11];
    size_t wrapped_len = (data[12] << 24) | (data[13] << 16) | (data[14] << 8) | data[15];
    if (wrapped_len == 0 || wrapped_len > 64) return false;
    LayoutAfterWrappedKey(data + 16, wrapped_len, data, len, out);
    out->keyclass = keyclass;
    return true;
}
```

`DecryptBlobV5Plus` 三处：

1. **v7/8 有 `v7.ciphertext && v7.ciphertext_len > 0`**：照原不动（`iv = v7.ciphertext - 32;` / `tag = v7.ciphertext - 16;`）。
2. **v7/8 无 ciphertext 的回退**（`wrapped_key` 已由 bplist 给出）：
   ```cpp
   BlobFixedLayout tail;
   LayoutAfterWrappedKey(wrapped_key, wrapped_len, data, len, &tail);
   iv = tail.iv; tag = tail.tag; ciphertext = tail.ciphertext; ciphertext_len = tail.ciphertext_len;
   ```
3. **v7/8 bplist 解析失败回退到固定布局**：
   ```cpp
   BlobFixedLayout fixed;
   if (ParseFixedBlobLayout(data, len, &fixed)) {
       keyclass = fixed.keyclass; wrapped_key = fixed.wrapped_key; wrapped_len = fixed.wrapped_len;
       iv = fixed.iv; tag = fixed.tag; ciphertext = fixed.ciphertext; ciphertext_len = fixed.ciphertext_len;
   }
   ```
4. **v5/6 固定布局分支**：
   ```cpp
   BlobFixedLayout fixed;
   if (!ParseFixedBlobLayout(data, len, &fixed)) return "";
   keyclass = fixed.keyclass; wrapped_key = fixed.wrapped_key; wrapped_len = fixed.wrapped_len;
   iv = fixed.iv; tag = fixed.tag; ciphertext = fixed.ciphertext; ciphertext_len = fixed.ciphertext_len;
   ```

函数体内旧写法清零：`data[8] << 24`、`data[12] << 24`、`iv = wrapped_key + wrapped_len;`、`iv = data + 16 + wrapped_len;`、`tag = iv + 16;`、`ciphertext = tag + 16;`；`if (!wrapped_key || ciphertext_len == 0) return "";` 与 v7 有 ciphertext 的两行取法照原。

---

## 三、语义等价性核对

| 原写法 | 收口后 | 等价性说明 |
|---|---|---|
| `if (sqlite3_prepare_v2(...) == SQLITE_OK) { ... finalize; }` | `if (sqlite3_prepare_v2(...) != SQLITE_OK) return false;` | prepare 失败时原代码不调 finalize（stmt 未产生），helper 同样不调；测试探针断言 `g_finalize_n == 0` |
| `if (sqlite3_step(stmt) == SQLITE_ROW) { int ver = ...; finalize; return ...; } finalize;` | `found=false; if (step==ROW) { *out_ver=...; found=true; } finalize; return found;` | finalize 由两处合并为单出口，仍恰好 1 次；无行时原代码不设 `ver`（保持旧值），helper 不写 `*out_ver`（测试断言 `ver == -777` 不变） |
| `if (ver <= 3) return kKeychainV3; if (ver <= 9) return kKeychainV9; return kKeychainV11;`（两处） | `KeychainVersionFromValue(ver)` | 比较序与边界不变（3→V3、4→V9、9→V9、10→V11） |
| 原 v5/6：`if (len < 88) return "";` 然后 `wrapped_len==0 \|\| >64 → return ""` | `ParseFixedBlobLayout` 里 `!data \|\| !out \|\| len < 88 → false`；`wrapped_len == 0 \|\| > 64 → false`；`if (!Parse...) return "";` | 两处守卫按原序保留；新增的 `data/out` 空指针守卫在调用点不可能触发（局部变量地址 & 栈上实参） |
| 原 v7/8 回退：`if (len >= 88) { keyclass = ...; wrapped_len = ...; if (wrapped_len > 0 && wrapped_len <= 64) { wrapped_key = data+16; iv=...; ... } }` | `if (ParseFixedBlobLayout(data, len, &fixed)) { 逐项赋值 }` | 失败分支原来会改局部 `keyclass`/`wrapped_len`，但紧接着 `if (!wrapped_key \|\| ciphertext_len == 0) return "";` 直接返回（`wrapped_key` 仍为 nullptr），返回值一致；成功分支逐项赋值相同 |
| 原 v7/8 无 ciphertext 回退：`iv = wrapped_key + wrapped_len; tag = iv+16; ciphertext = tag+16; if (ciphertext <= data + len) ciphertext_len = (data + len) - ciphertext;` | `LayoutAfterWrappedKey(wrapped_key, wrapped_len, data, len, &tail)` 后取 4 个字段 | 指针算术与越界条件逐字相同；`ciphertext_len` 初值 0 与原来局部变量初值 0 一致；helper 把 `tail.keyclass = 0` 写进临时结构体，调用点不读取，不影响 `keyclass`（仍为 `v7.keyclass`） |
| 两处 `const char* tables[] = {"genp","inet","cert","keys",nullptr};` | `kKeychainTables[]` | 字面量与顺序相同，循环条件同为以 nullptr 结尾 |

---

## 四、测试对拍（`tests/test_keychain_server_refactor.py`，87 断言）

结构沿用 `test_post_exploit_offsets.py` / `test_ucred_stealer_raw_paths.py`：`strip_comments` / `func_body` / `func_full` / `block_from`。

1. **静态对拍（约 60 条）**
   - `kKeychainTables` 表形态（4 个表名 + nullptr）、`kKeychainTables[` 计数 == 5、`const char* tables[]` 清零、两处函数体内走表且无 `tables[`。
   - `QueryKeychainVersionValue` 6 条形态断言（空指针守卫 / prepare / step==ROW / column_int / 单出口 finalize / return found）+ `KeychainVersionFromValue` 3 条。
   - `GetKeychainDBVersion` 走两处 helper + 两处 `KeychainVersionFromValue(ver)` + `int ver = 0;` + 兜底 `kKeychainV11`，反向断言 6 个旧符号清零。
   - `BlobFixedLayout` 7 字段序（`keyclass, wrapped_key, wrapped_len, iv, tag, ciphertext, ciphertext_len`）；`LayoutAfterWrappedKey` 8 条体断言；`ParseFixedBlobLayout` 6 条体断言。
   - `DecryptBlobV5Plus`：`LayoutAfterWrappedKey(...)` 1 次、`ParseFixedBlobLayout(...)` 2 次、`if (!ParseFixedBlobLayout(data, len, &fixed)) return "";`、v7 有 ciphertext 两行照原、`if (!wrapped_key || ciphertext_len == 0) return "";` 照原；6 个旧写法反向清零；旧的 `if (len < 88) return "";` / `if (wrapped_len == 0 || wrapped_len > 64) return "";` 已不在 `DecryptBlobV5Plus` 体内。
   - 计数：`LayoutAfterWrappedKey(` 3（1 定义 + 1 内部调用 + 1 调用点）、`ParseFixedBlobLayout(` 3（1 定义 + 2 调用）、`QueryKeychainVersionValue(` 3、`KeychainVersionFromValue(` 3。
   - 6 个新符号都在 `KeychainServer::KeychainServer()` 之前（匿名命名空间内）。
2. **Linux 探针**（`.slb-scratch/keychain_server_refactor_probe.cpp`，g++ -std=c++17，真编译真跑）
   - 抽 `struct BlobFixedLayout` + 4 个 helper 全文；自写 sqlite3 最小 stub（`sqlite3` / `sqlite3_stmt` / `sqlite3_prepare_v2` / `sqlite3_step` / `sqlite3_column_int` / `sqlite3_finalize` + `SQLITE_OK 0` / `SQLITE_ROW 100`）。
   - 布局：`keyclass=2`、`wrapped_len=40` → `wrapped_key == data+16`、`iv == data+56`、`tag == data+72`、`ciphertext == data+88`、`ciphertext_len == 128-88 == 40`。
   - 边界：`len=87/0`、`data=nullptr`、`out=nullptr` 全 false；`len=88` 为 true 且 `ciphertext_len == 0`、`ciphertext == data+88`；`wrapped_len=0/65` false、`64` true。
   - 大端拼装样例 `keyclass = 0x01020304`。
   - `LayoutAfterWrappedKey` 越界（len=80）`ciphertext_len == 0`、`keyclass == 0`、透传 `wrapped_key/wrapped_len`。
   - `KeychainVersionFromValue` 7 例（0/3/4/9/10/11/99）。
   - `QueryKeychainVersionValue`：prepare 失败 → false 且不写 `out_ver`、不调 finalize；无行 → false 且 finalize 1 次；有行 → true、写 `out_ver == 5`、finalize 1 次；3 个空指针守卫。
   - 收尾输出 `keychain_server_refactor_probe OK`。

---

## 五、踩坑

1. `kKeychainTables[` 首次断言写成 4，实际 5 —— 定义处 `kKeychainTables[] = {...}` 本身也含 `kKeychainTables[`，改为 5 并写明构成（1 定义 + 2 for 条件 + 2 取用）。
2. `} // namespace keychain` 在 `strip_comments` 后的 `code` 里被剥掉 → 断言改在原文 `src` 上查。
3. 探针首次编译报 `expected unqualified-id before '{'`：把 `func_body`（只有 `{...}`）当函数全文拼了进去 → 探针拼装改用 `func_full(...)` 抽签名 + 函数体；sqlite3 stub 也要放在被抽 helper **之前**（原先写在 `main` 前，`QueryKeychainVersionValue` 编译时看不到类型/函数声明）。

---

## 六、未改项与遗留

- `DecryptBlobV4` 保持原样（`return Base64Encode(data, len);`，简化占位）。
- `parse_keychain_blob_v7` 的 bplist 扫描循环未动（单处，无重复点）。
- `aes_key_unwrap` 的 RFC 3394 循环未动（单处）。
- `GetRawKeychain` 的 `fread` 循环与 `CopyKeychainDBToTmpDirect` 的 `fread/fwrite` 循环形似但 sink 不同（`writer->Write` vs `fwrite(out)`），且前者是可变参数函数，未合并。
- `KeychainServer.cpp` 测试仍按「源码静态对拍 + 探针」模式；未新增整文件可编译路径（缺 `CommonCrypto/CommonCrypto.h` 的 Linux 替代，属于环境限制）。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_keychain_server_refactor.py     # checks=87 fails=0
python3 tests/test_ucred_stealer_raw_paths.py      # 回归
python3 tests/test_ucred_stealer_accessor.py       # 回归
python3 tests/test_docs_build_protocol.py          # 回归（PROTOCOL 同步）
```

本轮全量回归 23 个脚本全绿（见 commit 前的回归输出）。
