# 第 94 轮：ThreatIndicators.m dispatch_once 外框与替换行收口（TIRunOnce / TIReplaceAll）

- 日期：2026-12-31
- 目标文件：`src/common/ThreatIndicators.m`（125 → 135 行；`git diff --stat`：16 insertions / 6 deletions）
- 新增测试：`tests/test_threatindicators_once_helper.py`（151 断言，全绿）
- 基线 commit：`0152ed6`（第 93 轮）
- 依赖：无新增（Foundation / dispatch；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper A | — | `static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block)`（置于 `kTI_MediaProcKey` 之后、`TI_WalletBundleIdentifiers` 之前） |
| `TI_WalletBundleIdentifiers` | `dispatch_once(&once, ^{ ... });` | `TIRunOnce(&once, ^{ ... });` |
| `TI_WalletAgrpPatterns` | 同上 | 同上 |
| `TI_VarCleanRules` | 同上 | 同上 |
| `TI_IsKnownC2Host` | 同上 | 同上 |
| 新增 helper B | — | `static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to)`（紧跟 `TIRunOnce` 之后） |
| `TI_Base64URLDecode`（`'-'`→`'+'`） | `[t replaceOccurrencesOfString:@"-" withString:@"+" options:0 range:NSMakeRange(0, t.length)];` | `TIReplaceAll(t, @"-", @"+");` |
| `TI_Base64URLDecode`（`'_'`→`'/'`） | `[t replaceOccurrencesOfString:@"_" withString:@"/" options:0 range:NSMakeRange(0, t.length)];` | `TIReplaceAll(t, @"_", @"/");` |

收口后剥注释计数：`dispatch_once(&once, ^{` **4 → 0**、`TIRunOnce(&once, ^{` **0 → 4**、`TIRunOnce(` **0 → 5**（1 定义 + 4 调用）、`dispatch_once` **8 → 6**（4 处调用外框 + helper 内 1 + 源码其它）、`replaceOccurrencesOfString:` **2 → 1**（仅 helper 内）、`TIReplaceAll(` **0 → 3**（1 定义 + 2 调用）。

**语义等价关键**：
1. `TIRunOnce` 把同一个 `dispatch_once_t*`（各函数体内 `static dispatch_once_t once;` 4 处保留）透传给 `dispatch_once`，一次性初始化语义与线程安全语义不变；
2. 4 处原始 block 内容（数组字面量、规则字典、NSSet 构建）逐字未动；
3. `TIReplaceAll` 的 `options:0` + `NSMakeRange(0, t.length)` 全串替换语义与收口前逐字一致；
4. 两条替换调用顺序仍为先 `'-'`→`'+'`、后 `'_'`→`'/'`；
5. `TI_Base64URLDecode` 的补 `'='` 循环、`NSDataBase64DecodingIgnoreUnknownCharacters`、`isKindOfClass:[NSString class]` 判定逐字保留。

---

## 二、改动明细

### 2.1 新增 helper（`kTI_MediaProcKey` 之后、`TI_WalletBundleIdentifiers` 之前）

```objc
// 第 94 轮：4 处 dispatch_once 单例初始化外框收口（once 指针 + 一次性初始化块）。
static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block) {
    dispatch_once(once, block);
}

// 第 94 轮：base64url → base64 的字符替换收口（'-'→'+' / '_'→'/' 共用同段 range 替换）。
static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to) {
    [t replaceOccurrencesOfString:from withString:to options:0 range:NSMakeRange(0, t.length)];
}
```

### 2.2 调用点 1–4（4 个单例函数）

```objc
NSArray<NSString*>* TI_WalletBundleIdentifiers(void) {
    static NSArray<NSString*>* list;
    static dispatch_once_t once;
    TIRunOnce(&once, ^{
        list = @[
            @"im.token.app", @"vip.mytokenpocket", @"pro.tokenpocket.tp",
            ...
        ];
    });
    return list;
}
```

