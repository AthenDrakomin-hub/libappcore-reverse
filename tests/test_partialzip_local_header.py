#!/usr/bin/env python3
"""test_partialzip_local_header.py — 第 84 轮：PartialZip.m 本地文件头读取块收口对拍

第 84 轮把 src/sample/PartialZip.m 里
- (id)_fetchFileHeader:(const zip_central_directory_file_header*)header
与
- (id)_fetchCompressedFile:(const zip_central_directory_file_header*)header error:(NSError**)error
两处逐字同形的 4 行本地文件头读取块：

    if (!local) return nil;
    zip_local_file_header lh;
    memcpy(&lh, local.bytes, sizeof(lh));
    if (lh.signature != ZIP_LOCAL_FILE_HEADER_SIG) {

收口为文件内 static 函数（置于 zip_local_file_header typedef 之后、@interface Partial () 之前）：

    static int LPReadLocalHeader(NSData* local, zip_local_file_header* out) {
        if (!local) return 0;
        memcpy(out, local.bytes, sizeof(*out));
        return out->signature == ZIP_LOCAL_FILE_HEADER_SIG ? 1 : -1;
    }

返回值：1 = 签名有效 / 0 = local 为空 / -1 = 签名非法。

两处调用点改为 4 行:
    zip_local_file_header lh;
    int lhr = LPReadLocalHeader(local, &lh);
    if (lhr == 0) return nil;
    if (lhr < 0) {
各自的错误处理体（_fetchFileHeader: 的 NSLog + return nil；_fetchCompressedFile:error: 的
msg 构造 + NSLog + LPErr(13, msg) + return nil）逐字保留。

做七件事：
  1. helper 形态断言（签名 2 参 / 体内 3 行逐行一致 / 3 个 return / 无 if 以外的分支）
  2. 位置序：zip_local_file_header typedef < helper < @interface Partial () < @implementation Partial
     < _fetchFileHeader: < _fetchCompressedFile:error:
  3. 两处调用点：行级锚定（缩进 4）、4 行新块各 1、旧 4 行清零、两处错误处理体保留
  4. 18 项计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 段 + 两处新 4 行块换回旧 4 行后 == 基线全文）
  6. git 基线 1b3aab0（第 83 轮）对拍 + 行数 533 → 542
  7. Linux g++ 探针：抽 helper 原文映射成 C++（NSData* → Data*，local.bytes → local->bytes），
     真编译真跑，覆盖 local=nullptr（返回 0 且 out 不被写）/ 有效签名（返回 1 且 30 字节
     逐字段拷贝）/ 签名错（返回 -1 且 out 已拷贝）/ 两次调用覆盖 out

该文件依赖 Foundation / ObjC 运行时，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_partialzip_local_header.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/PartialZip.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "1b3aab0"  # 第 83 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static int LPReadLocalHeader("
SIG_HDR = "- (id)_fetchFileHeader:"
SIG_COMP = "- (id)_fetchCompressedFile:"

HELPER_LINES = [
    "if (!local) return 0;",
    "memcpy(out, local.bytes, sizeof(*out));",
    "return out->signature == ZIP_LOCAL_FILE_HEADER_SIG ? 1 : -1;",
]

NEW_BLOCK = ("    zip_local_file_header lh;\n"
             "    int lhr = LPReadLocalHeader(local, &lh);\n"
             "    if (lhr == 0) return nil;\n"
             "    if (lhr < 0) {\n")

OLD_BLOCK = ("    if (!local) return nil;\n"
             "    zip_local_file_header lh;\n"
             "    memcpy(&lh, local.bytes, sizeof(lh));\n"
             "    if (lh.signature != ZIP_LOCAL_FILE_HEADER_SIG) {\n")

# 旧 4 行中「已被挪走/改写」的 3 行（第 2 行 zip_local_file_header lh; 在新块里保留，故不列入残留）
OLD_LINES = [
    "if (!local) return nil;",
    "memcpy(&lh, local.bytes, sizeof(lh));",
    "if (lh.signature != ZIP_LOCAL_FILE_HEADER_SIG) {",
]

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("if (!local) return nil;", 2, 0),
    ("zip_local_file_header lh;", 2, 2),
    ("memcpy(&lh, local.bytes, sizeof(lh));", 2, 0),
    ("if (lh.signature != ZIP_LOCAL_FILE_HEADER_SIG) {", 2, 0),
    ("LPReadLocalHeader(", 0, 3),
    ("int lhr = LPReadLocalHeader(local, &lh);", 0, 2),
    ("if (lhr == 0) return nil;", 0, 2),
    ("if (lhr < 0) {", 0, 2),
    ("memcpy(out, local.bytes, sizeof(*out));", 0, 1),
    ("out->signature == ZIP_LOCAL_FILE_HEADER_SIG ? 1 : -1", 0, 1),
    ("if (!local) return 0;", 0, 1),
    ("local.bytes", 2, 1),
    ("Local file header signature is invalid!", 2, 2),
    ("ZIP_LOCAL_FILE_HEADER_SIG", 5, 4),
    ("_getBytesInRange:NSMakeRange(header->localHeaderOffset, 30)", 2, 2),
    ("lh.signature", 4, 2),
    ("valueWithBytes:&lh objCType:@encode(zip_local_file_header)", 1, 1),
    ("LPErr(13, msg)", 1, 1),
]


def build_probe(helper_src):
    """抽 helper 原文映射成 C++：NSData* -> Data*；local.bytes -> local->bytes。"""
    b = helper_src
    b = b.replace("static int LPReadLocalHeader(NSData* local, zip_local_file_header* out) {",
                  "static int LPReadLocalHeader(Data* local, zip_local_file_header* out) {")
    b = b.replace("memcpy(out, local.bytes, sizeof(*out));",
                  "memcpy(out, local->bytes, sizeof(*out));")
    return r'''#include <cstdio>
#include <cstring>
#include <cstdint>

#define ZIP_LOCAL_FILE_HEADER_SIG 0x04034b50u

typedef struct __attribute__((packed)) _zip_local_file_header {
    uint32_t signature;
    uint16_t versionNeeded;
    uint16_t flags;
    uint16_t compressionMethod;
    uint16_t lastModTime;
    uint16_t lastModDate;
    uint32_t crc32;
    uint32_t compressedSize;
    uint32_t uncompressedSize;
    uint16_t fileNameLength;
    uint16_t extraFieldLength;
} zip_local_file_header;

struct Data {
    const char* bytes;
    size_t length;
};

''' + b + r'''

static zip_local_file_header mkHdr(uint32_t sig) {
    zip_local_file_header h;
    std::memset(&h, 0, sizeof(h));
    h.signature = sig;
    h.versionNeeded = 20;
    h.flags = 0x0800;
    h.compressionMethod = 8;
    h.lastModTime = 0x1234;
    h.lastModDate = 0x5678;
    h.crc32 = 0xdeadbeef;
    h.compressedSize = 111;
    h.uncompressedSize = 222;
    h.fileNameLength = 14;
    h.extraFieldLength = 3;
    return h;
}

int main() {
    int ok = 1;

    // 1) local == nullptr -> 0，out 不被写（哨兵不动）
    zip_local_file_header out;
    std::memset(&out, 0x5a, sizeof(out));
    zip_local_file_header sentinel = out;
    int r = LPReadLocalHeader(nullptr, &out);
    if (r != 0) { ok = 0; printf("FAIL null local r=%d\n", r); }
    if (std::memcmp(&out, &sentinel, sizeof(out)) != 0) { ok = 0; printf("FAIL out modified on null local\n"); }

    // 2) 有效签名 -> 1，且 30 字节逐字段拷贝
    zip_local_file_header good = mkHdr(ZIP_LOCAL_FILE_HEADER_SIG);
    Data d1{reinterpret_cast<const char*>(&good), sizeof(good)};
    std::memset(&out, 0, sizeof(out));
    r = LPReadLocalHeader(&d1, &out);
    if (r != 1) { ok = 0; printf("FAIL valid sig r=%d\n", r); }
    if (std::memcmp(&out, &good, sizeof(good)) != 0) { ok = 0; printf("FAIL valid copy mismatch\n"); }
    if (out.fileNameLength != 14 || out.extraFieldLength != 3 || out.compressedSize != 111 ||
        out.uncompressedSize != 222 || out.crc32 != 0xdeadbeef || out.compressionMethod != 8) {
        ok = 0; printf("FAIL field copy\n");
    }

    // 3) 签名错 -> -1，且 out 已被拷贝（错误处理体要读 lh.signature）
    zip_local_file_header bad = mkHdr(0x12345678u);
    Data d2{reinterpret_cast<const char*>(&bad), sizeof(bad)};
    std::memset(&out, 0, sizeof(out));
    r = LPReadLocalHeader(&d2, &out);
    if (r != -1) { ok = 0; printf("FAIL bad sig r=%d\n", r); }
    if (out.signature != 0x12345678u) { ok = 0; printf("FAIL bad sig out.signature=%x\n", out.signature); }
    if (out.fileNameLength != 14) { ok = 0; printf("FAIL bad sig copy failed\n"); }

    // 4) 第二次调用覆盖 out（先有效后错，再回有效）
    std::memset(&out, 0, sizeof(out));
    r = LPReadLocalHeader(&d2, &out);
    if (r != -1 || out.signature != 0x12345678u) { ok = 0; printf("FAIL 2nd call bad\n"); }
    r = LPReadLocalHeader(&d1, &out);
    if (r != 1 || out.signature != ZIP_LOCAL_FILE_HEADER_SIG) { ok = 0; printf("FAIL 2nd call good\n"); }
    if (out.fileNameLength != 14 || out.compressedSize != 111) { ok = 0; printf("FAIL 2nd call fields\n"); }

    if (ok) printf("partialzip_local_header_probe OK\n");
    return ok ? 0 : 1;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/sample/PartialZip.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 LPReadLocalHeader 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"LPReadLocalHeader 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static int LPReadLocalHeader(NSData* local, zip_local_file_header* out) {" in h,
              "helper 签名应为 static int LPReadLocalHeader(NSData* local, zip_local_file_header* out)")
        check(hb.count("return ") == 2, f"helper 体内应恰 2 个 return（if 内 return 0 + 末尾三目 return），实际 {hb.count('return ')}")
        check("if (!local) return 0;" in hb, "helper 应先判 local 为空并返回 0")
        check("memcpy(out, local.bytes, sizeof(*out));" in hb,
              "helper 应 memcpy(out, local.bytes, sizeof(*out))")
        check("? 1 : -1" in hb, "helper 签名有效/非法应返回 1 / -1")
        depth_pairs = [("if (", "仅 1 处 if")]
        check(hb.count("if (") == 1, f"helper 体内应恰 1 处 if，实际 {hb.count('if (')}")
        check("return nil" not in hb, "helper 不应含 oc 的 return nil")
        check("ZIP_LOCAL_FILE_HEADER_SIG" in hb, "helper 应使用 ZIP_LOCAL_FILE_HEADER_SIG 宏")
        # 3 个 return 分别为 0 / 三目 / -1
        check(hb.count("return 0;") == 1, "helper 应有 return 0 恰 1 处")
        check(hb.count("return out->signature == ZIP_LOCAL_FILE_HEADER_SIG ? 1 : -1;") == 1,
              "helper 末尾 return 三目表达式应逐字一致")

    # ---- 2. 位置序 ----
    i_typedef = src.find("} zip_local_file_header; // 30 bytes")
    i_helper = src.find(SIG_HELPER)
    i_ext = src.find("@interface Partial ()")
    i_impl = src.find("@implementation Partial")
    i_hdr = src.find(SIG_HDR)
    i_comp = src.find(SIG_COMP)
    check(0 <= i_typedef < i_helper < i_ext < i_impl < i_hdr < i_comp,
          "位置序应为 zip_local_file_header typedef < helper < @interface Partial () "
          f"< @implementation Partial < _fetchFileHeader: < _fetchCompressedFile: "
          f"({i_typedef}/{i_helper}/{i_ext}/{i_impl}/{i_hdr}/{i_comp})")

    # ---- 3. 两处调用点 ----
    check(src.count(NEW_BLOCK) == 2, f"4 行新块应恰 2 处，实际 {src.count(NEW_BLOCK)}")
    for sig in (SIG_HDR, SIG_COMP):
        mb = body_of(src, sig)
        check(mb is not None, f"找不到方法 {sig}")
        if mb is None:
            continue
        check(mb.count("int lhr = LPReadLocalHeader(local, &lh);") == 1,
              f"{sig} 体内 LPReadLocalHeader 调用应 1 处")
        check(mb.count("if (lhr == 0) return nil;") == 1, f"{sig} 体内应含 lhr==0 早退")
        check(mb.count("if (lhr < 0) {") == 1, f"{sig} 体内应含 lhr<0 分支")
        for old in OLD_LINES:
            check(old not in mb, f"{sig} 体内旧 4 行残留: {old}")
        check("memcpy(&lh" not in mb, f"{sig} 体内仍含 memcpy(&lh ...)")
        # 顺序：lh 声明 < 调用 < lhr==0 < lhr<0
        i0 = mb.find("zip_local_file_header lh;")
        i1 = mb.find("int lhr = LPReadLocalHeader(local, &lh);")
        i2 = mb.find("if (lhr == 0) return nil;")
        i3 = mb.find("if (lhr < 0) {")
        check(0 <= i0 < i1 < i2 < i3, f"{sig} 体内 4 行顺序应为 lh 声明 < 调用 < lhr==0 < lhr<0")

    # 两处错误处理体逐字保留（各自的 nslog / msg 构造）
    hdr_b = body_of(src, SIG_HDR)
    comp_b = body_of(src, SIG_COMP)
    if hdr_b is not None:
        check('NSLog(@"Local file header signature is invalid! Expected %x, got %x",' in hdr_b,
              "_fetchFileHeader: 的 NSLog 应保留")
        check("ZIP_LOCAL_FILE_HEADER_SIG, lh.signature);" in hdr_b,
              "_fetchFileHeader: 的 NSLog 参数应保留")
        check("return [NSValue valueWithBytes:&lh objCType:@encode(zip_local_file_header)];" in hdr_b,
              "_fetchFileHeader: 的 NSValue 返回应保留")
        check("if (!header) return nil;" in hdr_b, "_fetchFileHeader: 的 header 早退应保留")
        check("NSData* local = [self _getBytesInRange:NSMakeRange(header->localHeaderOffset, 30) error:nil];" in hdr_b,
              "_fetchFileHeader: 的取字节调用应保留")
    if comp_b is not None:
        check('@"Local file header signature is invalid! Expected %x, got %x",' in comp_b,
              "_fetchCompressedFile:error: 的 msg 格式串应保留")
        check("if (error) *error = LPErr(13, msg);" in comp_b,
              "_fetchCompressedFile:error: 的 LPErr(13, msg) 应保留")
        check("uint64_t dataOff = (uint64_t)header->localHeaderOffset + sizeof(zip_local_file_header)" in comp_b,
              "_fetchCompressedFile:error: 的 dataOff 计算应保留")
        check("if (header->flags & 0x0001) {" in comp_b, "encrypted 早退应保留")
        check("if (header->flags & 0x0008) {" in comp_b, "data descriptor 早退应保留")
        check("if (!header) {" in comp_b, "nil header 早退应保留")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 84 轮：_fetchFileHeader:")
        hdr_end = src.find("\n\n", i_helper)
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0 and hdr_end > 0:
            rebuilt = src[:hdr_start] + src[hdr_end + 2:]
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            check(rebuilt.count(NEW_BLOCK) == 2, "重建后新块计数应仍为 2")
            rebuilt = rebuilt.replace(NEW_BLOCK, OLD_BLOCK, 2)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与两处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 LPReadLocalHeader")
        check(len(base.splitlines()) == 533, f"基线行数应 533，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 542, f"当前行数应 542，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "partialzip_local_header_probe.cpp"
        probe_bin = SCRATCH / "partialzip_local_header_probe"
        probe_src = build_probe(h)
        probe_cpp.write_text(probe_src, encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "partialzip_local_header_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_partialzip_local_header] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
