# 第 78 轮：UserOffsetStore 七处 CFStringCreateWithCString 收口（UOSMakeCFString）

- 日期：2026-12-31
- 目标文件：`src/kernel/UserOffsetStore.cpp`（667 → 670 行；新增 10 行（空行 + `#if` + 4 行注释 + 3 行函数 + `#endif`），七处调用点各 2 行 → 各 1 行（-7），净 +3）
- 新增测试：`tests/test_user_offset_store_cfstring.py`（57 断言，全绿，含 g++ 探针真编译真跑）
- 基线 commit：`7f10196`（第 77 轮）
- 依赖：无新增（CoreFoundation 分支本来就在 `#if defined(__APPLE__)` 内；Linux 无 CoreFoundation → 源码静态对拍 + 文本重建等价 + git 基线对拍 + 片段探针真编译）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| `LoadRaw` | `CFStringRef cfKey = CFStringCreateWithCString(kCFAllocatorDefault, full_key, kCFStringEncodingUTF8);`（2 行） | `CFStringRef cfKey = UOSMakeCFString(full_key);`（1 行） |
| `SaveRaw` | 同上（2 行） | 同上（1 行） |
| `RemoveRaw` | 同上（2 行） | 同上（1 行） |
| `LoadStringRaw` | 同上（2 行） | 同上（1 行） |
| `SaveStringRaw` | 同 2 行 ×2（`full_key` + `value`） | `cfKey = UOSMakeCFString(full_key);` + `cfVal = UOSMakeCFString(value);`（2 行） |
| `RemoveStringRaw` | 同上（2 行） | 同上（1 行） |
| 新增 helper | — | `static CFStringRef UOSMakeCFString(const char* s)`（`#if defined(__APPLE__)` 内，FormatKey 之后、file_get 之前） |

收口后剥注释全文件 `CFStringCreateWithCString(` **只剩 helper 内 1 处**（基线 7 处），`UOSMakeCFString(` **8 处**（1 定义 + 7 调用）。

---

## 二、改动明细

### 2.1 新增 helper（`FormatKey` 之后、`file_get` 之前，行 29-37）

```cpp
#if defined(__APPLE__)
// 第 78 轮：CFString 构造收口。LoadRaw / SaveRaw / RemoveRaw / LoadStringRaw /
// SaveStringRaw / RemoveStringRaw 七处逐字同形的
// `CFStringCreateWithCString(kCFAllocatorDefault, <str>, kCFStringEncodingUTF8)`
// （6 处 full_key + 1 处 value）→ UOSMakeCFString(s)。语义逐项不变（原样转调，参数一致）。
static CFStringRef UOSMakeCFString(const char* s) {
    return CFStringCreateWithCString(kCFAllocatorDefault, s, kCFStringEncodingUTF8);
}
#endif
```

- 三实参逐项：`allocator = kCFAllocatorDefault`、`cStr = s`、`encoding = kCFStringEncodingUTF8`，与原调用点逐项一致；返回值原样透传（含 `NULL`，调用点原有的 `if (cfKey)` / `if (cfKey && cfVal)` 判空分支全部保留）。
- 包在 `#if defined(__APPLE__) ... #endif` 内（与六处调用点的编译条件一致；非 Darwin 构建不引入未声明符号）。

### 2.2 七处调用点（改后行号）

| 行 | 函数 | 改后代码 |
|---|---|---|
| 135 | `UserOffsetStore::LoadRaw` | `CFStringRef cfKey = UOSMakeCFString(full_key);` |
| 184 | `UserOffsetStore::SaveRaw` | `CFStringRef cfKey = UOSMakeCFString(full_key);` |
| 212 | `UserOffsetStore::RemoveRaw` | `CFStringRef cfKey = UOSMakeCFString(full_key);` |
| 570 | `UserOffsetStore::LoadStringRaw` | `CFStringRef cfKey = UOSMakeCFString(full_key);` |
| 595 | `UserOffsetStore::SaveStringRaw` | `CFStringRef cfKey = UOSMakeCFString(full_key);` |
| 596 | `UserOffsetStore::SaveStringRaw` | `CFStringRef cfVal = UOSMakeCFString(value);` |
| 613 | `UserOffsetStore::RemoveStringRaw` | `CFStringRef cfKey = UOSMakeCFString(full_key);` |

`SaveStringRaw` 内 `cfKey` 行在 `cfVal` 行之前（与原顺序一致）。

### 2.3 计数对照（剥注释后）

