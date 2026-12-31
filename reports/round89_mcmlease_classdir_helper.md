# 第 89 轮：MCMLease.m classDir switch 收口（MCMClassDirForClass）

- 日期：2026-12-31
- 目标文件：`src/mcm/MCMLease.m`（167 → 168 行；`git diff --stat`：17 insertions / 16 deletions）
- 新增测试：`tests/test_mcmlease_classdir_helper.py`（130 断言，全绿）
- 基线 commit：`7e92e94`（第 88 轮）
- 依赖：无新增（Foundation / ObjC；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended)`（置于 `#import <Foundation/Foundation.h>` 之后、`@implementation MCMLease` 之前；体内 switch 5 case + `default: break;` + 末尾 `return @"Data";`） |
| `initWithClass:identifier:group:part:flags:`（原行 23-30，6 分支） | `NSString* classDir; switch (cls) { …6 case… }` | `NSString* classDir = MCMClassDirForClass(cls, YES);`（缩进 8） |
| `enumerateIdentifiersForClass:`（原行 117-122，4 分支） | `NSString* classDir; switch (cls) { …3 case + default… }` | `NSString* classDir = MCMClassDirForClass(cls, NO);`（缩进 4） |

收口后剥注释全文件 `switch (cls) {` **2 → 1**（仅 helper 内）、`case MCMContainerClass` **8 → 5**、`default:` **2 → 1**、`classDir = @"…"` 六个旧 case 赋值行全清零；新增 `MCMClassDirForClass(` **3**（1 定义 + 2 调用）。

**语义等价关键**：两处原 switch 不同形 —— 前者（init）有 Temporary / Cache 两个专门分支；后者（enumerate）没有，Temporary / Cache 走 `default: classDir = @"Data";`。helper 用 `BOOL extended` 区分：`extended=YES` 时 Temporary/Cache 分别返 `@"Data/Temporary"` / `@"Data/Caches"`；`extended=NO` 时二者 `break` 出 switch 回落末尾 `return @"Data";`，与原 default 语义逐项一致。

---

## 二、改动明细

### 2.1 新增 helper（行 7-19）

```objc
// 第 89 轮：initWithClass: 与 enumerateIdentifiersForClass: 两处 classDir switch 收口。
// extended=YES：覆盖 Temporary / Cache（initWithClass: 原 6 分支语义）；
// extended=NO：Temporary / Cache 回落 default @"Data"（enumerateIdentifiersForClass: 原 4 分支语义）。
static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended) {
    switch (cls) {
        case MCMContainerClassApplication: return @"Application";
        case MCMContainerClassData: return @"Data/Application";
        case MCMContainerClassGroup: return @"Data/Group";
        case MCMContainerClassTemporary: if (extended) return @"Data/Temporary"; break;
        case MCMContainerClassCache: if (extended) return @"Data/Caches"; break;
        default: break;
    }
    return @"Data";
}
```

### 2.2 调用点 1（`initWithClass:`，行 36-37）

```objc
        // 构造容器根路径
        NSString* base = @"/var/mobile/Containers";
        NSString* classDir = MCMClassDirForClass(cls, YES);
```

### 2.3 调用点 2（`enumerateIdentifiersForClass:`，行 122-123）

```objc
    NSString* base = @"/var/mobile/Containers";
    NSString* classDir = MCMClassDirForClass(cls, NO);
```

### 2.4 计数对照（剥注释后）

