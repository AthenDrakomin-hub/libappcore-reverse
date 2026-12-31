# 第 68 轮：WalletKeychainExtractor 两处 base64 编码循环收口（SafeText / ExtractWithHandle → Base64Encode）

- 日期：2026-12-31
- 目标文件：`src/permissions/WalletKeychainExtractor.mm`（474 → 464 行，两处 14 行循环合并为 1 个 helper）
- 新增测试：`tests/test_wallet_extractor_base64.py`（62 断言，全绿）
- 依赖：`<sqlite3.h>` / `<CommonCrypto/CommonCryptor.h>`（仅 `__APPLE__`）→ 文件为 Objective-C++，Linux 上不可整体编译；沿用「源码静态对拍 + 片段探针真编译真跑」模式（探针只抽 `Base64Encode`，只依赖 `<string>/<cstdint>/<cstring>`）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `SafeText` 非可打印分支 | `static const char* b64 = "ABCDEFG…+/"; std::string out; const uint8_t* d = (const uint8_t*)s.data(); for (size_t i = 0; i < s.size(); i += 3) { size_t n = s.size() - i; uint32_t v = …; out += b64[…] ×4; } return out;` | `return Base64Encode((const uint8_t*)s.data(), s.size());` |
| `ExtractWithHandle` 原始 blob | `static const char* b64 = …; const uint8_t* d = (const uint8_t*)blob; std::string out; out.reserve(((blen + 2) / 3) * 4); for (int i = 0; i < blen; i += 3) { int n = blen - i; uint32_t v = …; out += b64[…] ×4; } row.data = out;` | `row.data = Base64Encode((const uint8_t*)blob, (size_t)blen);` |
| 新增 | — | `static std::string Base64Encode(const uint8_t* d, size_t len)` |

两处「3 字节 → 4 字符 + 尾部 `=` 填充」逐行同形（只有源指针与长度类型不同：`std::string::size()` 的 `size_t` vs `int blen`），收口后 **全文件 b64 表字面量与 `b64[` 只在 helper 内**。

---

## 二、改动明细

### 2.1 新增 helper（`#endif` 之后、`SafeText` 之前，行 161-175）

```cpp
// 原始字节 → 标准 base64（SafeText 非可打印分支 / ExtractWithHandle 原始 blob 共用）
static std::string Base64Encode(const uint8_t* d, size_t len) {
    static const char* b64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string out;
    out.reserve(((len + 2) / 3) * 4);
    for (size_t i = 0; i < len; i += 3) {
        size_t n = len - i;
        uint32_t v = (uint32_t)d[i] << 16;
        if (n > 1) v |= (uint32_t)d[i + 1] << 8;
        if (n > 2) v |= d[i + 2];
        out += b64[(v >> 18) & 0x3F];
        out += b64[(v >> 12) & 0x3F];
        out += (n > 1) ? b64[(v >> 6) & 0x3F] : '=';
        out += (n > 2) ? b64[v & 0x3F] : '=';
    }
    return out;
}
```

- `reserve(((len + 2) / 3) * 4)` 取自原 `ExtractWithHandle` 处预算式；原 `SafeText` 处无 reserve —— 只是少一次扩容，输出不变。
- 循环变量由原 `int i` / `int n` 统一为 `size_t`：`blen > 0` 已由调用点 `if (blob && blen > 0)` 保证，`len == 0` 时循环不进入，行为一致。

### 2.2 `SafeText` 改写（行 180-201）

```cpp
// 明文 → XML 安全文本（可打印则原样，否则 base64）
static std::string SafeText(const std::string& s) {
    bool printable = !s.empty();
    for (unsigned char c : s) {
        if (c < 0x20 && c != '\n' && c != '\r' && c != '\t') { printable = false; break; }
    }
    if (printable) {
        std::string out;
        out.reserve(s.size());
        for (char c : s) {
            switch (c) {
                case '&': out += "&amp;"; break;
                case '<': out += "&lt;"; break;
                case '>': out += "&gt;"; break;
                case '"': out += "&quot;"; break;
                case '\'': out += "&apos;"; break;
                default: out += c;
            }
        }
        return out;
    }
    return Base64Encode((const uint8_t*)s.data(), s.size());
}
```

- 可打印分支（`printable` 判定、5 个 XML 实体转义、`out.reserve(s.size())`）逐行未动。

### 2.3 `ExtractWithHandle` 改写（行 298-303）

```cpp
        if (blob && blen > 0) {
            // base64 编码原始 blob
            row.data = Base64Encode((const uint8_t*)blob, (size_t)blen);

            // 第2/3层: per-row key unwrap + AES-GCM 解密
```

