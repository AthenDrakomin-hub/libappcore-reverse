#!/usr/bin/env python3
"""test_version_coverage.py — 第 12 轮：iOS 15.0-26.0.99 版本覆盖对拍测试

做三件事：
  1. 解析 src/kernel/VersionSupport.cpp 的 4 张表（flavor 区间 / 机型 / build / catalog）
  2. 与样本侧 src/sample/UIOpserSvc.m（Legacy1516Selector 复刻）逐项对拍
  3. 用 g++ 编译 tests/version_support_test.cpp 并运行，确认 iOS 26 判定逻辑正确

运行: python3 tests/test_version_coverage.py
产物落 .slb-scratch/（不污染仓库）
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/kernel/VersionSupport.cpp"
OBJC = ROOT / "src/sample/UIOpserSvc.m"
TEST_CPP = ROOT / "tests/version_support_test.cpp"
SCRATCH = ROOT / ".slb-scratch"

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


# ----------------------------------------------------------------------------
# 1. 解析 C++ 表
# ----------------------------------------------------------------------------

def parse_cpp(cpp_text):
    out = {}

    # kFlavorRanges
    m = re.search(r"kFlavorRanges\[\]\s*=\s*\{(.*?)\n\};", cpp_text, re.S)
    out["ranges"] = dict(re.findall(r'\{"([^"]+)",\s*"([^"]+)"\}', m.group(1)))

    # kSupportedDevices
    m = re.search(r"kSupportedDevices\[\]\s*=\s*\{(.*?)\n\};", cpp_text, re.S)
    out["devices"] = re.findall(r'"([^"]+)"', m.group(1))

    # kBuildTable
    m = re.search(r"kBuildTable\[\]\s*=\s*\{(.*?)\n\};", cpp_text, re.S)
    builds = {}
    for ver, body in re.findall(r'\{"(\d+\.\d+(?:\.\d+)?)",\s*\{([^}]*)\}\}', m.group(1)):
        builds[ver] = re.findall(r'"([^"]+)"', body)
    out["builds"] = builds

    # kCatalog
    m = re.search(r"kCatalog\[\]\s*=\s*\{(.*?)\n\};", cpp_text, re.S)
    out["catalog"] = re.findall(r'\{"([^"]+)",\s*(\d+),\s*(\d+)\}', m.group(1))
    return out


# ----------------------------------------------------------------------------
# 2. 解析 ObjC 表（样本侧复刻）
# ----------------------------------------------------------------------------

def parse_objc(objc_text):
    out = {}

    m = re.search(r"DPSupportedRanges \{\s*return @\{(.*?)\n    \};", objc_text, re.S)
    out["ranges"] = dict(re.findall(r'@"([^"]+)":\s*@"([^"]+)"', m.group(1)))

    m = re.search(r"DPSupportedDevices \{\s*return @\[(.*?)\];", objc_text, re.S)
    out["devices"] = re.findall(r'@"([^"]+)"', m.group(1))

    m = re.search(r'LKBuildTable\(void\) \{.*?t = @\{(.*?)\n        \};', objc_text, re.S)
    builds = {}
    for ver, body in re.findall(r'@"(\d+\.\d+(?:\.\d+)?)":\s*@\[([^\]]*)\]', m.group(1)):
        builds[ver] = re.findall(r'@"([^"]+)"', body)
    out["builds"] = builds

    # catalog: cN.flavorName = @"xxx"; ... priority = N;
    cat = []
    for flavor, prio in re.findall(r'c\d+\.flavorName = @"([^"]+)".*?priority = (\d+)', objc_text, re.S):
        cat.append((flavor, prio))
    out["catalog"] = cat
    return out


def main():
    cpp = parse_cpp(CPP.read_text(encoding="utf-8"))
    objc = parse_objc(OBJC.read_text(encoding="utf-8"))

    # ---- 表一致性 ----
    check(cpp["ranges"] == objc["ranges"],
          f"flavor 区间表不一致: cpp={cpp['ranges']} objc={objc['ranges']}")
    check(len(cpp["ranges"]) == 8, f"flavor 区间应为 8 项，实际 {len(cpp['ranges'])}")
    check(cpp["ranges"].get("xpf") == "15.0-26.0.x", "xpf 区间必须为 15.0-26.0.x")
    check(cpp["ranges"].get("momentarius") == "15.0-26.0.x", "momentarius 区间必须为 15.0-26.0.x")

    check(cpp["devices"] == objc["devices"],
          f"机型白名单不一致: cpp={len(cpp['devices'])} objc={len(objc['devices'])}")
    check(len(cpp["devices"]) == 45, f"机型应为 45 个，实际 {len(cpp['devices'])}")

    check(cpp["builds"] == objc["builds"], "build 白名单不一致")
    check("26.0.1" in cpp["builds"], "build 表缺 26.0.1")
    check(cpp["builds"].get("26.0.1") == ["23B5044l", "23B5059e", "23B5064e"],
          f"26.0.1 build 列表错: {cpp['builds'].get('26.0.1')}")
    check("17.3.1" in cpp["builds"], "build 表缺 17.3.1")
    check(len(cpp["builds"]) == 10, f"build 表应有 10 个版本，实际 {len(cpp['builds'])}")
    check(sum(len(v) for v in cpp["builds"].values()) == 23,
          f"build 总数应为 23，实际 {sum(len(v) for v in cpp['builds'].values())}")

    cpp_cat = [(f, p) for f, p, _ in cpp["catalog"]]
    check(len(cpp["catalog"]) == 5, f"catalog 应为 5 项，实际 {len(cpp['catalog'])}")
    # ObjC catalog 只有 flavor+priority（type 在 UIOpserSvc.m 里固定为 0）
    check([(f, p) for f, p in objc["catalog"]] == cpp_cat,
          f"catalog 不一致: cpp={cpp_cat} objc={objc['catalog']}")
    check([p for _, p in cpp_cat] == ["100", "90", "80", "70", "60"], "catalog priority 应为 100..60")

    # ---- 源码层面：确认 iOS 26 已进 VersionedOffsetProvider ----
    vop = (ROOT / "src/kernel/VersionedOffsetProvider.cpp").read_text(encoding="utf-8")
    check(re.search(r"case 17:", vop) is not None, "SelectOffsetTable 缺 case 17")
    check(re.search(r"case 18:", vop) is not None, "SelectOffsetTable 缺 case 18")
    check(re.search(r"case 26:", vop) is not None, "SelectOffsetTable 缺 case 26")
    check("OffsetProviderRuntimeXpf" in vop, "缺 OffsetProviderRuntimeXpf 运行时 provider")

    # ---- 第 53 轮：iOS 12-16 静态偏移表收口 kIosOffsetTables[] + OffsetProviderStatic ----
    m53 = re.search(r"kIosOffsetTables\[\]\s*=\s*\{(.*?)\n\};", vop, re.S)
    check(m53 is not None, "VersionedOffsetProvider.cpp 缺 kIosOffsetTables[] 表")
    if m53:
        rows = re.findall(r'\{(\d+),\s*"([^"]+)",\s*([^}]*)\}', m53.group(1))
        got = {}
        for major, label, rest in rows:
            vals = [int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", rest)]
            got[int(major)] = (label, vals)
        base15 = [0x20, 0x10, 0x18, 0x68, 0x08,
                  0x18, 0x1c, 0x20, 0x24, 0x28,
                  0x78, 0x80,
                  0x388, 0x28,
                  0x48, 0x18, 0x58,
                  0x10, 0x08]
        base14 = list(base15)
        base14[3] = 0x60      # ProcPid
        base14[12] = 0x380    # TaskItkSpace
        base14[14] = 0x40     # IpcPortKObject
        base14[16] = 0x50     # IpcPortNSRequests
        base13 = list(base14)
        base13[0] = 0x18      # ProcProcRO
        expect = {
            15: ("iOS 15.x", base15),
            16: ("iOS 16.x", base15),
            14: ("iOS 14.x", base14),
            13: ("iOS 13.x", base13),
            12: ("iOS 12.x", base13),
        }
        check(sorted(got) == [12, 13, 14, 15, 16],
              f"kIosOffsetTables major 集合应为 12..16，实际 {sorted(got)}")
        for major, (label, vals) in expect.items():
            check(major in got and got[major][0] == label,
                  f"kIosOffsetTables[{major}] label 应为 {label}")
            check(major in got and len(got[major][1]) == 19,
                  f"kIosOffsetTables[{major}] 应有 19 个偏移，实际 "
                  f"{len(got[major][1]) if major in got else 0}")
            check(major in got and got[major][1] == vals,
                  f"kIosOffsetTables[{major}] 数值原值被改: {got.get(major)}")
    check("static_assert(sizeof(kIosOffsetTables) / sizeof(kIosOffsetTables[0]) == 5"
          in vop, "缺 kIosOffsetTables 表长 static_assert == 5")
    check("class OffsetProviderStatic : public IOffsetProvider" in vop,
          "缺 OffsetProviderStatic 单表 provider 类")
    ms = re.search(r"class OffsetProviderStatic : public IOffsetProvider \{(.*?)\n\};",
                   vop, re.S)
    check(ms is not None, "取不到 OffsetProviderStatic 类体")
    if ms:
        body = ms.group(1)
        for f in ("proc_proc_ro", "proc_ro_ucred", "proc_ro_task", "proc_pid",
                  "proc_list_next", "ucred_uid", "ucred_ruid", "ucred_svuid",
                  "ucred_gid", "ucred_groups", "label_sandbox", "label_amfi",
                  "task_itk_space", "task_vmmap", "ipc_port_kobject",
                  "ipc_port_rights", "ipc_port_nsrequests", "vmmap_hdr",
                  "vmmap_entry_link"):
            check(f"t_.{f}" in body, f"OffsetProviderStatic 缺字段转发 t_.{f}")
        check("return t_.major" in body and "return t_.label" in body,
              "OffsetProviderStatic 的 MajorVersion/VersionString 未走表")
    check("IosTableForMajor(major_version)" in vop,
          "SelectOffsetTable 未走 IosTableForMajor 查表")
    check("class OffsetProvideriOS1" not in vop,
          "VersionedOffsetProvider.cpp 仍残留 5 个旧类定义 OffsetProvideriOS1x")
    for cnt in ("case 12:", "case 13:", "case 14:", "case 15:", "case 16:"):
        check(cnt not in vop, f"SelectOffsetTable 仍有旧硬编码分支 {cnt}")
    hdr = (ROOT / "include/kernel/VersionedOffsetProvider.h").read_text(encoding="utf-8")
    for old in ("class OffsetProvideriOS12;", "class OffsetProvideriOS15;"):
        check(old not in hdr, f"头文件仍残留前向声明 {old}")
    check("OffsetProviderStatic" in hdr, "头文件未说明收口后的 OffsetProviderStatic")

    # ---- 编译并运行 C++ 单测 ----
    SCRATCH.mkdir(exist_ok=True)
    exe = SCRATCH / "version_support_test"
    cmd = ["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
           f"-I{ROOT / 'include'}", str(TEST_CPP),
           str(ROOT / "src/kernel/VersionSupport.cpp"), "-o", str(exe)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stderr)
        check(False, f"C++ 单测编译失败 (rc={p.returncode})")
    else:
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        print(r.stdout.strip())
        check(r.returncode == 0, f"C++ 单测运行失败 (rc={r.returncode}): {r.stdout}")

    print(f"\n[test_version_coverage] checks={checks} fails={len(fails)}")
    if fails:
        for f in fails:
            print("  -", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
