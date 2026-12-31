#!/usr/bin/env python3
"""test_netsession_helpers.py — 第 73 轮：NetSession.m 两处 helper 收口对拍

第 73 轮把 src/sample/NetSession.m 里两处重复形态收口为文件内静态 helper：

  ① 摘要 → 小写 hex（sha256Hex: 与 buildSignatureForPayload: 两处逐字同形的三行）
       NSMutableString* s = [NSMutableString stringWithCapacity:CC_SHA256_DIGEST_LENGTH * 2];
       for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [s appendFormat:@"%02x", digest[i]];
       return s;
     → static NSString* NRHexString(const unsigned char* bytes, size_t len)

  ② JSON POST 请求构造（registerDevice 的 body 与 uploadFiles 的 manifestBody 两处 4 行，
     仅变量名 / URL / body 表达式不同）：
       NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:...];
       req.HTTPMethod = @"POST";
       [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
       req.HTTPBody = [NSJSONSerialization dataWithJSONObject:... options:0 error:nil];
     → static NSMutableURLRequest* NRJSONPostRequest(NSURL* url, NSDictionary* body)

做四件事：
  1. helper 形态断言（签名 / 体内语句 / return）
  2. 两处调用点断言（sha256Hex: 与 buildSignatureForPayload: 均 return NRHexString(...)；
     registerDevice 的 `NSMutableURLRequest* req = NRJSONPostRequest(url, body);` 与
     uploadFiles 的 `NSMutableURLRequest* mreq = NRJSONPostRequest(manifestURL, manifestBody);`）
  3. 计数与位置：%02x == 1、旧 hex 循环 == 0、旧 JSON POST 四行清零（mreq. == 0）、
     multipart 分支（[NSMutableURLRequest requestWithURL: 第 2 处 / HTTPMethod POST 第 2 处）未动、
     CC_SHA256( == 2（sha256Hex + sha256Raw）、CCHmac( == 1、位置序
     NRHexString < NRJSONPostRequest < @interface NRNetSession () < @implementation NRNetSession
  4. git HEAD 对拍 + 文本重建等价（helper 体内参数换回原变量后与原始块逐行相等）

该文件为 Objective-C（Foundation/WebKit/Security/DeviceCheck/CommonCrypto），Linux 不可编译，
走源码静态对拍 + 文本重建等价模式。

运行: python3 tests/test_netsession_helpers.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/sample/NetSession.m"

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


# 基线 commit：第 72 轮（NetSession.m 本轮改动之前）。固定 hash 而非
# HEAD，避免提交本轮改动后对拍基线漂移导致断言恒失败。
BASE_COMMIT = "63e24aa"


def git_head_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


ORIG_HEX_BODY = (
    "NSMutableString* s = [NSMutableString stringWithCapacity:CC_SHA256_DIGEST_LENGTH * 2];\n"
    "for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [s appendFormat:@\"%02x\", digest[i]];\n"
    "return s;"
)
ORIG_POST_REQ_BODY = (
    "NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];\n"
    "req.HTTPMethod = @\"POST\";\n"
    "[req setValue:@\"application/json\" forHTTPHeaderField:@\"Content-Type\"];\n"
    "req.HTTPBody = [NSJSONSerialization dataWithJSONObject:body options:0 error:nil];"
)
ORIG_POST_MREQ_BODY = (
    "NSMutableURLRequest* mreq = [NSMutableURLRequest requestWithURL:manifestURL];\n"
    "mreq.HTTPMethod = @\"POST\";\n"
    "[mreq setValue:@\"application/json\" forHTTPHeaderField:@\"Content-Type\"];\n"
    "mreq.HTTPBody = [NSJSONSerialization dataWithJSONObject:manifestBody options:0 error:nil];"
)


def norm_lines(s):
    return [l.strip() for l in s.strip().splitlines() if l.strip()]


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")

    # ---- 1. helper 形态 ----
    h_hex = func_full(src, "static NSString* NRHexString(const unsigned char* bytes, size_t len)")
    check(h_hex is not None, "找不到 NRHexString 定义")
    if h_hex:
        check("NSMutableString* s = [NSMutableString stringWithCapacity:len * 2];" in h_hex,
              "NRHexString 缺 stringWithCapacity:len * 2")
        check('for (size_t i = 0; i < len; i++) [s appendFormat:@"%02x", bytes[i]];' in h_hex,
              "NRHexString 缺 %02x 循环")
        check("return s;" in h_hex, "NRHexString 缺 return s")
        check(h_hex.count("return ") == 1, "NRHexString 应恰 1 个 return")
        check("%02x" in h_hex, "NRHexString 缺 %02x")

    h_post = func_full(src, "static NSMutableURLRequest* NRJSONPostRequest(NSURL* url, NSDictionary* body)")
    check(h_post is not None, "找不到 NRJSONPostRequest 定义")
    if h_post:
        check("[NSMutableURLRequest requestWithURL:url]" in h_post, "NRJSONPostRequest 缺 requestWithURL:url")
        check('req.HTTPMethod = @"POST";' in h_post, "NRJSONPostRequest 缺 HTTPMethod POST")
        check('[req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];' in h_post,
              "NRJSONPostRequest 缺 Content-Type")
        check("req.HTTPBody = [NSJSONSerialization dataWithJSONObject:body options:0 error:nil];" in h_post,
              "NRJSONPostRequest 缺 HTTPBody JSON 序列化")
        check("return req;" in h_post, "NRJSONPostRequest 缺 return req")
        check(h_post.count("return ") == 1, "NRJSONPostRequest 应恰 1 个 return")

    # ---- 2. 两处调用点 ----
    # ① sha256Hex: 与 buildSignatureForPayload:
    b_sha = body_of(src, "+ (NSString*)sha256Hex:(NSData*)data")
    check(b_sha is not None, "找不到 sha256Hex: 方法")
    if b_sha:
        check("return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);" in b_sha,
              "sha256Hex: 未改为 return NRHexString(...)")
        check("CC_SHA256(data.bytes, (CC_LONG)data.length, digest);" in b_sha,
              "sha256Hex: 的 CC_SHA256 调用丢失")
        check("%02x" not in b_sha, "sha256Hex: 体内仍残留 hex 循环")

    b_sig = body_of(src, "- (NSString*)buildSignatureForPayload:(NSData*)payload buildID:(NSString*)buildID")
    check(b_sig is not None, "找不到 buildSignatureForPayload: 方法")
    if b_sig:
        check("return NRHexString(digest, CC_SHA256_DIGEST_LENGTH);" in b_sig,
              "buildSignatureForPayload: 未改为 return NRHexString(...)")
        check("CCHmac(kCCHmacAlgSHA256, key.bytes, key.length, msg.bytes, msg.length, digest);" in b_sig,
              "buildSignatureForPayload: 的 CCHmac 调用丢失")
        check("%02x" not in b_sig, "buildSignatureForPayload: 体内仍残留 hex 循环")

    # ② JSON POST 两处
    check("NSMutableURLRequest* req = NRJSONPostRequest(url, body);" in src,
          "registerDevice 未改为 NSMutableURLRequest* req = NRJSONPostRequest(url, body);")
    check("NSMutableURLRequest* mreq = NRJSONPostRequest(manifestURL, manifestBody);" in src,
          "uploadFiles 清单未改为 NSMutableURLRequest* mreq = NRJSONPostRequest(manifestURL, manifestBody);")

    b_reg = body_of(src, "- (void)registerDeviceWithBaseURL:(NSURL*)baseURL")
    check(b_reg is not None and "NRJSONPostRequest(url, body)" in b_reg,
          "registerDevice 方法体内未接上 NRJSONPostRequest")
    b_up = body_of(src, "- (void)uploadFiles:(NSArray<NSString*>*)paths")
    check(b_up is not None and "NRJSONPostRequest(manifestURL, manifestBody)" in b_up,
          "uploadFiles 方法体内未接上 NRJSONPostRequest")
    # multipart 分支（第三个 POST 构造）必须原样保留
    check("[NSMutableURLRequest requestWithURL:url]" in src, "multipart 请求构造丢失")
    check('[req setValue:[NSString stringWithFormat:@"multipart/form-data; boundary=%@", boundary]' in src,
          "multipart Content-Type 头丢失")
    check('forHTTPHeaderField:@"Content-Type"];' in src, "multipart Content-Type 行丢失")

    # ---- 3. 计数 ----
    def cnt(s):
        return src.count(s)

    check(cnt("NRHexString(") == 3, f"NRHexString( 应 3（1 定义 + 2 调用），实际 {cnt('NRHexString(')}")
    check(cnt("NRJSONPostRequest(") == 3,
          f"NRJSONPostRequest( 应 3（1 定义 + 2 调用），实际 {cnt('NRJSONPostRequest(')}")
    check(cnt("%02x") == 1, f"%02x 应只剩 helper 内 1 处，实际 {cnt('%02x')}")
    check(cnt("NSMutableString* s = [NSMutableString stringWithCapacity:") == 1,
          f"NSMutableString 声明应 1 处，实际 {cnt('NSMutableString* s = [NSMutableString stringWithCapacity:')}")
    check(cnt("for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++)") == 0,
          "旧 hex for 循环应清零")
    check(cnt("for (size_t i = 0; i < len; i++)") == 1, "新 hex for 循环应 1 处")
    check(cnt("CC_SHA256(") == 2, f"CC_SHA256( 应 2（sha256Hex + sha256Raw），实际 {cnt('CC_SHA256(')}")
    check(cnt("CCHmac(") == 1, f"CCHmac( 应 1，实际 {cnt('CCHmac(')}")
    check(cnt("[NSMutableURLRequest requestWithURL:") == 2,
          f"requestWithURL 应 2（helper + multipart），实际 {cnt('[NSMutableURLRequest requestWithURL:')}")
    check(cnt('req.HTTPMethod = @"POST";') == 2,
          f'req.HTTPMethod = @"POST"; 应 2（helper + multipart），实际 {cnt(chr(39))}')
    check(cnt('[req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];') == 1,
          "application/json Content-Type 应只剩 helper 内 1 处")
    check(cnt("mreq.") == 0, f"mreq. 应清零（4 行都已进 helper），实际 {cnt('mreq.')}")
    check(cnt("dataTaskWithRequest:mreq") == 1, "dataTaskWithRequest:mreq 应 1 处")
    check(cnt("dataTaskWithRequest:req") == 2, f"dataTaskWithRequest:req 应 2 处，实际 {cnt('dataTaskWithRequest:req')}")
    check(cnt("@implementation NRNetSession") == 1, "缺 @implementation NRNetSession")
    check(cnt("@interface NRNetSession ()") == 1, "缺 @interface NRNetSession ()")
    check(cnt("return [NSData dataWithBytes:digest length:sizeof(digest)];") == 1,
          "sha256Raw: 未被误改")

    # ---- 位置序 ----
    i_hex = src.find("static NSString* NRHexString(")
    i_post = src.find("static NSMutableURLRequest* NRJSONPostRequest(")
    i_ifc = src.find("@interface NRNetSession ()")
    i_impl = src.find("@implementation NRNetSession")
    check(i_hex >= 0 and i_post > i_hex and i_ifc > i_post and i_impl > i_ifc,
          f"位置序应为 NRHexString < NRJSONPostRequest < @interface < @implementation（{i_hex}/{i_post}/{i_ifc}/{i_impl}）")

    # ---- 4. 文本重建等价 ----
    if h_hex:
        body = h_hex.split("{", 1)[1].rsplit("}", 1)[0]
        body = (body.replace("len", "CC_SHA256_DIGEST_LENGTH")
                    .replace("size_t i", "int i")
                    .replace("bytes[i]", "digest[i]"))
        lines = norm_lines(body)
        check(lines == norm_lines(ORIG_HEX_BODY),
              f"NRHexString 重建后与原始三行不一致:\n  {lines}\n  {norm_lines(ORIG_HEX_BODY)}")

    if h_post:
        body = h_post.split("{", 1)[1].rsplit("}", 1)[0]
        body = body.replace("return req;", "")
        # 与 registerDevice 原始四行比（url/body 同名）
        lines = norm_lines(body)
        check(lines == norm_lines(ORIG_POST_REQ_BODY),
              f"NRJSONPostRequest 重建后与 registerDevice 原始四行不一致:\n  {lines}\n  {norm_lines(ORIG_POST_REQ_BODY)}")
        # 与 manifest 原始四行比（req→mreq, url→manifestURL, body→manifestBody）
        body2 = re.sub(r"\breq\b", "mreq", body)
        body2 = (body2.replace("requestWithURL:url", "requestWithURL:manifestURL")
                      .replace("dataWithJSONObject:body", "dataWithJSONObject:manifestBody"))
        lines2 = norm_lines(body2)
        check(lines2 == norm_lines(ORIG_POST_MREQ_BODY),
              f"NRJSONPostRequest 重建后与 manifest 原始四行不一致:\n  {lines2}\n  {norm_lines(ORIG_POST_MREQ_BODY)}")

    # ---- 5. git HEAD 对拍 ----
    head = git_head_file("src/sample/NetSession.m")
    if head is not None:
        def squash(s):
            return "\n".join(l.strip() for l in s.splitlines() if l.strip())
        head_sq = squash(head)
        check(head.count("for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [s appendFormat:@\"%02x\", digest[i]];") == 2,
              "HEAD 里 hex 循环应 2 处")
        check(head_sq.count(squash(ORIG_POST_REQ_BODY)) == 1, "HEAD 里 registerDevice 四行应 1 处")
        check(head_sq.count(squash(ORIG_POST_MREQ_BODY)) == 1, "HEAD 里 manifest 四行应 1 处")
        check("NRHexString" not in head and "NRJSONPostRequest" not in head,
              "HEAD 不应已有本轮 helper")
        check(ORIG_POST_REQ_BODY not in src and ORIG_POST_MREQ_BODY not in src,
              "当前版本仍残留原 JSON POST 四行")
        check("for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [s appendFormat:@\"%02x\", digest[i]];" not in src,
              "当前版本仍残留旧 hex 循环")
    else:
        print("SKIP  git HEAD 不可用")

    print(f"[test_netsession_helpers] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