| 计数键 | 基线 `7e92e94` | 当前 |
|---|---|---|
| `switch (cls) {` | 2 | 1 |
| `case MCMContainerClassApplication: classDir = @"Application"; break;` | 2 | 0 |
| `case MCMContainerClassData: classDir = @"Data/Application"; break;` | 2 | 0 |
| `case MCMContainerClassGroup: classDir = @"Data/Group"; break;` | 2 | 0 |
| `case MCMContainerClassTemporary: classDir = @"Data/Temporary"; break;` | 1 | 0 |
| `case MCMContainerClassCache: classDir = @"Data/Caches"; break;` | 1 | 0 |
| `default: classDir = @"Data"; break;` | 2 | 0 |
| `NSString* classDir;` | 2 | 0 |
| `NSString* classDir = MCMClassDirForClass(cls, YES);` | 0 | 1 |
| `NSString* classDir = MCMClassDirForClass(cls, NO);` | 0 | 1 |
| `MCMClassDirForClass(` | 0 | 3（1 定义 + 2 调用） |
| `static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended) {` | 0 | 1 |
| `case MCMContainerClassApplication: return @"Application";` | 0 | 1 |
| `case MCMContainerClassData: return @"Data/Application";` | 0 | 1 |
| `case MCMContainerClassGroup: return @"Data/Group";` | 0 | 1 |
| `case MCMContainerClassTemporary: if (extended) return @"Data/Temporary"; break;` | 0 | 1 |
| `case MCMContainerClassCache: if (extended) return @"Data/Caches"; break;` | 0 | 1 |
| `default: break;` | 0 | 1 |
| `return @"Data";` | 0 | 1 |
| `@"/var/mobile/Containers"` | 2 | 2 |
| `leaseForClass:` | 3 | 3 |
| `NSLog(@"MCMLease` | 2 | 2 |
| `enumerateIdentifiersForClass:` | 2 | 2 |
| `enumerateContainersOfClass:` | 2 | 2 |
| `MCMFilzaStart` | 2 | 2 |
| `MCMEnsureState` | 2 | 2 |
| `MCMBridge` | 2 | 2 |
| `dispatch_once` | 2 | 2 |
| `activate:` | 2 | 2 |
| `invalidate` | 3 | 3 |
| `case MCMContainerClass` | 8 | 5 |
| `default:` | 2 | 1 |
| 文件行数 | 167 | 168 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉 helper 段（3 行注释 + 函数 + 尾空行），再把两处 `NSString* classDir = MCMClassDirForClass(cls, YES/NO);` 换回基线旧 switch 块后，**与基线 `7e92e94` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与两处调用点外零改动。
2. **init 路径逐类一致**（`extended=YES` 对拍基线 6 分支 switch）：
   | cls | 基线 `classDir` | 当前 |
   |---|---|---|
   | Application (1) | `@"Application"` | `@"Application"` |
   | Data (2) | `@"Data/Application"` | `@"Data/Application"` |
   | Group (3) | `@"Data/Group"` | `@"Data/Group"` |
   | Temporary (4) | `@"Data/Temporary"` | `@"Data/Temporary"` |
   | Cache (5) | `@"Data/Caches"` | `@"Data/Caches"` |
   | 其他 | `@"Data"` | `@"Data"` |
3. **enumerate 路径逐类一致**（`extended=NO` 对拍基线 4 分支 switch）：
   | cls | 基线 `classDir` | 当前 |
   |---|---|---|
   | Application (1) | `@"Application"` | `@"Application"` |
   | Data (2) | `@"Data/Application"` | `@"Data/Application"` |
   | Group (3) | `@"Data/Group"` | `@"Data/Group"` |
   | Temporary (4) | `@"Data"`（default） | `@"Data"`（break → 末尾 return） |
   | Cache (5) | `@"Data"`（default） | `@"Data"`（break → 末尾 return） |
   | 其他 | `@"Data"` | `@"Data"` |
4. **路径拼装不变**：`initWithClass:` 的 `group` / `identifier` 两分支 `_rootPath` 拼装串逐字保留；`enumerateIdentifiersForClass:` 的 `[base stringByAppendingPathComponent:classDir]` 与 `contentsOfDirectoryAtPath:path error:nil` 逐字保留。
5. **默认值兜底一致**：`default: break;` + `return @"Data";` 覆盖全部未列类值（含 0 / 6 / 99），与基线 `default: classDir = @"Data";` 一致。
6. **不改任何接口**：`include/mcm/MCMLease.h` 未动 —— 枚举（`MCMContainerClass` 1..5、`MCMContainerPart` 1..3）与类接口逐项不变。

---

## 四、测试覆盖（`tests/test_mcmlease_classdir_helper.py`，130 断言）

