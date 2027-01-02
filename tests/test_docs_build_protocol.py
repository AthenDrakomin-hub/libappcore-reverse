#!/usr/bin/env python3
"""test_docs_build_protocol.py — 第 19 轮：BUILD.md / PROTOCOL.md 与代码事实一致性对拍

对拍内容：
  1. BUILD.md §2.4 的 API 表 == server/appcore_server.py 的 @app.route 全部 20 条（method + path）
     且 admin_required 路由注明 admin、无装饰器路由认证列为「否」
  2. BUILD.md 旧口径清除（vpoker-inject-pack / --ip / --cmd / 6种框架级策略 /
     sock_port: 12-13 / time_waste: 14-15.1 / --verify）
  3. BUILD.md 表数（N张表）== server/database.py 的 CREATE TABLE 数
  4. BUILD.md 的 entitlements 表覆盖 entitlements.plist 全部 <key>
  5. BUILD.md 的 controller 用法：-H/--host + 13 个子命令（version/status/metadata/keychain/
     memo/sms/contacts/location/wallet/walletkc/filesystem/full/upload）
  6. PROTOCOL.md §1.3 命令表 == AcqViewCntrlr.mm 的 ServerIsCmdSupported NSSet（12 个）
  7. PROTOCOL.md §1.7 upload 命令类型 == kCollectors 5 项 + metadata/keychain/filesystem
  8. PROTOCOL.md §2.7 上传类型 == server/appcore_server.py 的 ALLOWED_UPLOAD_TYPES（17）
  9. PROTOCOL.md 钥匙串版本 V3/V9/V11 == include/acquisition/KeychainServer.h 枚举
 10. PROTOCOL.md status/version 返回文本与 AcqViewCntrlr.mm 的返回值一致

运行: python3 tests/test_docs_build_protocol.py
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


def read(p):
    return (ROOT / p).read_text(encoding="utf-8", errors="replace")


def section(text, start_marker, end_marker=None):
    i = text.index(start_marker)
    j = text.index(end_marker, i) if end_marker else len(text)
    return text[i:j]


def main():
    build = read("BUILD.md")
    proto = read("PROTOCOL.md")
    srv = read("server/appcore_server.py")
    dbpy = read("server/database.py")
    acq = read("src/server/AcqViewCntrlr.mm")
    kch = read("include/acquisition/KeychainServer.h")
    ents = read("entitlements.plist")

    # ---- 1. BUILD.md API 表 vs @app.route ----
    routes = []
    lines = srv.splitlines()
    for i, l in enumerate(lines):
        m = re.match(r'@app\.route\("([^"]+)",\s*methods=\[([^\]]+)\]', l)
        if not m:
            continue
        path = m.group(1)
        method = m.group(2).strip().strip('"')
        dec = ""
        for j in range(i + 1, min(i + 4, len(lines))):
            s = lines[j].strip()
            if s.startswith("@"):
                dec = s
            else:
                break
        routes.append((method, path, dec))
    check(len(routes) == 20, f"appcore_server.py 应有 20 个 /api 或 /upload 路由，实际 {len(routes)}")

    rows = {}
    for m in re.finditer(r"^\|\s*`(/[^`]*)`\s*\|\s*(GET|POST)\s*\|\s*([^|]+?)\s*\|\s*(.*?)\s*\|$", build, re.M):
        path, method, auth, desc = m.group(1), m.group(2), m.group(3), m.group(4)
        rows[(method, path)] = (auth, desc)
    check(len(rows) == 20, f"BUILD.md API 表应 20 行，实际 {len(rows)}")

    route_keys = set((m, p) for m, p, _ in routes)
    check(set(rows.keys()) == route_keys,
          f"BUILD.md API 表与代码路由不一致: 表多 {set(rows) - route_keys} / 表缺 {route_keys - set(rows)}")

    for method, path, dec in routes:
        if (method, path) not in rows:
            continue
        auth, desc = rows[(method, path)]
        if "admin_required" in dec:
            check(auth == "是" and "admin" in desc,
                  f"BUILD.md {method} {path} 是 admin_required，应标「是」+说明含 admin，实际 认证={auth} 说明={desc}")
        elif "login_required" in dec:
            check(auth == "是", f"BUILD.md {method} {path} 是 login_required，认证列应为「是」，实际 {auth}")
        else:
            check(auth == "否", f"BUILD.md {method} {path} 无认证装饰器，认证列应为「否」，实际 {auth}")

    # ---- 2. BUILD.md 旧口径清除 ----
    for bad in ("vpoker-inject-pack", "--ip ", "--cmd ", "--verify", "6种框架级策略",
                "sock_port: 12-13", "time_waste: 14-15.1", "MacDirtyCow", "Fugu15"):
        check(bad not in build, f"BUILD.md 仍含旧口径: {bad}")
    check("15 种" in build, "BUILD.md 未写 15 种策略")
    check("15.0" in build and "26.0.99" in build, "BUILD.md 缺 15.0–26.0.99 区间")
    check("scripts/inject_dylib.py" in build, "BUILD.md 未指向 scripts/inject_dylib.py")
    check("-H" in build and "--host" in build, "BUILD.md 的 controller 用法缺 -H/--host")

    # ---- 3. 表数 ----
    n_tables = len(re.findall(r"CREATE TABLE IF NOT EXISTS", dbpy))
    mt = re.search(r"\((\d+)张表\)", build)
    check(mt is not None, "BUILD.md 缺 (N张表)")
    if mt:
        check(int(mt.group(1)) == n_tables,
              f"BUILD.md 表数 {mt.group(1)} != database.py CREATE TABLE 数 {n_tables}")
    check(n_tables == 9, f"database.py CREATE TABLE 应 9 张，实际 {n_tables}")

    # ---- 4. entitlements 表覆盖 plist 全 key ----
    ent_keys = set(re.findall(r"<key>([^<]+)</key>", ents))
    check(len(ent_keys) == 13, f"entitlements.plist 应 13 个 key，实际 {len(ent_keys)}")
    ent_table = section(build, "**entitlements.plist 必需权限：**", "使用项目模板：")
    table_keys = set(re.findall(r"^\|\s*`([^`]+)`\s*\|", ent_table, re.M))
    missing = ent_keys - table_keys
    check(not missing, f"BUILD.md entitlements 表缺 key: {sorted(missing)}")
    extra = table_keys - ent_keys
    check(not extra, f"BUILD.md entitlements 表有 plist 里没有的 key: {sorted(extra)}")

    # ---- 5. controller 子命令 ----
    for sub in ("version", "status", "metadata", "keychain", "memo", "sms", "contacts",
                "location", "wallet", "walletkc", "filesystem", "full", "upload"):
        check(f"-p 1337 {sub}" in build, f"BUILD.md 未给 controller 子命令示例: {sub}")
    ctrl = read("controller/appcore_controller.py")
    adds = re.findall(r"subparsers\.add_parser\(\"(\w+)\"", ctrl)
    check(len(adds) == 13, f"controller 应有 13 个子命令，实际 {len(adds)}: {adds}")
    for sub in adds:
        check(f"-p 1337 {sub}" in build, f"BUILD.md 缺 controller 子命令 {sub} 的示例")

    # ---- 6. PROTOCOL.md §1.3 命令表 vs ServerIsCmdSupported NSSet ----
    m = re.search(r"ServerIsCmdSupported.*?NSSet\* supported = \[NSSet setWithArray:@\[(.*?)\]\]", acq, re.S)
    check(m is not None, "AcqViewCntrlr.mm 找不到 ServerIsCmdSupported 的 NSSet")
    cmd_set = re.findall(r'@"([^"]+)"', m.group(1)) if m else []
    check(len(cmd_set) == 12, f"ServerIsCmdSupported 应 12 个命令，实际 {len(cmd_set)}")
    cmd_sec = section(proto, "### 1.3 支持的命令", "### 1.4 数据传输")
    doc_cmds = re.findall(r"^\|\s*`(\w+)`\s*\|", cmd_sec, re.M)
    check(len(doc_cmds) == 12, f"PROTOCOL §1.3 命令表应 12 行，实际 {len(doc_cmds)}")
    check(set(doc_cmds) == set(cmd_set),
          f"PROTOCOL §1.3 与代码命令集不一致: 文档多 {set(doc_cmds) - set(cmd_set)} / 缺 {set(cmd_set) - set(doc_cmds)}")
    check("walletkc" in doc_cmds, "PROTOCOL §1.3 缺 walletkc")

    # ---- 7. PROTOCOL §1.7 upload 类型 == kCollectors + metadata/keychain/filesystem ----
    mk = re.search(r"kCollectors\[\] = \{(.*?)\};", acq, re.S)
    check(mk is not None, "AcqViewCntrlr.mm 找不到 kCollectors")
    collectors = re.findall(r'\{"([^"]+)"', mk.group(1)) if mk else []
    check(collectors == ["memo", "sms", "contacts", "location", "wallet"],
          f"kCollectors 异常: {collectors}")
    up_sec = section(proto, "### 1.7 upload 命令细节", "## 二、远程上传协议")
    doc_up = re.findall(r"^- `(\w+)`", up_sec, re.M)
    check(set(doc_up) == set(collectors) | {"metadata", "keychain", "filesystem"},
          f"PROTOCOL §1.7 上传类型与代码不一致: {set(doc_up)}")
    check("thumbnail" not in doc_up, "PROTOCOL §1.7 不应把 thumbnail 列进本地 upload 类型")

    # ---- 8. PROTOCOL §2.7 == ALLOWED_UPLOAD_TYPES ----
    ma = re.search(r"ALLOWED_UPLOAD_TYPES\s*=\s*\{(.*?)\}", srv, re.S)
    check(ma is not None, "appcore_server.py 找不到 ALLOWED_UPLOAD_TYPES")
    allowed = set(re.findall(r'"([^"]+)"', ma.group(1))) if ma else set()
    check(len(allowed) == 17, f"ALLOWED_UPLOAD_TYPES 应 17 个，实际 {len(allowed)}")
    p27 = proto.split("### 2.7 上传类型完整列表")[1]
    doc_types = re.findall(r"^\|\s*`([^`]+)`\s*\|", p27, re.M)
    check(len(doc_types) == 17, f"PROTOCOL §2.7 表应 17 行，实际 {len(doc_types)}")
    check(set(doc_types) == allowed,
          f"PROTOCOL §2.7 与白名单不一致: 文档多 {set(doc_types) - allowed} / 缺 {allowed - set(doc_types)}")

    # ---- 9. 钥匙串版本 V3/V9/V11 ----
    for v in ("kKeychainV3", "kKeychainV9", "kKeychainV11"):
        check(v in kch, f"KeychainServer.h 缺枚举 {v}")
    check("V3/V9/V11" in proto, "PROTOCOL 未写钥匙串三版本 V3/V9/V11")
    check("kKeychainV3 = 3" in kch and "kKeychainV9 = 9" in kch and "kKeychainV11 = 11" in kch,
          "KeychainServer.h 枚举值异常")

    # ---- 10. status / version 返回文本 ----
    check('@"exploited" : @"not_exploited"' in acq, "AcqViewCntrlr.mm 的 ServerGetDeviceStatus 返回值变了")
    check("`exploited`" in proto and "`not_exploited`" in proto,
          "PROTOCOL 未写 status 返回值为 exploited / not_exploited")
    mv = re.search(r'ServerGetAgentVersion\s*\{\s*return @"([^"]+)"', acq)
    check(mv is not None, "AcqViewCntrlr.mm 找不到 ServerGetAgentVersion 返回值")
    if mv:
        check(mv.group(1) in proto, f"PROTOCOL 未写 Agent 版本 {mv.group(1)}")

    print(f"[test_docs_build_protocol] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
