#!/usr/bin/env python3
"""test_realkmem_kr_result.py — 第 85 轮：RealDeviceKernelMemory.cpp kr 失败分支收口对拍

第 85 轮把 src/kernel/RealDeviceKernelMemory.cpp 里
ReadUnsafe（原行 41-44）与 WriteUnsafe（原行 57-60）两处逐字同形的 3 行 kr 失败分支：

    if (kr != KERN_SUCCESS) {
        return -1;
    }
    return (ssize_t)out_size;   // ReadUnsafe
    return (ssize_t)len;        // WriteUnsafe

收口为文件内 static 函数（置于 namespace kernel { 之后、构造函数之前）：

    static ssize_t KRResult(kern_return_t kr, ssize_t ok) {
        return kr == KERN_SUCCESS ? ok : (ssize_t)-1;
    }

两处调用点改为：
    return KRResult(kr, (ssize_t)out_size);
    return KRResult(kr, (ssize_t)len);

做七件事：
  1. helper 形态断言（签名 2 参 / 体内 1 行三目 / 1 个 return）
  2. 位置序：namespace kernel { < helper < 构造函数 < ReadUnsafe < WriteUnsafe < CanRead < CanWrite
  3. 两处调用点：行级锚定（缩进 4）、旧 3 行块清零、mach_vm 调用与入参早退保留
  4. 18 项计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 段 + 两处调用换回基线旧 4 行后 == 基线全文）
  6. git 基线 9193234（第 84 轮）对拍 + 行数 77 → 78
  7. Linux g++ 探针：抽 helper 原文（补 kern_return_t / KERN_SUCCESS / ssize_t stub）真编译真跑，
     覆盖 kr==0 透传 ok（0 / 1 / 4096）、kr!=0 → -1（KERN_INVALID_ARGUMENT / KERN_NO_ACCESS /
     大值）、ok 为负值不被误改

该文件依赖 mach/mach_vm.h，Linux 无法整文件编译，故走源码静态对拍 + 文本重建等价 + 片段探针。

运行: python3 tests/test_realkmem_kr_result.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/kernel/RealDeviceKernelMemory.cpp"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "9193234"  # 第 84 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static ssize_t KRResult("
SIG_READ = "ssize_t RealDeviceKernelMemory::ReadUnsafe("
SIG_WRITE = "ssize_t RealDeviceKernelMemory::WriteUnsafe("

HELPER_LINES = [
    "return kr == KERN_SUCCESS ? ok : (ssize_t)-1;",
]

NEW_CALL_READ = "    return KRResult(kr, (ssize_t)out_size);\n"
NEW_CALL_WRITE = "    return KRResult(kr, (ssize_t)len);\n"

OLD_BLOCK_READ = ("    if (kr != KERN_SUCCESS) {\n"
                  "        return -1;\n"
                  "    }\n"
                  "    return (ssize_t)out_size;\n")
OLD_BLOCK_WRITE = ("    if (kr != KERN_SUCCESS) {\n"
                   "        return -1;\n"
                   "    }\n"
                   "    return (ssize_t)len;\n")

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("if (kr != KERN_SUCCESS) {", 2, 0),
    ("return -1;", 6, 4),
    ("return KRResult(kr, (ssize_t)out_size);", 0, 1),
    ("return KRResult(kr, (ssize_t)len);", 0, 1),
    ("KRResult(", 0, 3),
    ("return kr == KERN_SUCCESS ? ok : (ssize_t)-1;", 0, 1),
    ("static ssize_t KRResult(kern_return_t kr, ssize_t ok) {", 0, 1),
    ("kern_return_t kr = mach_vm_read_overwrite(", 1, 1),
    ("kern_return_t kr = mach_vm_write(", 1, 1),
    ("if (tfp0_ == MACH_PORT_NULL || buf == nullptr || len == 0) return -1;", 2, 2),
    ("mach_vm_read_overwrite(", 1, 1),
    ("mach_vm_write(", 1, 1),
    ("(ssize_t)out_size", 1, 1),
    ("(ssize_t)len", 1, 1),
    ("if (!CanRead(addr)) return -1;", 1, 1),
    ("if (!CanWrite(addr)) return -1;", 1, 1),
    ("return ReadUnsafe(addr, buf, len);", 1, 1),
    ("return WriteUnsafe(addr, buf, len);", 1, 1),
]


def build_probe(helper_src):
    return r'''#include <cstdio>

typedef int kern_return_t;
typedef long ssize_t;
#define KERN_SUCCESS 0

''' + helper_src + r'''

int main() {
    int ok = 1;
    struct Case { kern_return_t kr; ssize_t in; ssize_t expect; const char* name; };
    Case cases[] = {
        {KERN_SUCCESS, 0,        0,         "kr=0 ok=0 -> 0"},
        {KERN_SUCCESS, 1,        1,         "kr=0 ok=1 -> 1"},
        {KERN_SUCCESS, 4096,     4096,      "kr=0 ok=4096 -> 4096"},
        {KERN_SUCCESS, -7,       -7,        "kr=0 ok=-7 -> -7 (透传)"},
        {1,            0,        -1,        "kr=1(KERN_FAILURE) ok=0 -> -1"},
        {5,            4096,     -1,        "kr=5(KERN_INVALID_ARGUMENT) ok=4096 -> -1"},
        {14,           100,      -1,        "kr=14(KERN_NO_ACCESS) ok=100 -> -1"},
        {-1,           12345,    -1,        "kr=-1 ok=12345 -> -1"},
    };
    for (const auto& c : cases) {
        ssize_t got = KRResult(c.kr, c.in);
        if (got != c.expect) { ok = 0; printf("FAIL %s got=%ld\n", c.name, (long)got); }
    }
    if (ok) printf("realkmem_kr_result_probe OK\n");
    return ok ? 0 : 1;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/kernel/RealDeviceKernelMemory.cpp")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 KRResult 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"KRResult 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static ssize_t KRResult(kern_return_t kr, ssize_t ok) {" in h,
              "helper 签名应为 static ssize_t KRResult(kern_return_t kr, ssize_t ok)")
        check(hb.count("return ") == 1, f"helper 体内应恰 1 个 return，实际 {hb.count('return ')}")
        check("if (" not in hb, "helper 体内不应有 if（用三目表达）")
        check("(ssize_t)-1" in hb, "helper 失败值应为 (ssize_t)-1")
        check("kr == KERN_SUCCESS" in hb, "helper 应判 kr == KERN_SUCCESS")
        check("ok" in hb, "helper 应透传 ok")
        check("static" in h.split("(")[0], "helper 应是 file-local static")

    # ---- 2. 位置序 ----
    i_ns = src.find("namespace kernel {")
    i_helper = src.find(SIG_HELPER)
    i_ctor = src.find("RealDeviceKernelMemory::RealDeviceKernelMemory(")
    i_rd = src.find(SIG_READ)
    i_wr = src.find(SIG_WRITE)
    i_canr = src.find("bool RealDeviceKernelMemory::CanRead(")
    i_canw = src.find("bool RealDeviceKernelMemory::CanWrite(")
    check(0 <= i_ns < i_helper < i_ctor < i_rd < i_wr < i_canr < i_canw,
          "位置序应为 namespace kernel { < helper < 构造函数 < ReadUnsafe < WriteUnsafe "
          f"< CanRead < CanWrite ({i_ns}/{i_helper}/{i_ctor}/{i_rd}/{i_wr}/{i_canr}/{i_canw})")

    # ---- 3. 两处调用点 ----
    check(src.count(NEW_CALL_READ) == 1, f"ReadUnsafe 新调用应恰 1 处，实际 {src.count(NEW_CALL_READ)}")
    check(src.count(NEW_CALL_WRITE) == 1, f"WriteUnsafe 新调用应恰 1 处，实际 {src.count(NEW_CALL_WRITE)}")
    for sig, call, keep in (
            (SIG_READ, NEW_CALL_READ.strip(), ("mach_vm_read_overwrite(", "mach_vm_size_t out_size = 0;",
                                               "&out_size", "if (tfp0_ == MACH_PORT_NULL || buf == nullptr || len == 0) return -1;")),
            (SIG_WRITE, NEW_CALL_WRITE.strip(), ("mach_vm_write(", "if (tfp0_ == MACH_PORT_NULL || buf == nullptr || len == 0) return -1;",
                                                 "(vm_offset_t)buf", "(mach_msg_type_number_t)len"))):
        mb = body_of(src, sig)
        check(mb is not None, f"找不到方法 {sig}")
        if mb is None:
            continue
        ml = norm_lines(mb)
        check(ml[-1] == call, f"{sig} 最后一行应为 {call!r}，实际 {ml[-1]!r}")
        check(mb.count("if (kr != KERN_SUCCESS) {") == 0, f"{sig} 体内旧 kr 失败分支未清零")
        check(mb.count("return -1;") == 1, f"{sig} 体内应只剩入口早退 1 个 return -1，实际 {mb.count('return -1;')}")
        check("KRResult(" not in mb.replace(call, ""), f"{sig} 体内 KRResult 调用应恰在末行")
        for k in keep:
            check(k in mb, f"{sig} 体内保留段缺失: {k}")
        # 顺序：入口早退 < mach_vm 调用 < KRResult 末行
        i_entry = mb.find("if (tfp0_ == MACH_PORT_NULL")
        i_vm = mb.find("mach_vm_read_overwrite(" if sig == SIG_READ else "mach_vm_write(")
        i_call = mb.find(call)
        check(0 <= i_entry < i_vm < i_call, f"{sig} 体内顺序应为 入口早退 < mach_vm 调用 < KRResult 调用")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 85 轮：ReadUnsafe / WriteUnsafe")
        hdr_end = src.find("\n\n", i_helper)
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0 and hdr_end > 0:
            rebuilt = src[:hdr_start] + src[hdr_end + 2:]
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            check(rebuilt.count(NEW_CALL_READ) == 1, "重建时未找到 ReadUnsafe 调用点")
            check(rebuilt.count(NEW_CALL_WRITE) == 1, "重建时未找到 WriteUnsafe 调用点")
            rebuilt = rebuilt.replace(NEW_CALL_READ, OLD_BLOCK_READ, 1)
            rebuilt = rebuilt.replace(NEW_CALL_WRITE, OLD_BLOCK_WRITE, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与两处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 KRResult")
        check(len(base.splitlines()) == 77, f"基线行数应 77，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 78, f"当前行数应 78，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "realkmem_kr_result_probe.cpp"
        probe_bin = SCRATCH / "realkmem_kr_result_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "realkmem_kr_result_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_realkmem_kr_result] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
