#!/usr/bin/env python3
"""test_data_collector_fallback.py — 第 65 轮：DataCollector 两处「主查询失败回退」收口对拍

第 65 轮把 src/acquisition/DataCollector.cpp 里 CollectMemo / CollectSMS 两处同形的
  CollectionResult r = SqliteToXml(path, sql1, root, row, cols1);
  if (r.ok) return r;
  CollectionResult r2 = SqliteToXml(path, sql2, root, row, cols2);
  return r2;
收口为：
  static CollectionResult SqliteToXmlWithFallback(dbPath, primarySql, primaryCols,
                                                  fallbackSql, fallbackCols, rootTag, rowTag)

做五件事：
  1. 断言 helper 签名与体内形态（调 SqliteToXml → if (r.ok) return r; → 回退再调）
  2. 断言 CollectMemo / CollectSMS 只做「转调 SqliteToXmlWithFallback」，并保留各自的 SQL 与列
     正向 4 条 ×2 + 反向：函数体内不再直调 SqliteToXml(
  3. 计数：SqliteToXml( == 3（1 定义 + helper 内 2 次）、SqliteToXmlWithFallback( == 3（1 定义 + 2 调用）
  4. 位置：SqliteToXml < SqliteToXmlWithFallback < CollectMemo < CollectSMS
  5. Linux 探针：抽 helper 原文 + CollectionResult / SqliteToXml 最小 stub 真编译真跑：
     主成功（调 1 次、参数逐项、返回主结果）、主失败回退成功（调 2 次、第 2 次参数是 fallbackSql/fallbackCols）、
     两次都失败（返回回退结果）、主成功时不跑回退

文件依赖 <sqlite3.h>（本机无开发头），故主体为源码静态对拍 + 片段探针。

运行: python3 tests/test_data_collector_fallback.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/acquisition/DataCollector.cpp"
HEADER = ROOT / "include/acquisition/DataCollector.h"
SCRATCH = ROOT / ".slb-scratch"

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return text


def func_body(src, sig):
    i = src.find(sig)
    if i < 0:
        return None
    j = src.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[j:k + 1]
    return None


def func_full(src, sig):
    i = src.find(sig)
    if i < 0:
        return None
    j = src.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    return None


PROBE = r'''
#include <string>
#include <vector>
#include <cstdio>

struct CollectionResult {
    bool ok = false;
    std::string format;
    std::string content;
    size_t records = 0;
    std::string error;
};

static int g_calls = 0;
static std::string g_db[4];
static std::string g_sql[4];
static std::string g_root[4];
static std::string g_row[4];
static std::vector<std::string> g_cols[4];
static bool g_return_ok[4] = {false, false, false, false};
static std::string g_return_content[4];

static CollectionResult SqliteToXml(const char* dbPath, const char* sql,
                                    const std::string& rootTag, const std::string& rowTag,
                                    const std::vector<std::string>& colNames) {
    int i = g_calls;
    if (i < 4) {
        g_db[i] = dbPath ? dbPath : "(null)";
        g_sql[i] = sql ? sql : "(null)";
        g_root[i] = rootTag;
        g_row[i] = rowTag;
        g_cols[i] = colNames;
    }
    ++g_calls;
    CollectionResult r;
    if (i < 4) {
        r.ok = g_return_ok[i];
        r.content = g_return_content[i];
        r.format = "xml";
        r.records = r.ok ? (size_t)(10 + i) : 0;
        if (!r.ok) r.error = std::string("stub-fail-") + (sql ? sql : "");
    }
    return r;
}

static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}
static void reset(void) {
    g_calls = 0;
    for (int i = 0; i < 4; i++) {
        g_db[i].clear(); g_sql[i].clear(); g_root[i].clear(); g_row[i].clear();
        g_cols[i].clear(); g_return_ok[i] = false; g_return_content[i].clear();
    }
}

int main(void) {
    // ---- 1. 主查询成功：只调 1 次，参数逐项透传，返回主结果 ----
    reset();
    g_return_ok[0] = true; g_return_content[0] = "PRIMARY-XML";
    {
        CollectionResult r = SqliteToXmlWithFallback(
            "/db/notes.sqlite",
            "SELECT a FROM T1",
            {"id", "title"},
            "SELECT b FROM T2",
            {"id"},
            "notes", "note");
        chk(g_calls == 1, "主成功只应调 SqliteToXml 1 次");
        chk(g_db[0] == "/db/notes.sqlite", "dbPath 透传");
        chk(g_sql[0] == "SELECT a FROM T1", "第 1 次应为主 SQL");
        chk(g_root[0] == "notes" && g_row[0] == "note", "rootTag/rowTag 透传（第 1 次）");
        chk(g_cols[0].size() == 2 && g_cols[0][0] == "id" && g_cols[0][1] == "title",
            "第 1 次应为主列 primaryCols");
        chk(r.ok == true, "主成功应返回 ok");
        chk(r.content == "PRIMARY-XML", "应返回主查询结果 content");
        chk(r.records == 10, "应返回主查询结果 records");
    }

    // ---- 2. 主失败 → 回退成功：调 2 次，第 2 次参数正确，返回回退结果 ----
    reset();
    g_return_ok[0] = false;
    g_return_ok[1] = true; g_return_content[1] = "FALLBACK-XML";
    {
        CollectionResult r = SqliteToXmlWithFallback(
            "/db/notes.sqlite",
            "SELECT a FROM T1",
            {"id", "title", "snippet", "modified"},
            "SELECT b FROM T2",
            {"id", "title", "snippet"},
            "notes", "note");
        chk(g_calls == 2, "主失败回退应调 SqliteToXml 2 次");
        chk(g_sql[0] == "SELECT a FROM T1", "第 1 次为主 SQL");
        chk(g_sql[1] == "SELECT b FROM T2", "第 2 次为 fallbackSql");
        chk(g_cols[1].size() == 3 && g_cols[1][0] == "id" && g_cols[1][2] == "snippet",
            "第 2 次应为 fallbackCols（3 列）");
        chk(g_root[1] == "notes" && g_row[1] == "note", "回退调用 rootTag/rowTag 与主相同");
        chk(g_db[1] == "/db/notes.sqlite", "回退调用 dbPath 与主相同");
        chk(r.ok == true, "回退成功应返回 ok");
        chk(r.content == "FALLBACK-XML", "应返回回退结果 content");
        chk(r.records == 11, "应返回回退结果 records");
    }

    // ---- 3. 两次都失败：仍调 2 次，返回回退结果（含其 error）----
    reset();
    g_return_ok[0] = false;
    g_return_ok[1] = false;
    {
        CollectionResult r = SqliteToXmlWithFallback(
            "/db/sms.db",
            "SELECT m FROM message",
            {"id", "address", "text", "date", "is_from_me", "service"},
            "SELECT j FROM joined",
            {"id", "address", "text", "date", "is_from_me"},
            "messages", "message");
        chk(g_calls == 2, "两次都失败仍调 2 次");
        chk(g_sql[1] == "SELECT j FROM joined", "第 2 次仍为 fallbackSql");
        chk(r.ok == false, "两次都失败应返回 ok=false");
        chk(r.error.find("SELECT j FROM joined") != std::string::npos,
            "应返回回退查询的 error（不是主查询的）");
        chk(g_root[1] == "messages" && g_row[1] == "message", "SMS 调用点 rootTag/rowTag 正确");
    }

    // ---- 4. 主成功时绝不跑回退：第 2 次调用计数器必须为 0 ----
    reset();
    g_return_ok[0] = true;
    {
        SqliteToXmlWithFallback("/db/x", "P", {"a"}, "F", {"b"}, "r", "w");
        chk(g_calls == 1, "主成功不应触发回退调用");
    }

    // ---- 5. 列表长度不同（主 4 / 回退 3）各自独立透传 ----
    reset();
    g_return_ok[0] = false;
    g_return_ok[1] = true;
    {
        SqliteToXmlWithFallback("/db/notes.sqlite", "P", {"a", "b", "c", "d"}, "F", {"x", "y"},
                                "r", "w");
        chk(g_cols[0].size() == 4 && g_cols[1].size() == 2, "主/回退列数各自独立透传");
        chk(g_cols[0][3] == "d" && g_cols[1][1] == "y", "列内容逐项正确");
    }

    printf("data_collector_fallback_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = CPP.read_text(encoding="utf-8")
    code = strip_comments(src)

    # ---------- 0. 前提 ----------
    check(CPP.exists(), "DataCollector.cpp 存在")
    check(HEADER.exists(), "DataCollector.h 存在")
    check("#include <sqlite3.h>" in code, "仍 include <sqlite3.h>")
    check("namespace acquisition {" in code, "仍 namespace acquisition")
    check("} // namespace acquisition" in src, "仍以 } // namespace acquisition 收尾")

    # ---------- 1. helper 形态 ----------
    hb = func_body(code, "static CollectionResult SqliteToXmlWithFallback(")
    check(hb is not None, "缺 SqliteToXmlWithFallback（第 65 轮）")
    if hb:
        check("CollectionResult r = SqliteToXml(dbPath, primarySql, rootTag, rowTag, primaryCols);" in hb,
              "helper 缺 SqliteToXml(dbPath, primarySql, rootTag, rowTag, primaryCols)")
        check("if (r.ok) return r;" in hb, "helper 缺 if (r.ok) return r;")
        check("return SqliteToXml(dbPath, fallbackSql, rootTag, rowTag, fallbackCols);" in hb,
              "helper 缺回退调用 SqliteToXml(dbPath, fallbackSql, rootTag, rowTag, fallbackCols)")
        check(hb.count("SqliteToXml(") == 2, "helper 内 SqliteToXml( 应正好 2 次")
        check(hb.find("SqliteToXml(dbPath, primarySql") < hb.find("if (r.ok) return r;") <
              hb.find("SqliteToXml(dbPath, fallbackSql"), "主查询 → 判断 → 回退 次序应正确")

    # ---------- 2. CollectMemo ----------
    mbody = func_body(code, "CollectionResult DataCollector::CollectMemo(const char* dbPath)")
    check(mbody is not None, "CollectMemo 存在")
    if mbody:
        check("return SqliteToXmlWithFallback(" in mbody, "CollectMemo 未转调 SqliteToXmlWithFallback")
        check("FROM ZNOTE ORDER BY ZMODIFICATIONDATE DESC LIMIT 2000" in mbody,
              "CollectMemo 缺主查询 ZNOTE 语句")
        check("SELECT Z_PK, ZTITLE, ZSNIPPET FROM ZNOTEBODY ORDER BY Z_PK DESC LIMIT 2000" in mbody,
              "CollectMemo 缺回退查询 ZNOTEBODY 语句")
        check('{"id", "title", "snippet", "modified"}' in mbody, "CollectMemo 缺主查询 4 列")
        check('{"id", "title", "snippet"}' in mbody, "CollectMemo 缺回退查询 3 列")
        check('"notes", "note");' in mbody, "CollectMemo 缺 rootTag/rowTag")
        check("SqliteToXml(" not in mbody, "CollectMemo 仍残留直接 SqliteToXml( 调用")
        check("CollectionResult r2" not in mbody, "CollectMemo 仍残留旧的 r2 变量")

    # ---------- 3. CollectSMS ----------
    sbody = func_body(code, "CollectionResult DataCollector::CollectSMS(const char* dbPath)")
    check(sbody is not None, "CollectSMS 存在")
    if sbody:
        check("return SqliteToXmlWithFallback(" in sbody, "CollectSMS 未转调 SqliteToXmlWithFallback")
        check("FROM message m ORDER BY m.date DESC LIMIT 5000" in sbody,
              "CollectSMS 缺主查询 message 语句")
        check("LEFT JOIN handle h ON m.handle_id = h.ROWID" in sbody,
              "CollectSMS 缺回退查询 JOIN handle 语句")
        check('{"id", "address", "text", "date", "is_from_me", "service"}' in sbody,
              "CollectSMS 缺主查询 6 列")
        check('{"id", "address", "text", "date", "is_from_me"}' in sbody,
              "CollectSMS 缺回退查询 5 列")
        check('"messages", "message");' in sbody, "CollectSMS 缺 rootTag/rowTag")
        check("SqliteToXml(" not in sbody, "CollectSMS 仍残留直接 SqliteToXml( 调用")
        check("CollectionResult r2" not in sbody, "CollectSMS 仍残留旧的 r2 变量")

    # ---------- 4. 计数与位置 ----------
    check(code.count("SqliteToXml(") == 3,
          f"SqliteToXml( 计数应为 3（1 定义 + helper 内 2 次），实际 {code.count('SqliteToXml(')}")
    check(code.count("SqliteToXmlWithFallback(") == 3,
          f"SqliteToXmlWithFallback( 计数应为 3（1 定义 + 2 调用），实际 {code.count('SqliteToXmlWithFallback(')}")
    i_def = src.find("static CollectionResult SqliteToXml(const char* dbPath,")
    i_help = src.find("static CollectionResult SqliteToXmlWithFallback(")
    i_memo = src.find("CollectionResult DataCollector::CollectMemo(")
    i_sms = src.find("CollectionResult DataCollector::CollectSMS(")
    check(0 < i_def < i_help < i_memo < i_sms,
          f"位置应为 SqliteToXml < SqliteToXmlWithFallback < CollectMemo < CollectSMS（实际 {i_def}/{i_help}/{i_memo}/{i_sms}）")

    # ---------- 5. Linux 探针 ----------
    helper_full = func_full(code, "static CollectionResult SqliteToXmlWithFallback(")
    if helper_full:
        probe = SCRATCH / "data_collector_fallback_probe.cpp"
        SCRATCH.mkdir(parents=True, exist_ok=True)
        head, sep, tail = PROBE.partition("static int fails = 0;")
        probe_src = (
            "#include <cstdint>\n#include <cstring>\n\n"
            + head + "\n\n" + helper_full + "\n\n" + sep + tail
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "data_collector_fallback_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-800:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-400:]}")
            check("PROBE-FAIL" not in rr.stdout, f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("data_collector_fallback_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")
    else:
        check(False, "探针前提不全（SqliteToXmlWithFallback 全文抽不出）")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails[:40]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
