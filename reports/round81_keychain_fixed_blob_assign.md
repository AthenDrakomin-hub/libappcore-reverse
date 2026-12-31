# 第 81 轮：KeychainServer 固定布局字段拷贝收口（AssignFixedBlobFields）

- 日期：2026-12-31
- 目标文件：`src/acquisition/KeychainServer.cpp`（725 → 732 行；`git diff --stat`：21 insertions / 14 deletions）
- 新增测试：`tests/test_keychain_fixed_blob_assign.py`（68 断言，全绿）
- 基线 commit：`cef3124`（第 80 轮）
- 依赖：无新增（C++ / CommonCrypto / sqlite3；Linux 上以源码静态对拍 + 文本重建等价 + g++ 片段探针验证）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static void AssignFixedBlobFields(const BlobFixedLayout& fixed, uint32_t& keyclass, const uint8_t*& wrapped_key, size_t& wrapped_len, const uint8_t*& iv, const uint8_t*& tag, const uint8_t*& ciphertext, size_t& ciphertext_len)`（置于 `ParseFixedBlobLayout` 之后、`aes_key_unwrap` 之前；体内 7 行逐字段直拷） |
| `DecryptBlobV5Plus` v7/8 回退分支（缩进 16） | 7 行 `xxx = fixed.xxx;` 拷贝 | 2 行 `AssignFixedBlobFields(fixed, keyclass, wrapped_key, wrapped_len, iv, tag, ciphertext, ciphertext_len);` |
| `DecryptBlobV5Plus` v5/6 分支（缩进 8） | 同形 7 行 | 同形 2 行调用 |

收口后剥注释全文件七个 `= fixed.<field>;` 各 **2 → 1**（只剩 helper 内）、`AssignFixedBlobFields(` **0 → 3**（1 定义 + 2 调用）；`ParseFixedBlobLayout(` **3 → 3**、`BlobFixedLayout fixed;` **2 → 2**、`LayoutAfterWrappedKey(` **3 → 3** 不变。

---

## 二、改动明细

### 2.1 新增 helper（行 237-252，`ParseFixedBlobLayout` 之后、`aes_key_unwrap` 之前）

```cpp
// 第 81 轮：DecryptBlobV5Plus 里两处逐字同形的 7 行字段拷贝
// （fixed.keyclass / wrapped_key / wrapped_len / iv / tag / ciphertext / ciphertext_len
//   → 同名局部变量）→ AssignFixedBlobFields(fixed, ...)。语义逐项不变（逐字段直拷）。
static void AssignFixedBlobFields(const BlobFixedLayout& fixed,
                                  uint32_t& keyclass,
                                  const uint8_t*& wrapped_key, size_t& wrapped_len,
                                  const uint8_t*& iv, const uint8_t*& tag,
                                  const uint8_t*& ciphertext, size_t& ciphertext_len) {
    keyclass = fixed.keyclass;
    wrapped_key = fixed.wrapped_key;
    wrapped_len = fixed.wrapped_len;
    iv = fixed.iv;
    tag = fixed.tag;
    ciphertext = fixed.ciphertext;
    ciphertext_len = fixed.ciphertext_len;
}
```

### 2.2 调用点 1（v7/8 回退分支，行 650-652）

```cpp
        if (!wrapped_key) {
            // bplist 解析失败, 回退到固定布局
            BlobFixedLayout fixed;
            if (ParseFixedBlobLayout(data, len, &fixed)) {
                AssignFixedBlobFields(fixed, keyclass, wrapped_key, wrapped_len,
                                      iv, tag, ciphertext, ciphertext_len);
            }
        }
```

### 2.3 调用点 2（v5/6 分支，行 658-663）

```cpp
    } else {
        // 版本 5/6: 固定布局
        BlobFixedLayout fixed;
        if (!ParseFixedBlobLayout(data, len, &fixed)) return "";
        AssignFixedBlobFields(fixed, keyclass, wrapped_key, wrapped_len,
                              iv, tag, ciphertext, ciphertext_len);
    }
```

### 2.4 计数对照（剥注释后）

| 计数键 | 基线 `cef3124` | 当前 |
|---|---|---|
| `AssignFixedBlobFields(` | 0 | 3（1 定义 + 2 调用） |
| `keyclass = fixed.keyclass;` | 2 | 1 |
| `wrapped_key = fixed.wrapped_key;` | 2 | 1 |
| `wrapped_len = fixed.wrapped_len;` | 2 | 1 |
| `iv = fixed.iv;` | 2 | 1 |
| `tag = fixed.tag;` | 2 | 1 |
| `ciphertext = fixed.ciphertext;` | 2 | 1 |
| `ciphertext_len = fixed.ciphertext_len;` | 2 | 1 |
| `ParseFixedBlobLayout(` | 3 | 3 |
| `BlobFixedLayout fixed;` | 2 | 2 |
| `LayoutAfterWrappedKey(` | 3 | 3 |
| `iv = tail.iv;` | 1 | 1 |
| `ciphertext_len = tail.ciphertext_len;` | 1 | 1 |
| 文件行数 | 725 | 732 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉 helper 块（5 行注释 + 函数 + 尾部空行），再把两处新调用点（2 行）换回基线旧 7 行块（缩进 16 / 8）后，**与基线 `cef3124` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与两处调用点外零改动。
2. **拷贝语义一致**：7 个字段按同名直拷，顺序不变（`keyclass → wrapped_key → wrapped_len → iv → tag → ciphertext → ciphertext_len`），无校验、无分支、不改 `fixed`。
3. **调用时机一致**：调用点 1 仍在 `ParseFixedBlobLayout(data, len, &fixed)` 为真的分支内（失败时不拷贝）；调用点 2 仍在 `if (!ParseFixedBlobLayout(...)) return "";` 之后。
4. **未动面**：`tail` 四行（bplist 分支的 `LayoutAfterWrappedKey(wrapped_key, wrapped_len, data, len, &tail);` → `iv = tail.iv;` …）、`if (!wrapped_key || ciphertext_len == 0) return "";`、最终校验 `if (ciphertext_len == 0 || keyclass == 0 || keyclass > 6) return "";`、`struct BlobFixedLayout` / `LayoutAfterWrappedKey` / `ParseFixedBlobLayout` / `aes_key_unwrap` 定义体。

---

## 四、测试覆盖（`tests/test_keychain_fixed_blob_assign.py`，68 断言）

1. helper 形态：定义唯一；签名 8 参逐项（`const BlobFixedLayout& fixed` / `uint32_t& keyclass` / `const uint8_t*& wrapped_key` / `size_t& wrapped_len` / `const uint8_t*& iv` / `const uint8_t*& tag` / `const uint8_t*& ciphertext` / `size_t& ciphertext_len`）；体内 7 行逐行 == 期望；无 `return`；无 `if (` 分支；恰 7 次赋值。
2. 位置序：`ParseFixedBlobLayout < AssignFixedBlobFields < aes_key_unwrap`。
3. 两调用点：均在 `DecryptBlobV5Plus` 体内（各 1 处，缩进 16 / 8）；调用点区域内旧 7 行 `= fixed.<field>;` 清零；调用参数顺序 == 期望（`fixed` + 7 个同名变量）。
4. 计数对拍：13 项基线与当前双对拍（见 2.4 表）。
5. 未动面：`tail` 四行保留（`iv = tail.iv;` / `tag = tail.tag;` / `ciphertext = tail.ciphertext;` / `ciphertext_len = tail.ciphertext_len;`）、`LayoutAfterWrappedKey(` 3 处、`ParseFixedBlobLayout(` 3 处、`BlobFixedLayout fixed;` 2 处、`if (!wrapped_key || ciphertext_len == 0) return "";` 与 `if (ciphertext_len == 0 || keyclass == 0 || keyclass > 6) return "";` 保留、`aes_key_unwrap` 定义唯一。
6. 文本重建等价：删 helper 块 + 两处调用换回基线旧 7 行 → `rebuilt == base`。
7. git 基线对拍：固定 `BASE_COMMIT = "cef3124"`（不用 HEAD）；基线 `AssignFixedBlobFields(` 0 处、旧 7 行块 2 处、行数 725；当前 3 处 / 0 处旧块 / 732 行。
8. Linux g++ 探针：抽 `struct BlobFixedLayout` + helper 原文 + 最小 stub，`g++ -std=c++11 -O0` 真编译真跑，覆盖七字段逐一拷贝（`kc=3`、`wk=0x11`、`wl=40`、`iv=0x22`、`tag=0x33`、`ct=0x44`、`ctl=123`）、`fixed` 不被修改、第二次调用覆盖旧值（`kc=6`、`wl=24`、`ctl=456`），探针输出 `keychain_fixed_blob_assign_probe OK`。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_keychain_fixed_blob_assign.py
# → [test_keychain_fixed_blob_assign] checks=68 fails=0

git diff cef3124 -- src/acquisition/KeychainServer.cpp
# → 21 insertions(+), 14 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（43 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout cef3124 -- src/acquisition/KeychainServer.cpp PROTOCOL.md
rm -f tests/test_keychain_fixed_blob_assign.py reports/round81_keychain_fixed_blob_assign.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `struct BlobFixedLayout`、`LayoutAfterWrappedKey`、`ParseFixedBlobLayout`、`aes_key_unwrap` 定义体。
- v7/8 段：bplist 解析成功路径、`if (!wrapped_key)` 判空、`if (!wrapped_key || ciphertext_len == 0) return "";`。
- v5/6 段：`if (!ParseFixedBlobLayout(data, len, &fixed)) return "";` 早退。
- 最终校验 `if (ciphertext_len == 0 || keyclass == 0 || keyclass > 6) return "";` 与后续 AKS 解包器检查（`if (!unwrapper_ || !unwrapper_->IsInitialized()) return "";`）。
- `KeychainServer` 其他全部方法与第 61 轮收口的 `kKeychainTables[]` / `QueryKeychainVersionValue` / `KeychainVersionFromValue` / `BlobFixedLayout` 布局解析路径。

**风险**：无协议层改动；字段拷贝顺序、值、调用时机逐项不变，对外行为（keychain blob v5+ 解密结果）不变。
