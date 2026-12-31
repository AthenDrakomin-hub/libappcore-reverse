#!/usr/bin/env python3
"""test_status_offsets.py — 第 22 / 24 / 27 轮：AcqViewCntrlr status/version 输出
   offsets=<usable>/19 sample=<hits>/80 runtime=<0|1> 对拍

做六件事：
  1. AcqViewCntrlr.h：usableOffsetFields 属性 + ServerGetOffsetStatus / RefreshOffsetSummary 声明
  2. AcqViewCntrlr.mm：
     - include "kernel/KernelStructAccessor.h"
     - viewDidLoad 调 [self RefreshOffsetSummary]
     - Sploit 里拿到 offsets 后 `KernelStructAccessor acc(km.get(), offsets.get())` 刷新 usableOffsetFields
     - status / version 分发处拼接 [self ServerGetOffsetStatus]
     - ServerGetOffsetStatus 实现 `offsets=%ld/%d sample=%ld/80` + KernelStructAccessor::TotalFieldCount()
     - 第 24 轮：sampleOffsetHits 属性 + acc.SampleOffsetCount() / offsets->SampleOverrideCount()
     - RefreshOffsetSummary 实现 MakeOffsetProvider() + `KernelStructAccessor acc(nullptr, offsets.get())`
       + acc.UsableFieldCount()
     - 原契约不动：`@"exploited" : @"not_exploited"`、ServerGetAgentVersion 返回 @"2.6.1"
  3. sim/linux_simulator.py：OFFSET_FIELDS_USABLE / OFFSET_FIELDS_TOTAL / offset_status_line，
     _handle 的 status / version 输出带 offsets= 后缀
  4. tests/test_1337_simulator.py：断言改为带 offsets 后缀的完整串
  5. PROTOCOL.md §1.3：status / version 行含 `offsets=<usable>/19`，且保留 `exploited` / `not_exploited` / `2.6.1`
  6. 编译 + 运行 tests/status_offsets_test.cpp（断言数 >= 40，fails == 0）
  7. 第 27 轮：runtimeResolve 属性 + `runtime=%ld` 格式串 + acc.RequiresRuntimeResolve()
     + simulator OFFSET_RUNTIME_RESOLVE + PROTOCOL `runtime=<0|1>`

运行: python3 tests/test_status_offsets.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".slb-scratch"
SCRATCH.mkdir(exist_ok=True)
TEST_CPP = ROOT / "tests/status_offsets_test.cpp"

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


def func_body(src, name):
    """截取 - (…)<name> { … } 的 Objective-C 方法体（按大括号配平）。

    第 39 轮：正则从 `name\\s*\\{` 放宽为 `name[^{;]*\\{` —— 这样带参数的方法
    （如 `- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc {`）
    也能按方法名前缀截到方法体（无参方法行为不变）。
    """
    m = re.search(r"-\s*\([^)]*\)\s*" + re.escape(name) + r"[^{;]*\{", src)
    if not m:
        return ""
    i = src.find("{", m.end() - 1)
    if i < 0:
        return ""
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    return ""


def main():
    h = read("include/server/AcqViewCntrlr.h")
    mm = read("src/server/AcqViewCntrlr.mm")
    sim = read("sim/linux_simulator.py")
    simtest = read("tests/test_1337_simulator.py")
    proto = read("PROTOCOL.md")

    # ---- 1. 头文件 ----
    check("property (nonatomic, assign) NSInteger usableOffsetFields;" in h,
          "AcqViewCntrlr.h 缺 usableOffsetFields 属性")
    check("- (NSString*)ServerGetOffsetStatus;" in h,
          "AcqViewCntrlr.h 缺 ServerGetOffsetStatus 声明")
    check("- (void)RefreshOffsetSummary;" in h,
          "AcqViewCntrlr.h 缺 RefreshOffsetSummary 声明")
    check("第 22 轮" in h, "AcqViewCntrlr.h 缺第 22 轮注释")
    check("property (nonatomic, assign) NSInteger sampleOffsetHits;" in h,
          "AcqViewCntrlr.h 缺 sampleOffsetHits 属性（第 24 轮）")
    check("第 24 轮" in h, "AcqViewCntrlr.h 缺第 24 轮注释")
    # 第 27 轮
    check("property (nonatomic, assign) NSInteger runtimeResolve;" in h,
          "AcqViewCntrlr.h 缺 runtimeResolve 属性（第 27 轮）")
    check("第 27 轮" in h, "AcqViewCntrlr.h 缺第 27 轮注释")

    # ---- 2. 源文件 ----
    check('#import "kernel/KernelStructAccessor.h"' in mm,
          'AcqViewCntrlr.mm 未 import "kernel/KernelStructAccessor.h"')
    check("[self RefreshOffsetSummary];" in mm, "AcqViewCntrlr.mm 缺 [self RefreshOffsetSummary] 调用")
    # 第 39 轮：4 项赋值已收口到 ApplyOffsetCountersFromAccessor:（参数改指针 acc->）
    check("self.usableOffsetFields = (NSInteger)acc->UsableFieldCount();" in mm,
          "AcqViewCntrlr.mm 缺 usableOffsetFields 赋值")
    check("self.sampleOffsetHits = (NSInteger)acc->SampleOffsetCount();" in mm,
          "AcqViewCntrlr.mm 缺 sampleOffsetHits 赋值（第 24 轮）")

    od = func_body(mm, "ServerGetOffsetStatus")
    check(od != "", "找不到 ServerGetOffsetStatus 方法体")
    if od:
        check('@"offsets=%ld/%d sample=%ld/80"' not in od,
              'ServerGetOffsetStatus 仍残留第 24 轮旧格式串（缺 runtime= 段）')
        check("(long)self.usableOffsetFields" in od,
              "ServerGetOffsetStatus 未取 self.usableOffsetFields")
        check("(long)self.sampleOffsetHits" in od,
              "ServerGetOffsetStatus 未取 self.sampleOffsetHits")
        check("kernel::KernelStructAccessor::TotalFieldCount()" in od,
              "ServerGetOffsetStatus 未用 KernelStructAccessor::TotalFieldCount()")
        # 第 27 轮：runtime=%ld 段
        check('@"offsets=%ld/%d sample=%ld/80 runtime=%ld samplegroups=%ld/27"' in od,
              'ServerGetOffsetStatus 缺 @"offsets=%ld/%d sample=%ld/80 runtime=%ld samplegroups=%ld/27" 格式串')
        check("(long)self.runtimeResolve" in od,
              "ServerGetOffsetStatus 未取 self.runtimeResolve")

    rf = func_body(mm, "RefreshOffsetSummary")
    check(rf != "", "找不到 RefreshOffsetSummary 方法体")
    if rf:
        check("VersionedOffsetProvider::MakeOffsetProvider()" in rf,
              "RefreshOffsetSummary 未调用 VersionedOffsetProvider::MakeOffsetProvider()")
        check("kernel::KernelStructAccessor acc(nullptr, offsets.get())" in rf,
              "RefreshOffsetSummary 未用 KernelStructAccessor acc(nullptr, offsets.get())")
        # 第 39 轮：4 项赋值收口到 ApplyOffsetCountersFromAccessor:，这里只调一行
        check("[self ApplyOffsetCountersFromAccessor:&acc];" in rf,
              "RefreshOffsetSummary 未调用 ApplyOffsetCountersFromAccessor:")
        check("self.usableOffsetFields = 0;" in rf,
              "RefreshOffsetSummary 缺 offsets 为空时置 0 分支")
        check("self.sampleOffsetHits = 0;" in rf,
              "RefreshOffsetSummary 缺 offsets 为空时 sampleOffsetHits 置 0 分支")
        # 第 27 轮
        check("self.runtimeResolve = 0;" in rf,
              "RefreshOffsetSummary 缺 offsets 为空时 runtimeResolve 置 0 分支")

    # 第 39 轮：4 项赋值的新家（ApplyOffsetCountersFromAccessor:）
    acc_body = func_body(mm, "ApplyOffsetCountersFromAccessor")
    check(acc_body != "", "找不到 ApplyOffsetCountersFromAccessor: 方法体（第 39 轮）")
    if acc_body:
        check("self.usableOffsetFields = (NSInteger)acc->UsableFieldCount();" in acc_body,
              "ApplyOffsetCountersFromAccessor 缺 usableOffsetFields 赋值")
        check("self.sampleOffsetHits = (NSInteger)acc->SampleOffsetCount();" in acc_body,
              "ApplyOffsetCountersFromAccessor 缺 sampleOffsetHits 赋值")
        check("self.runtimeResolve = acc->RequiresRuntimeResolve() ? 1 : 0;" in acc_body,
              "ApplyOffsetCountersFromAccessor 缺 runtimeResolve 赋值")
        check("self.sampleGroupResolved = (NSInteger)acc->SampleGroupResolvedCount();" in acc_body,
              "ApplyOffsetCountersFromAccessor 缺 sampleGroupResolved 赋值")
        check("if (!acc) return;" in acc_body,
              "ApplyOffsetCountersFromAccessor 缺 acc 空指针保护（第 39 轮）")

    # status / version 分发处拼接 offsets 后缀
    m = re.search(r'\[cmd isEqualToString:@"status"\](.*?)\[cmd isEqualToString:@"upload"\]',
                  mm, re.S)
    check(m is not None, "找不到 status … upload 的分发段")
    if m:
        seg = m.group(1)
        check("[self ServerGetOffsetStatus]" in seg, "status/version 分发段未拼接 ServerGetOffsetStatus")
        check(seg.count("[self ServerGetOffsetStatus]") == 2,
              f"status 与 version 应各拼接一次 ServerGetOffsetStatus，实际 "
              f"{seg.count('[self ServerGetOffsetStatus]')}")
        check('@"%@ %@"' in seg, '分发段缺 @"%@ %@" 拼接格式')
        check("[self ServerGetDeviceStatus]" in seg and "[self ServerGetAgentVersion]" in seg,
              "分发段缺 ServerGetDeviceStatus / ServerGetAgentVersion")

    # 原契约不能被破坏（test_docs_build_protocol 依赖）
    check('@"exploited" : @"not_exploited"' in mm,
          "ServerGetDeviceStatus 原返回值被改（应为 exploited : not_exploited）")
    mv = re.search(r'ServerGetAgentVersion\s*\{\s*return @"([^"]+)"', mm)
    check(mv is not None and mv.group(1) == "2.6.1",
          "ServerGetAgentVersion 原返回值被改（应仍为 2.6.1）")

    # Sploit 里 offsets 刷新
    check("kernel::KernelStructAccessor acc(km.get(), offsets.get());" in mm,
          "Sploit 里缺 KernelStructAccessor acc(km.get(), offsets.get())")
    check('NSLog(@"Offset summary: %@", [self ServerGetOffsetStatus]);' in mm,
          "Sploit 里缺 Offset summary 日志")
    # 第 39 轮：抽函数后 4 项赋值全文件只剩 1 处（在 ApplyOffsetCountersFromAccessor: 里）
    check(mm.count("self.sampleOffsetHits = (NSInteger)acc->SampleOffsetCount();") == 1,
          f"sampleOffsetHits 赋值应全文件仅 1 处（ApplyOffsetCountersFromAccessor 内），实际 "
          f"{mm.count('self.sampleOffsetHits = (NSInteger)acc->SampleOffsetCount();')}")
    check(mm.count("self.runtimeResolve = acc->RequiresRuntimeResolve() ? 1 : 0;") == 1,
          f"runtimeResolve 赋值应全文件仅 1 处（ApplyOffsetCountersFromAccessor 内），实际 "
          f"{mm.count('self.runtimeResolve = acc->RequiresRuntimeResolve() ? 1 : 0;')}")
    check(mm.count("[self ApplyOffsetCountersFromAccessor:&acc];") == 2,
          f"Sploit + RefreshOffsetSummary 应各调一次 ApplyOffsetCountersFromAccessor:，实际 "
          f"{mm.count('[self ApplyOffsetCountersFromAccessor:&acc];')}")
    check("- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc;" in mm,
          "AcqViewCntrlr.mm 缺 ApplyOffsetCountersFromAccessor: 的类扩展声明（第 39 轮）")

    # ---- 3. simulator ----
    check("OFFSET_FIELDS_USABLE = 19" in sim, "linux_simulator.py 缺 OFFSET_FIELDS_USABLE = 19")
    check("OFFSET_FIELDS_TOTAL = 19" in sim, "linux_simulator.py 缺 OFFSET_FIELDS_TOTAL = 19")
    check("def offset_status_line(profile=None):" in sim, "linux_simulator.py 缺 offset_status_line(profile)")
    check("def offset_status_line():" not in sim,
          "linux_simulator.py 仍残留无参 offset_status_line()（第 28 轮应带 profile）")
    check("SAMPLE_OFFSET_HITS = 0" in sim, "linux_simulator.py 缺 SAMPLE_OFFSET_HITS = 0")
    check("SAMPLE_OFFSET_TOTAL = 80" in sim, "linux_simulator.py 缺 SAMPLE_OFFSET_TOTAL = 80")
    check('"offsets=%d/%d sample=%d/%d" % (' not in sim,
          "offset_status_line 仍残留第 24 轮旧格式串（缺 runtime= 段）")
    check("OFFSET_FIELDS_USABLE, OFFSET_FIELDS_TOTAL," not in sim and
          "SAMPLE_OFFSET_HITS, SAMPLE_OFFSET_TOTAL," not in sim,
          "offset_status_line 仍残留第 27 轮的常量直填写法（第 28 轮应走 profile 表）")
    check("OFFSET_RUNTIME_RESOLVE = 0" in sim,
          "linux_simulator.py 缺 OFFSET_RUNTIME_RESOLVE = 0")
    check('"offsets=%d/%d sample=%d/%d runtime=%d samplegroups=%d/%d" % (' in sim,
          "offset_status_line 格式串不对（应为 offsets=%d/%d sample=%d/%d runtime=%d）")
    # 第 28 轮：offset_status_line 改为走 OFFSET_PROFILE_TABLE（参数化），不再直接引用旧的 4 个常量
    check("OFFSET_RUNTIME_RESOLVE)" not in sim,
          "offset_status_line 仍直接引用 OFFSET_RUNTIME_RESOLVE（第 28 轮应走 profile 表）")
    check('("exploited " + offset_status_line(self.profile)).encode()' in sim,
          "simulator 的 status 输出未拼 offsets 后缀（第 28 轮：应带 self.profile）")
    check('(AGENT_VERSION + " " + offset_status_line(self.profile)).encode()' in sim,
          "simulator 的 version 输出未拼 offsets 后缀（第 28 轮：应带 self.profile）")

    # ---- 3b. 第 28 轮：profile 按 iOS 主版本切三段取值 ----
    check("OFFSET_PROFILE_TABLE = {}" in sim, "linux_simulator.py 缺 OFFSET_PROFILE_TABLE")
    check('DEFAULT_OFFSET_PROFILE = "15"' in sim, 'linux_simulator.py 缺 DEFAULT_OFFSET_PROFILE = "15"')
    check('for _v in ("11", "12", "13", "14", "15", "16"):' in sim,
          "profile 表缺 11–16 硬编码档")
    check('for _v in ("17", "18", "26"):' in sim, "profile 表缺 17/18/26 RuntimeXpf 档")
    check("OFFSET_PROFILE_TABLE[_v] = (19, 19, 0, 80, 0, 0)" in sim,
          "11–16 档取值应为 (19, 19, 0, 80, 0, 0)（第 36 轮加 samplegroups 命中组数）")
    check("OFFSET_PROFILE_TABLE[_v] = (0, 19, 0, 80, 1, 0)" in sim,
          "17/18/26 档取值应为 (0, 19, 0, 80, 1, 0)")
    check("def resolve_offset_profile(profile=None):" in sim, "linux_simulator.py 缺 resolve_offset_profile")
    check("def offset_profile_values(profile=None):" in sim, "linux_simulator.py 缺 offset_profile_values")
    check("def offset_status_line(profile=None):" in sim,
          "offset_status_line 应带 profile 形参（第 28 轮）")
    check("u, t, sh, st, rt, sg = offset_profile_values(profile)" in sim,
          "offset_status_line 未走 offset_profile_values(profile)")
    check('"offsets=%d/%d sample=%d/%d runtime=%d samplegroups=%d/%d" % (' in sim
          and "u, t, sh, st, rt, sg, SAMPLE_GROUPS_TOTAL)" in sim,
          "offset_status_line 格式串不对（第 36 轮：带 samplegroups=%d/%d）")
    check('p.add_argument("--profile", default="",' in sim,
          "serve 子命令缺 --profile 参数")
    check('p2.add_argument("--profile", default="",' in sim,
          "selftest 子命令缺 --profile 参数")
    check("def __init__(self, root, port=1337, upload_base=None, host=\"0.0.0.0\", profile=None):" in sim,
          "SimServer.__init__ 缺 profile 形参")
    check("self.profile = profile" in sim, "SimServer 缺 self.profile 赋值")
    check("srv = SimServer(args.root, args.port, args.upload_base or None, args.host," in sim,
          "serve 未把 --profile 传给 SimServer")
    check("def selftest(root, upload_base=None, profile=None):" in sim,
          "selftest 签名缺 profile 形参")
    check("checks = selftest(args.root, args.upload_base or None, args.profile or None)" in sim,
          "main 未把 --profile 传给 selftest")
    # ---- 3c. 第 32 轮：metadata 的 os_version / os_build 跟着 --profile 走动 ----
    check("OS_VERSION_TABLE = {" in sim, "linux_simulator.py 缺 OS_VERSION_TABLE（第 32 轮）")
    check('"15": ("15.4.1", "19E258"),' in sim,
          "OS_VERSION_TABLE 缺默认档 15 → (15.4.1, 19E258)")
    check('"17": ("17.4", "21E219"),' in sim, "OS_VERSION_TABLE 缺 17 档")
    check('"26": ("26.0", "23A344"),' in sim, "OS_VERSION_TABLE 缺 26 档")
    check("def resolve_os_profile(profile=None):" in sim, "缺 resolve_os_profile")
    check("def resolve_os_version(profile=None):" in sim, "缺 resolve_os_version")
    check("def resolve_os_build(profile=None):" in sim, "缺 resolve_os_build")
    check("return _lookup(OS_VERSION_TABLE, profile)" in sim,
          "resolve_os_profile 未走 _lookup 归一（第 42 轮）")
    check("def collect_metadata(root, profile=None):" in sim,
          "collect_metadata 缺 profile 形参（第 32 轮）")
    check("def collect_metadata(root):" not in sim,
          "collect_metadata 仍残留无 profile 版本")
    check("os_version, os_build = resolve_os_profile(profile)" in sim,
          "collect_metadata 未走 resolve_os_profile")
    check('"os_version": "15.4.1",' not in sim,
          "collect_metadata 仍残留恒定的 os_version 字面量（第 32 轮应走表）")
    check('"os_build": "19E258",' not in sim,
          "collect_metadata 仍残留恒定的 os_build 字面量（第 32 轮应走表）")
    check("def do_upload(root, upload_base, type_, profile=None):" in sim,
          "do_upload 缺 profile 形参（第 32 轮）")
    check('send("metadata", "metadata.json", collect_metadata(root, profile))' in sim,
          "do_upload 的 metadata 采集未透传 profile")
    check("conn.sendall(collect_metadata(self.root, self.profile).encode())" in sim,
          "_handle 的 metadata 命令未透传 self.profile")
    check("do_upload(self.root, self.upload_base, type_," in sim
          and "self.profile)," in sim,
          "_handle 的 upload 命令未透传 self.profile")
    check("meta = collect_metadata(root, profile)" in sim,
          "selftest 的 metadata 采集未透传 profile")
    check('add("metadata", mj.get("exploited") is True' in sim,
          "selftest 的 metadata 检查应带 os_version/os_build 一致性")

    # ---- 3d. 第 34 轮：metadata 的 product / hardware 跟着 --profile 走 ----
    check("DEVICE_PROFILE_TABLE = {" in sim, "linux_simulator.py 缺 DEVICE_PROFILE_TABLE（第 34 轮）")
    check('"15": ("iPhone13,4", "D54pAP"),' in sim, "DEVICE_PROFILE_TABLE 缺默认档 15")
    check('"17": ("iPhone15,2", "D73AP"),' in sim, "DEVICE_PROFILE_TABLE 缺 17 档")
    check('"26": ("iPhone16,1", "D83AP"),' in sim, "DEVICE_PROFILE_TABLE 缺 26 档")
    check("def resolve_device_profile(profile=None):" in sim, "缺 resolve_device_profile")
    check("def resolve_product(profile=None):" in sim, "缺 resolve_product")
    check("def resolve_hardware(profile=None):" in sim, "缺 resolve_hardware")
    check("return _lookup(DEVICE_PROFILE_TABLE, profile)" in sim,
          "resolve_device_profile 未走 _lookup 归一（第 42 轮）")
    check("product, hardware = resolve_device_profile(profile)" in sim,
          "collect_metadata 未走 resolve_device_profile")
    check('"product": "iPhone13,4",' not in sim,
          "collect_metadata 仍残留恒定的 product 字面量（第 34 轮应走表）")
    check('"hardware": "D74AP",' not in sim,
          "collect_metadata 仍残留恒定的 hardware 字面量（第 34 轮应走表，且 D74AP 属 iPhone15,3 不属 iPhone13,4）")
    check('"15": ("iPhone13,4", "D54pAP"),' in sim,
          "默认档 product/hardware 应为 iPhone13,4 / D54pAP")

    # ---- 3e. 第 36 轮：status / version 追加 samplegroups=<resolved>/27 ----
    check("SAMPLE_GROUPS_TOTAL = 27" in sim, "linux_simulator.py 缺 SAMPLE_GROUPS_TOTAL = 27（第 36 轮）")
    check("SAMPLE_GROUPS_RESOLVED = 0" in sim, "linux_simulator.py 缺 SAMPLE_GROUPS_RESOLVED = 0（第 36 轮）")
    check('property (nonatomic, assign) NSInteger sampleGroupResolved;' in h,
          "AcqViewCntrlr.h 缺 sampleGroupResolved 属性（第 36 轮）")
    check("self.sampleGroupResolved = (NSInteger)acc->SampleGroupResolvedCount();" in mm,
          "AcqViewCntrlr.mm 缺 sampleGroupResolved 赋值（第 36 / 39 轮）")
    check(mm.count("self.sampleGroupResolved = (NSInteger)acc->SampleGroupResolvedCount();") == 1,
          "sampleGroupResolved 赋值应全文件仅 1 处（ApplyOffsetCountersFromAccessor 内，第 39 轮）")
    check("self.sampleGroupResolved = 0;" in mm,
          "RefreshOffsetSummary 缺 offsets 为空时 sampleGroupResolved 置 0 分支")
    od36 = func_body(mm, "ServerGetOffsetStatus")
    check('samplegroups=%ld/27"' in od36, "ServerGetOffsetStatus 缺 samplegroups=%ld/27 段")
    check("(long)self.sampleGroupResolved" in od36,
          "ServerGetOffsetStatus 未取 self.sampleGroupResolved")
    check("int SampleGroupResolvedCount() const;" in read("include/kernel/KernelStructAccessor.h"),
          "KernelStructAccessor.h 缺 SampleGroupResolvedCount 声明（第 36 轮）")
    check("KernelStructAccessor::SampleGroupResolvedCount(" in read("src/kernel/KernelStructAccessor.cpp"),
          "KernelStructAccessor.cpp 缺 SampleGroupResolvedCount 实现（第 36 轮）")
    check("SampleStructGroupCount()" in read("src/kernel/KernelStructAccessor.cpp") and "SampleStructGroupAt(" in read("src/kernel/KernelStructAccessor.cpp"),
          "SampleGroupResolvedCount 未走 SampleStructGroupCount/SampleStructGroupAt")
    check("SampleGroupResolvedCount" in read("tests/test_kernel_struct_accessor.py"),
          "test_kernel_struct_accessor.py 缺 SampleGroupResolvedCount（第 36 轮）")
    check('"offsets=%d/%d sample=%d/%d runtime=%d samplegroups=%d/%d" % (' in sim,
          "offset_status_line 缺第 36 轮新格式串")
    check("samplegroups=0/27" in sim, "sim 注释/自检缺 samplegroups=0/27")
    check('off_line.count("=") == 4' in sim,
          "selftest 的 off_line.count('=') 应为 4（第 36 轮四段）")
    check("samplegroups=<resolved>/27" in proto,
          "PROTOCOL 缺 samplegroups=<resolved>/27 说明（第 36 轮）")
    check(proto.count("samplegroups=<resolved>/27") >= 2,
          "PROTOCOL 里 samplegroups=<resolved>/27 应出现 >=2 次（status/version）")
    check('r == "exploited offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27"' in simtest,
          "test_1337_simulator.py 的 status 断言未带 samplegroups（第 36 轮）")
    check('r == "2.6.1 offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27"' in simtest,
          "test_1337_simulator.py 的 version 断言未带 samplegroups（第 36 轮）")
    check('r == "exploited offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27"' in simtest,
          "test_1337_simulator.py 的 --profile 17.4 status 断言未带 samplegroups（第 36 轮）")
    check('r == "2.6.1 offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27"' in simtest,
          "test_1337_simulator.py 的 --profile 17.4 version 断言未带 samplegroups（第 36 轮）")
    check("SampleGroupResolvedCount" in read("tests/status_offsets_test.cpp"),
          "status_offsets_test.cpp 缺 SampleGroupResolvedCount 断言（第 36 轮）")

    # ---- 3f. 第 37 轮：metadata 的 udid / serial 跟着 --profile 走 ----
    check("UDID_SERIAL_TABLE = {" in sim, "linux_simulator.py 缺 UDID_SERIAL_TABLE（第 37 轮）")
    check('"15": ("00008101-001A2B3C4D5E6F70", "F2LZX0ABCDEF"),' in sim,
          "UDID_SERIAL_TABLE 缺默认档 15（应保留原恒定 udid/serial）")
    check('"17": ("00008110-0017A2B3C4D5E6FC", "F2LXK0AB17A7"),' in sim,
          "UDID_SERIAL_TABLE 缺 17 档")
    check('"26": ("00008130-0026A2B3C4D5E6FE", "F2LXK0AB26A9"),' in sim,
          "UDID_SERIAL_TABLE 缺 26 档")
    check("def resolve_udid_serial(profile=None):" in sim, "缺 resolve_udid_serial")
    check("def resolve_udid(profile=None):" in sim, "缺 resolve_udid")
    check("def resolve_serial(profile=None):" in sim, "缺 resolve_serial")
    check("return _lookup(UDID_SERIAL_TABLE, profile)" in sim,
          "resolve_udid_serial 未走 _lookup 归一（第 42 轮）")
    check("udid, serial = resolve_udid_serial(profile)" in sim,
          "collect_metadata 未走 resolve_udid_serial")
    check('"udid": "00008101-001A2B3C4D5E6F70",' not in sim,
          "collect_metadata 仍残留恒定的 udid 字面量（第 37 轮应走表）")
    check('"serial": "F2LZX0ABCDEF",' not in sim,
          "collect_metadata 仍残留恒定的 serial 字面量（第 37 轮应走表）")
    check('"udid": udid,' in sim and '"serial": serial,' in sim,
          "collect_metadata 的 udid/serial 未取表变量")
    check("UDID_SERIAL_TABLE" in simtest and "resolve_udid" in simtest,
          "test_1337_simulator.py 缺 UDID_SERIAL_TABLE / resolve_udid 表驱动断言（第 37 轮）")
    check('check("profile.ud17"' in simtest, "test_1337_simulator.py 缺 profile.ud17 断言")
    check('check("profile.ud_all_shape"' in simtest,
          "test_1337_simulator.py 缺 udid/serial 形态断言（第 37 轮）")
    check('check("profile17.udid"' in simtest,
          "test_1337_simulator.py 缺 profile17.udid 端到端断言（第 37 轮）")
    check("udid / serial" in proto and "UDID_SERIAL_TABLE" in proto,
          "PROTOCOL 缺第 37 轮 udid/serial 随 --profile 的说明")

    # ---- 3g. 第 38 轮：metadata 的 device_name 跟着 --profile 走 ----
    check("DEVICE_NAME_TABLE = {" in sim, "linux_simulator.py 缺 DEVICE_NAME_TABLE（第 38 轮）")
    check('"15": "iPhone 12 Pro Max",   # 默认档' in sim,
          "DEVICE_NAME_TABLE 缺默认档 15（iPhone 12 Pro Max）")
    check('"17": "iPhone 14 Pro",' in sim, "DEVICE_NAME_TABLE 缺 17 档（iPhone 14 Pro）")
    check('"26": "iPhone 15 Pro",' in sim, "DEVICE_NAME_TABLE 缺 26 档（iPhone 15 Pro）")
    check("def resolve_device_name(profile=None):" in sim, "缺 resolve_device_name")
    check("return _lookup(DEVICE_NAME_TABLE, profile)" in sim,
          "resolve_device_name 未走 _lookup 归一（第 42 轮）")
    check("device_name = resolve_device_name(profile)" in sim,
          "collect_metadata 未走 resolve_device_name")
    check('"device_name": "iPhone",' not in sim,
          "collect_metadata 仍残留恒定的 device_name 字面量（第 38 轮应走表）")
    check('"device_name": device_name,' in sim,
          "collect_metadata 的 device_name 未取表变量")
    check("DEVICE_NAME_TABLE" in simtest and "resolve_device_name" in simtest,
          "test_1337_simulator.py 缺 DEVICE_NAME_TABLE / resolve_device_name 表驱动断言（第 38 轮）")
    check('check("profile.dn17"' in simtest, "test_1337_simulator.py 缺 profile.dn17 断言")
    check('check("profile.dn_all_unique"' in simtest,
          "test_1337_simulator.py 缺 device_name 唯一性断言（第 38 轮）")
    check('check("profile17.device_name"' in simtest,
          "test_1337_simulator.py 缺 profile17.device_name 端到端断言（第 38 轮）")
    check("device_name" in proto and "DEVICE_NAME_TABLE" in proto,
          "PROTOCOL 缺第 38 轮 device_name 随 --profile 的说明")

    # ---- 3h. 第 39 轮：AcqViewCntrlr 偏移计数 4 项赋值收口到 ApplyOffsetCountersFromAccessor: ----
    check("- (void)ApplyOffsetCountersFromAccessor:(kernel::KernelStructAccessor*)acc;" in mm,
          "AcqViewCntrlr.mm 缺 ApplyOffsetCountersFromAccessor: 类扩展声明（第 39 轮）")
    check("@interface AcqViewCntrlr_ ()" in mm,
          "AcqViewCntrlr.mm 缺类扩展 @interface AcqViewCntrlr_ ()（第 39 轮）")
    check(mm.count("[self ApplyOffsetCountersFromAccessor:&acc];") == 2,
          f"Sploit + RefreshOffsetSummary 应各调一次 ApplyOffsetCountersFromAccessor:，实际 "
          f"{mm.count('[self ApplyOffsetCountersFromAccessor:&acc];')}")
    check(mm.count("self.usableOffsetFields = (NSInteger)acc->UsableFieldCount();") == 1,
          "usableOffsetFields 赋值应全文件仅 1 处（第 39 轮）")
    check(mm.count("self.sampleOffsetHits = (NSInteger)acc->SampleOffsetCount();") == 1,
          "sampleOffsetHits 赋值应全文件仅 1 处（第 39 轮）")
    check(mm.count("self.runtimeResolve = acc->RequiresRuntimeResolve() ? 1 : 0;") == 1,
          "runtimeResolve 赋值应全文件仅 1 处（第 39 轮）")
    check(mm.count("self.sampleGroupResolved = (NSInteger)acc->SampleGroupResolvedCount();") == 1,
          "sampleGroupResolved 赋值应全文件仅 1 处（第 39 轮）")
    check("acc.UsableFieldCount()" not in mm and "acc.SampleOffsetCount()" not in mm
          and "acc.RequiresRuntimeResolve()" not in mm
          and "acc.SampleGroupResolvedCount()" not in mm,
          "AcqViewCntrlr.mm 仍残留旧的点号 acc. 取值（第 39 轮应全走 acc->）")
    check("RefreshOffsetCountersFromAccessor" not in mm,
          "AcqViewCntrlr.mm 出现了未约定的旧函数名 RefreshOffsetCountersFromAccessor")
    check("第 39 轮" in mm, "AcqViewCntrlr.mm 缺第 39 轮注释")

    # ---- 3i. 第 42 轮：sim 表驱动 resolve_* 统一走 _lookup(table, profile) ----
    check("def _lookup(table, profile=None):" in sim,
          "linux_simulator.py 缺 _lookup(table, profile) 统一入口（第 42 轮）")
    check("return table[resolve_offset_profile(profile)]" in sim,
          "_lookup 未走 resolve_offset_profile 归一（第 42 轮）")
    for tbl, fn in (
        ("OFFSET_PROFILE_TABLE", "offset_profile_values"),
        ("OS_VERSION_TABLE", "resolve_os_profile"),
        ("DEVICE_PROFILE_TABLE", "resolve_device_profile"),
        ("UDID_SERIAL_TABLE", "resolve_udid_serial"),
        ("DEVICE_NAME_TABLE", "resolve_device_name"),
    ):
        check(f"return _lookup({tbl}, profile)" in sim,
              f"{fn} 未走 _lookup({tbl}, profile)（第 42 轮）")
    check(sim.count("_lookup(") >= 6,
          f"_lookup 调用点应 >=6 处（定义 1 + 5 个函数转发），实际 {sim.count('_lookup(')}")

    # PROTOCOL §1.3 取值对照
    check("iOS 主版本" in proto and "17 / 18 / 26" in proto,
          "PROTOCOL 缺 iOS 主版本 → 三段取值对照表")
    check("PRODUCT" in proto or "product" in proto, "PROTOCOL 缺 product 说明")
    check("D54pAP" in proto and "iPhone15,2" in proto,
          "PROTOCOL 缺第 34 轮 device（product/hardware）随 --profile 的说明")
    check("--profile" in proto, "PROTOCOL 缺 simulator --profile 说明")
    check("os_version" in proto and "17.4" in proto,
          "PROTOCOL 缺 metadata os_version 随 --profile 变动的说明（第 32 轮）")

    # ---- 4. simulator 测试断言 ----
    check('r == "exploited offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27"' in simtest,
          "test_1337_simulator.py 的 status 断言未更新为带 offsets+sample+runtime 后缀")
    check('r == "2.6.1 offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27"' in simtest,
          "test_1337_simulator.py 的 version 断言未更新为带 offsets+sample+runtime 后缀")
    check('r == "exploited offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27"' in simtest,
          "test_1337_simulator.py 缺 --profile 17.4 的 status 断言（第 28 轮）")
    check('r == "2.6.1 offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27"' in simtest,
          "test_1337_simulator.py 缺 --profile 17.4 的 version 断言（第 28 轮）")
    check('_L.resolve_offset_profile("17.4") == "17"' in simtest,
          "test_1337_simulator.py 缺 resolve_offset_profile 表驱动断言")
    check('_L.resolve_os_version("17.4") == "17.4"' in simtest,
          "test_1337_simulator.py 缺 resolve_os_version 表驱动断言（第 32 轮）")
    check('check("profile17.metadata"' in simtest,
          "test_1337_simulator.py 缺 profile17.metadata 端到端断言（第 32 轮）")
    check('check("profile.dev17"' in simtest,
          "test_1337_simulator.py 缺 dev 表驱动断言（第 34 轮）")
    check('check("profile17.device"' in simtest,
          "test_1337_simulator.py 缺 profile17.device 端到端断言（第 34 轮）")

    # ---- 5. PROTOCOL 契约 ----
    for row in ("| `status` | 无 |", "| `version` | 无 |"):
        check(row in proto, f"PROTOCOL 缺命令行 {row}")
    n_offsets = proto.count("offsets=<usable>/19")
    check(n_offsets >= 2, f"PROTOCOL 里 offsets=<usable>/19 应出现 >=2 次（status/version），实际 {n_offsets}")
    n_samples = proto.count("sample=<hits>/80")
    check(n_samples >= 2, f"PROTOCOL 里 sample=<hits>/80 应出现 >=2 次（status/version），实际 {n_samples}")
    n_runtime = proto.count("runtime=<0|1>")
    check(n_runtime >= 2, f"PROTOCOL 里 runtime=<0|1> 应出现 >=2 次（status/version），实际 {n_runtime}")
    check("`exploited`" in proto and "`not_exploited`" in proto,
          "PROTOCOL 缺 exploited / not_exploited 说明")
    check("`2.6.1`" in proto, "PROTOCOL 缺 2.6.1 说明")

    # ---- 6. 编译 + 运行 C++ 单测 ----
    check(TEST_CPP.exists(), "tests/status_offsets_test.cpp 不存在")
    if TEST_CPP.exists():
        t = read("tests/status_offsets_test.cpp")
        check("[status_offsets_test] checks=" in t, "C++ 单测缺统计行")
        check("KernelStructAccessor accNoMem(nullptr, &off)" in t,
              "C++ 单测缺 nullptr km 的 UsableFieldCount 断言")
        check("SampleOverrideCount" in t, "C++ 单测缺 SampleOverrideCount 断言（第 24 轮）")
        check("sample=" in t, "C++ 单测缺 sample= 格式断言（第 24 轮）")
        check("RequiresRuntimeResolve" in t, "C++ 单测缺 RequiresRuntimeResolve 断言（第 27 轮）")
        check("runtime=" in t, "C++ 单测缺 runtime= 格式断言（第 27 轮）")

        exe = SCRATCH / "status_offsets_test"
        cmd = [
            "g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
            f"-I{ROOT / 'include'}",
            str(TEST_CPP),
            str(ROOT / "src/kernel/KernelStructAccessor.cpp"),
            str(ROOT / "src/kernel/SampleStructGroups.cpp"),   # 第 25 轮
            str(ROOT / "src/kernel/XpfPatchfinder.cpp"),
            str(ROOT / "src/kernel/UserOffsetStore.cpp"),
            str(ROOT / "src/kernel/VersionSupport.cpp"),
            str(ROOT / "src/kernel/VersionedOffsetProvider.cpp"),
            "-ldl", "-o", str(exe),
        ]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, f"C++ 单测编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            run = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            out = run.stdout + run.stderr
            m2 = re.search(r"\[status_offsets_test\] checks=(\d+) fails=(\d+)", out)
            check(m2 is not None, "C++ 单测没有输出统计行")
            if m2:
                n_checks, n_fails = int(m2.group(1)), int(m2.group(2))
                print(f"[status_offsets_test] checks={n_checks} fails={n_fails}")
                check(n_fails == 0, f"C++ 单测失败 {n_fails} 项")
                check(n_checks >= 40, f"C++ 断言数 {n_checks} < 40")

    print(f"[test_status_offsets] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