| 计数键 | 基线 `7f10196` | 当前 |
|---|---|---|
| `CFStringCreateWithCString(` | 7 | 1（helper 内） |
| `UOSMakeCFString(` | 0 | 8（1 定义 + 7 调用） |
| `CFStringRef cfKey = UOSMakeCFString(full_key);` | 0 | 6 |
| `CFStringRef cfVal = UOSMakeCFString(value);` | 0 | 1 |
| `#if defined(__APPLE__)` | 7 | 8（新增 helper 1 对） |
| `#endif` | 7 | 8 |
| `CFStringRef cfKey = CFStringCreateWithCString(kCFAllocatorDefault, full_key,` | 6 | 0 |
| `CFStringRef cfVal = CFStringCreateWithCString(kCFAllocatorDefault, value,` | 1 | 0 |
| 文件行数 | 667 | 670 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删除 `HELPER_BLOCK`（空行 + `#if` + 4 注释 + 3 行函数 + `#endif`）并把 `NEW_KEY_LINE` → `OLD_KEY_BLOCK`（2 行）、`NEW_VAL_LINE` → `OLD_VAL_BLOCK`（2 行）后，**与基线逐字相等**（`rebuilt == base`）。说明除该 helper 与七处调用外零改动。
2. **参数逐项一致**：`kCFAllocatorDefault` / UTF8 编码 / 原字符串指针（`full_key` 或 `value`）与基线完全相同；返回值为 `CFStringCreateWithCString` 原样返回，调用点对 `NULL` 的分支（`if (cfKey)`、`if (cfKey && cfVal)`、`if (cfKey) CFRelease(cfKey);`）一律未动。
3. **生命周期语义不变**：`CFRelease(cfKey)` / `CFRelease(cfVal)` 调用位置、`CFPreferencesCopyAppValue` / `CFPreferencesSetAppValue` / `CFPreferencesAppSynchronize` 顺序均未动。
4. **g++ 探针**（`.slb-scratch/user_offset_store_cfstring_probe.cpp`）：抽 helper 原文 + 最小 CF stub 真编译真跑，验证返回值透传、cStr 指针、编码常量 `0x08000100`、分配器 `kCFAllocatorDefault`、第二次调用参数更新、stub 返回 NULL 时透传 NULL。

---

## 四、测试覆盖（`tests/test_user_offset_store_cfstring.py`，57 断言）

1. helper 形态：`return CFStringCreateWithCString(kCFAllocatorDefault, s, kCFStringEncodingUTF8);` 唯一 return、无 `if (`、含 `kCFAllocatorDefault` 与 `kCFStringEncodingUTF8`。
2. helper 位于 `#if defined(__APPLE__) ... #endif` 块内，且该块内无嵌套 `#if/#endif`；全文件 helper 定义仅 1 处。
3. 位置序：`FormatKey` < helper < `file_get`。
4. 七处调用点：`cfKey = UOSMakeCFString(full_key);` ×6、`cfVal = UOSMakeCFString(value);` ×1；六个函数体内各 1 处 `UOSMakeCFString(full_key)` 且无 `CFStringCreateWithCString`；`SaveStringRaw` 体内恰 2 处且 `cfKey` 在 `cfVal` 之前。
5. 全文件计数（见 2.3 表）。
6. 基线对拍（`BASE_COMMIT = "7f10196"`，固定 hash）：基线 7 处 `CFStringCreateWithCString(`、无 `UOSMakeCFString`、旧 full_key 块 6、旧 value 块 1、行数 667、`#if` 7 对。
7. 文本重建等价：删 helper 块 + 换回旧 2 行原文后逐字 == 基线（失败时打印首个差异行号与行数差）。
8. g++ 探针：`g++ -std=c++17 -O0 -Wall -Wextra`，以 `user_offset_store_cfstring_probe OK` 收尾。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_user_offset_store_cfstring.py
# → [test_user_offset_store_cfstring] checks=57 fails=0

git diff 7f10196 -- src/kernel/UserOffsetStore.cpp
# → 17 insertions(+), 14 deletions(-)（净 +3 行）

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（40 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout 7f10196 -- src/kernel/UserOffsetStore.cpp PROTOCOL.md
rm -f tests/test_user_offset_store_cfstring.py reports/round78_user_offset_store_cfstring.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `FormatKey`（第 58 轮收口）、`file_get` / `file_set` / `file_get_str` / `file_set_str` 文件 fallback 逻辑。
- `LoadOneRaw` / `SaveOneRaw`（第 58 轮）与其调用点。
- 各偏移表：`kOffsetFieldNames`、`kSampleOffsetNames`、`kFieldSampleNames[19]`、`kLaraAuxKeys[3]`、`kLaraGlobalNames[6]`、`kExtraGlobalNames[4]`。
- `Load` / `LoadRaw` / `Save` / `SaveRaw` / `Remove` / `RemoveRaw` / `Has` 公共接口签名与 CFPreferences 语义：`CFPreferencesCopyAppValue(cfKey, kCFPreferencesAnyApplication)`、`CFPreferencesSetAppValue(cfKey, cfVal, kCFPreferencesAnyApplication)`、`CFPreferencesSetAppValue(cfKey, nullptr, kCFPreferencesAnyApplication)`、`CFPreferencesAppSynchronize`、`CFRelease(cfKey)` / `CFRelease(cfVal)` 调用序。
- `LoadStringRaw` / `SaveStringRaw` / `RemoveStringRaw` 的非 Apple 路径（`file_get_str` / `file_set_str`）。
- 文件顶部 `#include <CoreFoundation/CoreFoundation.h>` 的 `#if defined(__APPLE__)` 包裹。

**风险**：无协议层改动；CFString 创建参数与租约/释放语义逐项不变，非 Apple 构建编译面不变。
