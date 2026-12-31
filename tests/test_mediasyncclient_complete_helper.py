#!/usr/bin/env python3
"""test_mediasyncclient_complete_helper.py — 第 93 轮：MediaSyncClient.m completion 判空回调收口对拍

第 93 轮把 src/telemetry/MediaSyncClient.m 的 5 处逐字同形回调块：

    if (completion) completion(NO, nil, nil);         (syncMediaManifest: data 为 nil)
    if (completion) completion(ok, r, e);             (主站成功 / 无镜像)
    if (completion) completion(NO, nil, nil);         (postBody:toURL: url 为 nil)
    if (completion) completion(NO, nil, err);         (dataTask 出错)
    if (completion) completion(ok, json, nil);        (dataTask 完成)

收口为文件内 static 函数（置于 kKeyMediaIds 之后、@interface MediaSyncClient () 之前）：

    static void MSCComplete(void (^completion)(BOOL, NSDictionary*, NSError*), BOOL ok,
                            NSDictionary* json, NSError* error) {
        if (completion) completion(ok, json, error);
    }

五处调用点改为：
    MSCComplete(completion, NO, nil, nil);                       （缩进 8）
    MSCComplete(completion, ok, r, e);                           （缩进 12）
    if (!url) { MSCComplete(completion, NO, nil, nil); return; } （缩进 4，同行早退）
    if (err) { MSCComplete(completion, NO, nil, err); return; }  （缩进 8，同行早退）
    MSCComplete(completion, ok, json, nil);                      （缩进 8）

（判空从 5 处收敛到 helper 内 1 处；nil completion 时不回调、不崩，语义与收口前一致。）

做七件事：
  1. helper 形态断言（签名两行逐字 / 体内 1 行 / 恰 1 个 if / 恰 1 处 completion 调用 /
     file-local static / 实参顺序 (completion, ok, json, error)）
  2. 位置序：kKeyMediaIds < helper < @interface MediaSyncClient () < @implementation MediaSyncClient
     < +shared < -init < syncMediaManifest: < postBody: < webViewProbeJavaScript
     < scanWalletPathsWithRoot: < setState: < registerTap < markLastDecryptUploadDay
  3. 五处调用点：整行逐字锚定（缩进 8 / 12 / 4 同行早退 / 8 同行早退 / 8）各 1 处；
     各方法体内旧 `if (completion) completion(` 清零、内容保留（if (!data) / if (!url) /
     if (err) / if (ok || !self.mirrorURL) / setState / [t resume]）
  4. 55 项计数对拍（剥注释，基线 015a850 与当前双对拍）
  5. 文本重建等价（删 helper 注释+定义 + 五处调用换回基线旧行后 == 基线全文）
  6. git 基线 015a850（第 92 轮）对拍 + 行数 238 → 244
  7. Linux g++ 探针：抽 helper 原文映射成 C++（block 类型 → CompletionFn typedef /
     BOOL→bool / NSDictionary*→const void* / NSError*→const void*），真编译真跑：
       - completion 非空：5 组参数全量透传（ok / json / error 指针与值一致）、回调恰 5 次
       - completion 为空（nullptr）：不崩、无回调、无副作用
       - 与基线逐字语义参考实现 ref 双向对拍（回调次数 / 参数序列 / stdout 逐字一致）

该文件依赖 UIKit / Foundation，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_mediasyncclient_complete_helper.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/telemetry/MediaSyncClient.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "015a850"  # 第 92 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static void MSCComplete("
SIG_KEY_IDS = "static NSString* const kKeyMediaIds"
SIG_IFACE = "@interface MediaSyncClient ()"
SIG_IMPL = "@implementation MediaSyncClient\n"
SIG_SHARED = "+ (instancetype)shared {"
SIG_INIT = "- (instancetype)init {"
SIG_SYNC = "- (void)syncMediaManifest:"
SIG_POST = "- (void)postBody:(NSData*)body"
SIG_PROBE = "- (NSString*)webViewProbeJavaScript {"
SIG_SCAN = "- (NSArray<NSDictionary*>*)scanWalletPathsWithRoot:"
SIG_SETSTATE = "- (void)setState:(id)value forKey:(NSString*)key {"
SIG_TAP = "- (BOOL)registerTap {"
SIG_DAY = "- (void)markLastDecryptUploadDay {"

HELPER_SIG_1 = "static void MSCComplete(void (^completion)(BOOL, NSDictionary*, NSError*), BOOL ok,"
HELPER_SIG_2 = "                        NSDictionary* json, NSError* error) {"
HELPER_BODY = ["if (completion) completion(ok, json, error);"]

# 五处调用点：整行逐字
CALL_1 = "        MSCComplete(completion, NO, nil, nil);"
CALL_2 = "            MSCComplete(completion, ok, r, e);"
CALL_3 = "    if (!url) { MSCComplete(completion, NO, nil, nil); return; }"
CALL_4 = "        if (err) { MSCComplete(completion, NO, nil, err); return; }"
CALL_5 = "        MSCComplete(completion, ok, json, nil);"

# 基线旧行（用于重建）
OLD_1 = "        if (completion) completion(NO, nil, nil);"
OLD_2 = "            if (completion) completion(ok, r, e);"
OLD_3 = "    if (!url) { if (completion) completion(NO, nil, nil); return; }"
OLD_4 = "        if (err) { if (completion) completion(NO, nil, err); return; }"
OLD_5 = "        if (completion) completion(ok, json, nil);"

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("if (completion) completion(", 5, 1),
    ("if (completion)", 5, 1),
    ("completion(NO, nil, nil);", 2, 0),
    ("completion(ok, r, e);", 1, 0),
    ("completion(NO, nil, err);", 1, 0),
    ("completion(ok, json, nil);", 1, 0),
    ("MSCComplete(", 0, 6),
    ("static void MSCComplete(", 0, 1),
    ("if (completion) completion(ok, json, error);", 0, 1),
    ("void (^completion)(BOOL, NSDictionary*, NSError*)", 0, 1),
    ("MSCComplete(completion, NO, nil, nil);", 0, 2),
    ("MSCComplete(completion, ok, r, e);", 0, 1),
    ("MSCComplete(completion, NO, nil, err);", 0, 1),
    ("MSCComplete(completion, ok, json, nil);", 0, 1),
    ("postBody:", 3, 3),
    ("syncMediaManifest:", 1, 1),
    ("completionHandler:", 1, 1),
    ("completion:completion", 1, 1),
    ("@interface MediaSyncClient ()", 1, 1),
    ("@implementation MediaSyncClient", 1, 1),
    ("@implementation", 1, 1),
    ("@end", 2, 2),
    ("shared", 1, 1),
    ("dispatch_once", 2, 2),
    ("kKeySplashOff", 2, 2),
    ("kKeySpin", 2, 2),
    ("kKeyUploadLedger", 4, 4),
    ("kKeyUploadedSha", 1, 1),
    ("kKeyMediaIds", 2, 2),
    ("kLaraDayKey", 3, 3),
    ("kDefaultSyncURL", 2, 2),
    ("kDefaultMirror", 2, 2),
    ("kProcKey", 2, 2),
    ("NSURLSession", 5, 5),
    ("NSUserDefaults", 4, 4),
    ("setState:", 6, 6),
    ("stateForKey:", 3, 3),
    ("registerTap", 1, 1),
    ("isUploadEnabled", 1, 1),
    ("markLastDecryptUploadDay", 1, 1),
    ("lastDecryptUploadDay", 1, 1),
    ("webViewProbeJavaScript", 1, 1),
    ("scanWalletPathsWithRoot:", 1, 1),
    ("if (!data)", 1, 1),
    ("if (!url)", 1, 1),
    ("if (err)", 1, 1),
    ("if (ok)", 1, 1),
    ("if (ok || !self.mirrorURL)", 1, 1),
    ("if (!s) return;", 1, 1),
    ("weakSelf", 2, 2),
    ("mutableCopy", 1, 1),
    ('@"proc"', 1, 1),
    ('@"media_ids"', 3, 3),
    ("mirrorURL", 3, 3),
    ("syncURL", 2, 2),
    ("static NSString* const", 10, 10),
    ("static void ", 0, 1),
]


def map_helper_to_cpp(helper_src):
    """把 ObjC helper 原文映射成 C++ 供 g++ 探针真跑。"""
    b = helper_src
    b = b.replace("static void MSCComplete(void (^completion)(BOOL, NSDictionary*, NSError*), BOOL ok,",
                  "static void MSCComplete(CompletionFn completion, bool ok,")
    b = b.replace(HELPER_SIG_2, "                        const void* json, const void* error) {")
    for bad in ("SELECTOR", "BOOL", "NSDictionary", "NSError", "^"):
        assert bad not in b, f"helper 映射残留: {bad}"
    return b


def build_probe(helper_src):
    b = map_helper_to_cpp(helper_src)
    return r'''#include <cstdio>
#include <cstddef>

typedef void (*CompletionFn)(bool, const void*, const void*);

''' + b + r'''

// 基线逐字语义的参考实现（内联判空 + 直接调用）
static void CompleteRef(CompletionFn completion, bool ok, const void* json, const void* error) {
    if (completion) completion(ok, json, error);
}

static int g_cb = 0;
static bool g_lastOk = false;
static const void* g_lastJson = nullptr;
static const void* g_lastErr = nullptr;

static void OnComplete(bool ok, const void* json, const void* error) {
    g_cb++;
    g_lastOk = ok;
    g_lastJson = json;
    g_lastErr = error;
    printf("CB ok=%d json=%p err=%p\n", ok ? 1 : 0, json, error);
}

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    const void* J1 = (const void*)0x1001ULL;
    const void* E1 = (const void*)0x2002ULL;

    // ---- 1. completion 非空：5 组参数（与源码 5 处调用一一对应）----
    struct Case { bool ok; const void* json; const void* error; const char* name; };
    Case cs[] = {
        {false, nullptr, nullptr, "1_sync_data_nil"},
        {true,  J1,      E1,      "2_mirror_branch"},
        {false, nullptr, nullptr, "3_post_url_nil"},
        {false, nullptr, E1,      "4_task_err"},
        {true,  J1,      nullptr, "5_task_done"},
    };
    int n = (int)(sizeof(cs) / sizeof(cs[0]));
    for (int i = 0; i < n; i++) {
        g_cb = 0; g_lastOk = false; g_lastJson = nullptr; g_lastErr = nullptr;
        MSCComplete(OnComplete, cs[i].ok, cs[i].json, cs[i].error);
        chk(g_cb == 1, cs[i].name);
        chk(g_lastOk == cs[i].ok, cs[i].name);
        chk(g_lastJson == cs[i].json, cs[i].name);
        chk(g_lastErr == cs[i].error, cs[i].name);
    }

    // ---- 2. completion 为空：不崩、无回调 ----
    g_cb = 0;
    MSCComplete(nullptr, false, nullptr, nullptr);
    MSCComplete(nullptr, true, J1, E1);
    chk(g_cb == 0, "null completion 不应回调");

    // ---- 3. 与基线语义 ref 双向对拍（stdout 逐字一致）----
    printf("=== ref ===\n");
    g_cb = 0;
    for (int i = 0; i < n; i++) CompleteRef(OnComplete, cs[i].ok, cs[i].json, cs[i].error);
    int refCb = g_cb;
    printf("=== new ===\n");
    g_cb = 0;
    for (int i = 0; i < n; i++) MSCComplete(OnComplete, cs[i].ok, cs[i].json, cs[i].error);
    int newCb = g_cb;
    chk(refCb == newCb && newCb == n, "ref 与 new 回调次数应一致且为 5");

    printf("=== ref_null ===\n");
    CompleteRef(nullptr, true, J1, E1);
    printf("=== new_null ===\n");
    MSCComplete(nullptr, true, J1, E1);

    if (fails == 0) printf("mediasyncclient_complete_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/telemetry/MediaSyncClient.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 MSCComplete 定义")
    check(ssrc.count("static void MSCComplete(") == 1,
          f"MSCComplete 定义应恰 1 处，实际 {ssrc.count('static void MSCComplete(')}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_BODY,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_BODY}")
        check(HELPER_SIG_1 in h, "helper 签名第一行应为 static void MSCComplete(void (^completion)(BOOL, NSDictionary*, NSError*), BOOL ok,")
        check(HELPER_SIG_2 in h, "helper 签名第二行应为 24 空格缩进的 NSDictionary* json, NSError* error) {")
        check(hb.count("if (") == 1, f"helper 体内应恰 1 个 if，实际 {hb.count('if (')}")
        check("if (completion) completion(ok, json, error);" in hb,
              "helper 应先判空 completion，再以 (ok, json, error) 顺序透传")
        check("static" in h.split("(")[0], "helper 应是 file-local static")
        check(h.strip().endswith("}"), "helper 定义应以 } 收尾")

    # ---- 2. 位置序 ----
    i_key = src.find(SIG_KEY_IDS)
    i_helper = src.find(SIG_HELPER)
    i_iface = src.find(SIG_IFACE)
    i_impl = src.find(SIG_IMPL)
    i_shared = src.find(SIG_SHARED)
    i_init = src.find(SIG_INIT)
    i_sync = src.find(SIG_SYNC)
    i_post = src.find(SIG_POST)
    i_probe = src.find(SIG_PROBE)
    i_scan = src.find(SIG_SCAN)
    i_setstate = src.find(SIG_SETSTATE)
    i_tap = src.find(SIG_TAP)
    i_day = src.find(SIG_DAY)
    check(0 <= i_key < i_helper < i_iface < i_impl < i_shared < i_init < i_sync < i_post
          < i_probe < i_scan < i_setstate < i_tap < i_day,
          "位置序应为 kKeyMediaIds < helper < @interface MediaSyncClient () "
          "< @implementation MediaSyncClient < +shared < -init < syncMediaManifest: "
          "< postBody: < webViewProbeJavaScript < scanWalletPathsWithRoot: < setState: "
          "< registerTap < markLastDecryptUploadDay "
          f"({i_key}/{i_helper}/{i_iface}/{i_impl}/{i_shared}/{i_init}/{i_sync}/{i_post}/"
          f"{i_probe}/{i_scan}/{i_setstate}/{i_tap}/{i_day})")

    # ---- 3. 五处调用点 ----
    lines = src.splitlines()
    for name, call in (("CALL_1", CALL_1), ("CALL_2", CALL_2), ("CALL_3", CALL_3),
                       ("CALL_4", CALL_4), ("CALL_5", CALL_5)):
        occ = [l for l in lines if l == call]
        check(len(occ) == 1, f"{name} 整行（含缩进）应恰 1 处，实际 {len(occ)}: {call!r}")
        check(src.count(call.strip()) >= 1, f"{name} 文本应存在: {call.strip()!r}")
    check(src.count("MSCComplete(completion, NO, nil, nil);") == 2,
          "MSCComplete(completion, NO, nil, nil); 应恰 2 处（sync 与 postBody）")

    sync_b = body_of(src, SIG_SYNC)
    post_b = body_of(src, SIG_POST)
    check(sync_b is not None, "找不到 syncMediaManifest: 方法体")
    check(post_b is not None, "找不到 postBody:toURL:completion: 方法体")
    if sync_b is not None:
        check("if (completion) completion(" not in sync_b, "syncMediaManifest: 旧回调行未清零")
        check("MSCComplete(completion, NO, nil, nil);" in sync_b, "syncMediaManifest: 缺 data nil 早退回调")
        check("MSCComplete(completion, ok, r, e);" in sync_b, "syncMediaManifest: 缺主站完成回调")
        check("if (!data) {" in sync_b, "syncMediaManifest: 应保留 JSON 序列化失败早退")
        check("if (ok || !self.mirrorURL) {" in sync_b, "syncMediaManifest: 应保留主站成功 / 无镜像判定")
        check("[self postBody:data toURL:mirror completion:completion];" in sync_b,
              "syncMediaManifest: 镜像回落调用（completion 原样透传）应保留")
        check("@\"v1/media/sync\"" in sync_b, "syncMediaManifest: 镜像路径应保留")
    if post_b is not None:
        check("if (completion) completion(" not in post_b, "postBody: 旧回调行未清零")
        check("if (!url) { MSCComplete(completion, NO, nil, nil); return; }" in post_b,
              "postBody: 缺 url 为 nil 的同行早退")
        check("if (err) { MSCComplete(completion, NO, nil, err); return; }" in post_b,
              "postBody: 缺 dataTask 出错的同行早退")
        check("MSCComplete(completion, ok, json, nil);" in post_b, "postBody: 缺完成回调")
        check("BOOL ok = [(NSHTTPURLResponse*)resp statusCode] / 100 == 2;" in post_b,
              "postBody: 2xx 判定应保留")
        check("[s setState:json ?: @{} forKey:kKeyUploadLedger];" in post_b,
              "postBody: 成功时写 ledger 应保留")
        check("[t resume];" in post_b, "postBody: 应保留 [t resume]")

    # 其余方法未被误改
    check("if (completion) completion(" in src, "helper 内判空调用应保留（唯一 1 处）")
    shared_b = body_of(src, SIG_SHARED)
    check(shared_b is not None and "dispatch_once" in shared_b, "shared 单例应保留")
    check("webViewProbeJavaScript" in src and "safe-area-inset-top" in src,
          "WebView 探针 JS 应保留")
    check("/var/mobile/Containers/Data/Application" in src, "钱包路径扫描默认根应保留")
    check("MCMMetadataIdentifier" in src, "容器元数据 plist 解析应保留")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 93 轮：5 处 completion")
        check(hdr_start > 0, "找不到 helper 头部注释块")
        if hdr_start > 0:
            i_h = src.find(SIG_HELPER)
            h_end = i_h + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接两个换行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            for new, old in ((CALL_1, OLD_1), (CALL_2, OLD_2), (CALL_3, OLD_3),
                             (CALL_4, OLD_4), (CALL_5, OLD_5)):
                check(rebuilt.count(new) == 1, f"重建时未找到调用行 {new!r}")
                rebuilt = rebuilt.replace(new, old, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与五处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 MSCComplete")
        check(base.count("if (completion) completion(") == 5, "基线应恰有 5 处旧回调行")
        check(len(base.splitlines()) == 238, f"基线行数应 238，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 244, f"当前行数应 244，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "mediasyncclient_complete_probe.cpp"
        probe_bin = SCRATCH / "mediasyncclient_complete_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            out = rr.stdout
            check(rr.returncode == 0 and "mediasyncclient_complete_probe OK" in out,
                  f"探针运行失败: rc={rr.returncode} out={out[:300]} err={rr.stderr[:200]}")
            seg = out.split("=== ref ===\n")
            if len(seg) == 2:
                part = seg[1].split("=== new ===\n")
                if len(part) == 2:
                    ref_seg = part[0]
                    new_seg = part[1].split("=== ref_null ===\n")[0]
                    check(ref_seg == new_seg,
                          f"ref 与 new 的 5 组回调 stdout 应逐字一致:\nref={ref_seg!r}\nnew={new_seg!r}")
                    check(ref_seg.count("CB ") == 5, f"5 组参数应回调 5 次，实际 {ref_seg.count('CB ')}")
            seg2 = out.split("=== ref_null ===\n")
            if len(seg2) == 2:
                part2 = seg2[1].split("=== new_null ===\n")
                if len(part2) == 2:
                    check(part2[0] == "", f"ref 空 completion 不应有回调输出: {part2[0]!r}")
                    check(part2[1].split("mediasyncclient_complete_probe OK")[0] == "",
                          f"new 空 completion 不应有回调输出: {part2[1]!r}")

    print(f"[test_mediasyncclient_complete_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
