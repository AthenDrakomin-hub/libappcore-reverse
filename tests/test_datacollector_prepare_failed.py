#!/usr/bin/env python3
"""test_datacollector_prepare_failed.py — 第 87 轮：DataCollector.cpp prepare 失败分支收口对拍

第 87 轮把 src/acquisition/DataCollector.cpp 里
SqliteToXml（原行 116-120）与 CollectContacts（原行 236-240）两处逐字同形的 3 行
prepare 失败分支：

    res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);
    sqlite3_close(db);
    return res;

收口为文件内 static 函数（置于 ColumnText 之后、「通用 SQL 采集」注释之前）：

    static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db) {
        res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);
        sqlite3_close(db);
        return res;
    }

两处调用点改为：
    return APPrepareFailed(res, db);        // 缩进 8（SqliteToXml）
    return APPrepareFailed(res, db);        // 缩进 12（CollectContacts 的 fallback 内层）

做七件事：
  1. helper 形态断言（签名 2 参 / 体内 3 行逐行 / 恰 1 个 return / 无 if / 是 file-local static / 引用入参）
  2. 位置序：namespace acquisition { < ColumnText < helper < SqliteToXml < CollectContacts
  3. 两处调用点：行级锚定（缩进 8 / 12）、旧 3 行块清零、保留段（sql2 回退 / res.format / sqlite3_finalize）
  4. 22 项计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 段 + 两处调用换回基线旧 3 行后 == 基线全文）
  6. git 基线 fa24f57（第 86 轮）对拍 + 行数 448 → 455
  7. Linux g++ 探针：抽 helper 原文 + CollectionResult / sqlite3 stub 真编译真跑，
     覆盖 res.error 拼接、res 已设字段（format / content / records / ok）保留、sqlite3_close 被调 1 次
     且参数 == db、两次调用互不干扰

运行: python3 tests/test_datacollector_prepare_failed.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/acquisition/DataCollector.cpp"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "fa24f57"  # 第 86 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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
    return re.sub(r"//[^\n]*", "", text)


def norm_lines(s):
    return [l.strip() for l in s.strip().splitlines() if l.strip()]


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


def body_of(src, sig):
    f = func_full(src, sig)
    if f is None:
        return None
    return f.split("{", 1)[1].rsplit("}", 1)[0]


def git_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


SIG_HELPER = "static CollectionResult APPrepareFailed("
SIG_COLTEXT = "static std::string ColumnText("
SIG_SQLXML = "static CollectionResult SqliteToXml("
SIG_CONTACTS = "CollectionResult DataCollector::CollectContacts(const char* dbPath) {"

HELPER_LINES = [
    'res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);',
    "sqlite3_close(db);",
    "return res;",
]

NEW_CALL_8 = "        return APPrepareFailed(res, db);\n"
NEW_CALL_12 = "            return APPrepareFailed(res, db);\n"

OLD_BLOCK_8 = ('        res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);\n'
               "        sqlite3_close(db);\n"
               "        return res;\n")
OLD_BLOCK_12 = ('            res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);\n'
                "            sqlite3_close(db);\n"
                "            return res;\n")

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ('res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);', 2, 1),
    ("sqlite3_close(db);", 6, 5),
    ("return APPrepareFailed(res, db);", 0, 2),
    ("APPrepareFailed(", 0, 3),
    ("static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db) {", 0, 1),
    ("return res;", 12, 11),
    ("sqlite3_prepare_v2(", 3, 3),
    ('res.format = "xml";', 1, 1),
    ('res.format = "vcf";', 1, 1),
    ('res.format = "json";', 2, 2),
    ("if (db) sqlite3_close(db);", 2, 2),
    ("sqlite3_finalize(st);", 2, 2),
    ('const char* sql2 = "SELECT ROWID, First, Last FROM ABPerson ORDER BY ROWID";', 1, 1),
    ("if (sqlite3_prepare_v2(db, sql2, -1, &st, nullptr) != SQLITE_OK) {", 1, 1),
    ("if (sqlite3_prepare_v2(db, sql, -1, &st, nullptr) != SQLITE_OK) {", 2, 2),
    ('res.error = std::string("db not found: ")', 2, 2),
    ('"sqlite open failed"', 1, 1),
    ("std::ostringstream xml;", 1, 1),
    ("std::ostringstream vcf;", 1, 1),
    ("static std::string ColumnText(", 1, 1),
    ("static CollectionResult SqliteToXml(", 1, 1),
    ("CollectionResult DataCollector::CollectContacts(const char* dbPath) {", 1, 1),
]


def build_probe(helper_src):
    return r'''#include <cstdio>
#include <cstddef>
#include <string>

struct CollectionResult {
    bool ok = false;
    std::string format;
    std::string content;
    size_t records = 0;
    std::string error;
};

struct sqlite3 { int tag; };

static int g_close_calls = 0;
static sqlite3* g_last_closed = nullptr;
static std::string g_errmsg = "boom";

static const char* sqlite3_errmsg(sqlite3* db) {
    (void)db;
    return g_errmsg.c_str();
}
static int sqlite3_close(sqlite3* db) {
    g_close_calls++;
    g_last_closed = db;
    return 0;
}

''' + helper_src + r'''

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    // 1. res 已设字段保留 + error 拼接 + close 被调 1 次且参数 == db
    CollectionResult r;
    r.ok = true;
    r.format = "xml";
    r.content = "<a/>";
    r.records = 7;
    sqlite3 db;
    db.tag = 42;
    g_close_calls = 0;
    g_last_closed = nullptr;
    g_errmsg = "boom";
    CollectionResult out = APPrepareFailed(r, &db);
    chk(out.error == "prepare failed: boom", "error 拼接正确");
    chk(out.format == "xml", "format 保留");
    chk(out.content == "<a/>", "content 保留");
    chk(out.records == 7, "records 保留");
    chk(out.ok == true, "ok 保留");
    chk(g_close_calls == 1, "sqlite3_close 调用 1 次");
    chk(g_last_closed == &db, "sqlite3_close 参数 == &db");
    chk(r.error == "prepare failed: boom", "入参 res.error 已写入（引用语义）");

    // 2. 第二次调用：errmsg 变化 + 另一 db + 空字段
    CollectionResult r2;
    sqlite3 db2;
    db2.tag = 7;
    g_close_calls = 0;
    g_last_closed = nullptr;
    g_errmsg = "no such table: ABPerson";
    CollectionResult out2 = APPrepareFailed(r2, &db2);
    chk(out2.error == "prepare failed: no such table: ABPerson", "第二次 error 拼接正确");
    chk(out2.format.empty(), "第二次 format 为空");
    chk(out2.content.empty(), "第二次 content 为空");
    chk(out2.records == 0, "第二次 records 仍 0");
    chk(out2.ok == false, "第二次 ok 仍 false");
    chk(g_close_calls == 1, "第二次 sqlite3_close 调用 1 次");
    chk(g_last_closed == &db2, "第二次 sqlite3_close 参数 == &db2");
    chk(out.error == "prepare failed: boom", "第一次返回值不被第二次影响");

    if (fails == 0) printf("datacollector_prepare_failed_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/acquisition/DataCollector.cpp")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 APPrepareFailed 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"APPrepareFailed 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db) {" in h,
              "helper 签名应为 static CollectionResult APPrepareFailed(CollectionResult& res, sqlite3* db)")
        check(hb.count("return ") == 1, f"helper 体内应恰 1 个 return，实际 {hb.count('return ')}")
        check("if (" not in hb, "helper 体内不应有 if")
        check("sqlite3_errmsg(db)" in hb, "helper 内应调 sqlite3_errmsg(db)")
        check("sqlite3_close(db);" in hb, "helper 内应调 sqlite3_close(db)")
        check('std::string("prepare failed: ")' in hb, 'helper 应拼 "prepare failed: " 前缀')
        check("CollectionResult& res" in h, "helper 入参 res 应为引用（保字段写入）")
        check("static" in h.split("(")[0], "helper 应是 file-local static")

    # ---- 2. 位置序 ----
    i_ns = src.find("namespace acquisition {")
    i_col = src.find(SIG_COLTEXT)
    i_helper = src.find(SIG_HELPER)
    i_sql = src.find(SIG_SQLXML)
    i_contacts = src.find(SIG_CONTACTS)
    i_common = src.find("// 通用 SQL 采集：将结果拼成 XML 行")
    check(0 <= i_ns < i_col < i_helper < i_common < i_sql < i_contacts,
          "位置序应为 namespace acquisition { < ColumnText < helper < 「通用 SQL 采集」注释 < SqliteToXml "
          f"< CollectContacts ({i_ns}/{i_col}/{i_helper}/{i_common}/{i_sql}/{i_contacts})")

    # ---- 3. 两处调用点 ----
    check(src.count("return APPrepareFailed(res, db);") == 2,
          f"APPrepareFailed 调用应恰 2 处，实际 {src.count('return APPrepareFailed(res, db);')}")
    lines = src.splitlines()
    call_lines = [(i, l) for i, l in enumerate(lines) if l.strip() == "return APPrepareFailed(res, db);"]
    check(len(call_lines) == 2, f"调用行级应恰 2 处，实际 {len(call_lines)}")
    if len(call_lines) == 2:
        check(call_lines[0][1] == "        return APPrepareFailed(res, db);",
              f"第 1 处缩进应 8，实际 {len(call_lines[0][1]) - len(call_lines[0][1].lstrip())}")
        check(call_lines[1][1] == "            return APPrepareFailed(res, db);",
              f"第 2 处缩进应 12，实际 {len(call_lines[1][1]) - len(call_lines[1][1].lstrip())}")
    xml_body = body_of(src, SIG_SQLXML)
    check(xml_body is not None and xml_body.count("return APPrepareFailed(res, db);") == 1,
          "SqliteToXml 体内应有 1 处 APPrepareFailed 调用")
    con_body = body_of(src, SIG_CONTACTS)
    check(con_body is not None and con_body.count("return APPrepareFailed(res, db);") == 1,
          "CollectContacts 体内应有 1 处 APPrepareFailed 调用")
    # 旧 3 行块清零（剥注释后只剩 helper 内那 1 份）
    check(ssrc.count('res.error = std::string("prepare failed: ") + sqlite3_errmsg(db);') == 1,
          "准备失败 error 赋值应只剩 helper 内 1 份")
    check(OLD_BLOCK_8 not in src, "旧 8 缩进 3 行块未清零")
    check(OLD_BLOCK_12 not in src, "旧 12 缩进 3 行块未清零")
    # 保留段
    for k in ("const char* sql2 = \"SELECT ROWID, First, Last FROM ABPerson ORDER BY ROWID\";",
              "// 回退: 最简结构",
              'if (sqlite3_prepare_v2(db, sql, -1, &st, nullptr) != SQLITE_OK) {',
              "if (sqlite3_prepare_v2(db, sql2, -1, &st, nullptr) != SQLITE_OK) {",
              "sqlite3_finalize(st);",
              'res.format = "xml";',
              'res.format = "vcf";'):
        check(k in src, f"保留段缺失: {k}")
    # 收集函数结尾的 close/finalize 仍在（行级统计，避免 `if (db) sqlite3_close(db);` 的子串误计数）
    if xml_body:
        check(xml_body.count("sqlite3_finalize(st);") == 1, "SqliteToXml 应保留 1 处 sqlite3_finalize")
        check(sum(1 for l in xml_body.splitlines() if l.strip() == "sqlite3_close(db);") == 1,
              "SqliteToXml 应保留 1 处独立行 sqlite3_close(db);")
        check("if (db) sqlite3_close(db);" in xml_body, "SqliteToXml 应保留 open 失败分支里的 if (db) sqlite3_close(db);")
    if con_body:
        check(con_body.count("sqlite3_finalize(st);") == 1, "CollectContacts 应保留 1 处 sqlite3_finalize")
        check(sum(1 for l in con_body.splitlines() if l.strip() == "sqlite3_close(db);") == 1,
              "CollectContacts 应保留 1 处独立行 sqlite3_close(db);")
        check("if (db) sqlite3_close(db);" in con_body, "CollectContacts 应保留 open 失败分支里的 if (db) sqlite3_close(db);")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 87 轮：SqliteToXml(115-120)")
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0:
            i_helper = src.find(SIG_HELPER)
            h_end = i_helper + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接空行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            # 先替换缩进 12 的（12 缩进串含 8 缩进串作为子串，不能先换 8）
            check(rebuilt.count(NEW_CALL_12) == 1, "重建时未找到 12 缩进调用点")
            rebuilt = rebuilt.replace(NEW_CALL_12, OLD_BLOCK_12, 1)
            check(rebuilt.count(NEW_CALL_8) == 1, "重建时未找到 8 缩进调用点")
            rebuilt = rebuilt.replace(NEW_CALL_8, OLD_BLOCK_8, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与两处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 APPrepareFailed")
        check(len(base.splitlines()) == 448, f"基线行数应 448，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 455, f"当前行数应 455，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "datacollector_prepare_failed_probe.cpp"
        probe_bin = SCRATCH / "datacollector_prepare_failed_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "datacollector_prepare_failed_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_datacollector_prepare_failed] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
