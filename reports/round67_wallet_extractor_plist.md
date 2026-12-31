# 第 67 轮：WalletKeychainExtractor 三处 plist 头尾拼接收口（DisableOTA / DisableScreenTime / PatchMobileGestalt → BuildPlistXml）

- 日期：2026-12-31
- 目标文件：`src/permissions/WalletKeychainExtractor.mm`（478 → 474 行）
- 新增测试：`tests/test_wallet_extractor_plist.py`（73 断言，全绿）
- 依赖：`<sqlite3.h>` / `<CommonCrypto/CommonCryptor.h>`（仅 `__APPLE__`）→ 文件为 Objective-C++，Linux 上不可整体编译；沿用「源码静态对拍 + 片段探针真编译真跑」模式（探针只抽 `BuildPlistXml`，只依赖 `<string>`）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `DisableOTA` | `std::string xml = "<?xml…?>\n" "<!DOCTYPE plist …>\n" "<plist version=\"1.0\">\n<dict>\n" + 3 行 OTA key + "</dict>\n</plist>\n"; return WritePlist(path, xml);` | `return WritePlist(path, BuildPlistXml("  <key>com.apple.softwareupdateservicesd</key><true/>\n" … "  <key>com.apple.softwareupdate.autoinstall</key><true/>\n"));` |
| `DisableScreenTime` | 同上头尾 + 2 行 ScreenTime key | `return WritePlist(path, BuildPlistXml("  <key>ScreenTimeEnabled</key><false/>\n" "  <key>RestrictionsEnabled</key><false/>\n"));` |
| `PatchMobileGestalt(model)` | 同上头尾 + `ArtworkDeviceProductDescription`（含 `+ model +` 运行期拼接）+ `UpdateAllowed` | `return WritePlist(path, BuildPlistXml("  <key>ArtworkDeviceProductDescription</key><string>" + model + "</string>\n" "  <key>UpdateAllowed</key><false/>\n"));` |
| 新增 | — | `static std::string BuildPlistXml(const std::string& body)`（kHead 四段字面量 + kTail + `std::string(kHead) + body + kTail`） |

三处 plist 的 XML 头（`<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0">\n<dict>\n`）与尾（`</dict>\n</plist>\n`）逐字节相同，只有中间 body 不同；收口后 **全文件 `<!DOCTYPE plist` / `<plist version=` / `</dict>` / `</plist>` 各只剩 helper 内 1 处**，写盘的 plist 字节完全不变。

---

## 二、改动明细

### 2.1 新增 helper（`WritePlist` 定义之后、行 432-444）

```cpp
// ============================================================================
// plist 头尾拼接（DisableOTA / DisableScreenTime / PatchMobileGestalt 共用）
// ============================================================================

static std::string BuildPlistXml(const std::string& body) {
    static const char kHead[] =
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" "
        "\"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n"
        "<plist version=\"1.0\">\n<dict>\n";
    static const char kTail[] = "</dict>\n</plist>\n";
    return std::string(kHead) + body + kTail;
}
```

- `kHead` 四段字面量逐段与原三处头完全一致（含 `<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" ` 末尾空格，以及换行前的 `\n`）。
- `kTail` 为 `"</dict>\n</plist>\n"`，与原三处尾逐字节一致。
- `static const char kHead[]` 放函数内静态存储：无动态分配，无 IO；helper 是纯 `std::string` 拼接。

### 2.2 `DisableOTA` 改写（行 446-453）

```cpp
bool WalletKeychainExtractor::DisableOTA() {
    // libuiopsersvc: [OTA] OTA via launchd RemoteCall
    // → /private/var/db/com.apple.xpc.launchd/disabled.plist
    const char* path = "/private/var/db/com.apple.xpc.launchd/disabled.plist";
    return WritePlist(path, BuildPlistXml(
        "  <key>com.apple.softwareupdateservicesd</key><true/>\n"
        "  <key>com.apple.mobile.softwareupdated</key><true/>\n"
        "  <key>com.apple.softwareupdate.autoinstall</key><true/>\n"));
}
```

### 2.3 `DisableScreenTime` 改写（行 456-463）

```cpp
bool WalletKeychainExtractor::DisableScreenTime() {
    // [ST] /var/mobile/Library/Preferences/com.apple.ScreenTimeAgent.plist
    const char* path =
        "/var/mobile/Library/Preferences/com.apple.ScreenTimeAgent.plist";
    return WritePlist(path, BuildPlistXml(
        "  <key>ScreenTimeEnabled</key><false/>\n"
        "  <key>RestrictionsEnabled</key><false/>\n"));
}
```

### 2.4 `PatchMobileGestalt` 改写（行 465-473）