1. helper 形态：定义唯一；签名 `static NSString* MCMClassDirForClass(MCMContainerClass cls, BOOL extended)`；体内行级一致（`switch (cls) {` + 5 case + `default: break;` + `}` + `return @"Data";`）；恰 1 个 `switch (cls)`；恰 5 个 `case MCMContainerClass`；恰 6 个 `return `（3 固定 + 2 extended + 1 兜底）；Temporary / Cache 两条 `if (extended) return ...; break;` 逐字一致；`default: break;`；末尾 `return @"Data";`；file-local static；第二参 `BOOL extended`。
2. 位置序：`#import <Foundation/Foundation.h> < helper < @implementation MCMLease < initWithClass: < @implementation MCMSharedAPI < enumerateIdentifiersForClass: < MCMFilzaStart`。
3. 两调用点：行级锚定（缩进 8 的 YES 调用 / 缩进 4 的 NO 调用）；`initWithClass:` 体内恰 1 处 YES 且不含 NO；`enumerateIdentifiersForClass:` 体内恰 1 处 NO 且不含 YES；两方法体内旧 switch 清零（`switch (cls) {` / `classDir = @"Application"; break;` / `default: classDir = @"Data"; break;` / `NSString* classDir;`）；保留段（`base` 赋值 / group 分支 / 两条 `_rootPath` 拼装 / `stringByAppendingPathComponent:classDir` / `contentsOfDirectoryAtPath:path error:nil` / `return contents ?: @[];`）；`initWithClass:` 内顺序 base < classDir < `_rootPath`；全文件 `switch (cls) {` 只剩 helper 内 1 处、`classDir = @` 清零；`leaseForClass:` / `partDomain:` / `activate:` / `invalidate` / `dealloc` / `sharedAPI` / `enumerateContainersOfClass:` / `MCMFilzaStart` / `MCMEnsureState` / `MCMBridge` 保留。
4. 32 项计数：基线与当前双对拍（见 2.4 表）。
5. 文本重建等价：删 helper 段 + 两处调用换回基线旧 switch → `rebuilt == base`。
6. git 基线对拍 + 行数：固定 `BASE_COMMIT = "7e92e94"`（不用 HEAD）；基线无 `MCMClassDirForClass`、行数 167 / 当前 168。
7. Linux g++ 探针：抽 helper 原文映射成 C++（`NSString*`→`const char*` / `BOOL`→`bool` / `@"..."`→`"..."` / `MCMContainerClass` 枚举 stub 1..5），`g++ -std=c++11 -O0` 真编译真跑：
   - 对 cls ∈ {0,1,2,3,4,5,6,99} × extended ∈ {true,false} 共 16 组，逐一与基线两个 switch 的参考实现（`ref_init` 6 分支 / `ref_enum` 4 分支）`strcmp` 逐字比对
   - 显式断言：`extended=false` 时 Temporary/Cache → `"Data"`；`extended=true` 时 Temporary → `"Data/Temporary"`、Cache → `"Data/Caches"`；cls=0/99 恒 `"Data"`；Application/Data/Group 两态一致
   探针以 `mcmlease_classdir_probe OK` 收尾。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_mcmlease_classdir_helper.py
# → [test_mcmlease_classdir_helper] checks=130 fails=0

git diff 7e92e94 -- src/mcm/MCMLease.m
# → 17 insertions(+), 16 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（51 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout 7e92e94 -- src/mcm/MCMLease.m PROTOCOL.md
rm -f tests/test_mcmlease_classdir_helper.py reports/round89_mcmlease_classdir_helper.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `MCMLease` 类：`-initWithClass:identifier:group:part:flags:` 的 `_containerClass` / `_identifier` / `_active` 初始化与两条 `_rootPath` 拼装（group / identifier）、`+leaseForClass:identifier:group:part:flags:error:`、`+leaseForClass:identifier:group:part:partDomain:flags:error:`（`partDomain` 版本）、`-activate:`（含 `NSError errorWithDomain:@"MCMLease" code:404` 构造）、`-invalidate`、`-dealloc`。
- `MCMSharedAPI` 类：`+sharedAPI`（`dispatch_once` 单例）、`-enumerateIdentifiersForClass:` 的 `base` / `path` / `contents` 枚举与 `return contents ?: @[];`、`-enumerateContainersOfClass:`。
- 全局函数：`MCMFilzaStart`（classes 数组 + 两层循环 `[api enumerateContainersOfClass:]` / `[lease activate:nil]`）、`MCMEnsureState`、`MCMBridge`。
- `include/mcm/MCMLease.h`：`MCMContainerClass` / `MCMContainerPart` 枚举、`MCMLease` / `MCMSharedAPI` 接口、三个全局函数声明（未改）。
- 基线 167 行文件其余所有行（文本重建等价已证明）。

**风险**：无协议层改动；classDir 映射逐类不变（含 enumerate 路径对 Temporary/Cache 的原 default `@"Data"` 回落），`_rootPath` 与目录枚举路径不变。`MCMLease.m` 此前无任何测试引用（第 88 轮巡检「未被 test 引用的 src 文件」清单），本轮首次纳入回归。