- `if (blob && blen > 0)` 守卫原样保留；`(size_t)blen` 为显式转换（原 `int` → `size_t`）。

### 2.4 计数与位置

| 符号 | 计数 | 位置 |
|---|---|---|
| `Base64Encode(` | 3 | 行 162 定义 + 行 200（SafeText）/ 行 302（ExtractWithHandle） |
| b64 表字面量 | 1 | 行 163（helper 内） |
| `b64[` | 4 | 行 171-174（helper 内） |
| `(v >> 18)` | 1 | 行 171 |
| `out.reserve(((len + 2) / 3) * 4);` | 1 | 行 165 |
| `std::string out;` | 2 | 行 164（helper）+ 行 186（SafeText 可打印分支） |
| `size_t n = len - i;` | 1 | 行 167 |

位置序：`Base64Encode`（162）< `SafeText`（180）< `BuildWalletSQL`（250）< `ExtractWithHandle`（261）。

---

## 三、语义等价性核对

| 项 | 原行为 | 收口后 | 等价性 |
|---|---|---|---|
| 字母表 | `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/`（标准 base64，无 `-` `_`） | helper 内同一字面量 | 逐字节相同 |
| 移位与掩码 | `(v >> 18) & 0x3F` / `(v >> 12) & 0x3F` / `(v >> 6) & 0x3F` / `v & 0x3F` | 同 | 相同 |
| 尾部填充 | `n > 1 ? b64[(v>>6)&0x3F] : '='` / `n > 2 ? b64[v&0x3F] : '='` | 同 | 相同 |
| 源数据 | SafeText：`(const uint8_t*)s.data()` + `s.size()`；ExtractWithHandle：`(const uint8_t*)blob` + `blen` | 各自显式传入 | 相同 |
| 空输入 | SafeText：`s` 空 → `printable=false` → 走 base64 循环（len 0）→ 返回 `""`；ExtractWithHandle：`blen > 0` 阻断 | helper `len==0` 循环不进入 → 返回 `""` | 相同 |
| 循环变量类型 | SafeText `size_t`；ExtractWithHandle `int` | 统一 `size_t` | `blen > 0` 已保证；`i += 3` 在 `len ≤ INT_MAX` 下数值相同 |
| 预留容量 | SafeText 无 reserve；ExtractWithHandle `((blen + 2) / 3) * 4` | helper 统一 reserve | 仅容量提示，输出字符串逐字节相同 |
| `out` 累加顺序 | 每轮依次追加 4 字符 | 同 | 相同 |
| `row.data` 赋值 | `row.data = out;` | `row.data = Base64Encode(…)` | 相同 |
| 其余（`SafeText` 的 XML 转义、`blob && blen > 0` 之后的解密分支） | 原样 | 未动 | 相同 |

---

## 四、测试对拍（`tests/test_wallet_extractor_base64.py`，62 断言）

1. **静态对拍**（`strip_comments` / `func_body` / `func_full`）
   - 前提：`#import "permissions/WalletKeychainExtractor.h"`、`namespace permissions {`、`} // namespace permissions` 收尾、`Base64Encode` 不进头文件。
   - helper 形态 20 条：b64 表字面量、`std::string out;`、`out.reserve(((len + 2) / 3) * 4);`、`for (size_t i = 0; i < len; i += 3) {`、`size_t n = len - i;`、`uint32_t v = (uint32_t)d[i] << 16;`、两条 `if (n > …) v |= …`、4 条 `out += …`（含两条 `? b64[…] : '='`）、`return out;`、单 `return`、无 `fopen/fwrite/sqlite3/printf`。
   - `SafeText`：`return Base64Encode((const uint8_t*)s.data(), s.size());`、`bool printable = !s.empty();`、`out.reserve(s.size());`、5 个实体各 1 条；反向 6 条（`b64` / `b64[` / `(v >> 18)` / `uint32_t v` / `for (size_t i = 0` / `std::string d` 清零）+ b64 表字面量不在 SafeText 内。
   - `ExtractWithHandle`：`row.data = Base64Encode((const uint8_t*)blob, (size_t)blen);`、`if (blob && blen > 0) {` 保留；反向 6 条（`b64` / `b64[` / `(v >> 18)` / `uint32_t v` / `out.reserve(((blen + 2) / 3) * 4)` / `row.data = out;` 清零）+ b64 表字面量不在其内。
   - 计数：`Base64Encode(` == 3、b64 表字面量 == 1、`b64[` == 4、`(v >> 18)` == 1、`out.reserve(((len + 2) / 3) * 4);` == 1、`std::string out;` == 2、`size_t n = len - i;` == 1。
   - 位置序：`Base64Encode` < `SafeText` < `BuildWalletSQL` < `ExtractWithHandle`。