`TI_WalletAgrpPatterns` / `TI_VarCleanRules` / `TI_IsKnownC2Host` 同形（`    TIRunOnce(&once, ^{`，缩进 4，各 1 处）。

### 2.3 调用点 5/6（`TI_Base64URLDecode` 内）

```objc
    NSMutableString* t = [s mutableCopy];
    TIReplaceAll(t, @"-", @"+");
    TIReplaceAll(t, @"_", @"/");
    while (t.length % 4 != 0) [t appendString:@"="];
```

### 2.4 未动面（逐字保留）
- 15 个 `kTI_` 常量（域名 6 / 端点 4 / DHLock 模板与 keychain service / ATHelper 标记 2 / MediaProcKey）——`NSString* const kTI_` 15 → 15；
- `TI_WalletBundleIdentifiers` / `TI_WalletAgrpPatterns` / `TI_VarCleanRules` / `TI_IsKnownC2Host` 的数组/字典内容与 `return list;` / `return rules;` / `return [set containsObject:host.lowercaseString];`；
- `TI_Base64URLDecode`：`isKindOfClass:[NSString class]` 判定、`NSMutableString t`、补 `'='` 循环、`NSDataBase64DecodingIgnoreUnknownCharacters`；
- `TI_DecodeDistributionConfig`：XOR 循环 `j * 31 + 7`、`NSJSONSerialization JSONObjectWithData:out options:0 error:&err`、`return obj;` / `return nil;`；
- `TI_IsKnownC2Host`：`setWithArray` + `containsObject:host.lowercaseString`、`@"hwvpn.top"` 2 处、`@"im.token.app"`、`@"%im.token%"`、`@"/var/tmp"`。

---

## 三、测试对拍（`tests/test_threatindicators_once_helper.py`，151 断言）

1. **helper 形态**：`TIRunOnce` 签名逐字 + 体内归一化恰 1 行 `dispatch_once(once, block);` + file-local static；`TIReplaceAll` 签名逐字 + 体内归一化恰 1 行 range 替换 + 保留 `options:0` 与 `NSMakeRange(0, t.length)` + file-local static；两签名各恰 1 处定义。
2. **位置序**：`kTI_MediaProcKey < TIRunOnce < TIReplaceAll < TI_WalletBundleIdentifiers < TI_WalletAgrpPatterns < TI_VarCleanRules < TI_Base64URLDecode < TI_DecodeDistributionConfig < TI_IsKnownC2Host`。
3. **调用点**：`    TIRunOnce(&once, ^{` 整行（含缩进 4）恰 4 处；4 个函数体内各 1 处、旧 `dispatch_once(&once, ^{` 清零、各保留 `static dispatch_once_t once;`；两处 `TIReplaceAll(t, @"-", @"+");` / `TIReplaceAll(t, @"_", @"/");` 整行各 1 处且 `'-'` 调用先于 `'_'` 调用；补 `'='` 循环与解码选项保留。
4. **45 项计数双对拍**（剥注释，基线 `0152ed6` vs 当前）：
   - 变化项：`dispatch_once(&once, ^{` 4→0、`TIRunOnce(&once, ^{` 0→4、`TIRunOnce(` 0→5、`dispatch_once(once, block);` 0→1、`dispatch_once` 8→6、`dispatch_block_t` 0→1、`replaceOccurrencesOfString:` 2→1、`TIReplaceAll(` 0→3、`TIReplaceAll(t, @"-", @"+");` 0→1、`TIReplaceAll(t, @"_", @"/");` 0→1、`static void TIRunOnce(dispatch_once_t* once, dispatch_block_t block) {` 0→1、`static void TIReplaceAll(NSMutableString* t, NSString* from, NSString* to) {` 0→1、`[t replaceOccurrencesOfString:from withString:to options:0 range:NSMakeRange(0, t.length)];` 0→1、`NSMutableString` 1→2、`static void ` 0→2、`t.length` 3→2；
   - 不变项：`static dispatch_once_t once;` 4→4、`NSString* const kTI_` 15→15、`kTI_` 15→15、4 个单例函数名各 1→1、`TI_Base64URLDecode` 3→3、`TI_DecodeDistributionConfig` 1→1、`isKindOfClass:[NSString class]` 2→2、`NSMutableData` 2→2、`NSSet` 2→2、`return list;` 2→2、`return rules;` 1→1、`return obj;` 1→1、`return nil;` 3→3、`return NO;` 1→1、`NSJSONSerialization` 1→1、`while (t.length % 4 != 0)` 1→1、`options:NSDataBase64DecodingIgnoreUnknownCharacters` 1→1、`j * 31 + 7` 1→1、`setWithArray` 1→1、`containsObject:host.lowercaseString` 1→1、`@"hwvpn.top"` 2→2、`@"im.token.app"` 1→1、`@"%im.token%"` 1→1、`@"/var/tmp"` 1→1。
