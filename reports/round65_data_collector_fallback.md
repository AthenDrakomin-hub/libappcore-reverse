# 第 65 轮：DataCollector 两处「主查询失败回退」收口（CollectMemo / CollectSMS → SqliteToXmlWithFallback）

- 日期：2026-12-31
- 目标文件：`src/acquisition/DataCollector.cpp`（448 → 448 行，两处 9 行重试块合并为 1 个 helper + 两个 9 行调用）
- 新增测试：`tests/test_data_collector_fallback.py`（36 断言，全绿）
- 依赖：`<sqlite3.h>`（本机 `/usr/include/sqlite3.h` 实际存在，但 DataCollector.cpp 还依赖其它 iOS 头文件，整体不编）；沿用「源码静态对拍 + 片段探针真编译真跑」模式（探针只抽 helper 原文，SqliteToXml 换成可记账 stub）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `CollectMemo` | `SqliteToXml(path, "…FROM ZNOTE…", "notes", "note", {id,title,snippet,modified})` → `if (r.ok) return r;` → `SqliteToXml(path, "SELECT Z_PK, ZTITLE, ZSNIPPET FROM ZNOTEBODY…", "notes", "note", {id,title,snippet})` → `return r2;` | `return SqliteToXmlWithFallback(path, 主语句, 主列, 回退语句, 回退列, "notes", "note");` |
| `CollectSMS` | 同形两段（主 `message` 6 列 / 回退 `LEFT JOIN handle` 5 列） | `return SqliteToXmlWithFallback(path, 主语句, 主列, 回退语句, 回退列, "messages", "message");` |
| 新增 | — | `static CollectionResult SqliteToXmlWithFallback(dbPath, primarySql, primaryCols, fallbackSql, fallbackCols, rootTag, rowTag)` |

两处重试块逐行同形（只有 SQL 与列清单不同），收口后 **全文件 `SqliteToXml(` 只剩 3 处：1 定义 + helper 内 2 次调用**（`CollectMemo` / `CollectSMS` 体内直调清零）。

---

## 二、改动明细

### 2.1 新增 helper（`SqliteToXml` 之后、`// memo - 备忘录` 分节之前，行 144-156）

```cpp
// 先跑主查询, 未成功再跑版本兼容的回退查询并返回其结果（CollectMemo / CollectSMS 共用）
static CollectionResult SqliteToXmlWithFallback(const char* dbPath,
                                                const char* primarySql,
                                                const std::vector<std::string>& primaryCols,
                                                const char* fallbackSql,
                                                const std::vector<std::string>& fallbackCols,
                                                const std::string& rootTag,
                                                const std::string& rowTag) {
    CollectionResult r = SqliteToXml(dbPath, primarySql, rootTag, rowTag, primaryCols);
    if (r.ok) return r;
    return SqliteToXml(dbPath, fallbackSql, rootTag, rowTag, fallbackCols);
}
```

- 语义：主查询 `ok` 直接返回；否则返回回退查询的结果（**不论回退自身是否 ok**，与原 `return r2;` 一致）。
- 不做任何额外校验（不判 `dbPath`/`sql` 空 —— 与原来一致，原两处也不判，全部交给 `SqliteToXml` 内部 `if (!dbPath || FileSizeOf(dbPath) < 0)` 守卫）。

### 2.2 `CollectMemo` 改写（行 162-173）

```cpp
CollectionResult DataCollector::CollectMemo(const char* dbPath) {
    const char* path = dbPath ? dbPath : DefaultMemoDB();
    // notes.sqlite: ZNOTE(ZTITLE/ZSNIPPET/ZACCOUNT), ZATTACHMENT, ZACCOUNT
    // 不同 iOS 版本表名略有差异，优先 ZNOTE，失败回退 ZNOTEBODY
    return SqliteToXmlWithFallback(
        path,
        "SELECT Z_PK, ZTITLE, ZSNIPPET, ZMODIFICATIONDATE "
        "FROM ZNOTE ORDER BY ZMODIFICATIONDATE DESC LIMIT 2000",
        {"id", "title", "snippet", "modified"},
        "SELECT Z_PK, ZTITLE, ZSNIPPET FROM ZNOTEBODY ORDER BY Z_PK DESC LIMIT 2000",
        {"id", "title", "snippet"},
        "notes", "note");
}
```

### 2.3 `CollectSMS` 改写（行 180-197）

