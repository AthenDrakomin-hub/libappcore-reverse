# 第 87 轮：DataCollector.cpp prepare 失败分支收口（APPrepareFailed）

- 日期：2026-12-31
- 目标文件：`src/acquisition/DataCollector.cpp`（448 → 455 行；`git diff --stat`：13 insertions / 6 deletions）
- 新增测试：`tests/test_datacollector_prepare_failed.py`（89 断言，全绿）
- 基线 commit：`fa24f57`（第 86 轮）
- 依赖：无新增（C++ / sqlite3；Linux 有 sqlite3.h → 片段探针用 stub 替代 sqlite3）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db)`（置于 `ColumnText` 之后、「通用 SQL 采集」注释之前；体内 3 行） |
| `SqliteToXml`（原行 116-120） | 3 行 `res.error = ...` + `sqlite3_close(db);` + `return res;` | `return APPrepareFailed(res, db);`（缩进 8） |
| `CollectContacts` fallback 内层（原行 236-240） | 同形块 | `return APPrepareFailed(res, db);`（缩进 12） |

收口后剥注释全文件 `res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);` **2 → 1**、`sqlite3_close(db);` **6 → 5**、`return res;` **12 → 11**；新增 `APPrepareFailed(` **3**（1 定义 + 2 调用）。

---

## 二、改动明细

### 2.1 新增 helper（行 97-106，`ColumnText` 之后、「通用 SQL 采集」注释之前）

```cpp
// 第 87 轮：SqliteToXml(115-120) 与 CollectContacts(236-240) 两处逐字同形的 3 行 prepare 失败分支
// （res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);
//   sqlite3_close(db);
//   return res;）
// → 收口为文件内 static 函数 APPrepareFailed（引用入参保留 res 已设字段，按值返回）。
static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db) {
    res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);
    sqlite3_close(db);
    return res;
}
```

### 2.2 调用点 1（`SqliteToXml`，行 127-129）

```cpp
    sqlite3_stmt* st = nullptr;
    if (sqlite3_prepare_v2(db, sql, -1, &st, nullptr) != SQLITE_OK) {
        return APPrepareFailed(res, db);
    }
```

### 2.3 调用点 2（`CollectContacts` fallback 内层，行 245-247）

```cpp
        if (sqlite3_prepare_v2(db, sql2, -1, &st, nullptr) != SQLITE_OK) {
            return APPrepareFailed(res, db);
        }