5. **文本重建等价**：删两个 helper 注释+定义、4 处 `    TIRunOnce(&once, ^{` 换回 `    dispatch_once(&once, ^{`、两处 `TIReplaceAll(...)` 换回基线旧行 → 重建文本与 `0152ed6` 全文逐字相等。
6. **git 基线 / 行数**：`0152ed6:src/common/ThreatIndicators.m` 125 行、旧 `dispatch_once(&once, ^{` 4 处、无 helper；当前 135 行。
7. **Linux g++ 探针（`.slb-scratch/threatindicators_once_probe.cpp`）**：抽两个 helper 原文映射成 C++（`dispatch_once_t` / `dispatch_block_t` 本地 stub；`NSMutableString*`→`std::string*`、`NSString*`→`const char*`、range 替换 → `ReplaceOccurrences` stub），`g++ -std=c++11 -O0` 真编译真跑：
   - `TIRunOnce` + 4 个 once 单例重建（`OnceWalletIds` / `OnceAgrpPatterns` / `OnceRules` / `OnceC2Set`，block 以无捕获 lambda 表达）：多次调用返回同一对象、初始化总计数恰 4、block 内赋值对调用者可见；
   - `TIReplaceAll`：`'-'`→`'+'`、`'_'`→`'/'`、多次出现全替换；
   - base64url → base64：helper 版 `B64UrlNew` 与基线两行内联语义参考版 `B64UrlRef` 在 12 组输入（`a-b_c` / `AAAA` / `AA` / `A` / `aGVsbG8td29ybGQ_` / `-__-` / `abc` / `abcd` / `ab-c` / `a_b` / 空串 / `a---___b`）逐字一致且补 `'='` 后长度为 4 的倍数；显式断言 `a-b_c` → `a+b/c===`、`AA` → `AA==`、`AAA` → `AAA=`；
   - 探针以 `threatindicators_once_probe OK` 收尾，`checks=151 fails=0`。

跑法：`python3 tests/test_threatindicators_once_helper.py`。

---

## 四、失败分支与判定

| 现象 | 判定 | 处置 |
|---|---|---|
| 探针编译报 `expected primary-expression before '^'` | C++ 无 ObjC block 语法 | 探针侧将 `^{ ... }` 重建为无捕获 lambda `[]() { ... }`（源码仍是 ObjC block，未动）；探针保留原文 helper 映射 |
| 探针断言 `a-b_c 应转 a+b/c` 失败 | `a-b_c` 长度 5，`while (size % 4)` 会补 3 个 `=` 到 8 | 修正断言为 `a+b/c===`（与基线 `Ref` 行为一致，非源码缺陷） |
| 文本重建不相等 | 调用点替换或额外改动 | 核对 helper 删除边界（`// 第 94 轮：4 处 dispatch_once` 起至 `TIReplaceAll` 定义结束）与 6 处调用行整行等价 |

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_threatindicators_once_helper.py
git --no-pager diff --stat
git --no-pager diff src/common/ThreatIndicators.m
```