```cpp
bool WalletKeychainExtractor::PatchMobileGestalt(const std::string& model) {
    // [OTA][MG] MobileGestalt.plist 修改
    const char* path = "/private/var/containers/Shared/SystemGroup/systemgroup."
                       "com.apple.MobileGestalt.plist";
    return WritePlist(path, BuildPlistXml(
        "  <key>ArtworkDeviceProductDescription</key><string>" + model + "</string>\n"
        "  <key>UpdateAllowed</key><false/>\n"));
}
```

- `+ model +` 是运行期拼接，结果类型为 `std::string`，直接作为 `BuildPlistXml` 的 `const std::string&` 实参。
- 相邻字面量 `"</string>\n"` 与 `"  <key>UpdateAllowed</key><false/>\n"` 由编译器自动连接（与原写法完全一致）。

### 2.5 计数与位置

| 符号 | 计数 | 位置 |
|---|---|---|
| `WritePlist(` | 4 | 行 423 定义 + 450 / 460 / 469 三处调用 |
| `WritePlist(path,` | 3 | 行 450 / 460 / 469 |
| `BuildPlistXml(` | 4 | 行 436 定义 + 450 / 460 / 469 三处调用 |
| `<?xml version` | 2 | 行 349（`ExportKeychainToXML` 的 competitor XML，未动）+ 行 438（helper 内） |
| `<!DOCTYPE plist` | 1 | 行 439（helper 内） |
| `<plist version=` | 1 | 行 441（helper 内） |
| `</dict>` | 1 | 行 442（helper 内） |
| `</plist>` | 1 | 行 442（helper 内） |

位置序：`WritePlist` 定义（423）< `BuildPlistXml`（436）< `DisableOTA`（446）< `DisableScreenTime`（456）< `PatchMobileGestalt`（465）。

---

## 三、语义等价性核对

| 项 | 原行为 | 收口后 | 等价性 |
|---|---|---|---|
| XML 头（4 行） | 三处各自拼一份 | `kHead` 一份 | 逐字节相同（`<?xml version="1.0" encoding="UTF-8"?>\n` + DOCTYPE 两行 + `<plist version="1.0">\n<dict>\n`） |
| XML 尾（2 行） | 三处各自拼 `"</dict>\n</plist>\n"` | `kTail` 一份 | 逐字节相同 |
| body | 三处各自字面量（OTA 3 行 / ScreenTime 2 行 / MG 2 行） | 原字面量逐行传入 | 相同（含缩进 2 空格、`<true/>` / `<false/>` 自闭合） |
| `PatchMobileGestalt` 的 model | `"…<string>" + model + "</string>\n"` | 原样在实参中拼接 | 相同（C++ 相邻字面量连接规则不变） |
| 拼接顺序 | `xml = 头; … 尾` | `std::string(kHead) + body + kTail` | 左结合，结果 = 头+body+尾 |
| 写盘 | `WritePlist(path, xml)`：fopen "wb" → fwrite → fclose | 未改 `WritePlist` | 相同 |
| 路径 / 注释 | 三条 `const char* path` 与注释原样保留 | 原样 | 相同 |
| `ExportKeychainToXML`（行 349 的 `<?xml version`） | 自建 competitor XML | 未动 | 相同 |

---

## 四、测试对拍（`tests/test_wallet_extractor_plist.py`，73 断言）

1. **静态对拍**（`strip_comments` / `func_body` / `func_full`）
   - 前提：`#import "permissions/WalletKeychainExtractor.h"`、`namespace permissions {`、`} // namespace permissions` 收尾；`BuildPlistXml` 不进头文件（`header` 内不含该名）。
   - helper 形态（从**原文 src** 抽，见 §五 踩坑 1）：kHead 四段字面量逐段、`static const char kHead[] =`、`kTail` 字面量、`return std::string(kHead) + body + kTail;`、单 `return`、无 `fopen/fwrite/fclose/ofstream/WritePlist`。
   - `DisableOTA`：`return WritePlist(path, BuildPlistXml(` + `));` + 3 个 key + 原路径；反向 6 条（`<?xml version` / `<!DOCTYPE plist` / `<plist version=` / `</dict>` / `</plist>` / `std::string xml` 清零）。
   - `DisableScreenTime`：同上，2 个 key + 原路径 + 反向 6 条。
   - `PatchMobileGestalt`：`+ model +`、`UpdateAllowed`、`com.apple.MobileGestalt.plist` 路径 + 反向 6 条。
   - 计数：`<?xml version` == 2（`ExportKeychainToXML` 1 + helper 1）、helper 内 == 1、`<!DOCTYPE plist` == 1、`<plist version=` == 1、`</dict>` == 1、`</plist>` == 1、`BuildPlistXml(` == 4、`WritePlist(path,` == 3、`WritePlist(` == 4；行 349 的 `std::string xml = "<?xml version` 保留。
   - 位置序：`WritePlist` < `BuildPlistXml` < `DisableOTA` < `DisableScreenTime` < `PatchMobileGestalt`。
