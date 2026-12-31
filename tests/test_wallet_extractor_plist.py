#!/usr/bin/env python3
"""test_wallet_extractor_plist.py — 第 67 轮：WalletKeychainExtractor.mm 三处 plist 头尾拼接收口对拍

第 67 轮把 src/permissions/WalletKeychainExtractor.mm 里 DisableOTA / DisableScreenTime /
PatchMobileGestalt 三处「同形 plist 头 `<dict>` + 各自 body + 同形尾 `</dict>\\n</plist>\\n`」
收口为：
  static std::string BuildPlistXml(const std::string& body)

做五件事：
  1. 断言 BuildPlistXml 形态（kHead 四段字面量 / kTail / `return std::string(kHead) + body + kTail;`），
     且不夹任何 IO（fopen/fwrite/ofstream）
  2. 断言三个调用点：DisableOTA（3 个 OTA key）/ DisableScreenTime（2 个 key）/
     PatchMobileGestalt（ArtworkDeviceProductDescription + `+ model +` 运行期拼接 + UpdateAllowed）
     均已改为 `return WritePlist(path, BuildPlistXml(...));`
  3. 反向断言：三个函数体内 <?xml version / <!DOCTYPE plist / <plist version= / </dict> / `std::string xml` 清零
  4. 计数与位置：<?xml version == 2（ExportKeychainToXML 1 + helper 1）、<!DOCTYPE plist == 1、
     <plist version= == 1、</dict> == 1、</plist> == 1、BuildPlistXml( == 4（1 定义 + 3 调用）、
     WritePlist(path, == 3、WritePlist( == 4（1 定义 + 3 调用）；
     WritePlist 定义 < BuildPlistXml < DisableOTA < DisableScreenTime < PatchMobileGestalt
  5. Linux 探针：抽 BuildPlistXml 原文 + main（空 body / OTA body / ScreenTime body /
     MobileGestalt body 含运行期 model / head 精确形态 / 多次调用纯函数性）

该文件为 Objective-C++（.mm）且依赖 sqlite3/CommonCrypto，Linux 上无法整体编译，
故主体为源码静态对拍 + 片段探针（helper 只用到 <string>）。

运行: python3 tests/test_wallet_extractor_plist.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/permissions/WalletKeychainExtractor.mm"
HEADER = ROOT / "include/permissions/WalletKeychainExtractor.h"
SCRATCH = ROOT / ".slb-scratch"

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
    text = re.sub(r"//[^\n]*", "", text)
    return text


def func_body(src, sig):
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
                return src[j:k + 1]
    return None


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


PROBE = r'''
static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}

int main(void) {
    const char* head =
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" "
        "\"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n"
        "<plist version=\"1.0\">\n<dict>\n";
    const char* tail = "</dict>\n</plist>\n";
    const std::string h(head);
    const std::string t(tail);

    // ---- 1. 空 body → 头 + 尾（body 段为空但头尾齐全）----
    {
        std::string r = BuildPlistXml("");
        chk(r == h + t, "空 body：应为 头 + 尾");
        chk(r.size() == h.size() + t.size(), "空 body：长度应为 头 + 尾");
    }

    // ---- 2. OTA body（3 个 key）----
    {
        std::string body =
            "  <key>com.apple.softwareupdateservicesd</key><true/>\n"
            "  <key>com.apple.mobile.softwareupdated</key><true/>\n"
            "  <key>com.apple.softwareupdate.autoinstall</key><true/>\n";
        std::string r = BuildPlistXml(body);
        chk(r == h + body + t, "OTA body 应原样插入头尾之间");
        chk(r.find("<key>com.apple.softwareupdateservicesd</key><true/>") != std::string::npos,
            "OTA key1 保留");
        chk(r.find("<key>com.apple.mobile.softwareupdated</key><true/>") != std::string::npos,
            "OTA key2 保留");
        chk(r.find("<key>com.apple.softwareupdate.autoinstall</key><true/>") != std::string::npos,
            "OTA key3 保留");
        chk(r.rfind(tail) == r.size() - t.size(), "OTA：应以 </dict>\\n</plist>\\n 结尾");
    }

    // ---- 3. ScreenTime body（2 个 key）----
    {
        std::string body =
            "  <key>ScreenTimeEnabled</key><false/>\n"
            "  <key>RestrictionsEnabled</key><false/>\n";
        std::string r = BuildPlistXml(body);
        chk(r == h + body + t, "ScreenTime body 应原样插入");
        chk(r.find("<key>ScreenTimeEnabled</key><false/>") != std::string::npos,
            "ScreenTimeEnabled 保留");
        chk(r.find("<key>RestrictionsEnabled</key><false/>") != std::string::npos,
            "RestrictionsEnabled 保留");
    }

    // ---- 4. MobileGestalt body（含运行期 model 拼接）----
    {
        std::string model = "iPhone15,2";
        std::string body =
            "  <key>ArtworkDeviceProductDescription</key><string>" + model + "</string>\n"
            "  <key>UpdateAllowed</key><false/>\n";
        std::string r = BuildPlistXml(body);
        chk(r == h + body + t, "MobileGestalt body 应原样插入");
        chk(r.find("<string>iPhone15,2</string>") != std::string::npos,
            "model 应出现在 <string>…</string> 内");
        chk(r.find("<key>UpdateAllowed</key><false/>") != std::string::npos,
            "UpdateAllowed 保留");
        // model 变化 → 输出随之变化
        std::string r2 = BuildPlistXml(
            "  <key>ArtworkDeviceProductDescription</key><string>" + std::string("iPad14,3") +
            "</string>\n  <key>UpdateAllowed</key><false/>\n");
        chk(r2.find("iPad14,3") != std::string::npos && r2.find("iPhone15,2") == std::string::npos,
            "换 model 后输出随之改变");
    }

    // ---- 5. head 精确形态 + body 紧跟 head ----
    {
        std::string r = BuildPlistXml("@BODY@");
        chk(r.compare(0, h.size(), h) == 0, "输出应以 <?xml …<dict>\\n 头开头");
        chk(r.find("@BODY@") == h.size(), "body 紧跟头之后");
        chk(r.size() == h.size() + 6 + t.size(), "@BODY@ 长度 6 对得上");
        chk(r.find("<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" ") != std::string::npos,
            "DOCTYPE 段完整（含末尾空格与引号）");
        chk(r.find("\"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n") != std::string::npos,
            "DTD URL 行完整");
    }

    // ---- 6. 多次调用互不影响（纯函数，无静态累加）----
    {
        std::string a = BuildPlistXml("<a/>");
        std::string b = BuildPlistXml("<b/>");
        std::string c = BuildPlistXml("<a/>");
        chk(a != b, "不同 body 输出不同");
        chk(a == c, "同 body 重复调用输出一致");
        chk(a == h + "<a/>" + t, "a 结果一致");
        chk(b == h + "<b/>" + t, "b 结果一致");
    }

    printf("wallet_extractor_plist_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8")
    code = strip_comments(src)

    # ---------- 0. 前提 ----------
    check(SRC.exists(), "WalletKeychainExtractor.mm 存在")
    check('#import "permissions/WalletKeychainExtractor.h"' in code,
          "仍 import permissions/WalletKeychainExtractor.h")
    check("namespace permissions {" in code, "仍 namespace permissions")
    check("} // namespace permissions" in src, "仍以 } // namespace permissions 收尾")
    check(HEADER.exists(), "WalletKeychainExtractor.h 存在")
    if HEADER.exists():
        hdr = HEADER.read_text(encoding="utf-8")
        check("BuildPlistXml" not in hdr, "BuildPlistXml 为文件内 static，不应进头文件")

    # ---------- 1. helper 形态 ----------
    # 注意：helper 内字面量含 "//Apple//" 与 "http://"，strip_comments 会把 // 之后当注释剥掉，
    # 故 helper 形态一律从原文 src 抽取。
    hb = func_body(src, "static std::string BuildPlistXml(const std::string& body)")
    check(hb is not None, "缺 BuildPlistXml（第 67 轮）")
    if hb:
        for lit in (
            '"<?xml version=\\"1.0\\" encoding=\\"UTF-8\\"?>\\n"',
            '"<!DOCTYPE plist PUBLIC \\"-//Apple//DTD PLIST 1.0//EN\\" "',
            '"\\"http://www.apple.com/DTDs/PropertyList-1.0.dtd\\">\\n"',
            '"<plist version=\\"1.0\\">\\n<dict>\\n"',
        ):
            check(lit in hb, f"BuildPlistXml 缺头字面量: {lit}")
        check("static const char kHead[] =" in hb, "BuildPlistXml 缺 kHead")
        check('static const char kTail[] = "</dict>\\n</plist>\\n";' in hb,
              "BuildPlistXml 缺 kTail = </dict>\\n</plist>\\n")
        check("return std::string(kHead) + body + kTail;" in hb,
              "BuildPlistXml 应 return std::string(kHead) + body + kTail;")
        check(hb.count("return ") == 1, "BuildPlistXml 应只有 1 个 return")
        for io in ("fopen", "fwrite", "fclose", "ofstream", "WritePlist"):
            check(io not in hb, f"BuildPlistXml 不应夹 IO: {io}")

    # ---------- 2. 三个调用点 ----------
    ota = func_body(code, "bool WalletKeychainExtractor::DisableOTA()")
    check(ota is not None, "DisableOTA 存在")
    if ota:
        check("return WritePlist(path, BuildPlistXml(" in ota,
              "DisableOTA 未改为 return WritePlist(path, BuildPlistXml(...))")
        check("));" in ota, "DisableOTA 缺调用收尾 ))")
        for k in ("com.apple.softwareupdateservicesd", "com.apple.mobile.softwareupdated",
                  "com.apple.softwareupdate.autoinstall"):
            check(f"<key>{k}</key><true/>" in ota, f"DisableOTA 缺 key {k}")
        check('"/private/var/db/com.apple.xpc.launchd/disabled.plist"' in ota,
              "DisableOTA 路径不应变")
        for gone in ("<?xml version", "<!DOCTYPE plist", "<plist version=", "</dict>",
                     "</plist>", "std::string xml"):
            check(gone not in ota, f"DisableOTA 仍残留旧代码: {gone}")

    st = func_body(code, "bool WalletKeychainExtractor::DisableScreenTime()")
    check(st is not None, "DisableScreenTime 存在")
    if st:
        check("return WritePlist(path, BuildPlistXml(" in st,
              "DisableScreenTime 未改为 return WritePlist(path, BuildPlistXml(...))")
        check("));" in st, "DisableScreenTime 缺调用收尾 ))")
        for k in ("ScreenTimeEnabled", "RestrictionsEnabled"):
            check(f"<key>{k}</key><false/>" in st, f"DisableScreenTime 缺 key {k}")
        check('"/var/mobile/Library/Preferences/com.apple.ScreenTimeAgent.plist"' in st,
              "DisableScreenTime 路径不应变")
        for gone in ("<?xml version", "<!DOCTYPE plist", "<plist version=", "</dict>",
                     "</plist>", "std::string xml"):
            check(gone not in st, f"DisableScreenTime 仍残留旧代码: {gone}")

    mg = func_body(code, "bool WalletKeychainExtractor::PatchMobileGestalt(const std::string& model)")
    check(mg is not None, "PatchMobileGestalt 存在")
    if mg:
        check("return WritePlist(path, BuildPlistXml(" in mg,
              "PatchMobileGestalt 未改为 return WritePlist(path, BuildPlistXml(...))")
        check("));" in mg, "PatchMobileGestalt 缺调用收尾 ))")
        check('"  <key>ArtworkDeviceProductDescription</key><string>" + model + "</string>\\n"'
              in mg.replace("\n", " ") or "+ model +" in mg,
              "PatchMobileGestalt 应保留 + model + 运行期拼接")
        check("+ model +" in mg, "PatchMobileGestalt 缺 + model +")
        check("<key>UpdateAllowed</key><false/>" in mg, "PatchMobileGestalt 缺 UpdateAllowed")
        check("com.apple.MobileGestalt.plist" in mg, "PatchMobileGestalt 路径不应变")
        for gone in ("<?xml version", "<!DOCTYPE plist", "<plist version=", "</dict>",
                     "</plist>", "std::string xml"):
            check(gone not in mg, f"PatchMobileGestalt 仍残留旧代码: {gone}")

    # ---------- 3. 计数 ----------
    check(code.count("<?xml version") == 2,
          f"<?xml version 计数应为 2（ExportKeychainToXML 1 + helper 1），实际 {code.count('<?xml version')}")
    if hb:
        check(hb.count("<?xml version") == 1, "helper 内 <?xml version 应恰好 1 处")
    check(code.count("<!DOCTYPE plist") == 1,
          f"<!DOCTYPE plist 计数应为 1（仅 helper），实际 {code.count('<!DOCTYPE plist')}")
    check(code.count("<plist version=") == 1,
          f"<plist version= 计数应为 1（仅 helper），实际 {code.count('<plist version=')}")
    check(code.count("</dict>") == 1,
          f"</dict> 计数应为 1（仅 helper），实际 {code.count('</dict>')}")
    check(code.count("</plist>") == 1,
          f"</plist> 计数应为 1（仅 helper），实际 {code.count('</plist>')}")
    check(code.count("BuildPlistXml(") == 4,
          f"BuildPlistXml( 计数应为 4（1 定义 + 3 调用），实际 {code.count('BuildPlistXml(')}")
    check(code.count("WritePlist(path,") == 3,
          f"WritePlist(path, 计数应为 3，实际 {code.count('WritePlist(path,')}")
    check(code.count("WritePlist(") == 4,
          f"WritePlist( 计数应为 4（1 定义 + 3 调用），实际 {code.count('WritePlist(')}")
    check("std::string xml = \"<?xml version" in code,
          "ExportKeychainToXML 的 xml 头（行 349）应保持不动")

    # ---------- 4. 位置序 ----------
    i_wp = src.find("bool WalletKeychainExtractor::WritePlist(")
    i_h = src.find("static std::string BuildPlistXml(")
    i_ota = src.find("bool WalletKeychainExtractor::DisableOTA()")
    i_st = src.find("bool WalletKeychainExtractor::DisableScreenTime()")
    i_mg = src.find("bool WalletKeychainExtractor::PatchMobileGestalt(")
    check(0 < i_wp < i_h < i_ota < i_st < i_mg,
          f"位置应为 WritePlist < BuildPlistXml < DisableOTA < DisableScreenTime < PatchMobileGestalt"
          f"（实际 {i_wp}/{i_h}/{i_ota}/{i_st}/{i_mg}）")

    # ---------- 5. Linux 探针 ----------
    # 同样从原文 src 抽（helper 含 "//" 字面量，code 已被 strip_comments 截断）
    helper_full = func_full(src, "static std::string BuildPlistXml(")
    if helper_full:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        probe = SCRATCH / "wallet_extractor_plist_probe.cpp"
        stub_part = PROBE.split("static int fails = 0;")[0]
        main_part = "static int fails = 0;" + PROBE.split("static int fails = 0;")[1]
        probe_src = (
            "#include <cstdint>\n#include <cstdio>\n#include <cstring>\n"
            "#include <cstddef>\n#include <string>\n\n"
            + stub_part + "\n\n" + helper_full + "\n\n" + main_part
        )
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "wallet_extractor_plist_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            "-o", str(exe), str(probe)],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译失败: {r.stderr[-600:]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode} out={rr.stdout[-400:]}")
            check("PROBE-FAIL" not in rr.stdout, f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check("wallet_extractor_plist_probe OK" in rr.stdout,
                  f"探针应以 OK 收尾（out={rr.stdout[-200:]}）")
    else:
        check(False, "探针前提不全（BuildPlistXml 全文抽不出）")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("\n".join("  - " + f for f in fails[:30]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
