#!/usr/bin/env python3
"""test_customrw_dispatch.py — 第 86 轮：CustomRWRealDeviceKernelMemory.cpp 回调校验块收口对拍

第 86 轮把 src/kernel/CustomRWRealDeviceKernelMemory.cpp 里
ReadUnsafe（原行 29-32）与 WriteUnsafe（原行 34-37）两处逐字同形的 2 行回调校验+转发块：

    if (!read_fn_ || !buf || len == 0) return -1;
    return read_fn_(addr, buf, len);
    // Write 侧仅 read_fn_ → write_fn_、buf 换成 const void*

收口为文件内模板函数（置于 namespace kernel { 之后、构造函数之前）：

    template <typename Fn, typename Buf>
    static ssize_t CRWDispatch(const Fn& fn, uint64_t addr, Buf buf, size_t len) {
        if (!fn || !buf || len == 0) return -1;
        return fn(addr, buf, len);
    }

两处调用点改为：
    return CRWDispatch(read_fn_, addr, buf, len);
    return CRWDispatch(write_fn_, addr, buf, len);

做七件事：
  1. helper 形态断言（template + static / 2 参模板 / 体内 2 行 / 恰 2 个 return / 恰 1 处 if）
  2. 位置序：namespace kernel { < helper < 构造函数 < Read < Write < ReadUnsafe < WriteUnsafe
     < CanRead < CanWrite < KallocDataAlloc < KmemAllocMultiple
  3. 两处调用点：函数体各只剩 1 行、旧 2 行块清零、行级锚定（缩进 4）
  4. 20 项计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 段 + 两处调用换回基线旧 2 行后 == 基线全文）
  6. git 基线 3b929e2（第 85 轮）对拍 + 行数 104 → 112
  7. Linux g++ 探针：抽 helper 原文 + std::function 读写回调真编译真跑，
     覆盖 read 正常/空回调/空 buf/len 0、write 正常/空回调/空 buf/len 0、
     回调返回 -1 透传、回调返回 0 透传、回调返回负值透传

该文件依赖 mach/mach.h，Linux 无法整文件编译，故走源码静态对拍 + 文本重建等价 + 片段探针。

运行: python3 tests/test_customrw_dispatch.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/kernel/CustomRWRealDeviceKernelMemory.cpp"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "3b929e2"  # 第 85 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static ssize_t CRWDispatch("
SIG_READU = "ssize_t CustomRWRealDeviceKernelMemory::ReadUnsafe("
SIG_WRITEU = "ssize_t CustomRWRealDeviceKernelMemory::WriteUnsafe("

HELPER_LINES = [
    "if (!fn || !buf || len == 0) return -1;",
    "return fn(addr, buf, len);",
]

NEW_CALL_READ = "    return CRWDispatch(read_fn_, addr, buf, len);\n"
NEW_CALL_WRITE = "    return CRWDispatch(write_fn_, addr, buf, len);\n"

OLD_BLOCK_READ = ("    if (!read_fn_ || !buf || len == 0) return -1;\n"
                  "    return read_fn_(addr, buf, len);\n")
OLD_BLOCK_WRITE = ("    if (!write_fn_ || !buf || len == 0) return -1;\n"
                   "    return write_fn_(addr, buf, len);\n")

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("if (!read_fn_ || !buf || len == 0) return -1;", 1, 0),
    ("if (!write_fn_ || !buf || len == 0) return -1;", 1, 0),
    ("return read_fn_(addr, buf, len);", 1, 0),
    ("return write_fn_(addr, buf, len);", 1, 0),
    ("CRWDispatch(", 0, 3),
    ("return -1;", 4, 3),
    ("if (!fn || !buf || len == 0) return -1;", 0, 1),
    ("return fn(addr, buf, len);", 0, 1),
    ("template <typename Fn, typename Buf>", 0, 1),
    ("template <typename Fn", 0, 1),
    ("return CRWDispatch(read_fn_, addr, buf, len);", 0, 1),
    ("return CRWDispatch(write_fn_, addr, buf, len);", 0, 1),
    ("len == 0", 2, 1),
    ("static ssize_t CRWDispatch(", 0, 1),
    ("if (!CanRead(addr)) return -1;", 1, 1),
    ("if (!CanWrite(addr)) return -1;", 1, 1),
    ("return ReadUnsafe(addr, buf, len);", 1, 1),
    ("return WriteUnsafe(addr, buf, len);", 1, 1),
    ("read_fn_", 3, 2),
    ("write_fn_", 3, 2),
]


def build_probe(helper_src):
    return r'''#include <cstdio>
#include <cstdint>
#include <cstddef>
#include <functional>
#include <cstring>

''' + helper_src + r'''

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    char buf[8] = {0};
    int r_calls = 0;
    int w_calls = 0;

    std::function<ssize_t(uint64_t, void*, size_t)> rf;
    rf = [&](uint64_t addr, void* b, size_t len) -> ssize_t {
        (void)addr;
        r_calls++;
        if (len >= 4) memcpy(b, "READ", 4);
        return (ssize_t)len;
    };
    std::function<ssize_t(uint64_t, const void*, size_t)> wf;
    wf = [&](uint64_t addr, const void* b, size_t len) -> ssize_t {
        (void)addr; (void)b;
        w_calls++;
        return (ssize_t)len;
    };
    std::function<ssize_t(uint64_t, void*, size_t)> emptyR;
    std::function<ssize_t(uint64_t, const void*, size_t)> emptyW;
    std::function<ssize_t(uint64_t, void*, size_t)> retneg;
    retneg = [](uint64_t, void*, size_t) -> ssize_t { return -1; };
    std::function<ssize_t(uint64_t, void*, size_t)> retzero;
    retzero = [](uint64_t, void*, size_t) -> ssize_t { return 0; };
    std::function<ssize_t(uint64_t, const void*, size_t)> retbig;
    retbig = [](uint64_t, const void*, size_t) -> ssize_t { return 4096; };

    // 1. read 正常：透传返回 + 回调被调 1 次 + 写进 buf
    ssize_t r = CRWDispatch(rf, 0x1234ULL, buf, (size_t)4);
    chk(r == 4, "read 正常返回 len");
    chk(r_calls == 1, "read 正常回调调用 1 次");
    chk(memcmp(buf, "READ", 4) == 0, "read 正常改写 buf");

    // 2. read 空回调 -> -1，不调用
    r_calls = 0;
    r = CRWDispatch(emptyR, 0x1234ULL, buf, (size_t)4);
    chk(r == -1, "read 空回调 -> -1");
    chk(r_calls == 0, "read 空回调未触发调用");

    // 3. read 空 buf -> -1
    r = CRWDispatch(rf, 0x1234ULL, (void*)nullptr, (size_t)4);
    chk(r == -1, "read 空 buf -> -1");

    // 4. read len == 0 -> -1
    r = CRWDispatch(rf, 0x1234ULL, buf, (size_t)0);
    chk(r == -1, "read len==0 -> -1");

    // 5. write 正常：透传 + 回调 1 次
    const char* src = "WRITE";
    r = CRWDispatch(wf, 0x2000ULL, src, (size_t)5);
    chk(r == 5, "write 正常返回 len");
    chk(w_calls == 1, "write 正常回调调用 1 次");

    // 6. write 空回调 -> -1
    w_calls = 0;
    r = CRWDispatch(emptyW, 0x2000ULL, src, (size_t)5);
    chk(r == -1, "write 空回调 -> -1");
    chk(w_calls == 0, "write 空回调未触发调用");

    // 7. write 空 buf -> -1
    r = CRWDispatch(wf, 0x2000ULL, (const void*)nullptr, (size_t)5);
    chk(r == -1, "write 空 buf -> -1");

    // 8. write len == 0 -> -1
    r = CRWDispatch(wf, 0x2000ULL, src, (size_t)0);
    chk(r == -1, "write len==0 -> -1");

    // 9. 回调返回 -1 / 0 / 4096 原样透传
    r = CRWDispatch(retneg, 0x3000ULL, buf, (size_t)1);
    chk(r == -1, "回调返回 -1 透传");
    r = CRWDispatch(retzero, 0x3000ULL, buf, (size_t)1);
    chk(r == 0, "回调返回 0 透传");
    r = CRWDispatch(retbig, 0x3000ULL, src, (size_t)1);
    chk(r == 4096, "回调返回 4096 透传");

    if (fails == 0) printf("customrw_dispatch_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/kernel/CustomRWRealDeviceKernelMemory.cpp")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 CRWDispatch 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"CRWDispatch 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static ssize_t CRWDispatch(const Fn& fn, uint64_t addr, Buf buf, size_t len) {" in h,
              "helper 签名应为 static ssize_t CRWDispatch(const Fn& fn, uint64_t addr, Buf buf, size_t len)")
        check(hb.count("return ") == 2, f"helper 体内应恰 2 个 return，实际 {hb.count('return ')}")
        check(hb.count("if (") == 1, f"helper 体内应恰 1 处 if，实际 {hb.count('if (')}")
        check("!fn" in hb, "helper 应判 !fn")
        check("!buf" in hb, "helper 应判 !buf")
        check("len == 0" in hb, "helper 应判 len == 0")
        check("fn(addr, buf, len)" in hb, "helper 应转发 fn(addr, buf, len)")
        check("static" in h.split("(")[0], "helper 应是 file-local static")
        # template 行紧邻 helper 之前
        i_h = src.find(SIG_HELPER)
        before = src[:i_h].rstrip().splitlines()
        check(before and before[-1].strip() == "template <typename Fn, typename Buf>",
              f"helper 前一行应为 template <typename Fn, typename Buf>，实际 {before[-1].strip() if before else None!r}")
        check("template <typename Fn, typename Buf>" in ssrc, "缺 template <typename Fn, typename Buf> 行")

    # ---- 2. 位置序 ----
    i_ns = src.find("namespace kernel {")
    i_helper = src.find(SIG_HELPER)
    i_ctor = src.find("CustomRWRealDeviceKernelMemory::CustomRWRealDeviceKernelMemory(")
    i_rd = src.find("ssize_t CustomRWRealDeviceKernelMemory::Read(")
    i_wr = src.find("ssize_t CustomRWRealDeviceKernelMemory::Write(")
    i_rdu = src.find(SIG_READU)
    i_wru = src.find(SIG_WRITEU)
    i_canr = src.find("bool CustomRWRealDeviceKernelMemory::CanRead(")
    i_canw = src.find("bool CustomRWRealDeviceKernelMemory::CanWrite(")
    i_kalloc = src.find("CustomRWRealDeviceKernelMemory::KallocDataAlloc(")
    i_kmulti = src.find("CustomRWRealDeviceKernelMemory::KmemAllocMultiple(")
    check(0 <= i_ns < i_helper < i_ctor < i_rd < i_wr < i_rdu < i_wru < i_canr < i_canw < i_kalloc < i_kmulti,
          "位置序应为 namespace kernel { < helper < 构造函数 < Read < Write < ReadUnsafe < WriteUnsafe "
          f"< CanRead < CanWrite < KallocDataAlloc < KmemAllocMultiple "
          f"({i_ns}/{i_helper}/{i_ctor}/{i_rd}/{i_wr}/{i_rdu}/{i_wru}/{i_canr}/{i_canw}/{i_kalloc}/{i_kmulti})")

    # ---- 3. 两处调用点 ----
    check(src.count(NEW_CALL_READ) == 1, f"ReadUnsafe 新调用应恰 1 处，实际 {src.count(NEW_CALL_READ)}")
    check(src.count(NEW_CALL_WRITE) == 1, f"WriteUnsafe 新调用应恰 1 处，实际 {src.count(NEW_CALL_WRITE)}")
    for sig, call, fn_name in ((SIG_READU, NEW_CALL_READ.strip(), "read_fn_"),
                               (SIG_WRITEU, NEW_CALL_WRITE.strip(), "write_fn_")):
        mb = body_of(src, sig)
        check(mb is not None, f"找不到方法 {sig}")
        if mb is None:
            continue
        ml = norm_lines(mb)
        check(ml == [call], f"{sig} 体内应只剩 1 行 {call!r}，实际 {ml}")
        check(mb.count("if (") == 0, f"{sig} 体内不应再有 if")
        check(mb.count("return -1;") == 0, f"{sig} 体内不应再有 return -1")
        check(fn_name in mb, f"{sig} 体内应传 {fn_name}")
        check(len(ml) == 1, f"{sig} 体内应恰 1 行，实际 {len(ml)}")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 86 轮：ReadUnsafe / WriteUnsafe")
        i_helper = src.find(SIG_HELPER)
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0:
            h_end = i_helper + len(h)  # 紧接 helper 结束花括号之后
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接空行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            check(rebuilt.count(NEW_CALL_READ) == 1, "重建时未找到 ReadUnsafe 调用点")
            check(rebuilt.count(NEW_CALL_WRITE) == 1, "重建时未找到 WriteUnsafe 调用点")
            rebuilt = rebuilt.replace(NEW_CALL_READ, OLD_BLOCK_READ, 1)
            rebuilt = rebuilt.replace(NEW_CALL_WRITE, OLD_BLOCK_WRITE, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与两处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 CRWDispatch")
        check(len(base.splitlines()) == 104, f"基线行数应 104，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 112, f"当前行数应 112，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "customrw_dispatch_probe.cpp"
        probe_bin = SCRATCH / "customrw_dispatch_probe"
        probe_src = "template <typename Fn, typename Buf>\n" + h
        probe_cpp.write_text(build_probe(probe_src), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "customrw_dispatch_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_customrw_dispatch] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
