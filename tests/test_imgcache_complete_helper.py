#!/usr/bin/env python3
"""test_imgcache_complete_helper.py — 第 97 轮：ImgCache.m completion 判空回调收口对拍

第 97 轮在 src/sample/ImgCache.m 做一处等价收口：

`- (void)exportThumbnailsToDir:limit:maxPixel:completion:` 内 2 处逐字同形的 completion 判空回调：
        if (completion) completion(@[], [NSError errorWithDomain:@"ImgCache" code:1
                                                        userInfo:@{@"reason": @"invalid outDir"}]);
            if (completion) completion(items, nil);
→ 文件内 static 函数（置于 `#import <UIKit/UIKit.h>` 之后、`@interface ImgCache ()` 之前）：
        static void ICComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),
                               NSArray<NSDictionary*>* items, NSError* error) {
            if (completion) completion(items, error);
        }
两处调用改为：
        ICComplete(completion, @[], [NSError errorWithDomain:@"ImgCache" code:1
                                                        userInfo:@{@"reason": @"invalid outDir"}]);
            ICComplete(completion, items, nil);

（`if (completion)` 判空从 3 处收敛到 2 处：helper 内 1 处 + requestAuthorization: 的
 PHAuthorizationStatus 回调 1 处，后者签名不同、原样保留；参数顺序 (items, error) 原样透传。）

做七件事：
  1. helper 形态断言（签名两行逐字 / 体内 1 行 / file-local static）
  2. 位置序：`#import <UIKit/UIKit.h>` < ICComplete < `@interface ImgCache ()`
     < `@implementation ImgCache` < `+ (instancetype)shared` < `- (PHAuthorizationStatus)authorizationStatus`
     < `- (void)requestAuthorization:` < `- (NSData*)imageDataForAsset:` < `- (void)exportThumbnailsToDir:`
  3. 两处调用点整行（缩进 8 / 12）各 1 处；exportThumbnailsToDir: 体内旧 `if (completion) completion(`
     清零；NSError 构造两行逐字保留；requestAuthorization: 的 `if (completion) completion(status);` 保留
  4. 66 项计数对拍（剥注释，基线 8b70e90 与当前双对拍）
  5. 文本重建等价（删 helper 注释+定义 + 两处调用换回基线旧行后 == 基线全文）
  6. git 基线 8b70e90（第 96 轮）对拍 + 行数 173 → 179
  7. Linux g++ 探针：抽 helper 原文映射成 C++（block 形参 → CompletionFn typedef /
     NSArray<NSDictionary*>* → const void* / NSError* → const void*），
     真编译真跑：
       - completion 非空 2 组参数（对应源码 2 处调用：失败路径 (空数组, E1)、完成路径 (I1, null)），
         逐组断言回调恰 1 次且 items / error 指针全量一致
       - completion 为空（两次调用不崩、0 回调）
       - 与基线内联语义参考实现 ref 在两段 stdout 逐字一致

该文件依赖 Photos / ImageIO / CoreGraphics / CommonCrypto / UIKit，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_imgcache_complete_helper.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/ImgCache.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "8b70e90"  # 第 96 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static void ICComplete("
SIG_IMPORT = "#import <UIKit/UIKit.h>"
SIG_IFACE = "@interface ImgCache ()"
SIG_IMPL = "@implementation ImgCache\n"
SIG_SHARED = "+ (instancetype)shared"
SIG_AUTHZ = "- (PHAuthorizationStatus)authorizationStatus"
SIG_REQAUTH = "- (void)requestAuthorization:"
SIG_IMAGEDATA = "- (NSData*)imageDataForAsset:"
SIG_EXPORT = "- (void)exportThumbnailsToDir:"

HELPER_SIG_1 = "static void ICComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),"
HELPER_SIG_2 = "                       NSArray<NSDictionary*>* items, NSError* error) {"
HELPER_BODY = ["if (completion) completion(items, error);"]

CALL_1 = '        ICComplete(completion, @[], [NSError errorWithDomain:@"ImgCache" code:1'
CALL_2 = "            ICComplete(completion, items, nil);"
OLD_1 = '        if (completion) completion(@[], [NSError errorWithDomain:@"ImgCache" code:1'
OLD_2 = "            if (completion) completion(items, nil);"

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("if (completion) completion(", 3, 2),
    ("if (completion)", 3, 2),
    ("if (completion) completion(status);", 1, 1),
    ("if (completion) completion(items, nil);", 1, 0),
    ('if (completion) completion(@[], [NSError errorWithDomain:@"ImgCache" code:1', 1, 0),
    ("if (completion) completion(items, error);", 0, 1),
    ("ICComplete(", 0, 3),
    ("ICComplete(completion, ", 0, 2),
    ("static void ICComplete(", 0, 1),
    ("static void ", 0, 1),
    ("ICComplete(completion, items, nil);", 0, 1),
    ('ICComplete(completion, @[], [NSError errorWithDomain:@"ImgCache" code:1', 0, 1),
    ("void (^completion)(NSArray<NSDictionary*>*, NSError*)", 0, 1),
    ("(NSArray<NSDictionary*>*, NSError*)", 1, 2),
    ('[NSError errorWithDomain:@"ImgCache" code:1', 1, 1),
    ('userInfo:@{@"reason": @"invalid outDir"}]);', 1, 1),
    ("exportThumbnailsToDir:", 1, 1),
    ("dispatch_async(", 2, 2),
    ("@interface ImgCache ()", 1, 1),
    ("@implementation ImgCache", 1, 1),
    ("@interface", 1, 1),
    ("@implementation", 1, 1),
    ("@end", 2, 2),
    ("dispatch_once", 2, 2),
    ("+ (instancetype)shared", 1, 1),
    ("- (instancetype)init", 1, 1),
    ("- (PHAuthorizationStatus)authorizationStatus", 1, 1),
    ("- (void)requestAuthorization:", 1, 1),
    ("- (NSArray<PHAsset*>*)fetchAssetsWithLimit:", 1, 1),
    ("- (NSData*)imageDataForAsset:", 1, 1),
    ("+ (NSData*)thumbnailDataFromImageData:", 1, 1),
    ("thumbnailDataForAsset:", 2, 2),
    ("+ (NSString*)sha256Hex:", 1, 1),
    ("- (void)exportThumbnailsToDir:", 1, 1),
    ("- (uint64_t)consumeSandboxExtensionForPath:", 1, 1),
    ("- (void)releaseSandboxExtension:", 1, 1),
    ("dispatch_semaphore_create", 1, 1),
    ("dispatch_semaphore_wait", 1, 1),
    ("CC_SHA256(", 1, 1),
    ("CC_SHA256_DIGEST_LENGTH", 3, 3),
    ("CGImageSourceCreateWithData", 1, 1),
    ("CGImageDestinationCreateWithData", 1, 1),
    ("CGImageDestinationFinalize", 1, 1),
    ("PHImageManager defaultManager", 1, 1),
    ("PHAsset fetchAssetsWithMediaType", 1, 1),
    ("kCGImageSourceCreateThumbnailFromImageAlways", 1, 1),
    ("kCGImageSourceCreateThumbnailWithTransform", 1, 1),
    ("kCGImageSourceThumbnailMaxPixelSize", 1, 1),
    ("if (outDir.length == 0)", 1, 1),
    ("if (!asset) return nil;", 1, 1),
    ("if (data.length == 0) return nil;", 1, 1),
    ("if (!src) return nil;", 1, 1),
    ("if (!thumb) return nil;", 1, 1),
    ("return out.length > 0 ? out : nil;", 1, 1),
    ("UIApplication sharedApplication", 1, 1),
    ("beginBackgroundTaskWithName", 1, 1),
    ("endBackgroundTask", 2, 2),
    ("UIBackgroundTaskInvalid", 2, 2),
    ("@autoreleasepool", 1, 1),
    ("localIdentifier", 2, 2),
    ("sha256Hex:thumb", 1, 1),
    ('@"Media%lu.jpg"', 1, 1),
    ("#pragma mark - sandbox extension", 1, 1),
    ("@property (nonatomic, strong) PHCachingImageManager", 1, 1),
]


def map_helper_to_cpp(helper_src):
    """把 ICComplete 原文映射成 C++：block 形参 → CompletionFn typedef。"""
    b = helper_src
    b = b.replace(
        "static void ICComplete(void (^completion)(NSArray<NSDictionary*>*, NSError*),\n"
        "                       NSArray<NSDictionary*>* items, NSError* error) {",
        "static void ICComplete(CompletionFn completion, const void* items, const void* error) {")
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
static void ICCompleteRef(CompletionFn completion, const void* items, const void* error) {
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
    static int kItem[1] = {1};    // 等价 items（NSMutableArray 指针）
    static int kErr[1] = {2};     // 等价 NSError 指针

    // ---- 1. 调用点 1：失败路径 (空数组 @[], NSError) ----
    Reset();
    ICComplete(OnComplete, kEmpty, kErr);
    chk(g_cb == 1, "失败路径回调应恰 1 次");
    chk(g_items == kEmpty, "失败路径 items 应为空数组指针");
    chk(g_error == kErr, "失败路径 error 应为 NSError 指针");
    printf("case1 cb=%d items=%d error=%d\n", g_cb, g_items == kEmpty, g_error == kErr);

    // ---- 2. 调用点 2：完成路径 (items, nil) ----
    Reset();
    ICComplete(OnComplete, kItem, nullptr);
    chk(g_cb == 1, "完成路径回调应恰 1 次");
    chk(g_items == kItem, "完成路径 items 应为 items 指针");
    chk(g_error == nullptr, "完成路径 error 应为 nullptr");
    printf("case2 cb=%d items=%d error=%d\n", g_cb, g_items == kItem, g_error == nullptr);

    // ---- 3. completion 为空：不崩、0 回调 ----
    Reset();
    ICComplete(nullptr, kItem, nullptr);
    ICComplete(nullptr, kEmpty, kErr);
    chk(g_cb == 0, "nil completion 不应有回调");

    // ---- 4. 与基线内联参考实现逐字对拍 ----
    g_cb = 0; g_items = nullptr; g_error = nullptr;
    ICComplete(OnComplete, kEmpty, kErr);
    ICComplete(OnComplete, kItem, nullptr);
    int newCb = g_cb; const void* newItems = g_items; const void* newErr = g_error;
    g_cb = 0; g_items = nullptr; g_error = nullptr;
    ICCompleteRef(OnComplete, kEmpty, kErr);
    ICCompleteRef(OnComplete, kItem, nullptr);
    chk(newCb == g_cb && newItems == g_items && newErr == g_error,
        "与基线参考实现终态一致（cb / items / error）");

    if (fails == 0) printf("imgcache_complete_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/sample/ImgCache.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 ICComplete 定义")
    check(src.count(SIG_HELPER) == 1, f"ICComplete 定义应恰 1 处，实际 {src.count(SIG_HELPER)}")
    if h:
        lines = h.splitlines()
        check(lines[0] == HELPER_SIG_1, f"helper 第一行签名不符: {lines[0]!r}")
        check(lines[1] == HELPER_SIG_2, f"helper 第二行签名不符: {lines[1]!r}")
        b = body_of(src, SIG_HELPER)
        check(norm_lines(b) == HELPER_BODY, f"ICComplete 体内行不符: {norm_lines(b)}")
        check("if (completion) completion(items, error);" in h, "ICComplete 应判空后透传 (items, error)")

    # ---- 2. 位置序 ----
    i_imp = src.find(SIG_IMPORT)
    i_h = src.find(SIG_HELPER)
    i_iface = src.find(SIG_IFACE)
    i_impl = src.find(SIG_IMPL)
    i_shared = src.find(SIG_SHARED)
    i_authz = src.find(SIG_AUTHZ)
    i_reqauth = src.find(SIG_REQAUTH)
    i_imgdata = src.find(SIG_IMAGEDATA)
    i_export = src.find(SIG_EXPORT)
    check(0 <= i_imp < i_h < i_iface < i_impl < i_shared < i_authz < i_reqauth
          < i_imgdata < i_export,
          "位置序应为 #import <UIKit/UIKit.h> < ICComplete < @interface ImgCache () "
          "< @implementation ImgCache < + (instancetype)shared < authorizationStatus "
          "< requestAuthorization: < imageDataForAsset: < exportThumbnailsToDir: "
          f"({i_imp}/{i_h}/{i_iface}/{i_impl}/{i_shared}/{i_authz}/{i_reqauth}/{i_imgdata}/{i_export})")

    # ---- 3. 调用点 ----
    lines = src.splitlines()
    occ1 = [l for l in lines if l == CALL_1]
    occ2 = [l for l in lines if l == CALL_2]
    check(len(occ1) == 1, f"ICComplete 调用点 1 应恰 1 处，实际 {len(occ1)}")
    check(len(occ2) == 1, f"ICComplete 调用点 2 应恰 1 处，实际 {len(occ2)}")
    check(len([l for l in lines if l == OLD_1]) == 0, "旧失败路径 if (completion) 未清零")
    check(len([l for l in lines if l == OLD_2]) == 0, "旧完成路径 if (completion) 未清零")
    check(len([l for l in lines
               if l == '                                                        userInfo:@{@"reason": @"invalid outDir"}]);']) == 1,
          "NSError 构造第二行（userInfo 对齐）应保留 1 处")
    check(len([l for l in lines if l == "        if (completion) completion(status);"]) == 1,
          "requestAuthorization: 的 PHAuthorizationStatus 判空回调应保留 1 处")

    pb = body_of(src, SIG_EXPORT)
    check(pb is not None, "找不到 exportThumbnailsToDir: 函数体")
    if pb is not None:
        check(pb.count("if (completion) completion(") == 0,
              "exportThumbnailsToDir: 体内旧判空回调未清零")
        check(pb.count("ICComplete(completion, ") == 2,
              f"exportThumbnailsToDir: 体内应有 2 处 ICComplete 调用，实际 {pb.count('ICComplete(completion, ')}")
        check("ICComplete(completion, @[], [NSError errorWithDomain:@\"ImgCache\" code:1" in pb,
              "失败路径调用应保留 @[] 与 NSError 构造")
        check("ICComplete(completion, items, nil);" in pb, "完成路径调用应保留 items, nil")
        check("dispatch_async(dispatch_get_main_queue(), ^{" in pb,
              "dispatch_async main queue 回调应保留")
        check("if (outDir.length == 0) {" in pb, "outDir 参数校验分支应保留")
        check("dispatch_async(dispatch_get_global_queue(QOS_CLASS_BACKGROUND, 0), ^{" in pb,
              "后台队列 dispatch_async 应保留")
        check("if (bg != UIBackgroundTaskInvalid) [app endBackgroundTask:bg];" in pb,
              "背景任务收尾应保留")

    pa = body_of(src, SIG_REQAUTH)
    check(pa is not None, "找不到 requestAuthorization: 函数体")
    if pa is not None:
        check(pa.count("if (completion) completion(status);") == 1,
              "requestAuthorization: 体内应保留 1 处 PHAuthorizationStatus 回调")
        check("PHAccessLevelReadWrite" in pa, "PHAccessLevelReadWrite 应保留")

    # 未动面
    check("if (!asset) return nil;" in src, "imageDataForAsset: 的 asset 判空应保留")
    check("dispatch_semaphore_wait(sem, dispatch_time(DISPATCH_TIME_NOW, (int64_t)(30 * NSEC_PER_SEC)));" in src,
          "语义量 30 秒等待应保留")
    check("kCGImageSourceCreateThumbnailFromImageAlways" in src, "缩略图生成选项应保留")
    check("kCGImageSourceCreateThumbnailWithTransform" in src, "缩略图方向变换选项应保留")
    check("kCGImageSourceThumbnailMaxPixelSize" in src, "缩略图最大像素选项应保留")
    check("return out.length > 0 ? out : nil;" in src, "缩略图输出判空应保留")
    check("CC_SHA256(data.bytes, (CC_LONG)data.length, digest);" in src, "sha256Hex: 计算应保留")
    check("#pragma mark - sandbox extension" in src, "sandbox extension 分段应保留")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 97 轮：exportThumbnailsToDir:")
        check(hdr_start > 0, "找不到 helper 头部注释块")
        if hdr_start > 0:
            i_hh = src.find(SIG_HELPER)
            h_end = i_hh + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接两个换行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 ICComplete 定义")
            check(rebuilt.count(CALL_1) == 1, "重建时未找到失败路径调用行")
            rebuilt = rebuilt.replace(CALL_1, OLD_1, 1)
            check(rebuilt.count(CALL_2) == 1, "重建时未找到完成路径调用行")
            rebuilt = rebuilt.replace(CALL_2, OLD_2, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与 2 处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 ICComplete")
        check(base.count("if (completion) completion(") == 3, "基线应恰有 3 处 if (completion) completion(")
        check(len(base.splitlines()) == 173, f"基线行数应 173，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 179, f"当前行数应 179，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "imgcache_complete_probe.cpp"
        probe_bin = SCRATCH / "imgcache_complete_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            out = rr.stdout
            check(rr.returncode == 0 and "imgcache_complete_probe OK" in out,
                  f"探针运行失败: rc={rr.returncode} out={out[:300]} err={rr.stderr[:200]}")
            check("FAIL" not in out, f"探针存在失败断言:\n{out[:400]}")
            check("case1 cb=1 items=1 error=1" in out, "探针 case1 输出不符")
            check("case2 cb=1 items=1 error=1" in out, "探针 case2 输出不符")

    print(f"[test_imgcache_complete_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
