#!/usr/bin/env python3
"""test_metadataserver_helpers.py — 第 95 轮：MetadataServer.m 两处收口对拍

第 95 轮在 src/acquisition/MetadataServer.m 做两处等价收口：

A) GetSerialNumber / GetUDID 两方法体内逐字相同的返回体：
       return [[[UIDevice currentDevice] identifierForVendor] UUIDString];
   → 文件内 static 函数（置于 `#import <arpa/inet.h>` 之后、`@implementation IOSDeviceInfo` 之前）：
       static NSString* MetaDeviceVendorUUID(void) {
           return [[[UIDevice currentDevice] identifierForVendor] UUIDString];
       }
   两处改为 `    return MetaDeviceVendorUUID();`。

B) collectThumbnails: 内 4 项扩展名判定链：
       if ([ext isEqualToString:@"jpg"] || [ext isEqualToString:@"jpeg"] ||
           [ext isEqualToString:@"png"] || [ext isEqualToString:@"heic"]) {
   → 文件内 static 函数（紧跟 MetaDeviceVendorUUID 之后）：
       static BOOL MetaIsImageExt(NSString* ext) {
           return [@[@"jpg", @"jpeg", @"png", @"heic"] containsObject:ext];
       }
   调用点改为 `        if (MetaIsImageExt(ext)) {`。
   （调用点外 `NSString* ext = [[file pathExtension] lowercaseString];` 已小写化，
     NSString isEqualToString 与 NSArray containsObject: 对 NSString 元素判定等价。）

做七件事：
  1. 两个 helper 形态断言（签名 / 体内 1 行 / file-local static）
  2. 位置序：`#import <arpa/inet.h>` < MetaDeviceVendorUUID < MetaIsImageExt
     < `@implementation IOSDeviceInfo` < GetSerialNumber < GetUDID
     < `@implementation MetadataServer` < `@implementation ThumbCollector` < collectThumbnails:
  3. 两处同体调用点（缩进 4 整行，恰 2 处，各在 GetSerialNumber / GetUDID 体内 1 处）与
     扩展名调用点（缩进 8 整行，恰 1 处，collectThumbnails: 体内），旧形态清零，
     保留 `NSString* ext = [[file pathExtension] lowercaseString];` / `[thumbs addObject:...]`
  4. 60 项计数对拍（剥注释，基线 014c764 与当前双对拍）
  5. 文本重建等价（删两个 helper 注释+定义 + 复原 2 处 return 与 2 行 if 链后 == 基线全文）
  6. git 基线 014c764（第 94 轮）对拍 + 行数 170 → 179
  7. Linux g++ 探针：抽两个 helper 原文映射成 C++（`NSString*`→`std::string` / `const char*`，
     `UIDevice` 返回体 → `VendorUUID()` stub，`containsObject:` → `ContainsExt` stub），
     真编译真跑：
       - MetaDeviceVendorUUID：两次调用值一致、非空、与基线参考实现逐字一致
       - MetaIsImageExt：4 项扩展名（jpg / jpeg / png / heic）为 true，
         大写 `JPG` / 其它 gif / webp / bmp / 空串等为 false
       - 15 个文件名经 ExtOf（小写化扩展名）后，helper 版过滤与基线 4 连 isEqualToString
         参考实现逐项对拍（逐名一致 + 收集列表逐字相等）

该文件依赖 UIKit / Foundation / ObjC 运行时，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_metadataserver_helpers.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/acquisition/MetadataServer.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "014c764"  # 第 94 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_VENDOR = "static NSString* MetaDeviceVendorUUID(void) {"
SIG_EXT = "static BOOL MetaIsImageExt(NSString* ext) {"
SIG_IMPORT = "#import <arpa/inet.h>"
SIG_IOS = "@implementation IOSDeviceInfo"
SIG_SERIAL = "+ (NSString*)GetSerialNumber {"
SIG_UDID = "+ (NSString*)GetUDID {"
SIG_META = "@implementation MetadataServer"
SIG_THUMB = "@implementation ThumbCollector"
SIG_COLLECT = "- (NSArray*)collectThumbnails:(NSString*)directory {"

VENDOR_SIG = "static NSString* MetaDeviceVendorUUID(void) {"
VENDOR_BODY = ["return [[[UIDevice currentDevice] identifierForVendor] UUIDString];"]
EXT_SIG = "static BOOL MetaIsImageExt(NSString* ext) {"
EXT_BODY = ['return [@[@"jpg", @"jpeg", @"png", @"heic"] containsObject:ext];']

CALL_VENDOR = "    return MetaDeviceVendorUUID();"
OLD_RET = "    return [[[UIDevice currentDevice] identifierForVendor] UUIDString];"
CALL_EXT = "        if (MetaIsImageExt(ext)) {"
OLD_EXT_1 = '        if ([ext isEqualToString:@"jpg"] || [ext isEqualToString:@"jpeg"] ||'
OLD_EXT_2 = '            [ext isEqualToString:@"png"] || [ext isEqualToString:@"heic"]) {'

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("return [[[UIDevice currentDevice] identifierForVendor] UUIDString];", 2, 1),
    ("return MetaDeviceVendorUUID();", 0, 2),
    ("MetaDeviceVendorUUID", 0, 3),
    ("MetaIsImageExt", 0, 2),
    ("static NSString* MetaDeviceVendorUUID(void) {", 0, 1),
    ("static BOOL MetaIsImageExt(NSString* ext) {", 0, 1),
    ("static NSString* ", 0, 1),
    ("static BOOL ", 0, 1),
    ('[ext isEqualToString:@"jpg"]', 1, 0),
    ("[ext isEqualToString:", 4, 0),
    ("isEqualToString", 4, 0),
    ("containsObject:", 0, 1),
    ('@[@"jpg", @"jpeg", @"png", @"heic"]', 0, 1),
    ("identifierForVendor", 2, 1),
    ("UUIDString", 2, 1),
    ("@implementation", 3, 3),
    ("@end", 3, 3),
    ("+ (NSString*)GetSerialNumber", 1, 1),
    ("+ (NSString*)GetUDID", 1, 1),
    ("GetSerialNumber", 2, 2),
    ("GetUDID", 2, 2),
    ("if (MetaIsImageExt(ext)) {", 0, 1),
    ('if ([ext isEqualToString:@"jpg"] || [ext isEqualToString:@"jpeg"] ||', 1, 0),
    ('[ext isEqualToString:@"png"] || [ext isEqualToString:@"heic"]) {', 1, 0),
    ("NSString* ext = [[file pathExtension] lowercaseString];", 1, 1),
    ("[thumbs addObject:[directory stringByAppendingPathComponent:file]];", 1, 1),
    ("return thumbs;", 1, 1),
    ("contentsOfDirectoryAtPath:directory error:nil", 1, 1),
    ("NSMutableArray* thumbs = [NSMutableArray array];", 1, 1),
    ("NSArray* files = [fm contentsOfDirectoryAtPath:directory error:nil];", 1, 1),
    ("for (NSString* file in files) {", 1, 1),
    ("@implementation IOSDeviceInfo", 1, 1),
    ("@implementation MetadataServer", 1, 1),
    ("@implementation ThumbCollector", 1, 1),
    ("GetDeviceName", 2, 2),
    ("GetDeviceType", 2, 2),
    ("GetIOSVersion", 3, 3),
    ("IsLockscreenOn", 1, 1),
    ("AAFrameworkGetKey:", 1, 1),
    ("IsSupported", 1, 1),
    ("OnNewSession:", 1, 1),
    ("CollectMetadata", 2, 2),
    ("startCollection", 1, 1),
    ("collectThumbnails:", 1, 1),
    ("UIDevice currentDevice", 10, 9),
    ("NSFileManager", 3, 3),
    ("NSLog(", 3, 3),
    ("return NO;", 1, 1),
    ("return nil;", 1, 1),
    ("network[@(ifa->ifa_name)]", 1, 1),
    ('@"udid"', 1, 1),
    ('@"serial_number"', 1, 1),
    ("NSJSONSerialization", 1, 1),
    ("send(client_fd", 1, 1),
    ("ifaddrs", 5, 5),
    ("getifaddrs", 1, 1),
    ("freeifaddrs", 1, 1),
    ("+ (BOOL)IsSupported", 1, 1),
    ("return major >= 12 && major <= 16;", 1, 1),
    ("[[UIDevice currentDevice] setBatteryMonitoringEnabled:YES];", 1, 1),
    ('@"battery_level"', 1, 1),
    ('@"network"', 1, 1),
]


def map_vendor_to_cpp(helper_src):
    """把 MetaDeviceVendorUUID 原文映射成 C++：返回体 → VendorUUID() stub 调用。"""
    b = helper_src
    b = b.replace("static NSString* MetaDeviceVendorUUID(void) {",
                  "static std::string MetaDeviceVendorUUID(void) {")
    b = b.replace("return [[[UIDevice currentDevice] identifierForVendor] UUIDString];",
                  "return VendorUUID();")
    for bad in ("UIDevice", "NSString", "identifierForVendor", "UUIDString"):
        assert bad not in b, f"helper 映射残留: {bad}"
    return b


def map_ext_to_cpp(helper_src):
    """把 MetaIsImageExt 原文映射成 C++：containsObject: → ContainsExt stub 调用。"""
    b = helper_src
    b = b.replace("static BOOL MetaIsImageExt(NSString* ext) {",
                  "static bool MetaIsImageExt(const char* ext) {")
    b = b.replace('return [@[@"jpg", @"jpeg", @"png", @"heic"] containsObject:ext];',
                  "return ContainsExt(ext);")
    for bad in ("NSString", "containsObject:", "@[", "@\"jpg\""):
        assert bad not in b, f"helper 映射残留: {bad}"
    return b


def build_probe(vendor_src, ext_src):
    v = map_vendor_to_cpp(vendor_src)
    e = map_ext_to_cpp(ext_src)
    return r'''#include <cstdio>
#include <string>

// ---- 基线 stub：UIDevice identifierForVendor → 固定 UUID 串 ----
static std::string VendorUUID() {
    return "00008110-0017A2B3C4D5E6FC";
}

// ---- 基线 stub：NSString 数组 @"jpg"/@"jpeg"/@"png"/@"heic" 的 containsObject: ----
static bool ContainsExt(const char* ext) {
    const char* exts[] = {"jpg", "jpeg", "png", "heic", nullptr};
    for (int i = 0; exts[i]; i++) {
        if (std::string(ext) == exts[i]) return true;
    }
    return false;
}

''' + v + r'''

''' + e + r'''

// ---- 基线逐字语义参考实现（收口前的原形态）----
static std::string VendorUUIDRef() {
    return VendorUUID();  // [[[UIDevice currentDevice] identifierForVendor] UUIDString]
}
static bool IsImageExtRef(const char* ext) {
    std::string s(ext);
    return s == "jpg" || s == "jpeg" || s == "png" || s == "heic";
}

// [[file pathExtension] lowercaseString] 的等价
static std::string Lower(std::string s) {
    for (size_t i = 0; i < s.size(); i++) {
        if (s[i] >= 'A' && s[i] <= 'Z') s[i] = (char)(s[i] - 'A' + 'a');
    }
    return s;
}
static std::string ExtOf(const std::string& name) {
    size_t p = name.rfind('.');
    if (p == std::string::npos) return "";
    return Lower(name.substr(p + 1));
}

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    // ---- 1. MetaDeviceVendorUUID：两次调用一致 / 非空 / 与基线参考一致 ----
    std::string u1 = MetaDeviceVendorUUID();
    std::string u2 = MetaDeviceVendorUUID();
    chk(!u1.empty(), "VendorUUID 非空");
    chk(u1 == u2, "VendorUUID 两次调用一致");
    chk(u1 == VendorUUIDRef(), "VendorUUID 与基线返回体一致");

    // ---- 2. MetaIsImageExt：4 项扩展名 true，其余 false ----
    chk(MetaIsImageExt("jpg") == true, "jpg 应 true");
    chk(MetaIsImageExt("jpeg") == true, "jpeg 应 true");
    chk(MetaIsImageExt("png") == true, "png 应 true");
    chk(MetaIsImageExt("heic") == true, "heic 应 true");
    chk(MetaIsImageExt("JPG") == false, "大写 JPG 应 false（调用点先 lowercaseString）");
    chk(MetaIsImageExt("gif") == false, "gif 应 false");
    chk(MetaIsImageExt("webp") == false, "webp 应 false");
    chk(MetaIsImageExt("bmp") == false, "bmp 应 false");
    chk(MetaIsImageExt("jpe") == false, "jpe 应 false");
    chk(MetaIsImageExt("") == false, "空串应 false");
    chk(MetaIsImageExt("jp") == false, "jp 应 false");
    chk(MetaIsImageExt("jpgx") == false, "jpgx 应 false");

    // ---- 3. 15 个文件名：helper 版过滤 vs 基线 4 连 isEqualToString ----
    const char* names[] = {
        "IMG_0001.JPG", "a.jpg", "b.jpeg", "c.png", "d.heic",
        "e.gif", "f.webp", "g.PNG", "h.bmp", "i",
        "j.jpe", "k.heic.jpg", "l.MOV", "m.JPG.bak", "n.HEIC",
    };
    int n = (int)(sizeof(names) / sizeof(names[0]));
    std::string listNew;
    std::string listRef;
    for (int i = 0; i < n; i++) {
        std::string ext = ExtOf(names[i]);
        bool a = MetaIsImageExt(ext.c_str());
        bool b = IsImageExtRef(ext.c_str());
        if (a != b) { fails++; printf("FAIL ext[%s] new=%d ref=%d\n", names[i], (int)a, (int)b); }
        if (a) { listNew += names[i]; listNew += ";"; }
        if (b) { listRef += names[i]; listRef += ";"; }
    }
    chk(listNew == listRef, "15 个文件名过滤列表逐字一致");
    chk(listNew == "IMG_0001.JPG;a.jpg;b.jpeg;c.png;d.heic;g.PNG;k.heic.jpg;n.HEIC;",
        "过滤列表应为 8 个图片文件（含 k.heic.jpg）");
    chk(ExtOf("IMG_0001.JPG") == "jpg" && ExtOf("d.heic") == "heic",
        "ExtOf 应小写化扩展名");
    chk(ExtOf("i") == "", "无扩展名文件 ExtOf 应返回空串");

    if (fails == 0) printf("metadataserver_helpers_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/acquisition/MetadataServer.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. 两个 helper 形态 ----
    h1 = func_full(src, SIG_VENDOR)
    h2 = func_full(src, SIG_EXT)
    check(h1 is not None, "找不到 MetaDeviceVendorUUID 定义")
    check(h2 is not None, "找不到 MetaIsImageExt 定义")
    check(ssrc.count("static NSString* MetaDeviceVendorUUID(") == 1,
          f"MetaDeviceVendorUUID 定义应恰 1 处，实际 {ssrc.count('static NSString* MetaDeviceVendorUUID(')}")
    check(ssrc.count("static BOOL MetaIsImageExt(") == 1,
          f"MetaIsImageExt 定义应恰 1 处，实际 {ssrc.count('static BOOL MetaIsImageExt(')}")
    if h1:
        b1 = body_of(src, SIG_VENDOR)
        check(norm_lines(b1) == VENDOR_BODY, f"MetaDeviceVendorUUID 体内行不符: {norm_lines(b1)}")
        check(VENDOR_SIG in h1, "MetaDeviceVendorUUID 签名应为 static NSString* MetaDeviceVendorUUID(void)")
        check("static" in h1.split("(")[0], "MetaDeviceVendorUUID 应是 file-local static")
    if h2:
        b2 = body_of(src, SIG_EXT)
        check(norm_lines(b2) == EXT_BODY, f"MetaIsImageExt 体内行不符: {norm_lines(b2)}")
        check(EXT_SIG in h2, "MetaIsImageExt 签名应为 static BOOL MetaIsImageExt(NSString* ext)")
        check("static" in h2.split("(")[0], "MetaIsImageExt 应是 file-local static")

    # ---- 2. 位置序 ----
    i_imp = src.find(SIG_IMPORT)
    i_v = src.find(SIG_VENDOR)
    i_e = src.find(SIG_EXT)
    i_ios = src.find(SIG_IOS)
    i_ser = src.find(SIG_SERIAL)
    i_udid = src.find(SIG_UDID)
    i_meta = src.find(SIG_META)
    i_thumb = src.find(SIG_THUMB)
    i_col = src.find(SIG_COLLECT)
    check(0 <= i_imp < i_v < i_e < i_ios < i_ser < i_udid < i_meta < i_thumb < i_col,
          "位置序应为 #import <arpa/inet.h> < MetaDeviceVendorUUID < MetaIsImageExt "
          "< @implementation IOSDeviceInfo < GetSerialNumber < GetUDID "
          "< @implementation MetadataServer < @implementation ThumbCollector < collectThumbnails: "
          f"({i_imp}/{i_v}/{i_e}/{i_ios}/{i_ser}/{i_udid}/{i_meta}/{i_thumb}/{i_col})")

    # ---- 3. 调用点 ----
    lines = src.splitlines()
    occ_v = [l for l in lines if l == CALL_VENDOR]
    check(len(occ_v) == 2, f"MetaDeviceVendorUUID 调用行（缩进 4）应恰 2 处，实际 {len(occ_v)}")
    check(src.count(OLD_RET) == 1, f"旧 identifierForVendor 返回体应仅剩 helper 内 1 处，实际 {src.count(OLD_RET)}")

    sb = body_of(src, SIG_SERIAL)
    ub = body_of(src, SIG_UDID)
    cb = body_of(src, SIG_COLLECT)
    for name, body in (("GetSerialNumber", sb), ("GetUDID", ub)):
        check(body is not None, f"找不到 {name} 函数体")
        if body is not None:
            check(body.count(CALL_VENDOR) == 1, f"{name} 体内应有 1 处 MetaDeviceVendorUUID 调用")
            check(OLD_RET not in body, f"{name} 体内旧返回体未清零")
    if cb is not None:
        check(cb.count(CALL_EXT) == 1, "collectThumbnails: 体内应有 1 处 MetaIsImageExt 调用")
        check("[ext isEqualToString:" not in cb, "collectThumbnails: 体内旧扩展名链未清零")
        check("NSString* ext = [[file pathExtension] lowercaseString];" in cb,
              "collectThumbnails: 应保留 ext 小写化")
        check("[thumbs addObject:[directory stringByAppendingPathComponent:file]];" in cb,
              "collectThumbnails: 应保留 addObject 行")
        check("return thumbs;" in cb, "collectThumbnails: 应保留 return thumbs;")

    # 其余未动面
    check("network[@(ifa->ifa_name)] = ip;" in src, "网络信息 ifaddrs 循环应保留")
    check("if (getifaddrs(&interfaces) == 0) {" in src, "getifaddrs 判定应保留")
    check("freeifaddrs(interfaces);" in src, "freeifaddrs 应保留")
    check("return major >= 12 && major <= 16;" in src, "IsSupported 版本区间应保留")
    check('@"serial_number"' in src and '@"udid"' in src, "元数据键 serial_number / udid 应保留")
    check('@"battery_level"' in src and '@"network"' in src, "电池 / 网络键应保留")
    check("NSJSONSerialization" in src, "JSON 序列化应保留")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h1 is not None and h2 is not None:
        hdr_start = src.find("// 第 95 轮：GetSerialNumber")
        check(hdr_start > 0, "找不到 helper 头部注释块")
        if hdr_start > 0:
            i_h1 = src.find(SIG_VENDOR)
            i_h2 = src.find(SIG_EXT)
            h_end = i_h2 + len(h2)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接两个换行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_VENDOR) == 0, "重建后仍含 MetaDeviceVendorUUID 定义")
            check(rebuilt.count(SIG_EXT) == 0, "重建后仍含 MetaIsImageExt 定义")
            check(rebuilt.count(CALL_VENDOR) == 2,
                  f"重建时 MetaDeviceVendorUUID 调用行应 2 处，实际 {rebuilt.count(CALL_VENDOR)}")
            rebuilt = rebuilt.replace(CALL_VENDOR, OLD_RET)
            check(rebuilt.count(CALL_EXT) == 1,
                  f"重建时 MetaIsImageExt 调用行应 1 处，实际 {rebuilt.count(CALL_EXT)}")
            rebuilt = rebuilt.replace(CALL_EXT, OLD_EXT_1 + "\n" + OLD_EXT_2, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与 3 处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_VENDOR) == 0 and base.count(SIG_EXT) == 0,
              "基线不应已有 MetaDeviceVendorUUID / MetaIsImageExt")
        check(base.count(OLD_RET) == 2, "基线应恰有 2 处 identifierForVendor 返回体")
        check(base.count("[ext isEqualToString:") == 4, "基线应恰有 4 处 [ext isEqualToString:")
        check(len(base.splitlines()) == 170, f"基线行数应 170，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 179, f"当前行数应 179，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h1 and h2:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "metadataserver_helpers_probe.cpp"
        probe_bin = SCRATCH / "metadataserver_helpers_probe"
        probe_cpp.write_text(build_probe(h1, h2), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            out = rr.stdout
            check(rr.returncode == 0 and "metadataserver_helpers_probe OK" in out,
                  f"探针运行失败: rc={rr.returncode} out={out[:300]} err={rr.stderr[:200]}")
            check("FAIL" not in out, f"探针存在失败断言:\n{out[:400]}")

    print(f"[test_metadataserver_helpers] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
