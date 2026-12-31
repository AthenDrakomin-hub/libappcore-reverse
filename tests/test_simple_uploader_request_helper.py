#!/usr/bin/env python3
"""test_simple_uploader_request_helper.py — 第 75 轮：SimpleUploader.m 上传请求构造收口对拍

第 75 轮把 src/upload/SimpleUploader.m 里两处逐字同形的上传 URL + 请求构造收口为
私有实例方法：

    - (void)uploadFile:(NSString*)filePath withType:(NSString*)type {
        NSURL* url = [NSURL URLWithString:[NSString stringWithFormat:@"upload/%@", type]
                              relativeToURL:_baseURL];
        NSMutableURLRequest* req = [self requestWithURL:url];
        …
    }
    - (void)uploadData:(NSData*)data withName:(NSString*)name type:(NSString*)type {
        （同上 3 行）
        …
    }

→ 私有声明 `@interface SimpleUploader () - (NSMutableURLRequest*)requestForUploadType:(NSString*)type; @end`
  + 实现 `- (NSMutableURLRequest*)requestForUploadType:(NSString*)type { NSURL* url = …; return [self requestWithURL:url]; }`
  + 两处调用点改为 `NSMutableURLRequest* req = [self requestForUploadType:type];`

做五件事：
  1. 私有声明与 helper 实现形态（3 行、单个 return）
  2. 两处调用点在各自方法体内，方法其余语句未动（uploadFile 的日志与 dataTask /
     uploadData 的 HTTPBody 与 dataTask 均保留）
  3. 计数：`upload/%@` == 1、`[self requestWithURL:url]` == 1、requestForUploadType == 4
     （1 声明 + 1 定义 + 2 调用）、未动面（requestWithURL: 实现体 6 行、DGA、init 等）
  4. 位置序：@interface SimpleUploader () < @implementation SimpleUploader <
     uploadFile:withType: < uploadData:withName:type: < requestForUploadType: 实现 <
     requestWithURL: 实现
  5. 文本重建等价（helper 体内参数/返回形态换回原始 3 行）+ git 基线 faa7e6f
     （第 74 轮，SimpleUploader.m 改动前：原块 2 处、upload/%@ 2 处、无私有方法名）

该文件为 Objective-C（Foundation/UIKit），Linux 不可编译，走源码静态对拍 + 文本重建等价模式。

运行: python3 tests/test_simple_uploader_request_helper.py
"""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/upload/SimpleUploader.m"

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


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


# 基线 commit：第 74 轮（SimpleUploader.m 本轮改动之前）。固定 hash 而非 HEAD。
BASE_COMMIT = "faa7e6f"


def git_head_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


ORIG_BLOCK_LINES = [
    "NSURL* url = [NSURL URLWithString:[NSString stringWithFormat:@\"upload/%@\", type]",
    "relativeToURL:_baseURL];",
    "NSMutableURLRequest* req = [self requestWithURL:url];",
]


