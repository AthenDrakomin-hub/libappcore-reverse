#!/usr/bin/env python3
"""test_dhl_lock_heartbeat_helpers.py — 第 72 轮：DHLockHeartbeat.m 两处 helper 收口对拍

第 72 轮把 src/lock/DHLockHeartbeat.m 里两处逐字同形的 ObjC 段收口为文件内静态 helper：

  ① POST 请求构造（sendHeartbeatWithCompletion 的 self.apiURL 与
     sendHeartbeatToURL:body:completion: 的 url，仅 URL 表达式不同）：
       NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:...];
       req.HTTPMethod = @"POST";
       req.HTTPBody = data;
       [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
     → static NSMutableURLRequest* DHLockJSONPostRequest(NSURL* url, NSData* body)

  ② 回调尾段（主站回调 / 备用域名回调两处逐字同形）：
       [s applyResponse:json];
       DHLockDecision d = s.blocking ? DHLockDecisionBlock : DHLockDecisionAllow;
       if (completion) completion(d, json, nil);
     → static void DHLockApplyJSONAndComplete(DHLockHeartbeatDelegate* s, NSDictionary* json,
                                              void (^completion)(DHLockDecision, NSDictionary*, NSError*))

做四件事：
  1. helper 形态断言（签名 / 体内语句 / return / 无多余副作用）
  2. 两个调用点断言：`DHLockJSONPostRequest(self.apiURL, data)` 与 `DHLockJSONPostRequest(url, data)`，
     两处尾段 `DHLockApplyJSONAndComplete(s, json, completion);`
  3. 计数与位置：request 构造 / POST / body / Content-Type 各只剩 helper 内 1 处；
     `[s applyResponse:json];` / `DHLockDecision d = ...` / `completion(d, json, nil)` 各 1 处；
     helper 调用各 3（1 定义 + 2 调用）；未动面（backupURL 切换 / code != 200 / [task resume] 2 /
     weakSelf 4 / dataTaskWithRequest:req 2 / NSInteger code 1）原样；位置序
     applyResponse 前置声明 < DHLockJSONPostRequest < DHLockApplyJSONAndComplete < @implementation
  4. git HEAD 对拍：HEAD 版本里这两段各 2 处，当前版本里原字面量 0 处（证明是搬走而非删掉语义）

该文件为 Objective-C（.m）且依赖 UIKit/Security/Foundation，Linux 上无法编译，
故走源码静态对拍 + 文本重建等价（把 helper 体内的 url/body 换回 self.apiURL/data 后
与《原始四行》逐行比较）模式。

运行: python3 tests/test_dhl_lock_heartbeat_helpers.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/lock/DHLockHeartbeat.m"

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


def func_full(src, sig):
    """从 sig 起找到 '{' 做花括号配平，返回 sig..'}' 全文（ObjC 方法/函数均可用）"""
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


# 基线 commit：第 71 轮（DHLockHeartbeat.m 本轮改动之前）。固定 hash 而非
# HEAD，避免提交本轮改动后对拍基线漂移导致断言恒失败。
BASE_COMMIT = "9e9fb2c"


def git_head_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


ORIG_POST_BLOCK_1 = (
    "    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:self.apiURL];\n"
    "    req.HTTPMethod = @\"POST\";\n"
    "    req.HTTPBody = data;\n"
    "    [req setValue:@\"application/json\" forHTTPHeaderField:@\"Content-Type\"];\n"
)
ORIG_POST_BLOCK_2 = (
    "    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:url];\n"
    "    req.HTTPMethod = @\"POST\";\n"
    "    req.HTTPBody = data;\n"
    "    [req setValue:@\"application/json\" forHTTPHeaderField:@\"Content-Type\"];\n"
)
ORIG_TAIL_BLOCK = (
    "        [s applyResponse:json];\n"
    "        DHLockDecision d = s.blocking ? DHLockDecisionBlock : DHLockDecisionAllow;\n"
    "        if (completion) completion(d, json, nil);\n"
)


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")

    # ---- 1. helper 形态 ----
    h_post = func_full(src, "static NSMutableURLRequest* DHLockJSONPostRequest(NSURL* url, NSData* body)")
    check(h_post is not None, "找不到 DHLockJSONPostRequest 定义")
    if h_post:
        check("[NSMutableURLRequest requestWithURL:url]" in h_post, "helper 缺 requestWithURL:url")
        check('req.HTTPMethod = @"POST";' in h_post, "helper 缺 HTTPMethod POST")
        check("req.HTTPBody = body;" in h_post, "helper 缺 HTTPBody = body")
        check('[req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];' in h_post,
              "helper 缺 Content-Type 头")
        check("return req;" in h_post, "helper 缺 return req")
        check(h_post.count("return ") == 1, "helper1 应恰 1 个 return")
        body1 = h_post.split("{", 1)[1].rsplit("}", 1)[0]
        check(body1.count("NSMutableURLRequest*") == 1, "helper1 体内应恰 1 个 req 声明")

    h_apply = func_full(src, "static void DHLockApplyJSONAndComplete(DHLockHeartbeatDelegate* s, NSDictionary* json,")
    check(h_apply is not None, "找不到 DHLockApplyJSONAndComplete 定义")
    if h_apply:
        check("[s applyResponse:json];" in h_apply, "helper2 缺 [s applyResponse:json];")
        check("DHLockDecision d = s.blocking ? DHLockDecisionBlock : DHLockDecisionAllow;" in h_apply,
              "helper2 缺决策取值行")
        check("if (completion) completion(d, json, nil);" in h_apply, "helper2 缺 completion 回调")
        check(h_apply.count("applyResponse") == 1, "helper2 内 applyResponse 应 1 处")
        check(h_apply.count("completion(") == 1, "helper2 内 completion 调用应 1 处")

    # ---- 2. 两个调用点 ----
    check("NSMutableURLRequest* req = DHLockJSONPostRequest(self.apiURL, data);" in src,
          "主站调用点未改为 DHLockJSONPostRequest(self.apiURL, data)")
    check("NSMutableURLRequest* req = DHLockJSONPostRequest(url, data);" in src,
          "备用域名调用点未改为 DHLockJSONPostRequest(url, data)")
    check(src.count("DHLockApplyJSONAndComplete(s, json, completion);") == 2,
          f"尾段调用点应 2 处，实际 {src.count('DHLockApplyJSONAndComplete(s, json, completion);')}")

    # 调用点所在方法体（验证在 sendHeartbeatWithCompletion / sendHeartbeatToURL 内部）
    m1 = func_full(src, "- (void)sendHeartbeatWithCompletion:")
    check(m1 is not None and "DHLockJSONPostRequest(self.apiURL, data)" in m1
          and "DHLockApplyJSONAndComplete(s, json, completion);" in m1,
          "sendHeartbeatWithCompletion 体内未接上两个 helper")
    m2 = func_full(src, "- (void)sendHeartbeatToURL:(NSURL*)url")
    check(m2 is not None and "DHLockJSONPostRequest(url, data)" in m2
          and "DHLockApplyJSONAndComplete(s, json, completion);" in m2,
          "sendHeartbeatToURL 体内未接上两个 helper")
    # 主站回调里 backupURL 切换仍在、仍早于唯一 Json 类型校验
    if m1:
        check("[s sendHeartbeatToURL:s.backupURL body:data completion:completion];" in m1,
              "主站 backupURL 回退丢失")
        check(m1.find("backupURL") < m1.find("code != 200"), "backupURL 回退应在 code 校验之前")
        check(m1.count("DHLockApplyJSONAndComplete") == 1, "主站回调尾段应恰 1 处")
    if m2:
        check(m2.count("DHLockApplyJSONAndComplete") == 1, "备用回调尾段应恰 1 处")
        check("sendHeartbeatToURL" not in m2.split("{", 1)[1].replace("dataTaskWithRequest", ""),
              "备用回调不应再递归调用自身（原逻辑无回退）")

    # ---- 3. 计数（原字面量清零 / helper 只剩 1 份） ----
    check(src.count("[NSMutableURLRequest requestWithURL:") == 1,
          f"requestWithURL 应只在 helper 内 1 处，实际 {src.count('[NSMutableURLRequest requestWithURL:')}")
    check(src.count('req.HTTPMethod = @"POST";') == 1,
          f'HTTPMethod = @"POST" 应 1 处，实际 {src.count(chr(39))}')
    check(src.count("req.HTTPBody = body;") == 1, "req.HTTPBody = body; 应 1 处")
    check(src.count("req.HTTPBody = data;") == 0, "req.HTTPBody = data; 应清零")
    check(src.count('[req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];') == 1,
          "Content-Type 头应 1 处")
    check(src.count("[s applyResponse:json];") == 1, "[s applyResponse:json]; 应 1 处")
    check(src.count("DHLockDecision d = s.blocking ? DHLockDecisionBlock : DHLockDecisionAllow;") == 1,
          "决策取值行应 1 处")
    check(src.count("if (completion) completion(d, json, nil);") == 1,
          "completion(d, json, nil) 应 1 处")
    check(src.count("DHLockJSONPostRequest(") == 3,
          f"DHLockJSONPostRequest( 应 3（1 定义 + 2 调用），实际 {src.count('DHLockJSONPostRequest(')}")
    check(src.count("DHLockApplyJSONAndComplete(") == 3,
          f"DHLockApplyJSONAndComplete( 应 3（1 定义 + 2 调用），实际 {src.count('DHLockApplyJSONAndComplete(')}")

    # 未动面
    check(src.count("[task resume];") == 2, f"[task resume]; 应 2 处，实际 {src.count('[task resume];')}")
    check(src.count("__weak typeof(self) weakSelf = self;") == 4,
          f"weakSelf 应 4 处（start/scheduleRetry/两 send），实际 {src.count('__weak typeof(self) weakSelf = self;')}")
    check(src.count("dataTaskWithRequest:req") == 2,
          f"dataTaskWithRequest:req 应 2 处，实际 {src.count('dataTaskWithRequest:req')}")
    check(src.count("NSInteger code =") == 1, "NSInteger code 应 1 处（仅主站回调）")
    check(src.count("code != 200") == 1, "code != 200 应 1 处")
    check(src.count("@implementation DHLockHeartbeatDelegate") == 1, "缺 @implementation")
    check(src.count("@end") == 3,
          f"@end 应 3 处（类扩展 / private category / @implementation），实际 {src.count('@end')}")

    # ---- 位置序 ----
    i_cat = src.find("@interface DHLockHeartbeatDelegate (DHLockHeartbeatPrivate)")
    i_post = src.find("static NSMutableURLRequest* DHLockJSONPostRequest(")
    i_apply = src.find("static void DHLockApplyJSONAndComplete(")
    i_impl = src.find("@implementation DHLockHeartbeatDelegate")
    check(i_cat >= 0 and i_post > i_cat and i_apply > i_post and i_impl > i_apply,
          f"位置序应为 category 声明 < helper1 < helper2 < @implementation（{i_cat}/{i_post}/{i_apply}/{i_impl}）")
    # 前置声明必须早于 helper2（helper2 里调用 applyResponse:）
    check("- (void)applyResponse:(NSDictionary*)json;" in src.split("static void DHLockApplyJSONAndComplete", 1)[0],
          "applyResponse: 前置声明应在 helper2 之前")

    # ---- 4. 文本重建等价：helper 信号 = 原四行 / 原三行 ----
    if h_post:
        rebuilt = (h_post.split("{", 1)[1].rsplit("}", 1)[0]
                   .replace("requestWithURL:url", "requestWithURL:self.apiURL")
                   .replace("req.HTTPBody = body;", "req.HTTPBody = data;")
                   .replace("return req;", ""))
        lines = [l.strip() for l in rebuilt.splitlines() if l.strip()]
        orig_lines = [l.strip() for l in ORIG_POST_BLOCK_1.splitlines() if l.strip()]
        check(lines == orig_lines,
              f"helper1 重建后与原始四行不一致:\n  {lines}\n  {orig_lines}")
    if h_apply:
        body2 = h_apply.split("{", 1)[1].rsplit("}", 1)[0]
        lines = [l.strip() for l in body2.splitlines() if l.strip()]
        orig_lines = [l.strip() for l in ORIG_TAIL_BLOCK.splitlines() if l.strip()]
        check(lines == orig_lines,
              f"helper2 重建后与原始三行不一致:\n  {lines}\n  {orig_lines}")

    # ---- 5. git HEAD 对拍 ----
    head = git_head_file("src/lock/DHLockHeartbeat.m")
    if head is not None:
        check(head.count(ORIG_POST_BLOCK_1) == 1, "HEAD 里主站四行应存在 1 处")
        check(head.count(ORIG_POST_BLOCK_2) == 1, "HEAD 里备用四行应存在 1 处")
        check(head.count(ORIG_TAIL_BLOCK) == 2, "HEAD 里尾段三行应存在 2 处")
        check(ORIG_POST_BLOCK_1 not in src and ORIG_POST_BLOCK_2 not in src,
              "当前版本仍残留原四行块")
        check(ORIG_TAIL_BLOCK not in src, "当前版本仍残留原三行尾段")
        check("DHLockJSONPostRequest" not in head, "HEAD 不应已有 DHLockJSONPostRequest")
    else:
        print("SKIP  git HEAD 不可用")

    print(f"[test_dhl_lock_heartbeat_helpers] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
