#!/usr/bin/env python3
"""test_filesystem_server_archive_entry.py — 第 64 轮：FilesystemServer 三处 archive_entry 填充收口对拍

第 64 轮把 src/acquisition/FilesystemServer.cpp 里
  WriteFileToArchive / WriteDirectoryHeader / WriteSymlinkHeader
三处同形的「archive_entry_new → set_pathname → set_filetype → set_perm → set_mtime」
收口为：
  static struct archive_entry* MakeArchiveEntry(const std::string& path, struct stat* st, mode_t filetype)
  static void SetArchiveOwnership(struct archive_entry* entry, struct stat* st)

做五件事：
  1. 断言 MakeArchiveEntry 体内形态（new / pathname / filetype / perm & 07777 / mtime / return entry）
     且不该出现的 set_uid/set_gid/set_size/set_atime/set_ctime/set_symlink 不在 helper 内
  2. 断言 SetArchiveOwnership 只做 set_uid + set_gid；三处调用点（AE_IFREG / AE_IFDIR / AE_IFLNK）
     正向形态 + 反向断言「旧的内联 archive_entry_new/set_pathname/set_filetype/set_perm/set_mtime」清零
  3. 计数：archive_entry_new( 等各 1（仅 helper 内）；MakeArchiveEntry( == 4（1 定义 + 3 调用）；
     SetArchiveOwnership( == 3（1 定义 + 2 调用）；symlink 调用点不含 SetArchiveOwnership
  4. 位置：MakeArchiveEntry < SetArchiveOwnership < WriteFileToArchive < WriteDirectoryHeader < WriteSymlinkHeader
  5. Linux 探针：抽两 helper 原文 + libarchive 最小 stub 真编译真跑：
     file/dir/symlink 三类 filetype、perm 掩码 07777、uid/gid 只在 SetArchiveOwnership 里写、
     调用序 new → pathname → filetype → perm → mtime、连续两次 new/free 计数

文件依赖 <archive.h>/<archive_entry.h>，Linux 上无 libarchive 开发头，故主体为源码静态对拍 + 片段探针。

运行: python3 tests/test_filesystem_server_archive_entry.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/acquisition/FilesystemServer.cpp"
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


PROBE_STUB = r'''
#define AE_IFREG 0100000
#define AE_IFDIR 0040000
#define AE_IFLNK 0120000
typedef unsigned int mode_t_p;
typedef unsigned int uid_t_p;
typedef unsigned int gid_t_p;
typedef long time_t_p;
struct stat {
    long st_size;
    mode_t_p st_mode;
    uid_t_p st_uid;
    gid_t_p st_gid;
    time_t_p st_atime;
    time_t_p st_mtime;
    time_t_p st_ctime;
};
struct archive_entry {
    std::string pathname;
    int filetype;
    unsigned perm;
    long long mtime;
    long long uid;
    long long gid;
};

static int g_new_calls = 0;
static int g_free_calls = 0;
static int g_order[32];
static int g_order_n = 0;

static void push_order(int v) {
    if (g_order_n < 32) g_order[g_order_n++] = v;
}

static archive_entry* archive_entry_new() {
    ++g_new_calls;
    push_order(1);                       // 1 = new
    archive_entry* e = new archive_entry();
    e->filetype = 0; e->perm = 0; e->mtime = 0; e->uid = 0; e->gid = 0;
    return e;
}
static void archive_entry_set_pathname(archive_entry* e, const char* p) {
    e->pathname = p; push_order(2);      // 2 = pathname
}
static void archive_entry_set_filetype(archive_entry* e, int t) {
    e->filetype = t; push_order(3);      // 3 = filetype
}
static void archive_entry_set_perm(archive_entry* e, unsigned p) {
    e->perm = p; push_order(4);          // 4 = perm
}
static void archive_entry_set_mtime(archive_entry* e, long long t, long n) {
    (void)n; e->mtime = t; push_order(5); // 5 = mtime
}
static void archive_entry_set_uid(archive_entry* e, long long u) {
    e->uid = u; push_order(6);           // 6 = uid
}
static void archive_entry_set_gid(archive_entry* e, long long g) {
    e->gid = g; push_order(7);           // 7 = gid
}
static void archive_entry_free(archive_entry* e) {
    ++g_free_calls; push_order(8); delete e; // 8 = free
}
'''

PROBE_MAIN = r'''
static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}
static void reset(void) {
    g_new_calls = 0; g_free_calls = 0; g_order_n = 0;
}

int main(void) {
    struct stat st;
    st.st_size = 12345; st.st_mode = 0100644; st.st_uid = 501; st.st_gid = 20;
    st.st_atime = 111; st.st_mtime = 222; st.st_ctime = 333;

    // ---- 1. 普通文件头：MakeArchiveEntry(AE_IFREG) + perm 掩码 + 字段 ----
    reset();
    {
        archive_entry* e = MakeArchiveEntry("/a/b.txt", &st, AE_IFREG);
        chk(e != nullptr, "MakeArchiveEntry 应返回非空 entry");
        chk(g_new_calls == 1, "archive_entry_new 调 1 次");
        chk(e->pathname == "/a/b.txt", "pathname 应等于传入路径");
        chk(e->filetype == AE_IFREG, "filetype 应为 AE_IFREG");
        chk(e->perm == (0100644 & 07777), "perm 应为 st_mode & 07777");
        chk(e->mtime == 222, "mtime 应为 st_mtime");
        chk(e->uid == 0 && e->gid == 0, "MakeArchiveEntry 不写 uid/gid");
        chk(g_order_n == 5 && g_order[0] == 1 && g_order[1] == 2 && g_order[2] == 3 &&
            g_order[3] == 4 && g_order[4] == 5,
            "调用序应为 new → pathname → filetype → perm → mtime");
        archive_entry_free(e);
        chk(g_free_calls == 1, "archive_entry_free 调 1 次");
    }

    // ---- 2. 目录头：AE_IFDIR + SetArchiveOwnership 写 uid/gid ----
    reset();
    {
        archive_entry* e = MakeArchiveEntry("/a/dir", &st, AE_IFDIR);
        chk(e->filetype == AE_IFDIR, "filetype 应为 AE_IFDIR");
        chk(e->uid == 0 && e->gid == 0, "仅 MakeArchiveEntry 时不写 uid/gid");
        SetArchiveOwnership(e, &st);
        chk(e->uid == 501, "SetArchiveOwnership 写 uid == st_uid");
        chk(e->gid == 20, "SetArchiveOwnership 写 gid == st_gid");
        chk(g_order_n == 7 && g_order[5] == 6 && g_order[6] == 7,
            "SetArchiveOwnership 顺序应为 uid → gid");
        archive_entry_free(e);
    }

    // ---- 3. symlink 头：AE_IFLNK，不调 SetArchiveOwnership → uid/gid 保持 0 ----
    reset();
    {
        archive_entry* e = MakeArchiveEntry("/a/link", &st, AE_IFLNK);
        chk(e->filetype == AE_IFLNK, "filetype 应为 AE_IFLNK");
        chk(e->uid == 0 && e->gid == 0, "symlink 路径不写 uid/gid");
        chk(e->pathname == "/a/link", "pathname 应等于传入路径");
        archive_entry_free(e);
    }

    // ---- 4. perm 掩码边界：st_mode 高位全 1 → perm == 07777 ----
    reset();
    {
        struct stat st2 = st;
        st2.st_mode = 0xFFFF;
        archive_entry* e = MakeArchiveEntry("/x", &st2, AE_IFREG);
        chk(e->perm == 07777, "perm 掩码应只留低 12 位 (07777)");
        archive_entry_free(e);
    }

    // ---- 5. 连续两次：new 2 / free 2，第二次字段独立 ----
    reset();
    {
        struct stat st3 = st;
        st3.st_mtime = 777;
        archive_entry* e1 = MakeArchiveEntry("/one", &st, AE_IFREG);
        archive_entry* e2 = MakeArchiveEntry("/two", &st3, AE_IFDIR);
        chk(g_new_calls == 2, "两次调用 new 2 次");
        chk(e1->pathname == "/one" && e2->pathname == "/two", "两次 pathname 各自独立");
        chk(e1->filetype == AE_IFREG && e2->filetype == AE_IFDIR, "两次 filetype 各自独立");
        chk(e1->mtime == 222 && e2->mtime == 777, "两次 mtime 各自独立");
        archive_entry_free(e1);
        archive_entry_free(e2);
        chk(g_free_calls == 2, "free 2 次");
    }

    printf("filesystem_server_archive_entry_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = CPP.read_text(encoding="utf-8")
    code = strip_comments(src)

    # ---------- 0. 前提 ----------
    check(CPP.exists(), "FilesystemServer.cpp 存在")
    check("#include <archive_entry.h>" in code, "仍 include <archive_entry.h>")
    check("namespace acquisition {" in code, "仍 namespace acquisition")
    check("} // namespace filesystem" in src and "} // namespace acquisition" in src,
          "仍以 namespace filesystem / acquisition 收尾")

    # ---------- 1. MakeArchiveEntry 形态 ----------
    hb = func_body(code, "static struct archive_entry* MakeArchiveEntry(const std::string& path, struct stat* st,")
    check(hb is not None, "缺 MakeArchiveEntry（第 64 轮）")
    if hb:
        check("struct archive_entry* entry = archive_entry_new();" in hb,
              "MakeArchiveEntry 缺 archive_entry_new()")
        check("archive_entry_set_pathname(entry, path.c_str());" in hb,
              "MakeArchiveEntry 缺 set_pathname(path.c_str())")
        check("archive_entry_set_filetype(entry, filetype);" in hb,
              "MakeArchiveEntry 缺 set_filetype(filetype)")
        check("archive_entry_set_perm(entry, st->st_mode & 07777);" in hb,
              "MakeArchiveEntry 缺 set_perm(st_mode & 07777)")
        check("archive_entry_set_mtime(entry, st->st_mtime, 0);" in hb,
              "MakeArchiveEntry 缺 set_mtime(st_mtime, 0)")
        check("return entry;" in hb, "MakeArchiveEntry 应 return entry")
        for gone in ("set_uid", "set_gid", "set_size", "set_atime", "set_ctime", "set_symlink"):
            check(gone not in hb, f"MakeArchiveEntry 不应含 {gone}")

    # ---------- 2. SetArchiveOwnership 形态 ----------
    ob = func_body(code, "static void SetArchiveOwnership(struct archive_entry* entry, struct stat* st)")
    check(ob is not None, "缺 SetArchiveOwnership（第 64 轮）")
    if ob:
        check("archive_entry_set_uid(entry, st->st_uid);" in ob,
              "SetArchiveOwnership 缺 set_uid(st_uid)")
        check("archive_entry_set_gid(entry, st->st_gid);" in ob,
              "SetArchiveOwnership 缺 set_gid(st_gid)")
        check(ob.find("set_uid(") < ob.find("set_gid("),
              "SetArchiveOwnership 内 uid 应在 gid 之前")

    # ---------- 3. 三处调用点 ----------
    fbody = func_body(code, "void FilesystemServer::WriteFileToArchive(struct archive* ar,")
    check(fbody is not None, "WriteFileToArchive 存在")
    if fbody:
        check("struct archive_entry* entry = MakeArchiveEntry(path, st, AE_IFREG);" in fbody,
              "WriteFileToArchive 未用 MakeArchiveEntry(AE_IFREG)")
        check("archive_entry_set_size(entry, st->st_size);" in fbody,
              "WriteFileToArchive 应保留 set_size")
        check("SetArchiveOwnership(entry, st);" in fbody, "WriteFileToArchive 未调 SetArchiveOwnership")
        check("archive_entry_set_atime(entry, st->st_atime, 0);" in fbody,
              "WriteFileToArchive 应保留 set_atime")
        check("archive_entry_set_ctime(entry, st->st_ctime, 0);" in fbody,
              "WriteFileToArchive 应保留 set_ctime")
        for gone in ("archive_entry_new(", "archive_entry_set_pathname(", "archive_entry_set_filetype(",
                     "archive_entry_set_perm(", "archive_entry_set_mtime(", "archive_entry_set_uid(",
                     "archive_entry_set_gid("):
            check(gone not in fbody, f"WriteFileToArchive 仍残留旧代码: {gone}")

    dbody = func_body(code, "void FilesystemServer::WriteDirectoryHeader(struct archive* ar,")
    check(dbody is not None, "WriteDirectoryHeader 存在")
    if dbody:
        check("struct archive_entry* entry = MakeArchiveEntry(path, st, AE_IFDIR);" in dbody,
              "WriteDirectoryHeader 未用 MakeArchiveEntry(AE_IFDIR)")
        check("SetArchiveOwnership(entry, st);" in dbody, "WriteDirectoryHeader 未调 SetArchiveOwnership")
        for gone in ("archive_entry_new(", "archive_entry_set_pathname(", "archive_entry_set_filetype(",
                     "archive_entry_set_perm(", "archive_entry_set_mtime(", "archive_entry_set_uid(",
                     "archive_entry_set_gid("):
            check(gone not in dbody, f"WriteDirectoryHeader 仍残留旧代码: {gone}")

    sbody = func_body(code, "void FilesystemServer::WriteSymlinkHeader(struct archive* ar,")
    check(sbody is not None, "WriteSymlinkHeader 存在")
    if sbody:
        check("struct archive_entry* entry = MakeArchiveEntry(path, st, AE_IFLNK);" in sbody,
              "WriteSymlinkHeader 未用 MakeArchiveEntry(AE_IFLNK)")
        check("archive_entry_set_symlink(entry, target);" in sbody,
              "WriteSymlinkHeader 应保留 set_symlink(target)")
        check("SetArchiveOwnership(" not in sbody,
              "WriteSymlinkHeader 不应调 SetArchiveOwnership（原实现不含 uid/gid）")
        for gone in ("archive_entry_new(", "archive_entry_set_pathname(", "archive_entry_set_filetype(",
                     "archive_entry_set_perm(", "archive_entry_set_mtime("):
            check(gone not in sbody, f"WriteSymlinkHeader 仍残留旧代码: {gone}")

    # ---------- 4. 计数与位置 ----------
    for sym, want in (("archive_entry_new(", 1), ("archive_entry_set_pathname(", 1),
                      ("archive_entry_set_filetype(", 1), ("archive_entry_set_perm(", 1),
                      ("archive_entry_set_mtime(", 1), ("archive_entry_set_uid(", 1),
                      ("archive_entry_set_gid(", 1), ("archive_entry_set_size(", 1),
                      ("archive_entry_set_atime(", 1), ("archive_entry_set_ctime(", 1),
                      ("archive_entry_set_symlink(", 1), ("MakeArchiveEntry(", 4),
                      ("SetArchiveOwnership(", 3)):
        got = code.count(sym)
        check(got == want, f"{sym} 计数应为 {want}，实际 {got}")
    i_make = src.find("static struct archive_entry* MakeArchiveEntry(")
    i_own = src.find("static void SetArchiveOwnership(")
    i_file = src.find("void FilesystemServer::WriteFileToArchive(")
    i_dir = src.find("void FilesystemServer::WriteDirectoryHeader(")
    i_lnk = src.find("void FilesystemServer::WriteSymlinkHeader(")
    check(0 < i_make < i_own < i_file < i_dir < i_lnk,
          f"位置应为 MakeArchiveEntry < SetArchiveOwnership < WriteFile < WriteDirectory < WriteSymlink（实际 {i_make}/{i_own}/{i_file}/{i_dir}/{i_lnk}）")

    # ---------- 5. Linux 探针 ----------
    mk_full = func_full(code, "static struct archive_entry* MakeArchiveEntry(")
    own_full = func_full(code, "static void SetArchiveOwnership(")
    if mk_full and own_full:
        probe = SCRATCH / "filesystem_server_archive_entry_probe.cpp"
        SCRATCH.mkdir(parents=True, exist_ok=True)
        probe_src = (
            "#include <cstdint>\n#include <cstdio>\n#include <cstring>\n#include <string>\n\n"
            + PROBE_STUB + "\n\n" + mk_full + "\n\n" + own_full + "\n\n" + PROBE_MAIN
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "filesystem_server_archive_entry_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-800:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-400:]}")
            check("PROBE-FAIL" not in rr.stdout, f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("filesystem_server_archive_entry_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")
    else:
        check(False, "探针前提不全（MakeArchiveEntry / SetArchiveOwnership 全文抽不出）")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails[:40]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
