#!/usr/bin/env python3
"""test_round99_helpers.py — 第 99 轮（收尾轮）：IDataWriter.cpp + CoreTrustBypass.cpp 收口对拍

第 99 轮在最后两个未覆盖文件各做一处等价收口：

A) src/common/IDataWriter.cpp（111 → 116 行）
   FileDataWriter::Write / MemoryWriter::Write 的 Write 前置判定：
        if (closed_ || fd_ < 0 || !buf) return -1;      → if (!iw_writable(closed_, buf) || fd_ < 0) return -1;
        if (closed_ || !buf) return -1;                  → if (!iw_writable(closed_, buf)) return -1;
   新增（#include <unistd.h> 之后）：
        static bool iw_writable(bool closed, const void* buf) {
            return !closed && buf != nullptr;
        }

B) src/exploit/CoreTrustBypass.cpp（101 → 116 行）
   Load() / UpdateLoadCommands() 两处 nullptr 结尾候选名数组遍历 → ct_first_named 模板 helper：
        template <typename Fn>
        static void* ct_first_named(const char* const* names, Fn fn, const char** out_name) { ... }
   Load():               ct_first_named(kCandidatePaths, [](const char* path) -> void* {
                             return dlopen(path, RTLD_NOW | RTLD_GLOBAL);
                         }, &hit);
   UpdateLoadCommands(): ct_first_named(names, [](const char* name) -> void* {
                             return dlsym(g_coretrust_handle, name);
                         }, &hit);

做四件事：
  1. 两文件 helper 形态 / 位置序 / 调用点整行 / 计数双对拍 / 文本重建等价 / 行数
  2. IDataWriter.cpp：g++ 真编译（.slb-scratch/idatawriter_round99_probe.cpp + src/common/IDataWriter.cpp），
     真跑行为断言（正常写 / 空缓冲 / 关闭后 / fd<0 / 扩容 / 覆写 / 非拥有 fd）
  3. CoreTrustBypass.cpp：抽 ct_first_named 原文编译片段探针（lambda 命中 / 未命中 / out_name 空 / 与基线 ref 对拍）
  4. 全部断言计数收尾（checks / fails）

运行: python3 tests/test_round99_helpers.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
IW_SRC = ROOT / "src/common/IDataWriter.cpp"
CT_SRC = ROOT / "src/exploit/CoreTrustBypass.cpp"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "dea6d3c"  # 第 98 轮 commit（固定 hash）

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


# ============================================================================
# A. IDataWriter.cpp
# ============================================================================

IW_HELPER_SIG = "static bool iw_writable(bool closed, const void* buf) {"
IW_HELPER_BODY = ["return !closed && buf != nullptr;"]
IW_NEW_1 = "    if (!iw_writable(closed_, buf) || fd_ < 0) return -1;"
IW_NEW_2 = "    if (!iw_writable(closed_, buf)) return -1;"
IW_OLD_1 = "    if (closed_ || fd_ < 0 || !buf) return -1;"
IW_OLD_2 = "    if (closed_ || !buf) return -1;"

IW_COUNTS = [
    ("if (closed_ || fd_ < 0 || !buf) return -1;", 1, 0),
    ("if (closed_ || !buf) return -1;", 1, 0),
    ("iw_writable(", 0, 3),
    ("static bool iw_writable(", 0, 1),
    ("iw_writable(closed_, buf)", 0, 2),
    ("if (!iw_writable(closed_, buf) || fd_ < 0) return -1;", 0, 1),
    ("if (!iw_writable(closed_, buf)) return -1;", 0, 1),
    ("return !closed && buf != nullptr;", 0, 1),
    ("static bool ", 0, 1),
    ("closed_ || ", 2, 0),
    ("FileDataWriter::Write", 1, 1),
    ("MemoryWriter::Write", 1, 1),
    ("FileDataWriter::Close", 1, 1),
    ("MemoryWriter::Close", 1, 1),
    ("return -1;", 2, 2),
    ("#include <unistd.h>", 1, 1),
    ("#include <fcntl.h>", 0, 1),
    ("write(fd_, buf, len)", 1, 1),
    ("memcpy(buffer_ + size_, buf, len);", 1, 1),
    ("realloc(buffer_, capacity_);", 1, 1),
    ("malloc(capacity_);", 1, 1),
    ("fsync(fd_);", 1, 1),
    ("close(fd_);", 1, 1),
]

IW_PROBE_MAIN = r'''#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <unistd.h>
#include <fcntl.h>
#include "common/IDataWriter.h"

static int fails = 0;
static void chk(bool c, const char* name) { if (!c) { fails++; printf("FAIL %s\n", name); } }

int main() {
    // ---- MemoryWriter 正常路径 ----
    writers::MemoryWriter mw;
    chk(mw.Write("hello", 5) == 5, "MemoryWriter 正常写入返回 5");
    chk(mw.GetSize() == 5, "MemoryWriter 大小 5");
    chk(std::memcmp(mw.GetData(), "hello", 5) == 0, "MemoryWriter 内容一致");
    chk(mw.Write(nullptr, 3) == -1, "MemoryWriter 空缓冲返回 -1");
    chk(mw.GetSize() == 5, "空缓冲不改变大小");
    chk(!mw.IsClosed(), "MemoryWriter 初始未关闭");
    mw.Close();
    chk(mw.IsClosed(), "MemoryWriter Close 后 IsClosed");
    chk(mw.Write("x", 1) == -1, "MemoryWriter 关闭后写入返回 -1");
    printf("mw_size_after_close=%zu\n", mw.GetSize());

    // ---- MemoryWriter 扩容（5000 > 4096 初始容量）----
    writers::MemoryWriter mw2;
    static char big[5000];
    std::memset(big, 'A', sizeof(big));
    chk(mw2.Write(big, sizeof(big)) == (ssize_t)sizeof(big), "MemoryWriter 5000 字节写入");
    chk(mw2.GetSize() == 5000, "MemoryWriter 扩容后大小 5000");
    void* rel = mw2.ReleaseData();
    chk(rel != nullptr && mw2.GetSize() == 0, "ReleaseData 交出所有权并清零大小");
    free(rel);

    // ---- FileDataWriter(int fd) 经 pipe ----
    int p[2];
    chk(pipe(p) == 0, "pipe 成功");
    {
        FileDataWriter fw(p[1]);
        chk(fw.Write("abc", 3) == 3, "FileDataWriter 写 3 字节");
        chk(fw.Write(nullptr, 3) == -1, "FileDataWriter 空缓冲返回 -1");
        chk(!fw.IsClosed(), "FileDataWriter 初始未关闭");
        fw.Close();
        chk(fw.IsClosed(), "FileDataWriter Close 后 IsClosed");
        chk(fw.Write("z", 1) == -1, "FileDataWriter 关闭后写入返回 -1");
        chk(write(p[1], "Q", 1) == 1, "非拥有 fd 关闭后仍可写（owns_fd_=false）");
    }
    char buf[16] = {0};
    ssize_t n = read(p[0], buf, sizeof(buf));
    chk(n == 4 && std::memcmp(buf, "abcQ", 4) == 0, "管道读出 abcQ");
    close(p[0]); close(p[1]);

    // ---- FileDataWriter(fd < 0) ----
    FileDataWriter bad(-1);
    chk(bad.Write("a", 1) == -1, "fd < 0 写入返回 -1");
    bad.Close();

    // ---- FileDataWriter(path) ----
    const char* tmp = ".slb-scratch/idatawriter_round99_probe.dat";
    {
        FileDataWriter fw(tmp);
        chk(fw.Write("hi", 2) == 2, "FileDataWriter(path) 写入 2 字节");
        fw.Flush();
    }
    {
        FileDataWriter fw(tmp);
        chk(fw.Write("!", 1) == 1, "FileDataWriter(path) O_TRUNC 覆写");
    }
    int fd = open(tmp, O_RDONLY);
    char rb[8] = {0};
    n = read(fd, rb, sizeof(rb));
    close(fd);
    chk(n == 1 && rb[0] == '!', "FileDataWriter(path) 覆写后文件仅 1 字节");

    if (fails == 0) printf("idatawriter_round99_probe OK\n");
    return fails ? 1 : 0;
}
'''


# ============================================================================
# B. CoreTrustBypass.cpp
# ============================================================================

CT_HELPER_SIG = "static void* ct_first_named(const char* const* names, Fn fn, const char** out_name) {"
CT_HELPER_BODY = [
    "for (int i = 0; names[i]; i++) {",
    "void* r = fn(names[i]);",
    "if (r) {",
    "if (out_name) *out_name = names[i];",
    "return r;",
    "}",
    "}",
    "return nullptr;",
]

CT_LOAD_NEW = """    const char* hit = nullptr;
    void* h = ct_first_named(kCandidatePaths, [](const char* path) -> void* {
        return dlopen(path, RTLD_NOW | RTLD_GLOBAL);
    }, &hit);
    if (h) {
        g_coretrust_handle = h;
        g_coretrust_path = hit;
        printf("[+] CoreTrustBypass: loaded %s\\n", g_coretrust_path.c_str());
        return true;
    }