2. **Linux 探针**（`.slb-scratch/wallet_extractor_plist_probe.cpp`，g++ -std=c++17 -O0 -Wall -Wextra 真编译真跑）
   - 抽 helper 原文，前置 `#include <string>`；main 内用逐字符 `head` / `tail` 常量对照。
   - ① 空 body → `h + t`（长度也对）。
   - ② OTA body（3 key）→ `h + body + t`、三个 key 都在、以 `</dict>\n</plist>\n` 结尾。
   - ③ ScreenTime body（2 key）→ `h + body + t`、两 key 都在。
   - ④ MobileGestalt body：`"…<string>" + model + "</string>\n"` 运行期 model → `h + body + t`、`<string>iPhone15,2</string>` 出现、`UpdateAllowed` 在、换 `iPad14,3` 后输出随之变（旧值不再出现）。
   - ⑤ head 精确形态：输出以 head 开头、`@BODY@` 紧跟 head 之后、长度 == `h.size() + 6 + t.size()`、DOCTYPE 段（含末尾空格与引号）与 DTD URL 行完整。
   - ⑥ 多次调用纯函数性：不同 body 输出不同、同 body 输出一致、结果 = `h + body + t`。
   - 运行结果：`checks=73 fails=0`（探针输出 `wallet_extractor_plist_probe OK (fails=0)`）。

---

## 五、踩坑

1. **`strip_comments` 会把字符串里的 `//` 当注释剥掉**：helper 的头字面量含 `"-//Apple//DTD PLIST 1.0//EN"` 与 `"http://www.apple.com/DTDs/PropertyList-1.0.dtd"` —— `re.sub(r"//[^\n]*", "", text)` 从 `//` 起把该行后半截切掉，导致「helper 缺头字面量」误报与探针编译报 `missing terminating " character`。修法：helper 的形态断言与探针全文抽取一律在**原文 `src`** 上做（`func_body(src, …)` / `func_full(src, …)`），只有不含 `//` 字面量的函数体与计数才用 `code`。
2. `<?xml version` 全文件计 2 而不是 1：`ExportKeychainToXML`（行 349）自建 competitor XML 也带 XML declaration，断言要写 2 并单独断言「helper 内 == 1」「行 349 那行保留」。
3. `WritePlist(path,` 与 `WritePlist(` 是两种口径：改后调用都成了 `WritePlist(path, BuildPlistXml(`，后者计 4（含定义行长签名 `WritePlist(const std::string& path,`）；断言分开写。
4. `PatchMobileGestalt` 的 body 是 `const char* + std::string + const char*` 混合表达式，`func_body` 静态判不出来「实参是 std::string」，靠探针里同样的表达式编译通过来证明。
5. helper 放在 `WritePlist` 之后（不在匿名 namespace 内）—— `.mm` 文件里的 `static` 自由函数在 `namespace permissions` 内是内部链接，Linux 探针抽出来后作为 top-level static 编过，两种语境都合法。

---

## 六、未改项与遗留

- `WalletKeychainExtractor.mm` 其余函数（`ParseWalletBlob` / `WalletAESKeyUnwrap` / `WalletGCMDecrypt` / `SafeText` / `IsWalletAgrp` / `BuildWalletSQL` / `ExtractWithHandle` / `ExportKeychainToXML` / `ExtractWalletKeychain` 等）未动。
- 同文件 187-193 / 304-310 两处 base64 编码循环同形（`uint32_t v = (uint32_t)d[i] << 16; … b64[(v >> 18) & 0x3F]`）—— 待下轮确认上下文是否可收口为 `Base64Encode(const uint8_t*, size_t)`。
- 其他候选文件（`AcqViewCntrlr.mm` 667 行的 `close(client); continue;`×3 / `send(client_fd, …)`×3、`ThreatIndicators.m` 的 `dispatch_once`×4、`AgentKeyUnwrapper.cpp` 422、`VersionSupport.cpp` 359、`KernelStructAccessor.cpp` 499、`SampleStructGroups.cpp` 200、未巡检的 `src/telemetry/*` / `src/upload/SimpleUploader.m` / `src/lock/DHLockHeartbeat.m` / `src/mcm/MCMLease.m` / `src/sample/*.m`）留待后续轮次。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_wallet_extractor_plist.py       # checks=73 fails=0
grep -n "WritePlist\|BuildPlistXml\|<?xml version\|<!DOCTYPE plist\|<plist version\|</dict>\|</plist>" src/permissions/WalletKeychainExtractor.mm
# 预期：349(xml 头) 423,450,460,469(WritePlist) 436-443(helper) 439/441/442(头尾字面量)
```

本轮全量回归 29 个脚本全绿（见 commit 前输出）。
