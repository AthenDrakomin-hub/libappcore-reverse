# 第 82 轮：UIOpserSvc 版本尾段比较块收口（DPCompareVersionToEnd）

- 日期：2026-12-31
- 目标文件：`src/sample/UIOpserSvc.m`（1339 → 1340 行；`git diff --stat`：15 insertions / 14 deletions）
- 新增测试：`tests/test_uiopser_version_compare.py`（78 断言，全绿）
- 基线 commit：`0c1e779`（第 81 轮）
- 依赖：无新增（Objective-C / UIKit / Mach；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static BOOL DPCompareVersionToEnd(NSArray<NSString*>* v, NSArray<NSString*>* e)`（置于 `#import <stdlib.h>` 之后、`#pragma mark - LKBoundHTTP` 之前；体内 6 行块 + 尾 `return YES;`） |
| `+version:inStart:end:` 的 `if (vi > si) {` 分支（缩进 12） | 7 行比较块（for j + 2 行取值 + 2 个 if + `}` + `return YES;`） | `return DPCompareVersionToEnd(v, e);` |
| `+version:inStart:end:` 末尾 `version == start` 分支（缩进 4） | 同形 7 行块 | `return DPCompareVersionToEnd(v, e);` |

收口后剥注释全文件 `for (NSUInteger j = 0; j < 3; j++) {` **2 → 1**、`NSInteger vj = ...` **2 → 1**、`NSInteger ej = ...` **2 → 1**、`if (vj < ej) return YES;` **2 → 1**、`if (vj > ej) return NO;` **2 → 1**；新增 `DPCompareVersionToEnd(` **3**（1 定义 + 2 调用）。

---

## 二、改动明细

### 2.1 新增 helper（行 19-31，`#import <stdlib.h>` 之后、`#pragma mark - LKBoundHTTP` 之前）

```objc
// 第 82 轮：+version:inStart:end: 两处逐字同形的 6 行版本尾段比较块
// （v 与 e 逐段比较前 3 段：vj < ej → YES；vj > ej → NO；全部相等 → YES）
// 收口为文件内 static 函数 DPCompareVersionToEnd。
static BOOL DPCompareVersionToEnd(NSArray<NSString*>* v, NSArray<NSString*>* e) {
    for (NSUInteger j = 0; j < 3; j++) {
        NSInteger vj = j < v.count ? [v[j] integerValue] : 0;
        NSInteger ej = j < e.count ? [e[j] integerValue] : 0;
        if (vj < ej) return YES;
        if (vj > ej) return NO;
    }
    return YES;
}
```

### 2.2 调用点 1（`if (vi > si) {` 分支内，缩进 12）

```objc
        if (vi > si) {
            // 已 > start，再比 end
            return DPCompareVersionToEnd(v, e);
        }
```

### 2.3 调用点 2（末尾 `version == start` 分支，缩进 4）

```objc
    // version == start：还需满足 <= end
    return DPCompareVersionToEnd(v, e);
}
```

### 2.4 计数对照（剥注释后）

| 计数键 | 基线 `0c1e779` | 当前 |
|---|---|---|
| `DPCompareVersionToEnd(` | 0 | 3（1 定义 + 2 调用） |
| `return DPCompareVersionToEnd(v, e);` | 0 | 2 |
| `for (NSUInteger j = 0; j < 3; j++) {` | 2 | 1 |
| `NSInteger vj = j < v.count ? [v[j] integerValue] : 0;` | 2 | 1 |
| `NSInteger ej = j < e.count ? [e[j] integerValue] : 0;` | 2 | 1 |
| `if (vj < ej) return YES;` | 2 | 1 |
| `if (vj > ej) return NO;` | 2 | 1 |
| `for (NSUInteger i = 0; i < 3; i++) {` | 1 | 1 |
| `NSInteger vi = i < v.count ? [v[i] integerValue] : 0;` | 1 | 1 |
| `NSInteger si = i < s.count ? [s[i] integerValue] : 0;` | 1 | 1 |
| `NSInteger ei = i < e.count ? [e[i] integerValue] : 0;` | 1 | 1 |
| `if (vi < si) return NO;` | 1 | 1 |
| `if (vi > si) {` | 1 | 1 |
| `componentsSeparatedByString:@"."` | 3 | 3 |
| `if (version.length == 0 \|\| start.length == 0 \|\| end.length == 0) return NO;` | 1 | 1 |
| `#pragma mark - LKBoundHTTP` | 1 | 1 |
| `return YES;` | 18 | 16 |
| `return NO;` | 37 | 36 |
| 文件行数 | 1339 | 1340 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉 helper 块（3 行注释 + 函数 + 尾空行），再把两处调用点（`\n` + 缩进 12 / 4 + 调用行）换回基线旧 7 行块（内部 for 体 +4 缩进）后，**与基线 `0c1e779` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与两处调用点外零改动。
2. **比较语义一致**：按版本段前 3 段逐位比较，缺位补 0；`v < e → YES`，`v > e → NO`，前三段全等 → YES。与基线两处块逐语句一致。
3. **调用时机一致**：调用点 1 仍在 `if (vi > si) {`（外层 `vi > si` 判定命中）分支内；调用点 2 仍在外层 for 循环走完后（`version == start` 情形）。
4. **返回值透传一致**：两处原本都是 `return YES;`（块内提前 `return YES/NO` 直接返回方法值），改为 `return DPCompareVersionToEnd(v, e);` 后返回值语义完全一致。