def norm_lines(s):
    return [l.strip() for l in s.strip().splitlines() if l.strip()]


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")

    # ---- 1. 私有声明 ----
    check("@interface SimpleUploader ()" in src, "缺私有类扩展 @interface SimpleUploader ()")
    decl = "- (NSMutableURLRequest*)requestForUploadType:(NSString*)type;"
    check(decl in src, "缺 requestForUploadType: 私有声明")
    i_ifc = src.find("@interface SimpleUploader ()")
    i_decl = src.find(decl)
    i_end = src.find("@end", i_ifc) if i_ifc >= 0 else -1
    check(i_ifc >= 0 and i_decl > i_ifc and i_end > i_decl,
          "私有声明应在 @interface SimpleUploader () … @end 之间")

    # ---- 2. helper 实现形态 ----
    h = func_full(src, "- (NSMutableURLRequest*)requestForUploadType:(NSString*)type {")
    check(h is not None, "找不到 requestForUploadType: 实现")
    if h:
        check("[NSURL URLWithString:[NSString stringWithFormat:@\"upload/%@\", type]" in h,
              "helper 缺 upload/%@ URL 拼接")
        check("relativeToURL:_baseURL];" in h, "helper 缺 relativeToURL:_baseURL")
        check("return [self requestWithURL:url];" in h, "helper 缺 return [self requestWithURL:url]")
        check(h.count("return ") == 1, "helper 应恰 1 个 return")
        check("NSMutableURLRequest* req" not in h, "helper 不应再声明局部 req")

    # ---- 3. 两处调用点 ----
    b1 = body_of(src, "- (void)uploadFile:(NSString*)filePath withType:(NSString*)type {")
    check(b1 is not None, "找不到 uploadFile:withType: 方法")
    if b1:
        check("NSMutableURLRequest* req = [self requestForUploadType:type];" in b1,
              "uploadFile:withType: 未接上 requestForUploadType:")
        check("NSData* fileData = [NSData dataWithContentsOfFile:filePath];" in b1,
              "uploadFile:withType: 的 fileData 读取丢失")
        check("req.HTTPBody = fileData;" in b1, "uploadFile:withType: 的 HTTPBody 赋值丢失")
        check("dataTaskWithRequest:req" in b1, "uploadFile:withType: 的 dataTask 丢失")
        check("upload/%@" not in b1, "uploadFile:withType: 体内仍残留 URL 拼接")
        check("requestWithURL:" not in b1, "uploadFile:withType: 体内仍残留 requestWithURL 调用")

    b2 = body_of(src, "- (void)uploadData:(NSData*)data withName:(NSString*)name type:(NSString*)type {")
    check(b2 is not None, "找不到 uploadData:withName:type: 方法")
    if b2:
        check("NSMutableURLRequest* req = [self requestForUploadType:type];" in b2,
              "uploadData:withName:type: 未接上 requestForUploadType:")
        check("req.HTTPBody = data;" in b2, "uploadData:withName:type: 的 HTTPBody 赋值丢失")
        check("dataTaskWithRequest:req" in b2, "uploadData:withName:type: 的 dataTask 丢失")
        check("upload/%@" not in b2, "uploadData:withName:type: 体内仍残留 URL 拼接")
        check("requestWithURL:" not in b2, "uploadData:withName:type: 体内仍残留 requestWithURL 调用")

    # ---- 4. 计数与未动面 ----
    def cnt(s):
        return src.count(s)

    check(cnt("requestForUploadType") == 4,
          f"requestForUploadType 应 4（1 声明 + 1 定义 + 2 调用），实际 {cnt('requestForUploadType')}")
    check(cnt("[self requestForUploadType:type]") == 2,
          f"[self requestForUploadType:type] 应 2 处，实际 {cnt('[self requestForUploadType:type]')}")
    check(cnt("upload/%@") == 1, f"upload/%@ 应只剩 helper 内 1 处，实际 {cnt('upload/%@')}")
    check(cnt("[self requestWithURL:url]") == 1,
          f"[self requestWithURL:url] 应只剩 helper 内 1 处，实际 {cnt('[self requestWithURL:url]')}")
    check(cnt("@implementation SimpleUploader") == 1, "缺 @implementation SimpleUploader")
    check(cnt("- (NSMutableURLRequest*)requestWithURL:(NSURL*)url {") == 1,
          "requestWithURL: 实现应保留 1 处")
    check(cnt("req.HTTPMethod = @\"POST\";") == 1, "requestWithURL: 的 POST 设置应保留")
    check(cnt("setTimeoutInterval:30") == 1, "requestWithURL: 的 30s 超时应保留")
    check(cnt("X-OS-Version") == 1 and cnt("X-Bundle-ID") == 1 and cnt("acquisition-id") == 1,
          "requestWithURL: 的三个自定义头应保留")
    check(cnt("application/octet-stream") == 1, "Content-Type 应保留")
    check(cnt("generateDomainForYear") == 2, "DGA generateDomainForYear 应保留（实现 + currentMonth 内调用）")
    check(cnt("currentMonthDomainWithSeed") == 2, "currentMonthDomainWithSeed 应保留（实现 + initWithDGASeed 调用）")
    check(cnt("initWithBaseURL:") == 2, "initWithBaseURL: 应保留（定义 + 转发调用）")
    check(cnt("initWithDGASeed:") == 1, "initWithDGASeed: 应保留")
    check(cnt("uploadThumbBatch:") == 1, "uploadThumbBatch: 应保留")

    # ---- 位置序 ----
    i_impl = src.find("@implementation SimpleUploader")
    i_u1 = src.find("- (void)uploadFile:(NSString*)filePath withType:(NSString*)type {")
    i_u2 = src.find("- (void)uploadData:(NSData*)data withName:(NSString*)name type:(NSString*)type {")
    i_h = src.find("- (NSMutableURLRequest*)requestForUploadType:(NSString*)type {")
    i_rw = src.find("- (NSMutableURLRequest*)requestWithURL:(NSURL*)url {")
    check(i_ifc >= 0 and i_impl > i_ifc and i_u1 > i_impl and i_u2 > i_u1
          and i_h > i_u2 and i_rw > i_h,
          f"位置序应为 @interface < @implementation < uploadFile < uploadData < "
          f"requestForUploadType: < requestWithURL:（{i_ifc}/{i_impl}/{i_u1}/{i_u2}/{i_h}/{i_rw}）")

    # ---- 5. 文本重建等价 ----
    if h:
        body = h.split("{", 1)[1].rsplit("}", 1)[0]
        body = body.replace("return [self requestWithURL:url];",
                            "NSMutableURLRequest* req = [self requestWithURL:url];")
        lines = norm_lines(body)
        check(lines == ORIG_BLOCK_LINES,
              f"helper 重建后与原始 3 行不一致:\n  {lines}\n  {ORIG_BLOCK_LINES}")

    # ---- 6. git 基线对拍 ----
    base = git_head_file("src/upload/SimpleUploader.m")
    if base is not None:
        def squash(s):
            return "\n".join(l.strip() for l in s.splitlines() if l.strip())
        base_sq = squash(base)
        orig_sq = "\n".join(ORIG_BLOCK_LINES)
        check(base_sq.count(orig_sq) == 2, f"基线里原 3 行块应 2 处，实际 {base_sq.count(orig_sq)}")
        check(base.count("upload/%@") == 2, f"基线里 upload/%@ 应 2 处，实际 {base.count('upload/%@')}")
        check(base.count("[self requestWithURL:url]") == 2,
              f"基线里 [self requestWithURL:url] 应 2 处，实际 {base.count('[self requestWithURL:url]')}")
        check("requestForUploadType" not in base, "基线不应已有本轮私有方法")
        check("@interface SimpleUploader ()" not in base, "基线不应已有私有类扩展")
        check(squash(src).count(orig_sq) == 0, "当前版本应无原 3 行块残留")
    else:
        print("SKIP  git 基线不可用")

    print(f"[test_simple_uploader_request_helper] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