"""
CT_LOAD_OLD = """    for (int i = 0; kCandidatePaths[i]; i++) {
        void* h = dlopen(kCandidatePaths[i], RTLD_NOW | RTLD_GLOBAL);
        if (h) {
            g_coretrust_handle = h;
            g_coretrust_path = kCandidatePaths[i];
            printf("[+] CoreTrustBypass: loaded %s\\n", g_coretrust_path.c_str());
            return true;
        }
    }
"""
CT_SYM_NEW = """    const char* hit = nullptr;
    void* fn = ct_first_named(names, [](const char* name) -> void* {
        return dlsym(g_coretrust_handle, name);
    }, &hit);
    if (fn) {
        printf("[*] CoreTrustBypass: calling %s on %s\\n", hit, machoPath.c_str());
        int rc = ((update_fn_t)fn)(machoPath.c_str(), machoPath.size());
        return rc == 0;
    }
"""
CT_SYM_OLD = """    for (int i = 0; names[i]; i++) {
        void* fn = dlsym(g_coretrust_handle, names[i]);
        if (fn) {
            printf("[*] CoreTrustBypass: calling %s on %s\\n", names[i], machoPath.c_str());
            int rc = ((update_fn_t)fn)(machoPath.c_str(), machoPath.size());
            return rc == 0;
        }
    }