```cpp
CollectionResult DataCollector::CollectSMS(const char* dbPath) {
    const char* path = dbPath ? dbPath : DefaultSmsDB();
    // sms.db: message(ROWID, address, text, date, is_from_me, handle_id)
    // iOS 14+: message 表 address 字段仍在；iOS 16+ 用 handle + message 关联
    return SqliteToXmlWithFallback(
        path,
        "SELECT m.ROWID, m.address, m.text, m.date, m.is_from_me, m.service "
        "FROM message m ORDER BY m.date DESC LIMIT 5000",
        {"id", "address", "text", "date", "is_from_me", "service"},
        // iOS 16+ 结构: handle(id, address) JOIN message(ROWID, handle_id, text, date, is_from_me)
        "SELECT m.ROWID, h.address, m.text, m.date, m.is_from_me "
        "FROM message m LEFT JOIN handle h ON m.handle_id = h.ROWID "
        "ORDER BY m.date DESC LIMIT 5000",
        {"id", "address", "text", "date", "is_from_me"},
        "messages", "message");
}
```

### 2.4 计数与位置

| 符号 | 计数 | 位置 |
|---|---|---|
| `SqliteToXml(` | 3 | 行 98 定义 + 行 152 / 154 helper 内 2 次 |
| `SqliteToXmlWithFallback(` | 3 | 行 145 定义 + 行 165 / 183 调用 |
| `CollectionResult r2` | 0 | `CollectMemo` / `CollectSMS` 体内清零 |

位置序：`static CollectionResult SqliteToXml(`（行 98）< `static CollectionResult SqliteToXmlWithFallback(`（行 145）< `DataCollector::CollectMemo(`（行 162）< `DataCollector::CollectSMS(`（行 180）。

---

## 三、语义等价性核对

| 项 | 原行为 | 收口后 | 等价性 |
|---|---|---|---|
| 主查询调用 | `SqliteToXml(path, sql1, "notes", "note", cols1)` | helper 内 `SqliteToXml(dbPath, primarySql, rootTag, rowTag, primaryCols)`，实参由调用点逐项传入 | 相同 |
| 主成功短路 | `if (r.ok) return r;`（不再跑回退） | helper 内同句 | 相同 |
| 回退查询 | `SqliteToXml(path, sql2, root, row, cols2)` 后 `return r2;` | helper 内 `return SqliteToXml(...)`，直接返回回退结果 | 相同（回退自身 ok=false 时也照样返回，含其 error） |
| `dbPath` 为空时的默认路径 | 调用点先算 `path = dbPath ? dbPath : DefaultMemoDB()/DefaultSmsDB()` 再传 | 未动，仍由调用点算 | 相同 |
| 列名清单 | memo 主 4 列 `{id,title,snippet,modified}` / 回退 3 列 `{id,title,snippet}`；sms 主 6 列（含 `service`）/ 回退 5 列（无 `service`） | 逐项一致（顺序也一致） | 相同 |
| rootTag / rowTag | memo `"notes","note"`；sms `"messages","message"` | 同 | 相同 |
| 其它函数 | `CollectContacts` / `CollectLocation` / `CollectWallet` / `SendOverFd` / `XmlEscape` / `JsonEscape` | 未动 | 相同 |

---

## 四、测试对拍（`tests/test_data_collector_fallback.py`，36 断言）

1. **静态对拍**（`strip_comments` / `func_body` / `func_full`）
   - 前提：`DataCollector.cpp` / `DataCollector.h` 存在、`#include <sqlite3.h>`、`namespace acquisition {`、`} // namespace acquisition` 收尾。
   - helper 形态 6 条：`CollectionResult r = SqliteToXml(dbPath, primarySql, rootTag, rowTag, primaryCols);`、`if (r.ok) return r;`、`return SqliteToXml(dbPath, fallbackSql, rootTag, rowTag, fallbackCols);`、`SqliteToXml(` 计 2、次序「主查询 → 判断 → 回退」。
   - `CollectMemo` 8 条：`return SqliteToXmlWithFallback(`、`FROM ZNOTE ORDER BY ZMODIFICATIONDATE DESC LIMIT 2000`、`SELECT Z_PK, ZTITLE, ZSNIPPET FROM ZNOTEBODY ORDER BY Z_PK DESC LIMIT 2000`、主 4 列、回退 3 列、`"notes", "note");`；反向：函数体内 `SqliteToXml(` 与 `CollectionResult r2` 清零。
   - `CollectSMS` 8 条：同形（`FROM message m ORDER BY m.date DESC LIMIT 5000`、`LEFT JOIN handle h ON m.handle_id = h.ROWID`、主 6 列、回退 5 列、`"messages", "message");`）；反向同。
   - 计数：`SqliteToXml(` == 3、`SqliteToXmlWithFallback(` == 3。
   - 位置序：`SqliteToXml` < `SqliteToXmlWithFallback` < `CollectMemo` < `CollectSMS`。
