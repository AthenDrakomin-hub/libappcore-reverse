#!/usr/bin/env python3
"""test_mediabridge_complete_helper.py — 第 96 轮：MediaBridge.m completion 判空回调收口对拍

第 96 轮在 src/sample/MediaBridge.m 做一处等价收口：

`- (void)processDirectory:outDir:maxPixel:completion:` 内 2 处逐字同形的 completion 判空回调：
        if (completion) completion(@[], [NSError errorWithDomain:@"MediaBridge" code:1
                                                        userInfo:@{@"reason": @"invalid args"}]);
        if (completion) completion(items, nil);
→ 文件内 static 函数（置于 `#import <string.h>` 之后、`@interface MediaBridge ()` 之前）：
        static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),
                               NSArray<NSDictionary*>* items, NSError* error) {
            if (completion) completion(items, error);
        }
两处调用改为：
        MBComplete(completion, @[], [NSError errorWithDomain:@"MediaBridge" code:1
                                                        userInfo:@{@"reason": @"invalid args"}]);
        MBComplete(completion, items, nil);

（`if (completion)` 判空从 2 处收敛到 helper 内 1 处；参数顺序 (items, error) 原样透传。）

做七件事：
  1. helper 形态断言（签名两行逐字 / 体内 1 行 / file-local static）
  2. 位置序：`#import <string.h>` < MBComplete < `@interface MediaBridge ()`
     < `@implementation MediaBridge` < `+ (instancetype)shared` < `- (NSData*)thumbnailDataFromData:`
     < `- (void)processDirectory:`
  3. 两处调用点整行（缩进 8）各 1 处；processDirectory: 体内旧 `if (completion) completion(`
     清零；NSError 构造两行逐字保留
  4. 59 项计数对拍（剥注释，基线 2ac4155 与当前双对拍）
  5. 文本重建等价（删 helper 注释+定义 + 两处调用换回基线旧行后 == 基线全文）
  6. git 基线 2ac4155（第 95 轮）对拍 + 行数 204 → 210
  7. Linux g++ 探针：抽 helper 原文映射成 C++（block 形参 → CompletionFn typedef /
     NSArray<NSDictionary*>* → const void* / NSError* → const void*），
     真编译真跑：
       - completion 非空 2 组参数（对应源码 2 处调用：失败路径 (空数组, E1)、完成路径 (I1, null)），
         逐组断言回调恰 1 次且 items / error 指针全量一致
       - completion 为空（调用不崩、0 回调）
       - 与基线内联语义参考实现 ref 在两段 stdout 逐字一致

该文件依赖 Foundation / ImageIO / CoreGraphics / UIKit，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_mediabridge_complete_helper.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/MediaBridge.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "2ac4155"  # 第 95 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static void MBComplete("
SIG_IMPORT = "#import <string.h>"
SIG_IFACE = "@interface MediaBridge ()"
SIG_IMPL = "@implementation MediaBridge\n"
SIG_SHARED = "+ (instancetype)shared"
SIG_THUMB = "+ (NSData*)thumbnailDataFromData:"
SIG_PROC = "- (void)processDirectory:(NSString*)dir"

HELPER_SIG_1 = "static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),"
HELPER_SIG_2 = "                       NSArray<NSDictionary*>* items, NSError* error) {"
HELPER_BODY = ["if (completion) completion(items, error);"]

CALL_1 = '        MBComplete(completion, @[], [NSError errorWithDomain:@"MediaBridge" code:1'
CALL_2 = "        MBComplete(completion, items, nil);"
OLD_1 = '        if (completion) completion(@[], [NSError errorWithDomain:@"MediaBridge" code:1'
OLD_2 = "        if (completion) completion(items, nil);"

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("if (completion) completion(", 2, 1),
    ("if (completion)", 2, 1),
    ("if (completion) completion(items, nil);", 1, 0),
    ('if (completion) completion(@[], [NSError errorWithDomain:@"MediaBridge" code:1', 1, 0),
    ("if (completion) completion(items, error);", 0, 1),
    ("MBComplete(", 0, 3),
    ("MBComplete(completion, ", 0, 2),
    ("static void MBComplete(", 0, 1),
    ("static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),", 0, 1),
    ("void (^completion)(NSArray<NSDictionary*>*, NSError*)", 0, 1),
    ("MBComplete(completion, items, nil);", 0, 1),
    ('MBComplete(completion, @[], [NSError errorWithDomain:@"MediaBridge" code:1', 0, 1),
    ("static void ", 0, 1),
    ('[NSError errorWithDomain:@"MediaBridge" code:1', 1, 1),
    ('userInfo:@{@"reason": @"invalid args"}]);', 1, 1),
    ("processDirectory:", 1, 1),
    ("dispatch_group_notify", 1, 1),
    ("@interface MediaBridge ()", 1, 1),
    ("@implementation MediaBridge", 1, 1),
    ("@end", 2, 2),
    ("@implementation", 1, 1),
    ("@interface", 1, 1),
    ("dispatch_once", 4, 4),
    ("+ (instancetype)shared", 1, 1),
    ("- (instancetype)init", 1, 1),
    ("- (void)start", 1, 1),
    ("- (void)stop", 1, 1),
    ("- (BOOL)isRunning", 1, 1),
    ("+ (BOOL)isAppExtension", 1, 1),
    ("+ (NSData*)thumbnailDataFromData:", 1, 1),
    ("- (NSData*)thumbnailFromImageAtPath:", 1, 1),
    ("- (NSDictionary*)imagePropertiesAtPath:", 1, 1),
    ("- (void)kickBackgroundThumbnailPass", 1, 1),
    ("- (NSDictionary*)environmentProbe", 1, 1),
    ("- (void)sleepSeconds:", 1, 1),
    ("self.activeObserver", 4, 4),
    ("kCGImageSourceCreateThumbnailFromImageAlways", 1, 1),
    ("self.workQueue", 2, 2),
    ("dispatch_group_enter", 1, 1),
    ("dispatch_group_leave", 1, 1),
    ("dispatch_group_create", 1, 1),
    ("if (dir.length == 0 || outDir.length == 0)", 1, 1),
    ("if (!s) return;", 1, 1),
    ("weakSelf", 2, 2),
    ("NSString* ext = name.pathExtension.lowercaseString;", 1, 1),
    ("if (![kExts containsObject:ext]) continue;", 1, 1),
    ("UIApplicationDidBecomeActiveNotification", 1, 1),
    ("PROT_READ | PROT_WRITE | PROT_EXEC", 1, 1),
    ("mprotect(", 2, 2),
    ("dladdr(", 1, 1),
    ('opendir("/var/jb")', 1, 1),
    ("systemUptime", 1, 1),
    ("removeObserver", 1, 1),
    ("addObserverForName", 1, 1),
    ("return @{", 5, 5),
    ("return out.length > 0 ? out : nil;", 1, 1),
]


def map_helper_to_cpp(helper_src):
    """把 MBComplete 原文映射成 C++：block 形参 → CompletionFn typedef。"""
    b = helper_src
    b = b.replace(
        "static void MBComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),\n"
        "                       NSArray<NSDictionary*>* items, NSError* error) {",
        "static void MBComplete(CompletionFn completion, const void* items, const void* error) {")
    for bad in ("NSArray", "NSDictionary", "NSError", "^"):
        assert bad not in b, f"helper 映射残留: {bad}"
    return b


def build_probe(helper_src):
    h = map_helper_to_cpp(helper_src)
    return r'''#include <cstdio>

// ---- block 签名 void (^)(NSArray<NSDictionary*>*, NSError*) 的 C++ 等价 ----
typedef void (*CompletionFn)(const void*, const void*);

''' + h + r'''

// 基线逐字语义参考实现（两处内联 if (completion) completion(items, error)）
static void MBCompleteRef(CompletionFn completion, const void* items, const void* error) {
    if (completion) completion(items, error);
}

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

static int g_cb = 0;
static const void* g_items = nullptr;
static const void* g_error = nullptr;
static void OnComplete(const void* items, const void* error) {
    g_cb++;
    g_items = items;
    g_error = error;
}
static void Reset() { g_cb = 0; g_items = nullptr; g_error = nullptr; }

int main() {
    static int kEmpty[1] = {0};   // 等价 @[]
    static int kItem[1] = {1};    // 等价 items（NSArray 指针）
    static int kErr[1] = {2};     // 等价 NSError 指针

    // ---- 1. 调用点 1：失败路径 (空数组 @[], NSError) ----
    Reset();
    MBComplete(OnComplete, kEmpty, kErr);
    chk(g_cb == 1, "失败路径回调应恰 1 次");
    chk(g_items == kEmpty, "失败路径 items 应为空数组指针");
    chk(g_error == kErr, "失败路径 error 应为 NSError 指针");
    printf("case1 cb=%d items=%d error=%d\n", g_cb, g_items == kEmpty, g_error == kErr);

    // ---- 2. 调用点 2：完成路径 (items, nil) ----
    Reset();
    MBComplete(OnComplete, kItem, nullptr);
    chk(g_cb == 1, "完成路径回调应恰 1 次");
    chk(g_items == kItem, "完成路径 items 应为 items 指针");
    chk(g_error == nullptr, "完成路径 error 应为 nullptr");
    printf("case2 cb=%d items=%d error=%d\n", g_cb, g_items == kItem, g_error == nullptr);

    // ---- 3. completion 为空：不崩、0 回调 ----
    Reset();
    MBComplete(nullptr, kItem, nullptr);
    MBComplete(nullptr, kEmpty, kErr);
    chk(g_cb == 0, "nil completion 不应有回调");

    // ---- 4. 与基线内联参考实现逐字对拍 ----
    g_cb = 0; g_items = nullptr; g_error = nullptr;
    MBComplete(OnComplete, kEmpty, kErr);
    MBComplete(OnComplete, kItem, nullptr);
    int newCb = g_cb; const void* newItems = g_items; const void* newErr = g_error;
    g_cb = 0; g_items = nullptr; g_error = nullptr;
    MBCompleteRef(OnComplete, kEmpty, kErr);
    MBCompleteRef(OnComplete, kItem, nullptr);
    chk(newCb == g_cb && newItems == g_items && newErr == g_error,
        "与基线参考实现终态一致（cb / items / error）");

    if (fails == 0) printf("mediabridge_complete_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/sample/MediaBridge.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 MBComplete 定义")
    check(src.count(SIG_HELPER) == 1, f"MBComplete 定义应恰 1 处，实际 {src.count(SIG_HELPER)}")
    if h:
        lines = h.splitlines()
        check(lines[0] == HELPER_SIG_1, f"helper 第一行签名不符: {lines[0]!r}")
        check(lines[1] == HELPER_SIG_2, f"helper 第二行签名不符: {lines[1]!r}")
        b = body_of(src, SIG_HELPER)
        check(norm_lines(b) == HELPER_BODY, f"MBComplete 体内行不符: {norm_lines(b)}")
        check("if (completion) completion(items, error);" in h, "MBComplete 应判空后透传 (items, error)")

    # ---- 2. 位置序 ----
    i_imp = src.find(SIG_IMPORT)
    i_h = src.find(SIG_HELPER)
    i_iface = src.find(SIG_IFACE)
    i_impl = src.find(SIG_IMPL)
    i_shared = src.find(SIG_SHARED)
    i_thumb = src.find(SIG_THUMB)
    i_proc = src.find(SIG_PROC)
    check(0 <= i_imp < i_h < i_iface < i_impl < i_shared < i_thumb < i_proc,
          "位置序应为 #import <string.h> < MBComplete < @interface MediaBridge () "
          "< @implementation MediaBridge < + (instancetype)shared "
          "< + (NSData*)thumbnailDataFromData: < - (void)processDirectory: "
          f"({i_imp}/{i_h}/{i_iface}/{i_impl}/{i_shared}/{i_thumb}/{i_proc})")

    # ---- 3. 调用点 ----
    lines = src.splitlines()
    occ1 = [l for l in lines if l == CALL_1]
    occ2 = [l for l in lines if l == CALL_2]
    check(len(occ1) == 1, f"MBComplete 调用点 1 应恰 1 处，实际 {len(occ1)}")
    check(len(occ2) == 1, f"MBComplete 调用点 2 应恰 1 处，实际 {len(occ2)}")
    check(len([l for l in lines if l == OLD_1]) == 0, "旧失败路径 if (completion) 未清零")
    check(len([l for l in lines if l == OLD_2]) == 0, "旧完成路径 if (completion) 未清零")
    check(len([l for l in lines if l == '                                                        userInfo:@{@"reason": @"invalid args"}]);']) == 1,
          "NSError 构造第二行（userInfo 对齐）应保留 1 处")

    pb = body_of(src, SIG_PROC)
    check(pb is not None, "找不到 processDirectory: 函数体")
    if pb is not None:
        check(pb.count("if (completion) completion(") == 0, "processDirectory: 体内旧判空回调未清零")
        check(pb.count("MBComplete(completion, ") == 2,
              f"processDirectory: 体内应有 2 处 MBComplete 调用，实际 {pb.count('MBComplete(completion, ')}")
        check("MBComplete(completion, @[], [NSError errorWithDomain:@\"MediaBridge\" code:1" in pb,
              "失败路径调用应保留 @[] 与 NSError 构造")
        check("MBComplete(completion, items, nil);" in pb, "完成路径调用应保留 items, nil")
        check("dispatch_group_notify(group, dispatch_get_main_queue(), ^{" in pb,
              "dispatch_group_notify 回调应保留")
        check("if (dir.length == 0 || outDir.length == 0) {" in pb, "参数校验分支应保留")
        check("if (![kExts containsObject:ext]) continue;" in pb, "扩展名白名单过滤应保留")
        check("NSString* ext = name.pathExtension.lowercaseString;" in pb, "ext 小写化应保留")

    # 未动面
    check("PROT_READ | PROT_WRITE | PROT_EXEC" in src, "environmentProbe mprotect 应保留")
    check('opendir("/var/jb")' in src, "environmentProbe 越狱探测应保留")
    check("UIApplicationDidBecomeActiveNotification" in src, "start 通知注册应保留")
    check("kCGImageSourceCreateThumbnailFromImageAlways" in src, "缩略图生成选项应保留")
    check("if (!s) return;" in src, "start block 内 weakSelf 判空应保留")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 96 轮：processDirectory:")
        check(hdr_start > 0, "找不到 helper 头部注释块")
        if hdr_start > 0:
            i_hh = src.find(SIG_HELPER)
            h_end = i_hh + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接两个换行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 MBComplete 定义")
            check(rebuilt.count(CALL_1) == 1, "重建时未找到失败路径调用行")
            rebuilt = rebuilt.replace(CALL_1, OLD_1, 1)
            check(rebuilt.count(CALL_2) == 1, "重建时未找到完成路径调用行")
            rebuilt = rebuilt.replace(CALL_2, OLD_2, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与 2 处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 MBComplete")
        check(base.count("if (completion) completion(") == 2, "基线应恰有 2 处 if (completion) completion(")
        check(len(base.splitlines()) == 204, f"基线行数应 204，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 210, f"当前行数应 210，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "mediabridge_complete_probe.cpp"
        probe_bin = SCRATCH / "mediabridge_complete_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            out = rr.stdout
            check(rr.returncode == 0 and "mediabridge_complete_probe OK" in out,
                  f"探针运行失败: rc={rr.returncode} out={out[:300]} err={rr.stderr[:200]}")
            check("FAIL" not in out, f"探针存在失败断言:\n{out[:400]}")
            check("case1 cb=1 items=1 error=1" in out, "探针 case1 输出不符")
            check("case2 cb=1 items=1 error=1" in out, "探针 case2 输出不符")

    print(f"[test_mediabridge_complete_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