```

### 2.4 计数对照（剥注释后）

| 计数键 | 基线 `fa24f57` | 当前 |
|---|---|---|
| `res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);` | 2 | 1（仅 helper 内） |
| `sqlite3_close(db);` | 6 | 5 |
| `return APPrepareFailed(res, db);` | 0 | 2 |
| `APPrepareFailed(` | 0 | 3（1 定义 + 2 调用） |
| `static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db) {` | 0 | 1 |
| `return res;` | 12 | 11 |
| `sqlite3_prepare_v2(` | 3 | 3 |
| `res.format = "xml";` | 1 | 1 |
| `res.format = "vcf";` | 1 | 1 |
| `res.format = "json";` | 2 | 2 |
| `if (db) sqlite3_close(db);` | 2 | 2 |
| `sqlite3_finalize(st);` | 2 | 2 |
| `const char* sql2 = "SELECT ROWID, First, Last FROM ABPerson ORDER BY ROWID";` | 1 | 1 |
| `if (sqlite3_prepare_v2(db, sql2, -1, &st, nullptr) != SQLITE_OK) {` | 1 | 1 |
| `if (sqlite3_prepare_v2(db, sql, -1, &st, nullptr) != SQLITE_OK) {` | 2 | 2 |
| `res.error = std::string("db not found: ")` | 2 | 2 |
| `"sqlite open failed"` | 1 | 1 |
| `std::ostringstream xml;` | 1 | 1 |
| `std::ostringstream vcf;` | 1 | 1 |
| `static std::string ColumnText(` | 1 | 1 |
| `static CollectionResult SqliteToXml(` | 1 | 1 |
| `CollectionResult DataCollector::CollectContacts(const char* dbPath) {` | 1 | 1 |
| 文件行数 | 448 | 455 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉 helper 段（4 行注释 + 函数 + 尾空行），再把两处调用换回基线旧 3 行后，**与基线 `fa24f57` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与两处调用点外零改动。
2. **字段保留一致**：旧代码写 `res.error`（`format` 等字段早已设置：`"xml"` / `"vcf"`）后 `return res;` 返回该 res 的拷贝；新代码以 `CollectionResult& res` 引用写入同一对象再 `return res;` 返回拷贝 —— `ok` / `format` / `content` / `records` 等已设字段逐项保留。
3. **关库时机一致**：旧 `sqlite3_close(db);` 在 `return res;` 之前；新 helper 内顺序 `res.error = ...` → `sqlite3_close(db);` → `return res;`，逐条相同。
4. **错误串一致**：`std::string("prepare failed: ") + sqlite3_errmsg(db)` 不变（错误信息文本、前缀、`sqlite3_errmsg` 调用时机都在 `sqlite3_close` 之前）。
5. **fallback 结构一致**：`CollectContacts` 的 sql2 回退分支（`// 回退: 最简结构` + `const char* sql2` + 内层 prepare 判）原样保留，只把内层失败体换成 `return APPrepareFailed(res, db);`。
6. **返回值类型一致**：`APPrepareFailed` 返回 `CollectionResult`，两方法返回类型也是 `CollectionResult`。

---

## 四、测试覆盖（`tests/test_datacollector_prepare_failed.py`，89 断言）

1. helper 形态：定义唯一；签名 `static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db)`；体内 3 行逐行一致；恰 1 个 `return `；无 `if (`；含 `sqlite3_errmsg(db)` / `sqlite3_close(db);` / `std::string("prepare failed: ")`；入参 `CollectionResult& res` 为引用；file-local static。
2. 位置序：`namespace acquisition {` < `ColumnText` < helper < 「通用 SQL 采集」注释 < `SqliteToXml` < `CollectContacts`。
3. 两调用点：`return APPrepareFailed(res, db);` 行级锚定（缩进 8 / 12）、`SqliteToXml` 与 `CollectContacts` 体内各恰 1 处；旧 8 缩进与 12 缩进 3 行块清零；保留段（`sql2` 回退串 / `// 回退: 最简结构` / 首次 prepare 判 / `sqlite3_finalize(st);` / `res.format = "xml"|"vcf";`）逐项在；两函数正常路径独立行 `sqlite3_close(db);` 各 1 处、`if (db) sqlite3_close(db);` 保留。
4. 22 项计数：基线与当前双对拍（见 2.4 表）。
5. 文本重建等价：删 helper 段 + 两处调用换回旧 3 行 → `rebuilt == base`（注意：先替换缩进 12 的调用，再替换缩进 8 的，否则 8 缩进串会命中 12 缩进行内的子串）。
6. git 基线对拍 + 行数：固定 `BASE_COMMIT = "fa24f57"`（不用 HEAD）；基线无 `APPrepareFailed`、行数 448 / 当前 455。
7. Linux g++ 探针：抽 helper 原文 + `CollectionResult` 结构（ok / format / content / records / error）+ `sqlite3` stub（`sqlite3_errmsg` 返回可控 errmsg、`sqlite3_close` 记录调用次数与末次参数），`g++ -std=c++11 -O0` 真编译真跑，覆盖：
   - 第一次调用：`out.error == "prepare failed: boom"`；`format` / `content` / `records` / `ok` 全部保留；`sqlite3_close` 恰调 1 次且参数 == `&db`；入参 `res.error` 被写入（引用语义）
   - 第二次调用：errmsg 变化（`"no such table: ABPerson"`）+ 另一 db + 空字段 → `error` 拼接正确、其余字段仍为默认值、close 计数重算为 1 且参数 == `&db2`、第一次返回值不被影响
   探针以 `datacollector_prepare_failed_probe OK` 收尾。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_datacollector_prepare_failed.py
# → [test_datacollector_prepare_failed] checks=89 fails=0

git diff fa24f57 -- src/acquisition/DataCollector.cpp
# → 13 insertions(+), 6 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（49 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout fa24f57 -- src/acquisition/DataCollector.cpp PROTOCOL.md
rm -f tests/test_datacollector_prepare_failed.py reports/round87_datacollector_prepare_failed.md
```

---

## 六、未动面 / 回滚

**未动面**：

- 工具函数：`FileSizeOf` / `TimeToStr` / `ColumnText` / `VcfEscape` / `XmlEscape` / `JsonEscape`。
- `SqliteToXml`：`db not found` 与 `sqlite open failed` 两处早退、`sqlite3_prepare_v2` 首次调用、XML 拼行循环、`sqlite3_finalize(st)` + `sqlite3_close(db)` 正常路径、`res.content` / `res.ok = true`。
- `CollectContacts`：`db not found` 与 `sqlite open failed` 两处早退、主 SQL（`ABPerson` LEFT JOIN `ABMultiValue` 两表 phone/email）、`// 回退: 最简结构` 与 `sql2` 回退、VCF 拼行循环（`BEGIN:VCARD` / `X-ROWID` / `FN` / `N` / `TEL;TYPE=CELL` / `EMAIL` / `END:VCARD`）、末尾 `vcf << "END:VCARD\n"` 兼容标记。
- `CollectMemo` / `CollectSMS` / `CollectLocation` / `CollectWallet` 其余采集方法（含第 65 轮收口的 `SqliteToXmlWithFallback` 调用点）。
- `include/acquisition/DataCollector.h`（`CollectionResult` 结构定义与 `DataCollector` 类声明）未改。

**风险**：无协议层改动；prepare 失败时错误串、关库时机与返回 res 的字段逐项不变，采集输出不变。