2. **Linux 探针**（`.slb-scratch/data_collector_fallback_probe.cpp`，g++ -std=c++17 -O0 -Wall -Wextra 真编译真跑）
   - 抽 helper 原文；前置 stub：`struct CollectionResult { ok / format / content / records / error }` + 可记账 `SqliteToXml`（记录 4 次调用的 dbPath / sql / rootTag / rowTag / colNames，按 `g_return_ok[i]` 返回；`records = ok ? 10+i : 0`；失败时 error 带上该次 sql）。
   - ① 主成功：只调 1 次、dbPath / sql / root / row / 主列逐项正确、返回主 `content == "PRIMARY-XML"` 与 `records == 10`。
   - ② 主失败 → 回退成功：调 2 次、第 2 次 sql 为 fallbackSql、cols 为 3 列 `{id,title,snippet}`、root/row/db 与主相同、返回回退 `content == "FALLBACK-XML"` 与 `records == 11`。
   - ③ 两次都失败：仍调 2 次、返回回退结果（`ok == false`，error 含回退 sql 而非主 sql）。
   - ④ 主成功时绝不触发回退（`g_calls == 1`）。
   - ⑤ 主 4 列 / 回退 2 列：各自独立透传，列数 4 与 2、元素逐项一致。
   - 运行结果：`checks=36 fails=0`（探针输出 `data_collector_fallback_probe OK`）。

---

## 五、踩坑

1. 反向断言 `"SqliteToXml(" not in mbody` 之所以可行，是因为 `SqliteToXmlWithFallback(` 的 `SqliteToXml` 后面跟的是 `W` 不是 `(` —— 用 `SqliteToXml(` 字面量就能精确区分 `SqliteToXml(` 直调与 `SqliteToXmlWithFallback(` 转调，不要写成 `"SqliteToXml" not in mbody`。
2. 探针 stub 的 `SqliteToXml` 签名必须与真实函数完全同形（`const char* dbPath, const char* sql, const std::string& rootTag, const std::string& rowTag, const std::vector<std::string>& colNames`），否则 helper 原文编译报 no matching function。
3. `g_return_ok[4]` 数组容量 4 足够（探针最多 2 次调用/例）；失败时 stub error 拼上 `sql`，这样「③ 两次都失败」能直接断言返回的是**回退查询的 error**（不是主查询的），比只断言 `ok == false` 强。
4. 第 3 组断言里 `r.error.find("SELECT j FROM joined") != npos` 钉死了「返回的是回退结果」，等价于原 `return r2;` 行为。

---

## 六、未改项与遗留

- `DataCollector.cpp` 其余函数（`CollectContacts` / `CollectLocation` / `CollectWallet` / `SendOverFd` / `XmlEscape` / `JsonEscape` / `TimeToStr` / `ColumnText`）未动。
- `SqliteToXml` 内部 prepare 失败分支（`res.error = ... "prepare failed: "` + `sqlite3_close(db)`）与 `CollectContacts` 里的 `sqlite3_open_v2` 相似但上下文不同，未收口。
- `DataCollector.cpp` 扫到的其余重复 2 行块为统一分节注释（`// ====` 7 处）与 `res.ok = true; return res;` 结尾，不属收口面。
- 其他候选文件（`SockPortStrategy.cpp` 428 / `AgentKeyUnwrapper.cpp` 422 / 未巡检的 `.mm`/`.m`/`VersionSupport.cpp` / `KernelStructAccessor.cpp` 等）留待后续轮次。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_data_collector_fallback.py      # checks=36 fails=0
grep -n "SqliteToXml(\|SqliteToXmlWithFallback(" src/acquisition/DataCollector.cpp
# 预期：98(定义) 152 154(helper 内) | 145(定义) 165 183(调用)
```

本轮全量回归 27 个脚本全绿（见 commit 前输出）。
