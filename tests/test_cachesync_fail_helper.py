#!/usr/bin/env python3
"""test_cachesync_fail_helper.py — 第 88 轮：CacheSync.m NSError 构造块收口对拍

第 88 轮把 src/sample/CacheSync.m 的
- (BOOL)packContainer:bundle:outPath:error:
里 3 处逐字同形的 4 行 NSError 构造块（唯一差异是 reason 字符串）：

    if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain
                                            code:CacheSyncErrorFail
                                        userInfo:@{@"reason": @"<reason>"}];
    return NO;

收口为文件内 static 函数（置于 AppendBE16 之后、「// 格式: "----WExt"」注释之前）：

    static BOOL CacheSyncFail(NSError** error, NSString* reason) {
        if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain
                                                code:CacheSyncErrorFail
                                            userInfo:@{@"reason": reason}];
        return NO;
    }

三处调用点改为（缩进 8）：
    return CacheSyncFail(error, @"container not readable");
    return CacheSyncFail(error, @"zip empty");
    return CacheSyncFail(error, @"write failed");

（uploadPackedFile: 里 `if (completion) completion(nil, [NSError ...])` 形态不同，
  属 completion 回调路径，不在本轮收口范围，逐字保留。）

做七件事：
  1. helper 形态断言（签名 2 参 / 体内 4 行逐行一致 / 恰 1 个 return + 恰 1 个 if /
     判空写回 *error / 不硬编码任何 reason 字符串）
  2. 位置序：AppendBE32 < AppendBE16 < helper < 「// 格式: "----WExt"」< packContainer: <
     uploadPackedFile: < sha256Hex: < openStoreAtPath:
  3. 三处调用点：行级锚定（缩进 8）、三个 reason 各 1 次、旧 4 行块清零、
     uploadPackedFile: 的 completion 版本保留、packContainer: 其余段保留
  4. 33 项计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 段 + 三处调用换回基线旧 4 行块后 == 基线全文）
  6. git 基线 e84fc08（第 87 轮）对拍 + 行数 363 → 362
  7. Linux g++ 探针：抽 helper 原文映射成 C++（NSError 构造 → MakeNSError stub），
     真编译真跑，覆盖 error 非空写回（domain/code/reason 三字段）、error == nullptr
     不崩且仍返回 NO、覆盖旧 *error 指针、三种 reason 全量、返回值恒 NO

该文件依赖 Foundation / ObjC 运行时，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_cachesync_fail_helper.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/CacheSync.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "e84fc08"  # 第 87 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static BOOL CacheSyncFail("
SIG_BE32 = "static void AppendBE32("
SIG_BE16 = "static void AppendBE16("
SIG_PACK = "- (BOOL)packContainer:"
SIG_UPLOAD = "- (void)uploadPackedFile:"
SIG_SHA = "+ (NSString*)sha256Hex:"
SIG_OPEN = "- (BOOL)openStoreAtPath:"
FMT_COMMENT = '// 格式: "----WExt"'

HELPER_LINES = [
    "if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain",
    "code:CacheSyncErrorFail",
    'userInfo:@{@"reason": reason}];',
    "return NO;",
]

CALL_A = 'return CacheSyncFail(error, @"container not readable");'
CALL_B = 'return CacheSyncFail(error, @"zip empty");'
CALL_C = 'return CacheSyncFail(error, @"write failed");'
CALL_LINES = [CALL_A, CALL_B, CALL_C]

OLD_BLOCK_A = ('        if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain\n'
               "                                                code:CacheSyncErrorFail\n"
               '                                            userInfo:@{@"reason": @"container not readable"}];\n'
               "        return NO;\n")
OLD_BLOCK_B = ('        if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain\n'
               "                                                code:CacheSyncErrorFail\n"
               '                                            userInfo:@{@"reason": @"zip empty"}];\n'
               "        return NO;\n")
OLD_BLOCK_C = ('        if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain\n'
               "                                                code:CacheSyncErrorFail\n"
               '                                            userInfo:@{@"reason": @"write failed"}];\n'
               "        return NO;\n")

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("[NSError errorWithDomain:kCacheSyncErrorDomain", 4, 2),
    ("code:CacheSyncErrorFail", 4, 2),
    ('userInfo:@{@"reason": ', 4, 2),
    ("if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain", 3, 1),
    ("if (error) *error = ", 3, 1),
    ("return NO;", 12, 10),
    ("return CacheSyncFail(", 0, 3),
    ("CacheSyncFail(", 0, 4),
    ("static BOOL CacheSyncFail(NSError** error, NSString* reason) {", 0, 1),
    ('@"reason": reason', 0, 1),
    ("if (completion) completion(nil, [NSError errorWithDomain:kCacheSyncErrorDomain", 1, 1),
    ('@"container not readable"', 1, 1),
    ('@"zip empty"', 1, 1),
    ('@"write failed"', 1, 1),
    ('@"zip empty or missing"', 1, 1),
    ("kMaxZip", 2, 2),
    ('"----WExt"', 1, 1),
    ("AppendBE32(", 6, 6),
    ("AppendBE16(", 3, 3),
    ("sqlite3_prepare_v2(", 3, 3),
    ("sqlite3_close(", 2, 2),
    ("sqlite3_finalize(", 3, 3),
    ("shouldIncludeCachePath", 2, 2),
    ("kSkipBundleTokens", 5, 5),
    ("kCacheSubpaths", 4, 4),
    ('NSLog(@"', 3, 3),
    ("packContainer:", 1, 1),
    ("uploadPackedFile:", 1, 1),
    ("sha256Hex", 2, 2),
    ("openStoreAtPath:", 1, 1),
    ("closeStore", 2, 2),
    ("return YES;", 6, 6),
    ("error:(NSError**)error", 1, 1),
]


def map_helper_to_cpp(helper_src):
    """把 ObjC helper 原文逐篇映射成 C++：BOOL→bool / NSString*→const char* /
    [NSError errorWithDomain:...] 三行 → MakeNSError(...) 调用。"""
    b = helper_src
    b = b.replace("static BOOL CacheSyncFail(NSError** error, NSString* reason) {",
                  "static bool CacheSyncFail(NSError** error, const char* reason) {")
    old_ns = ("    if (error) *error = [NSError errorWithDomain:kCacheSyncErrorDomain\n"
              "                                            code:CacheSyncErrorFail\n"
              '                                        userInfo:@{@"reason": reason}];')
    assert old_ns in b, "helper 内 NSError 构造三行未匹配映射模板"
    b = b.replace(old_ns,
                  "    if (error) *error = MakeNSError(kCacheSyncErrorDomain, CacheSyncErrorFail, reason);")
    b = b.replace("    return NO;", "    return false;")
    return b


def build_probe(helper_src):
    b = map_helper_to_cpp(helper_src)
    return r'''#include <cstdio>
#include <string>

struct NSError {
    std::string domain;
    int code;
    std::string reason;
};

static const char* const kCacheSyncErrorDomain = "CacheSyncErrorDomain";
enum { CacheSyncErrorFail = 1 };

static int g_make_calls = 0;

static NSError* MakeNSError(const char* domain, int code, const char* reason) {
    g_make_calls++;
    NSError* e = new NSError();
    e->domain = domain;
    e->code = code;
    e->reason = reason;
    return e;
}

''' + b + r'''

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    // 1. error 非空：返回 false，*error 写入 domain/code/reason 三字段
    g_make_calls = 0;
    NSError* e = nullptr;
    bool r = CacheSyncFail(&e, "container not readable");
    chk(r == false, "1 返回恒 false");
    chk(g_make_calls == 1, "1 NSError 恰构造 1 次");
    chk(e != nullptr, "1 *error 被写入");
    chk(e && e->domain == "CacheSyncErrorDomain", "1 domain == CacheSyncErrorDomain");
    chk(e && e->code == 1, "1 code == CacheSyncErrorFail(1)");
    chk(e && e->reason == "container not readable", "1 reason 透传");

    // 2. error == nullptr：不崩、不构造 NSError、仍返回 false
    g_make_calls = 0;
    bool r2 = CacheSyncFail(nullptr, "zip empty");
    chk(r2 == false, "2 error==nullptr 仍返回 false");
    chk(g_make_calls == 0, "2 error==nullptr 不构造 NSError");

    // 3. 覆盖已有 *error 指针（旧对象被替换）
    NSError* e3 = MakeNSError("old.cn", 99, "old");
    NSError* old = e3;
    g_make_calls = 0;
    r = CacheSyncFail(&e3, "write failed");
    chk(r == false, "3 返回 false");
    chk(g_make_calls == 1, "3 新建 1 个 NSError");
    chk(e3 != old, "3 *error 被替换为新指针");
    chk(e3 && e3->domain == "CacheSyncErrorDomain", "3 domain 被覆盖");
    chk(e3 && e3->code == 1, "3 code 被覆盖为 1");
    chk(e3 && e3->reason == "write failed", "3 reason 覆盖为 write failed");
    chk(old->domain == "old.cn" && old->code == 99 && old->reason == "old", "3 旧对象不被改写");

    // 4. 三种 reason 全量回传
    const char* reasons[3] = {"container not readable", "zip empty", "write failed"};
    for (int i = 0; i < 3; i++) {
        NSError* x = nullptr;
        bool rr = CacheSyncFail(&x, reasons[i]);
        chk(rr == false, "4 返回 false");
        chk(x != nullptr, "4 *error 非空");
        chk(x && x->reason == reasons[i], "4 reason 逐字回传");
        chk(x && x->domain == "CacheSyncErrorDomain" && x->code == 1, "4 domain/code 恒定");
    }

    // 5. 连续两次写同一 error 槽：第二次指针替换
    NSError* e5 = nullptr;
    CacheSyncFail(&e5, "zip empty");
    NSError* first = e5;
    CacheSyncFail(&e5, "write failed");
    chk(e5 != first, "5 第二次写同一 error 槽替换指针");
    chk(first && first->reason == "zip empty", "5 首次对象不被改写");
    chk(e5 && e5->reason == "write failed", "5 第二次 reason 正确");

    if (fails == 0) printf("cachesync_fail_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/sample/CacheSync.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 CacheSyncFail 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"CacheSyncFail 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check("static BOOL CacheSyncFail(NSError** error, NSString* reason) {" in h,
              "helper 签名应为 static BOOL CacheSyncFail(NSError** error, NSString* reason)")
        check(hb.count("return ") == 1, f"helper 体内应恰 1 个 return，实际 {hb.count('return ')}")
        check(hb.count("if (") == 1, f"helper 体内应恰 1 个 if，实际 {hb.count('if (')}")
        check("return NO;" in hb, "helper 应返回 NO（表示失败）")
        check("if (error)" in hb, "helper 应对 error 判空后再写 *error")
        check("*error = [NSError" in hb, "helper 应写回 *error")
        check("kCacheSyncErrorDomain" in hb, "helper 应使用 kCacheSyncErrorDomain")
        check("CacheSyncErrorFail" in hb, "helper 应使用 CacheSyncErrorFail")
        check('@"reason": reason' in hb, "helper 的 userInfo 应透传入参 reason")
        check("static" in h.split("(")[0], "helper 应是 file-local static")
        for lit in ('@"container not readable"', '@"zip empty"', '@"write failed"'):
            check(lit not in h, f"helper 内不应硬编码 {lit}")

    # ---- 2. 位置序 ----
    i_be32 = src.find(SIG_BE32)
    i_be16 = src.find(SIG_BE16)
    i_helper = src.find(SIG_HELPER)
    i_fmt = src.find(FMT_COMMENT)
    i_pack = src.find(SIG_PACK)
    i_upload = src.find(SIG_UPLOAD)
    i_sha = src.find(SIG_SHA)
    i_open = src.find(SIG_OPEN)
    check(0 <= i_be32 < i_be16 < i_helper < i_fmt < i_pack < i_upload < i_sha < i_open,
          "位置序应为 AppendBE32 < AppendBE16 < helper < 「// 格式: \"----WExt\"」< packContainer: "
          f"< uploadPackedFile: < sha256Hex: < openStoreAtPath: "
          f"({i_be32}/{i_be16}/{i_helper}/{i_fmt}/{i_pack}/{i_upload}/{i_sha}/{i_open})")

    # ---- 3. 三处调用点 ----
    lines = src.splitlines()
    for call in CALL_LINES:
        occ = [l for l in lines if l.strip() == call]
        check(len(occ) == 1, f"调用行 {call!r} 应恰 1 处，实际 {len(occ)}")
        if len(occ) == 1:
            l = occ[0]
            indent = len(l) - len(l.lstrip())
            check(indent == 8, f"调用 {call!r} 缩进应 8，实际 {indent}")
            check(l == "        " + call, f"调用行原文不符: {l!r}")
    check(src.count("return CacheSyncFail(") == 3,
          f"return CacheSyncFail( 应恰 3 处，实际 {src.count('return CacheSyncFail(')}")
    pack_b = body_of(src, SIG_PACK)
    up_b = body_of(src, SIG_UPLOAD)
    check(pack_b is not None, "找不到 packContainer: 方法体")
    check(up_b is not None, "找不到 uploadPackedFile: 方法体")
    if pack_b is not None:
        for call in CALL_LINES:
            check(pack_b.count(call) == 1, f"packContainer: 内应有 1 处 {call!r}")
        i0 = pack_b.find(CALL_A)
        i1 = pack_b.find(CALL_B)
        i2 = pack_b.find(CALL_C)
        check(0 <= i0 < i1 < i2, "packContainer: 内三处调用顺序应为 container < zip empty < write failed")
        for old in (OLD_BLOCK_A, OLD_BLOCK_B, OLD_BLOCK_C):
            check(old not in pack_b, "packContainer: 内旧 4 行块未清零")
        # 保留段
        for k in ("NSFileManager* fm = [NSFileManager defaultManager];",
                  "NSMutableData* recs = [NSMutableData data];",
                  "static const NSUInteger kMaxZip = 64 * 1024 * 1024;",
                  "if (totalSize + data.length > kMaxZip || keys.count >= kCacheSyncMaxTocEntries) break;",
                  "if (![out writeToFile:outPath atomically:YES]) {",
                  'NSLog(@"[CacheSync] packed %@ bundle=%@ entries=%lu bytes=%lu",',
                  "return YES;"):
            check(k in pack_b, f"packContainer: 保留段缺失: {k}")
        check(pack_b.count("return YES;") == 1, "packContainer: 应恰 1 处 return YES")
    if up_b is not None:
        check(up_b.count("CacheSyncFail(") == 0, "uploadPackedFile: 不应调用 CacheSyncFail（形态不同）")
        check("if (completion) completion(nil, [NSError errorWithDomain:kCacheSyncErrorDomain" in up_b,
              "uploadPackedFile: 的 completion 版本 NSError 构造应逐字保留")
        check('@"zip empty or missing"', "uploadPackedFile: 的 reason 字面量应保留")
        check('@"zip empty or missing"' in up_b,
              "uploadPackedFile: 的 reason 字面量应保留")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 88 轮：packContainer")
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0:
            i_helper = src.find(SIG_HELPER)
            h_end = i_helper + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接空行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            for new_call, old_block in ((CALL_A + "\n", OLD_BLOCK_A),
                                        (CALL_B + "\n", OLD_BLOCK_B),
                                        (CALL_C + "\n", OLD_BLOCK_C)):
                nc = "        " + new_call
                check(rebuilt.count(nc) == 1, f"重建时未找到调用点 {new_call.strip()!r}")
                rebuilt = rebuilt.replace(nc, old_block, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与三处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 CacheSyncFail")
        check(len(base.splitlines()) == 363, f"基线行数应 363，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 362, f"当前行数应 362，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "cachesync_fail_probe.cpp"
        probe_bin = SCRATCH / "cachesync_fail_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "cachesync_fail_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_cachesync_fail_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
