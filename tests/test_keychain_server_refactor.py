#!/usr/bin/env python3
"""test_keychain_server_refactor.py — 第 61 轮：KeychainServer.cpp 三组收口对拍

第 61 轮把 KeychainServer.cpp 里三组重复代码收口：
  A. 表清单        {"genp","inet","cert","keys",nullptr}（ExportKeychainToXML / GetKeychainDbItemsCount 各一份）
                   → static const char* const kKeychainTables[]
  B. 版本查询      GetKeychainDBVersion 里两段「prepare → step → column_int → finalize → 三档映射」
                   → QueryKeychainVersionValue(db, sql, &ver) + KeychainVersionFromValue(ver)
  C. 固定布局解析  DecryptBlobV5Plus 里三处「[8..11] keyclass / [12..15] wrapped_len /
                   wrapped_key=data+16 / iv=+wrapped_len / tag=iv+16 / ciphertext=tag+16」
                   → BlobFixedLayout + LayoutAfterWrappedKey + ParseFixedBlobLayout

做六件事：
  1. 断言 kKeychainTables 表形态、两处使用，且无局部 `const char* tables[]`
  2. 断言 QueryKeychainVersionValue / KeychainVersionFromValue 形态；GetKeychainDBVersion 走它们，
     反向断言其函数体内不再有 sqlite3_prepare_v2 / sqlite3_step / sqlite3_finalize / `ver <= 3`
  3. 断言 BlobFixedLayout 七个字段 + LayoutAfterWrappedKey / ParseFixedBlobLayout 形态
  4. 断言 DecryptBlobV5Plus 三处改写：LayoutAfterWrappedKey 1 次、ParseFixedBlobLayout 2 次，
     反向断言旧写法（data[8] << 24 / iv = wrapped_key + wrapped_len / iv = data + 16 + wrapped_len）清零
  5. 计数全文件调用次数
  6. Linux 探针：抽 BlobFixedLayout + 两个布局 helper + 两个版本 helper 原文，配 sqlite3 最小 stub
     真编译真跑（布局指针偏移、len<88 / wrapped_len==0 / >64 拒绝、keyclass 高位字节、
     ciphertext 越界置 0、版本三档映射、prepare 失败 / 无行 / 有行三种分支）

该文件依赖 <CommonCrypto/CommonCrypto.h> / <libkern/OSByteOrder.h>，Linux 上无法整体编译，
故主体为源码级静态对拍 + 片段探针。

运行: python3 tests/test_keychain_server_refactor.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/acquisition/KeychainServer.cpp"
HEADER = ROOT / "include/acquisition/KeychainServer.h"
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
    """从 sig 起截到配对的花括号结束（含签名与函数体）。"""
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


def block_from(src, start_marker, end_marker):
    i = src.find(start_marker)
    if i < 0:
        return None
    j = src.find(end_marker, i)
    if j < 0:
        return None
    return src[i:j + len(end_marker)]


SQLITE_STUB = r'''
// ---- sqlite3 最小 stub（只覆盖 QueryKeychainVersionValue 用到的 4 个符号）----
#define SQLITE_OK 0
#define SQLITE_ROW 100
struct sqlite3 { int dummy; };
struct sqlite3_stmt { int dummy; };
static int g_prepare_rc = SQLITE_OK;
static int g_step_rc = 0;
static int g_col_val = 0;
static int g_finalize_n = 0;

static int sqlite3_prepare_v2(sqlite3* db, const char* sql, int n,
                              sqlite3_stmt** ppStmt, const char** pzTail) {
    (void)sql; (void)n; (void)pzTail;
    if (!db || !ppStmt) return 1;
    if (g_prepare_rc != SQLITE_OK) { *ppStmt = nullptr; return g_prepare_rc; }
    static sqlite3_stmt st;
    *ppStmt = &st;
    return SQLITE_OK;
}
static int sqlite3_step(sqlite3_stmt* st) { (void)st; return g_step_rc; }
static int sqlite3_column_int(sqlite3_stmt* st, int col) { (void)st; (void)col; return g_col_val; }
static int sqlite3_finalize(sqlite3_stmt* st) { (void)st; ++g_finalize_n; return SQLITE_OK; }
'''

PROBE_MAIN = r'''
static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}


int main(void) {
    // ============ 1. ParseFixedBlobLayout 正常路径 ============
    uint8_t data[128];
    memset(data, 0, sizeof(data));
    // keyclass = 2 (big-endian @data[8..11])
    data[11] = 2;
    // wrapped_len = 40 (big-endian @data[12..15])
    data[15] = 40;

    BlobFixedLayout lay;
    memset(&lay, 0xAA, sizeof(lay));
    chk(ParseFixedBlobLayout(data, sizeof(data), &lay), "ParseFixedBlobLayout 正常应返回 true");
    chk(lay.keyclass == 2, "keyclass 应 == 2");
    chk(lay.wrapped_key == data + 16, "wrapped_key == data + 16");
    chk(lay.wrapped_len == 40, "wrapped_len == 40");
    chk(lay.iv == data + 16 + 40, "iv == data + 16 + wrapped_len");
    chk(lay.tag == lay.iv + 16, "tag == iv + 16");
    chk(lay.ciphertext == lay.tag + 16, "ciphertext == tag + 16");
    chk(lay.ciphertext_len == (size_t)(sizeof(data) - (16 + 40 + 32)),
        "ciphertext_len == len - (16 + wrapped_len + 32)");

    // ============ 2. len < 88 拒绝（原 `if (len < 88) return \"\";`）============
    {
        BlobFixedLayout l2;
        memset(&l2, 0xAA, sizeof(l2));
        chk(!ParseFixedBlobLayout(data, 87, &l2), "len=87 应返回 false");
        chk(!ParseFixedBlobLayout(data, 0, &l2), "len=0 应返回 false");
        chk(!ParseFixedBlobLayout(nullptr, sizeof(data), &l2), "data=nullptr 应返回 false");
        chk(!ParseFixedBlobLayout(data, sizeof(data), nullptr), "out=nullptr 应返回 false");
        chk(ParseFixedBlobLayout(data, 88, &l2), "len=88 应返回 true（边界）");
        chk(l2.ciphertext_len == 0, "len=88 时 ciphertext_len == 0");
        chk(l2.ciphertext == data + 88, "len=88 时 ciphertext == data + 88");
    }

    // ============ 3. wrapped_len 非法（0 / 65）拒绝 ============
    {
        uint8_t d2[128];
        BlobFixedLayout l2;
        memcpy(d2, data, sizeof(d2));
        d2[15] = 0;
        chk(!ParseFixedBlobLayout(d2, sizeof(d2), &l2), "wrapped_len=0 应返回 false");
        d2[15] = 65;
        chk(!ParseFixedBlobLayout(d2, sizeof(d2), &l2), "wrapped_len=65 应返回 false");
        d2[15] = 64;
        chk(ParseFixedBlobLayout(d2, sizeof(d2), &l2), "wrapped_len=64 应返回 true（边界）");
        chk(l2.wrapped_len == 64, "wrapped_len=64 读回 64");
    }

    // ============ 4. keyclass 高位字节（BE 拼装）============
    {
        uint8_t d3[128];
        memset(d3, 0, sizeof(d3));
        d3[8] = 0x01; d3[9] = 0x02; d3[10] = 0x03; d3[11] = 0x04;
        d3[15] = 40;
        BlobFixedLayout l3;
        chk(ParseFixedBlobLayout(d3, sizeof(d3), &l3), "keyclass BE 样例解析成功");
        chk(l3.keyclass == 0x01020304u, "keyclass == 0x01020304（big-endian）");
    }

    // ============ 5. LayoutAfterWrappedKey 越界（ciphertext > data + len → 0）============
    {
        BlobFixedLayout l4;
        // wrapped_key = data + 16, wrapped_len = 40 → ciphertext = data + 88；
        // 传 len=80 时 ciphertext 越界 → ciphertext_len 保持 0
        LayoutAfterWrappedKey(data + 16, 40, data, 80, &l4);
        chk(l4.iv == data + 56, "LayoutAfterWrappedKey iv == wrapped_key + wrapped_len");
        chk(l4.tag == data + 72, "LayoutAfterWrappedKey tag == iv + 16");
        chk(l4.ciphertext == data + 88, "LayoutAfterWrappedKey ciphertext == tag + 16");
        chk(l4.ciphertext_len == 0, "ciphertext 越界时 ciphertext_len == 0");
        chk(l4.keyclass == 0, "LayoutAfterWrappedKey 不写 keyclass（置 0）");
        chk(l4.wrapped_key == data + 16, "LayoutAfterWrappedKey 透传 wrapped_key");
        chk(l4.wrapped_len == 40, "LayoutAfterWrappedKey 透传 wrapped_len");
    }

    // ============ 6. KeychainVersionFromValue 三档映射 ============
    chk(KeychainVersionFromValue(0) == kKeychainV3, "ver=0 → kKeychainV3");
    chk(KeychainVersionFromValue(3) == kKeychainV3, "ver=3 → kKeychainV3（边界）");
    chk(KeychainVersionFromValue(4) == kKeychainV9, "ver=4 → kKeychainV9");
    chk(KeychainVersionFromValue(9) == kKeychainV9, "ver=9 → kKeychainV9（边界）");
    chk(KeychainVersionFromValue(10) == kKeychainV11, "ver=10 → kKeychainV11");
    chk(KeychainVersionFromValue(11) == kKeychainV11, "ver=11 → kKeychainV11");
    chk(KeychainVersionFromValue(99) == kKeychainV11, "ver=99 → kKeychainV11");

    // ============ 7. QueryKeychainVersionValue 三分支 ============
    {
        sqlite3 db;
        int ver = -777;

        // prepare 失败 → false（且 *out_ver 不被写）
        g_prepare_rc = 1; g_step_rc = SQLITE_ROW; g_col_val = 9; g_finalize_n = 0;
        chk(!QueryKeychainVersionValue(&db, "SELECT value FROM tversion WHERE key='version';", &ver),
            "prepare 失败 → false");
        chk(ver == -777, "prepare 失败不写 *out_ver");
        chk(g_finalize_n == 0, "prepare 失败不调 finalize");

        // 无行（step != SQLITE_ROW）→ false，但 finalize 被调 1 次
        g_prepare_rc = SQLITE_OK; g_step_rc = 101 /*SQLITE_DONE*/; g_col_val = 9; g_finalize_n = 0;
        chk(!QueryKeychainVersionValue(&db, "SELECT version FROM tversion;", &ver),
            "无行 → false");
        chk(ver == -777, "无行不写 *out_ver");
        chk(g_finalize_n == 1, "无行仍 finalize 一次");

        // 有行 → true，写 *out_ver，finalize 一次
        g_prepare_rc = SQLITE_OK; g_step_rc = SQLITE_ROW; g_col_val = 5; g_finalize_n = 0;
        chk(QueryKeychainVersionValue(&db, "SELECT version FROM tversion;", &ver), "有行 → true");
        chk(ver == 5, "有行写 *out_ver == 5");
        chk(g_finalize_n == 1, "有行 finalize 一次");

        // 空指针守卫
        g_prepare_rc = SQLITE_OK; g_step_rc = SQLITE_ROW; g_col_val = 9;
        chk(!QueryKeychainVersionValue(nullptr, "x", &ver), "db=nullptr → false");
        chk(!QueryKeychainVersionValue(&db, nullptr, &ver), "sql=nullptr → false");
        chk(!QueryKeychainVersionValue(&db, "x", nullptr), "out_ver=nullptr → false");
    }

    printf("keychain_server_refactor_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = CPP.read_text(encoding="utf-8")
    code = strip_comments(src)

    # ---------- 0. 前提 ----------
    check(CPP.exists(), "KeychainServer.cpp 存在")
    check('#include "acquisition/KeychainServer.h"' in code,
          "仍 include acquisition/KeychainServer.h")
    check("namespace keychain {" in code, "仍 namespace keychain")
    check("} // namespace keychain" in src, "仍以 } // namespace keychain 收尾")

    # ---------- 1. kKeychainTables ----------
    tbl = block_from(code, "static const char* const kKeychainTables[] = {", "};")
    check(tbl is not None, "缺 kKeychainTables[] 表（第 61 轮）")
    if tbl:
        names = re.findall(r'"(\w+)"', tbl)
        check(names == ["genp", "inet", "cert", "keys"],
              f"kKeychainTables 应为 genp/inet/cert/keys，实际 {names}")
        check("nullptr" in tbl, "kKeychainTables 应以 nullptr 收尾")
    check(code.count("kKeychainTables[") == 5,
          f"kKeychainTables[ 计数应为 5（1 定义 + 2 处 for 条件 + 2 处表名取用），实际 {code.count('kKeychainTables[')}")
    check("const char* tables[]" not in code, "局部 const char* tables[] 应已移除")
    # 两处使用
    ex = func_body(code, "KeychainServer::ExportKeychainToXML()")
    check(ex is not None, "ExportKeychainToXML 存在")
    if ex:
        check("ExportTableToXMLString(db, kKeychainTables[i], aks_ready)" in ex,
              "ExportKeychainToXML 未走 kKeychainTables 循环")
        check("tables[" not in ex, "ExportKeychainToXML 仍残留局部 tables[")
    cnt = func_body(code, "KeychainServer::GetKeychainDbItemsCount(sqlite3* db)")
    check(cnt is not None, "GetKeychainDbItemsCount 存在")
    if cnt:
        check('std::string(kKeychainTables[i])' in cnt,
              "GetKeychainDbItemsCount 未走 kKeychainTables 循环")
        check("tables[" not in cnt, "GetKeychainDbItemsCount 仍残留局部 tables[")

    # ---------- 2. 版本查询收口 ----------
    qv = func_body(code, "static bool QueryKeychainVersionValue(sqlite3* db, const char* sql, int* out_ver)")
    check(qv is not None, "缺 QueryKeychainVersionValue（第 61 轮）")
    if qv:
        check("if (!db || !sql || !out_ver) return false;" in qv,
              "QueryKeychainVersionValue 缺空指针守卫")
        check("if (sqlite3_prepare_v2(db, sql, -1, &stmt, nullptr) != SQLITE_OK) return false;" in qv,
              "QueryKeychainVersionValue 未走 sqlite3_prepare_v2")
        check("if (sqlite3_step(stmt) == SQLITE_ROW) {" in qv,
              "QueryKeychainVersionValue 未判 SQLITE_ROW")
        check("*out_ver = sqlite3_column_int(stmt, 0);" in qv,
              "QueryKeychainVersionValue 未写 *out_ver")
        check("sqlite3_finalize(stmt);" in qv, "QueryKeychainVersionValue 未 finalize")
        check(qv.count("sqlite3_finalize(stmt);") == 1,
              "QueryKeychainVersionValue 内 finalize 应只有 1 处（单出口）")
        check("return found;" in qv, "QueryKeychainVersionValue 应返回 found")
    kf = func_body(code, "static KeychainVersion KeychainVersionFromValue(int ver)")
    check(kf is not None, "缺 KeychainVersionFromValue（第 61 轮）")
    if kf:
        check("if (ver <= 3) return kKeychainV3;" in kf, "KeychainVersionFromValue 缺 <=3 → V3")
        check("if (ver <= 9) return kKeychainV9;" in kf, "KeychainVersionFromValue 缺 <=9 → V9")
        check("return kKeychainV11;" in kf, "KeychainVersionFromValue 缺 default → V11")

    gv = func_body(code, "KeychainServer::GetKeychainDBVersion(sqlite3* db)")
    check(gv is not None, "GetKeychainDBVersion 存在")
    if gv:
        check('QueryKeychainVersionValue(db, "SELECT value FROM tversion WHERE key=\'version\';", &ver)'
              in gv,
              "GetKeychainDBVersion 第一段未走 QueryKeychainVersionValue")
        check('QueryKeychainVersionValue(db, "SELECT version FROM tversion;", &ver)' in gv,
              "GetKeychainDBVersion 回退段未走 QueryKeychainVersionValue")
        check(gv.count("KeychainVersionFromValue(ver)") == 2,
              "GetKeychainDBVersion 应有两处 KeychainVersionFromValue(ver)")
        check("int ver = 0;" in gv, "GetKeychainDBVersion 缺 int ver = 0;")
        for gone in ("sqlite3_prepare_v2", "sqlite3_step", "sqlite3_finalize",
                     "sqlite3_column_int", "ver <= 3", "ver <= 9"):
            check(gone not in gv, f"GetKeychainDBVersion 内仍残留旧写法: {gone}")
        check("return kKeychainV11;" in gv, "GetKeychainDBVersion 缺兜底 return kKeychainV11")

    # ---------- 3. 固定布局解析收口 ----------
    bs = block_from(code, "struct BlobFixedLayout {", "};")
    check(bs is not None, "缺 struct BlobFixedLayout（第 61 轮）")
    if bs:
        fields = re.findall(r"^\s*(?:uint32_t|size_t|const uint8_t\*)\s+(\w+);", bs, flags=re.M)
        check(fields == ["keyclass", "wrapped_key", "wrapped_len", "iv", "tag",
                         "ciphertext", "ciphertext_len"],
              f"BlobFixedLayout 字段序不对：{fields}")

    lw = func_body(code, "static void LayoutAfterWrappedKey(const uint8_t* wrapped_key, size_t wrapped_len,")
    check(lw is not None, "缺 LayoutAfterWrappedKey（第 61 轮）")
    if lw:
        check("out->wrapped_key = wrapped_key;" in lw, "LayoutAfterWrappedKey 未写 wrapped_key")
        check("out->wrapped_len = wrapped_len;" in lw, "LayoutAfterWrappedKey 未写 wrapped_len")
        check("out->iv = wrapped_key + wrapped_len;" in lw, "LayoutAfterWrappedKey iv 算法变了")
        check("out->tag = out->iv + 16;" in lw, "LayoutAfterWrappedKey tag 算法变了")
        check("out->ciphertext = out->tag + 16;" in lw, "LayoutAfterWrappedKey ciphertext 算法变了")
        check("out->ciphertext_len = 0;" in lw, "LayoutAfterWrappedKey 缺 ciphertext_len 清零")
        check("if (out->ciphertext <= data + len) {" in lw, "LayoutAfterWrappedKey 缺越界判断")
        check("out->ciphertext_len = (size_t)((data + len) - out->ciphertext);" in lw,
              "LayoutAfterWrappedKey ciphertext_len 算法变了")

    pf = func_body(code, "static bool ParseFixedBlobLayout(const uint8_t* data, size_t len, BlobFixedLayout* out)")
    check(pf is not None, "缺 ParseFixedBlobLayout（第 61 轮）")
    if pf:
        check("if (!data || !out || len < 88) return false;" in pf,
              "ParseFixedBlobLayout 缺 len<88 / 空指针守卫")
        check("uint32_t keyclass = (data[8] << 24) | (data[9] << 16) | (data[10] << 8) | data[11];" in pf,
              "ParseFixedBlobLayout keyclass 拼装变了")
        check("size_t wrapped_len = (data[12] << 24) | (data[13] << 16) | (data[14] << 8) | data[15];" in pf,
              "ParseFixedBlobLayout wrapped_len 拼装变了")
        check("if (wrapped_len == 0 || wrapped_len > 64) return false;" in pf,
              "ParseFixedBlobLayout 缺 wrapped_len 合法性校验")
        check("LayoutAfterWrappedKey(data + 16, wrapped_len, data, len, out);" in pf,
              "ParseFixedBlobLayout 未走 LayoutAfterWrappedKey(data+16, ...)")
        check("out->keyclass = keyclass;" in pf, "ParseFixedBlobLayout 未回填 keyclass")

    # ---------- 4. DecryptBlobV5Plus 三处改写 ----------
    d5 = func_body(code, "KeychainServer::DecryptBlobV5Plus(const uint8_t* data, size_t len, uint32_t version)")
    check(d5 is not None, "DecryptBlobV5Plus 存在")
    if d5:
        check(d5.count("LayoutAfterWrappedKey(wrapped_key, wrapped_len, data, len, &tail)") == 1,
              "v7 无 ciphertext 回退未走 LayoutAfterWrappedKey")
        check(d5.count("ParseFixedBlobLayout(data, len, &fixed)") == 2,
              "DecryptBlobV5Plus 应有 2 处 ParseFixedBlobLayout（v7 回退 + v5/6 固定布局）")
        check("if (!ParseFixedBlobLayout(data, len, &fixed)) return \"\";" in d5,
              "v5/6 分支应直接 return \"\" 于解析失败")
        # 反向：旧写法清零
        for gone in ("data[8] << 24", "data[12] << 24",
                     "iv = wrapped_key + wrapped_len;",
                     "iv = data + 16 + wrapped_len;",
                     "tag = iv + 16;",
                     "ciphertext = tag + 16;"):
            check(gone not in d5, f"DecryptBlobV5Plus 仍残留旧布局写法: {gone}")
        # v7 有 ciphertext 的分支保留原样
        check("iv = v7.ciphertext - 32;" in d5, "v7 有 ciphertext 的 IV 取法应保持原样")
        check("tag = v7.ciphertext - 16;" in d5, "v7 有 ciphertext 的 tag 取法应保持原样")
        check("if (!wrapped_key || ciphertext_len == 0) return \"\";" in d5,
              "v7/8 收尾守卫应保留")
        check("if (len < 88) return \"\";" not in d5,
              "v5/6 的 len<88 判断应已收进 ParseFixedBlobLayout")
        check("if (wrapped_len == 0 || wrapped_len > 64) return \"\";" not in d5,
              "v5/6 的 wrapped_len 判断应已收进 ParseFixedBlobLayout")

    # ---------- 5. 计数 ----------
    check(code.count("LayoutAfterWrappedKey(") == 3,
          f"LayoutAfterWrappedKey( 计数应为 3（1 定义 + 1 内部调用 + 1 DecryptBlobV5Plus），实际 {code.count('LayoutAfterWrappedKey(')}")
    check(code.count("ParseFixedBlobLayout(") == 3,
          f"ParseFixedBlobLayout( 计数应为 3（1 定义 + 2 调用），实际 {code.count('ParseFixedBlobLayout(')}")
    check(code.count("QueryKeychainVersionValue(") == 3,
          f"QueryKeychainVersionValue( 计数应为 3（1 定义 + 2 调用），实际 {code.count('QueryKeychainVersionValue(')}")
    check(code.count("KeychainVersionFromValue(") == 3,
          f"KeychainVersionFromValue( 计数应为 3（1 定义 + 2 调用），实际 {code.count('KeychainVersionFromValue(')}")

    # 匿名命名空间位置（在第一个 `KeychainServer::KeychainServer()` 之前，原文 src 上比）
    i_ctor = src.find("KeychainServer::KeychainServer()")
    check(i_ctor > 0, "能找到 KeychainServer::KeychainServer()")
    for marker in ("static const char* const kKeychainTables[]",
                   "struct BlobFixedLayout {",
                   "static void LayoutAfterWrappedKey(",
                   "static bool ParseFixedBlobLayout(",
                   "static bool QueryKeychainVersionValue(",
                   "static KeychainVersion KeychainVersionFromValue("):
        i = src.find(marker)
        check(0 < i < i_ctor, f"{marker} 应在 KeychainServer 构造函数之前")

    # ---------- 6. Linux 探针 ----------
    lw_full = func_full(code, "static void LayoutAfterWrappedKey(")
    pf_full = func_full(code, "static bool ParseFixedBlobLayout(")
    qv_full = func_full(code, "static bool QueryKeychainVersionValue(")
    kf_full = func_full(code, "static KeychainVersion KeychainVersionFromValue(")
    if bs and lw_full and pf_full and qv_full and kf_full:
        probe = SCRATCH / "keychain_server_refactor_probe.cpp"
        SCRATCH.mkdir(parents=True, exist_ok=True)
        probe_src = (
            "#include <cstdint>\n#include <cstdio>\n#include <cstring>\n#include <cstddef>\n\n"
            "enum KeychainVersion { kKeychainV3 = 3, kKeychainV9 = 9, kKeychainV11 = 11 };\n\n"
            + SQLITE_STUB + "\n\n"
            + bs + "\n\n" + lw_full + "\n\n" + pf_full + "\n\n" + qv_full + "\n\n" + kf_full + "\n\n"
            + PROBE_MAIN
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "keychain_server_refactor_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-600:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行退出码非 0: rc={rr.returncode} out={rr.stdout[-600:]}")
            check("PROBE-FAIL" not in rr.stdout,
                  f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("keychain_server_refactor_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")
    else:
        check(False, "探针前提不全，未编译")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails[:30]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