2. **Linux 探针**（`.slb-scratch/wallet_extractor_base64_probe.cpp`，g++ -std=c++17 -O0 -Wall -Wextra 真编译真跑）
   - 抽 helper 原文；main 内置 `enc(const char*)` 包装。
   - RFC 4648 已知向量 10 条：`""`→`""`、`f`→`Zg==`、`fo`→`Zm8=`、`foo`→`Zm9v`、`foob`→`Zm9vYg==`、`fooba`→`Zm9vYmE=`、`foobar`→`Zm9vYmFy`、`M`→`TQ==`、`Ma`→`TWE=`、`Man`→`TWFu`。
   - 非可打印 / 高字节 5 条：`\x01\x02`→`AQI=`、`00 01 FF`→`AAH/`、`FF`→`/w==`、`FF FE`→`//4=`、`00`→`AA==`。
   - `nullptr, 0` → `""`（循环不接触指针）。
   - 256 字节全字节串：长度 344、首 4 字 `AAEC`、末 4 字 `/w==`（256=85×3+1，末组为单字节 `0xFF`）。
   - 48 个 `'A'` → `QUFB`×16（长度 64）。
   - 长度模 3 的三条分支：`x`→`eA==`（2 个 `=`）、`xx`→`eHg=`（1 个 `=`）、`xxx`→`eHh4`（无 `=`）。
   - 多次调用一致（纯函数）。
   - 运行结果：`checks=62 fails=0`（探针输出 `wallet_extractor_base64_probe OK (fails=0)`）。

---

## 五、踩坑

1. 探针里不能用「`chk(cond, "msg") || chk(cond2, "msg2")`」这种写法凑合成一个断言 —— `||` 会把两个 `chk` 调用串成 `bool || bool`，参数位置错位报 `initializing argument 2 of 'void chk(bool, const char*)'`。要分成两条 `chk(...)`。
2. 256 字节全字节串的末 4 字符别靠猜：256 = 85×3 + 1，末组是单字节 `0xFF` → `v = 0xFF0000` → `(v>>18)&0x3F = 0x3F → '/'`，`(v>>12)&0x3F = 0x30 → 'w'`，第 3/4 位因 `n==1` 填 `=` → `/w==`。
3. `std::string out;` 全文件有 2 处（helper + SafeText 可打印分支），不能断言 == 1；`out.reserve(` 也有 2 处（`((len + 2) / 3) * 4` 与 `s.size()`），要按完整字符串分别断言。
4. `b64` 表字面量里含 `+/`、不含 `//`，所以 `strip_comments` 不会误伤——与第 67 轮不同，本轮可用 `code` 做形态断言；但 `func_body` 的括号配平仍然依赖 `ExtractWithHandle` 里 SQL 字符串不含不配对的 `{`/`}`（已确认）。
5. `size_t n = len - i;` 与 `for (size_t i = 0; i < len; i += 3)` 在 `len==0` 时不执行循环，`Base64Encode(nullptr, 0)` 安全（有探针断言）。

---

## 六、未改项与遗留

- `WalletKeychainExtractor.mm` 其余函数（`ParseWalletBlob` / `WalletAESKeyUnwrap` / `WalletGCMDecrypt` / `IsWalletAgrp` / `BuildWalletSQL` / `ExtractWithHandle` 其余部分 / `ExtractFromHandle` / `ExtractModeForVersion` / `ExtractModeForCurrentDevice` / `Extract` / `WritePlist` / `BuildPlistXml` / `DisableOTA` / `DisableScreenTime` / `PatchMobileGestalt`）未动。
- 其他候选：`src/server/AcqViewCntrlr.mm` 667 行（`close(client); continue;`×3 行 296/305/314、`send(client_fd, …)`×3 行 599/623/636、`keychain::KeychainServer ks; std::string xml = ks.ExportKeychainToXML();`×2 行 533/616）、`src/common/ThreatIndicators.m`（`dispatch_once`×4）、`AgentKeyUnwrapper.cpp` 422、`VersionSupport.cpp` 359、`KernelStructAccessor.cpp` 499、`SampleStructGroups.cpp` 200、未巡检的 `src/telemetry/*` / `src/upload/SimpleUploader.m` / `src/lock/DHLockHeartbeat.m` / `src/mcm/MCMLease.m` / `src/sample/*.m` 留待后续轮次。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_wallet_extractor_base64.py       # checks=62 fails=0
grep -n "Base64Encode\|b64\[\|reserve(" src/permissions/WalletKeychainExtractor.mm
# 预期：162 定义 163 b64 表 165 reserve 171-174 b64[ 200/302 两处调用 187 SafeText reserve
```

本轮全量回归 30 个脚本全绿（见 commit 前输出）。