---

## 四、测试覆盖（`tests/test_uiopser_version_compare.py`，78 断言）

1. helper 形态：定义唯一；签名两参 `(NSArray<NSString*>* v, NSArray<NSString*>* e)`；体内 7 行（6 行块 + `return YES;`）逐行 == 期望；`return ` 恰 3（`return YES;` ×2、`return NO;` ×1）；循环上界 `j < 3`；保留两处 `if` 早退。
2. 位置序：`#import <stdlib.h>` < helper < `#pragma mark - LKBoundHTTP` < `+version:inStart:end:`。
3. 两调用点：在 `+version:inStart:end:` 体内 `return DPCompareVersionToEnd(v, e);` 恰 2 处（行级锚定：缩进 12 与 4）；体内旧 6 行关键字（`for (NSUInteger j...` / `NSInteger vj` / `NSInteger ej` / `if (vj < ej) return YES;` / `if (vj > ej) return NO;`）清零；保留段（空串判、三条 `componentsSeparatedByString:@"."`、外层 for i 及 `vi`/`si` 取值、`if (vi < si) return NO;`、`if (vi > si) {`、两处注释）全部在；调用顺序 12 缩进调用在 `if (vi > si) {` 之后、4 缩进调用在 `version == start` 注释之后。
4. 18 项计数：基线与当前双对拍（见 2.4 表）。
5. 文本重建等价：删 helper 块 + 两处调用换回基线旧 7 行（内部行 +4 缩进）→ `rebuilt == base`。
6. git 基线对拍 + 行数：固定 `BASE_COMMIT = "0c1e779"`（不用 HEAD）；基线无 `DPCompareVersionToEnd`、行数 1339 / 当前 1340。
7. Linux g++ 探针：抽 helper 原文 + 机械语法映射（`NSArray<NSString*>*` → `const NArray&`，`v.count` → `v.count()`，`[v[j] integerValue]` → `v[j].integerValue()`，`YES/NO` → `true/false`）+ 最小 stub，`g++ -std=c++11 -O0` 真编译真跑，覆盖 10 个用例：`15.0 < 26.0 → YES`、`26.0 > 15.0 → NO`、`15.0 == 15.0 → YES`、`15.0.1 > 15.0.0 → NO`、短数组补 0（`15` vs `15.0`、`15.0` vs `15`）→ YES、`15.0 < 15.0.1 → YES`、`15.0.2 > 15.0.1 → NO`、空 v → YES、空 e → NO，探针以 `uiopser_version_compare_probe OK` 收尾。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_uiopser_version_compare.py
# → [test_uiopser_version_compare] checks=78 fails=0

git diff 0c1e779 -- src/sample/UIOpserSvc.m
# → 15 insertions(+), 14 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（44 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout 0c1e779 -- src/sample/UIOpserSvc.m PROTOCOL.md
rm -f tests/test_uiopser_version_compare.py reports/round82_uiopser_version_compare.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `+version:inStart:end:` 的空串早退 `if (version.length == 0 || start.length == 0 || end.length == 0) return NO;`、三条 `componentsSeparatedByString:@"."`、外层 `for (NSUInteger i = 0; i < 3; i++)` 循环（`vi`/`si`/`ei` 取值、`if (vi < si) return NO;`、`if (vi > si) {`）、两处注释。
- `+isPACBypassRequired` / `+isPPLBypassRequired`（调用 `version:inStart:end:` 的上层判定）与 `DPSupportedRanges` / `DPSupportedDevices` / `flavorSupported:` / `catalog` 等其余 `Legacy1516Selector` 方法。
- `LKBoundHTTP`、`Legacy1516ExploitChoice`、`RemoteCall`、`RemotePointer`、`KeychainRemoteDumpResult`、`SDWebuiopser` 全部实现（含 `doRemoteCall*`、`remoteRead`/`remote_write` 系列）。

**风险**：无协议层改动；版本区间判定（`version:inStart:end:` 返回值）逐项不变，对外行为不变。