"""

CT_COUNTS = [
    ("for (int i = 0; kCandidatePaths[i]; i++) {", 1, 0),
    ("for (int i = 0; names[i]; i++) {", 1, 1),
    ("ct_first_named(", 0, 3),
    ("static void* ct_first_named(", 0, 1),
    ("template <typename Fn>", 0, 1),
    ("const char* hit = nullptr;", 0, 2),
    ("hit", 0, 6),
    ("dlopen(", 1, 1),
    ("dlsym(", 1, 1),
    ("kCandidatePaths", 4, 2),
    ("RTLD_NOW | RTLD_GLOBAL", 1, 1),
    ("RTLD_NOW", 1, 1),
    ("bool CoreTrustBypass::Load()", 1, 1),
    ("bool CoreTrustBypass::UpdateLoadCommands(", 1, 1),
    ("IsSupported()", 1, 1),
    ("BuildCoreTrustEntitlements", 1, 1),
    ("typedef int (*update_fn_t)", 1, 1),
    ("return rc == 0;", 1, 1),
    ("CoreTrustBypass::IsLoaded", 1, 1),
    ("LoadedPath", 1, 1),
    ("ct_ios_version", 2, 2),
    ("sysctlbyname", 1, 1),
    ("VersionInRange", 1, 1),
    ("out_name", 0, 3),
    ("if (out_name) *out_name = names[i];", 0, 1),
    ("return nullptr;", 0, 1),
    ("void* r = fn(names[i]);", 0, 1),
    ("for (int i = 0; names[i]; i++)", 1, 1),
    ("ct_first_named(kCandidatePaths,", 0, 1),
    ("ct_first_named(names,", 0, 1),
]

CT_PROBE_HEAD = r'''#include <cstdio>
#include <cstring>

'''


def build_ct_probe(helper_src):
    return CT_PROBE_HEAD + helper_src + r'''

static int fails = 0;
static void chk(bool c, const char* name) { if (!c) { fails++; printf("FAIL %s\n", name); } }

static void* fake_dlopen(const char* path) {
    return std::strcmp(path, "hit2") == 0 ? (void*)0x1234 : nullptr;
}
static void* fake_dlsym(const char* name) {
    return std::strcmp(name, "sym_b") == 0 ? (void*)0x5678 : nullptr;
}

// 基线逐字语义参考（两处内联 for 循环）
static void* ref_first_named(const char* const* names, void* (*fn)(const char*), const char** out_name) {
    for (int i = 0; names[i]; i++) {
        void* r = fn(names[i]);
        if (r) { if (out_name) *out_name = names[i]; return r; }
    }
    return nullptr;
}

int main() {
    // ---- case1: 命中第 2 项 ----
    const char* paths[] = {"miss1", "hit2", "hit3", nullptr};
    const char* hit = nullptr;
    void* h = ct_first_named(paths, [](const char* p) -> void* { return fake_dlopen(p); }, &hit);
    chk(h == (void*)0x1234, "命中第 2 项");
    chk(hit != nullptr && std::strcmp(hit, "hit2") == 0, "hit 带出第 2 项名");
    printf("case1 hit2=%d h=%d\n", hit != nullptr, h == (void*)0x1234);

    // ---- case2: 全不命中 → nullptr 且 hit 不变 ----
    const char* miss[] = {"nope1", "nope2", nullptr};
    const char* hit2 = nullptr;
    void* h2 = ct_first_named(miss, [](const char* p) -> void* { return fake_dlopen(p); }, &hit2);
    chk(h2 == nullptr, "未命中返回 nullptr");
    chk(hit2 == nullptr, "未命中不改 hit");
    printf("case2 miss=%d\n", h2 == nullptr && hit2 == nullptr);

    // ---- case3: out_name 为 nullptr 不崩 ----
    void* h3 = ct_first_named(paths, [](const char* p) -> void* { return fake_dlopen(p); }, nullptr);
    chk(h3 == (void*)0x1234, "out_name 为 nullptr 时仍能命中");
    printf("case3 out_null=%d\n", h3 == (void*)0x1234);

    // ---- case4: dlsym 型（UpdateLoadCommands 调用形态） ----
    const char* syms[] = {"sym_a", "sym_b", nullptr};
    const char* hit3 = nullptr;
    void* s = ct_first_named(syms, [](const char* n) -> void* { return fake_dlsym(n); }, &hit3);
    chk(s == (void*)0x5678, "符号命中第 2 项");
    chk(hit3 != nullptr && std::strcmp(hit3, "sym_b") == 0, "符号名带出 sym_b");
    printf("case4 sym=%d\n", s == (void*)0x5678 && hit3 != nullptr);

    // ---- case5: 与基线参考实现逐项一致 ----
    const char* hitr = nullptr;
    void* hr = ref_first_named(paths, fake_dlopen, &hitr);
    chk(hr == h && hitr == hit, "与基线参考实现一致（返回值 / hit 指针）");
    printf("case5 ref=%d\n", hr == h && hitr == hit);

    if (fails == 0) printf("coretrust_first_named_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    # ======================== A. IDataWriter.cpp ========================
    iw = IW_SRC.read_text(encoding="utf-8", errors="replace")
    iw_base = git_file("src/common/IDataWriter.cpp")
    siw = strip_comments(iw)
    sbase = strip_comments(iw_base) if iw_base else ""

    h1 = func_full(iw, IW_HELPER_SIG)
    check(h1 is not None, "找不到 iw_writable 定义")
    check(iw.count("static bool iw_writable(") == 1, "iw_writable 定义应恰 1 处")
    if h1:
        check(h1.splitlines()[0] == IW_HELPER_SIG, f"iw_writable 签名行不符: {h1.splitlines()[0]!r}")
        b = body_of(iw, IW_HELPER_SIG)
        check(norm_lines(b) == IW_HELPER_BODY, f"iw_writable 体内行不符: {norm_lines(b)}")

    i_inc = iw.find("#include <unistd.h>")
    i_h = iw.find(IW_HELPER_SIG)
    i_w1 = iw.find("ssize_t FileDataWriter::Write")
    i_w2 = iw.find("ssize_t MemoryWriter::Write")
    check(0 <= i_inc < i_h < i_w1 < i_w2,
          f"位置序应为 #include <unistd.h> < iw_writable < FileDataWriter::Write < MemoryWriter::Write "
          f"({i_inc}/{i_h}/{i_w1}/{i_w2})")

    lines = iw.splitlines()
    check(len([l for l in lines if l == IW_NEW_1]) == 1, "FileDataWriter::Write 调用行应恰 1 处")
    check(len([l for l in lines if l == IW_NEW_2]) == 1, "MemoryWriter::Write 调用行应恰 1 处")
    check(len([l for l in lines if l == IW_OLD_1]) == 0, "旧 FileDataWriter 前置判定未清零")
    check(len([l for l in lines if l == IW_OLD_2]) == 0, "旧 MemoryWriter 前置判定未清零")

    for key, b_exp, c_exp in IW_COUNTS:
        if iw_base is not None:
            check(sbase.count(key) == b_exp, f"IW 基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(siw.count(key) == c_exp, f"IW 当前计数不符 {key!r}: 期望 {c_exp}，实际 {siw.count(key)}")

    if iw_base is not None and h1 is not None:
        hdr = iw.find("// 第 99 轮：FileDataWriter / MemoryWriter")
        check(hdr > 0, "找不到 IW helper 注释块")
        if hdr > 0:
            h_end = iw.find(IW_HELPER_SIG) + len(h1)
            tail = iw[h_end:]
            check(tail.startswith("\n\n"), f"IW helper 之后应接两个换行，实际 {tail[:4]!r}")
            rebuilt = iw[:hdr] + tail.lstrip("\n")
            check(rebuilt.count(IW_HELPER_SIG) == 0, "IW 重建后仍含 iw_writable 定义")
            check(rebuilt.count(IW_NEW_1) == 1 and rebuilt.count(IW_NEW_2) == 1, "IW 重建时未找到调用行")
            rebuilt = rebuilt.replace(IW_NEW_1, IW_OLD_1, 1).replace(IW_NEW_2, IW_OLD_2, 1)
            rebuilt = rebuilt.replace("#include <fcntl.h>\n", "", 1)
            check(rebuilt == iw_base, "IDataWriter 文本重建后与基线全文不相等")

    if iw_base is not None:
        check(iw_base.count("iw_writable") == 0, "IW 基线不应已有 iw_writable")
        check(len(iw_base.splitlines()) == 111, f"IW 基线行数应 111，实际 {len(iw_base.splitlines())}")
    check(len(iw.splitlines()) == 117, f"IW 当前行数应 117，实际 {len(iw.splitlines())}")

    # ---- IDataWriter g++ 真编译探针 ----
    SCRATCH.mkdir(exist_ok=True)
    iw_probe = SCRATCH / "idatawriter_round99_probe.cpp"
    iw_bin = SCRATCH / "idatawriter_round99_probe"
    iw_probe.write_text(IW_PROBE_MAIN, encoding="utf-8")
    r = subprocess.run(["g++", "-std=c++11", "-O0", "-I", str(ROOT / "include"), "-o", str(iw_bin),
                        str(iw_probe), str(IW_SRC)], capture_output=True, text=True)
    check(r.returncode == 0, f"IDataWriter 真编译失败: {r.stderr[:400]}")
    if r.returncode == 0:
        rr = subprocess.run([str(iw_bin)], capture_output=True, text=True, cwd=ROOT)
        out = rr.stdout
        check(rr.returncode == 0 and "idatawriter_round99_probe OK" in out,
              f"IDataWriter 探针运行失败: rc={rr.returncode} out={out[:300]} err={rr.stderr[:200]}")
        check("FAIL" not in out, f"IDataWriter 探针存在失败断言:\n{out[:400]}")

    # ======================== B. CoreTrustBypass.cpp ========================
    ct = CT_SRC.read_text(encoding="utf-8", errors="replace")
    ct_base = git_file("src/exploit/CoreTrustBypass.cpp")
    sct = strip_comments(ct)
    sctb = strip_comments(ct_base) if ct_base else ""

    check("template <typename Fn>\nstatic void* ct_first_named(" in ct,
          "ct_first_named 前应有 template <typename Fn>")
    h2 = func_full(ct, CT_HELPER_SIG)
    check(h2 is not None, "找不到 ct_first_named 定义")
    check(ct.count("static void* ct_first_named(") == 1, "ct_first_named 定义应恰 1 处")
    if h2:
        b = body_of(ct, CT_HELPER_SIG)
        check(norm_lines(b) == CT_HELPER_BODY, f"ct_first_named 体内行不符: {norm_lines(b)}")

    i_kc = ct.find("static const char* kCandidatePaths[] = {")
    i_h2 = ct.find(CT_HELPER_SIG)
    i_load = ct.find("bool CoreTrustBypass::Load() {")
    i_upd = ct.find("bool CoreTrustBypass::UpdateLoadCommands(")
    i_ent = ct.find("std::string CoreTrustBypass::BuildCoreTrustEntitlements()")
    check(0 <= i_kc < i_h2 < i_load < i_upd < i_ent,
          f"位置序应为 kCandidatePaths < ct_first_named < Load < UpdateLoadCommands < BuildCoreTrustEntitlements "
          f"({i_kc}/{i_h2}/{i_load}/{i_upd}/{i_ent})")

    lines = ct.splitlines()
    check(len([l for l in lines if l == "    void* h = ct_first_named(kCandidatePaths, [](const char* path) -> void* {"]) == 1,
          "Load 的 ct_first_named 调用行应恰 1 处")
    check(len([l for l in lines if l == "    void* fn = ct_first_named(names, [](const char* name) -> void* {"]) == 1,
          "UpdateLoadCommands 的 ct_first_named 调用行应恰 1 处")
    check(len([l for l in lines if l == "    const char* hit = nullptr;"]) == 2, "const char* hit = nullptr; 应恰 2 处")
    check(len([l for l in lines if l == "    for (int i = 0; kCandidatePaths[i]; i++) {"]) == 0,
          "旧 kCandidatePaths 循环未清零")
    check(len([l for l in lines if l == "        void* h = dlopen(kCandidatePaths[i], RTLD_NOW | RTLD_GLOBAL);"]) == 0,
          "旧 dlopen 行未清零")
    check(len([l for l in lines if l == "        void* fn = dlsym(g_coretrust_handle, names[i]);"]) == 0,
          "旧 dlsym 行未清零")

    for key, b_exp, c_exp in CT_COUNTS:
        if ct_base is not None:
            check(sctb.count(key) == b_exp, f"CT 基线计数不符 {key!r}: 期望 {b_exp}，实际 {sctb.count(key)}")
        check(sct.count(key) == c_exp, f"CT 当前计数不符 {key!r}: 期望 {c_exp}，实际 {sct.count(key)}")

    if ct_base is not None and h2 is not None:
        hdr = ct.find("// 第 99 轮：nullptr 结尾候选名数组遍历收口")
        check(hdr > 0, "找不到 CT helper 注释块")
        if hdr > 0:
            h_end = ct.find(CT_HELPER_SIG) + len(h2)
            tail = ct[h_end:]
            check(tail.startswith("\n\n"), f"CT helper 之后应接两个换行，实际 {tail[:4]!r}")
            rebuilt = ct[:hdr] + tail.lstrip("\n")
            check(rebuilt.count(CT_HELPER_SIG) == 0, "CT 重建后仍含 ct_first_named 定义")
            check(rebuilt.count(CT_LOAD_NEW) == 1, "CT 重建时未找到 Load 段")
            check(rebuilt.count(CT_SYM_NEW) == 1, "CT 重建时未找到 UpdateLoadCommands 段")
            rebuilt = rebuilt.replace(CT_LOAD_NEW, CT_LOAD_OLD, 1).replace(CT_SYM_NEW, CT_SYM_OLD, 1)
            check(rebuilt == ct_base, "CoreTrustBypass 文本重建后与基线全文不相等")

    if ct_base is not None:
        check(ct_base.count("ct_first_named") == 0, "CT 基线不应已有 ct_first_named")
        check(len(ct_base.splitlines()) == 101, f"CT 基线行数应 101，实际 {len(ct_base.splitlines())}")
    check(len(ct.splitlines()) == 116, f"CT 当前行数应 116，实际 {len(ct.splitlines())}")

    # ---- CoreTrustBypass 片段探针 ----
    if h2:
        ct_probe = SCRATCH / "coretrust_first_named_probe.cpp"
        ct_bin = SCRATCH / "coretrust_first_named_probe"
        ct_probe.write_text(build_ct_probe("template <typename Fn>\n" + h2), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(ct_bin), str(ct_probe)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"CoreTrust 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(ct_bin)], capture_output=True, text=True)
            out = rr.stdout
            check(rr.returncode == 0 and "coretrust_first_named_probe OK" in out,
                  f"CoreTrust 探针运行失败: rc={rr.returncode} out={out[:300]} err={rr.stderr[:200]}")
            check("FAIL" not in out, f"CoreTrust 探针存在失败断言:\n{out[:400]}")
            check("case1 hit2=1 h=1" in out, "CT 探针 case1 输出不符")
            check("case2 miss=1" in out, "CT 探针 case2 输出不符")
            check("case3 out_null=1" in out, "CT 探针 case3 输出不符")
            check("case4 sym=1" in out, "CT 探针 case4 输出不符")
            check("case5 ref=1" in out, "CT 探针 case5 输出不符")

    print(f"[test_round99_helpers] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
