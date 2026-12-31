#!/usr/bin/env python3
"""test_autorun_claim_once.py — 第 98 轮：autorun.mm 一次性闸门收口对拍

第 98 轮在 src/autorun.mm 做一处等价收口（3 个文件级 bool 标志的「只执行一次」闸门）：

    if (s_scheduled) return;          if (s_ran) return;          if (s_autorun_started) return;
    s_scheduled = true;               s_ran = true;               s_autorun_started = true;
→ 文件内 static 函数（置于三个 static bool 声明之后、`// 全局变量 (逆向自 dylib)` 之前）：
        // 第 98 轮：3 处「只执行一次」闸门收口（已置位则返回 false 早退，否则置位并返回 true）。
        static bool ac_claim_once(bool* flag) {
            if (*flag) return false;
            *flag = true;
            return true;
        }
三处调用改为：
            if (!ac_claim_once(&s_scheduled)) return;
            if (!ac_claim_once(&s_ran)) return;
            if (!ac_claim_once(&s_autorun_started)) return;

（`if (s_x) return;` + `s_x = true;` 2 行 3 处 → 每处 1 行调用；置位时机与早退条件逐点等价。）

做七件事：
  1. helper 形态断言（签名行逐字 / 体内 3 行 / file-local static）
  2. 位置序：`#import "acquisition/MetadataServer.h"` < `s_autorun_started` < `s_scheduled` < `s_ran`
     < ac_claim_once < `// 全局变量` < `g_agentVersion` < `save_uuid_to_keychain`
     < `_ac_schedule_acquisition` < `libappcore_do_acquisition` < `libappcore_autorun`
     < `@interface _LibappcoreAutoInit` < `@implementation _LibappcoreAutoInit` < `+ (void)load`
  3. 三处调用点整行（缩进 4）各 1 处；三个入口函数体内旧 `if (s_x) return;` / `s_x = true;` 清零；
     各函数其余语句逐字保留
  4. 65 项计数对拍（剥注释，基线 28f635d 与当前双对拍）
  5. 文本重建等价（删 helper 注释+定义 + 三处调用换回基线旧 2 行后 == 基线全文）
  6. git 基线 28f635d（第 97 轮）对拍 + 行数 95 → 99
  7. Linux g++ 探针：抽 helper 原文直接编译成 C++（helper 本体即 C++：bool* 形参），
     真编译真跑：
       - 单 flag：首次 true / 二次 false / flag 置位且不再回退
       - 三 flag 独立（s_scheduled / s_ran / s_autorun_started）互不影响
       - 三个入口的状态机模拟（首次调用各执行正文一次；后续调用早退不执行正文）
       - 与基线逐字语义参考实现 ac_claim_once_ref（两行内联写法）逐次返回值与终态一致

该文件依赖 Foundation / Security / dlfcn（ObjC++ .mm），Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_autorun_claim_once.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/autorun.mm"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "28f635d"  # 第 97 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static bool ac_claim_once(bool* flag)"
SIG_IMPORT = '#import "acquisition/MetadataServer.h"'
SIG_FLAG_A = "static bool s_autorun_started = false;"
SIG_FLAG_S = "static bool s_scheduled = false;"
SIG_FLAG_R = "static bool s_ran = false;"
SIG_GLOBALS = "// 全局变量 (逆向自 dylib)"
SIG_AGENT = 'NSString* g_agentVersion = @"2.6.1";'
SIG_SAVEUUID = "void save_uuid_to_keychain(NSString* uuid)"
SIG_SCHED = "void _ac_schedule_acquisition(void)"
SIG_ACQ = "void libappcore_do_acquisition(void)"
SIG_RUN = "void libappcore_autorun(void)"
SIG_AUTO_IFACE = "@interface _LibappcoreAutoInit : NSObject"
SIG_AUTO_IMPL = "@implementation _LibappcoreAutoInit"
SIG_LOAD = "+ (void)load"

HELPER_SIG = "static bool ac_claim_once(bool* flag) {"
HELPER_BODY = ["if (*flag) return false;", "*flag = true;", "return true;"]

CALL_1 = "    if (!ac_claim_once(&s_scheduled)) return;"
CALL_2 = "    if (!ac_claim_once(&s_ran)) return;"
CALL_3 = "    if (!ac_claim_once(&s_autorun_started)) return;"

OLD_1 = "    if (s_scheduled) return;\n    s_scheduled = true;"
OLD_2 = "    if (s_ran) return;\n    s_ran = true;"
OLD_3 = "    if (s_autorun_started) return;\n    s_autorun_started = true;"

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("if (s_scheduled) return;", 1, 0),
    ("if (s_ran) return;", 1, 0),
    ("if (s_autorun_started) return;", 1, 0),
    ("s_scheduled = true;", 1, 0),
    ("s_ran = true;", 1, 0),
    ("s_autorun_started = true;", 1, 0),
    ("s_scheduled", 3, 2),
    ("s_ran", 3, 2),
    ("s_autorun_started", 3, 2),
    ("ac_claim_once(", 0, 4),
    ("ac_claim_once(&", 0, 3),
    ("static bool ac_claim_once(bool* flag)", 0, 1),
    ("if (!ac_claim_once(&s_scheduled)) return;", 0, 1),
    ("if (!ac_claim_once(&s_ran)) return;", 0, 1),
    ("if (!ac_claim_once(&s_autorun_started)) return;", 0, 1),
    ("static bool ", 3, 4),
    ("static bool s_autorun_started = false;", 1, 1),
    ("static bool s_scheduled = false;", 1, 1),
    ("static bool s_ran = false;", 1, 1),
    ("dispatch_async(", 2, 2),
    ("dispatch_after(", 1, 1),
    ("__attribute__((constructor))", 1, 1),
    ("+ (void)load", 1, 1),
    ("@interface _LibappcoreAutoInit : NSObject", 1, 1),
    ("@implementation _LibappcoreAutoInit", 1, 1),
    ("@end", 2, 2),
    ("libappcore_do_acquisition", 2, 2),
    ("libappcore_autorun", 2, 2),
    ("libappcore_do_acquisition();", 1, 1),
    ("libappcore_autorun();", 1, 1),
    ("save_uuid_to_keychain", 1, 1),
    ("SecItemAdd(", 1, 1),
    ("kSecClassGenericPassword", 1, 1),
    ("device_uuid", 1, 1),
    ("[IOSDeviceInfo IsSupported]", 1, 1),
    ("AcquisitionNotViable", 1, 1),
    ("AcqViewCntrlr_", 2, 2),
    ("[controller Sploit]", 1, 1),
    ("[controller RunServer]", 1, 1),
    ("getpid()", 1, 1),
    ("getppid()", 1, 1),
    ("_NSGetExecutablePath", 1, 1),
    ("strrchr(", 1, 1),
    ("g_execPathBuffer", 4, 4),
    ("g_execBasename", 2, 2),
    ("g_pcbBackupBuffer", 1, 1),
    ("g_agentVersion", 1, 1),
    ('"2.6.1"', 1, 1),
    ("DISPATCH_QUEUE_PRIORITY_BACKGROUND", 1, 1),
    ("3 * NSEC_PER_SEC", 1, 1),
    ("NSNotificationCenter", 2, 2),
    ("defaultCenter", 1, 1),
    ("Acquisition is not viable", 1, 1),
    ("autorun started", 1, 1),
    ("entry: PID=%d PPID=%d", 1, 1),
    ("@interface", 1, 1),
    ("@implementation", 1, 1),
    ("__bridge id", 4, 4),
    ("static bool ac_claim_once(", 0, 1),
    ("ac_claim_once(bool* flag) {", 0, 1),
    ("if (*flag) return false;", 0, 1),
    ("*flag = true;", 0, 1),
    ("return true;", 0, 1),
    ("if (!ac_claim_once(", 0, 3),
    ("if (!ac_claim_once(", 0, 3),
]


def build_probe(helper_src):
    return r'''#include <cstdio>

''' + helper_src + r'''

// 基线逐字语义参考实现（原 2 行内联写法：if (flag) return; flag = true;）
static bool ac_claim_once_ref(bool* flag) {
    if (*flag) return false;
    *flag = true;
    return true;
}

static int fails = 0;
static void chk(bool c, const char* name) {
    if (!c) { fails++; printf("FAIL %s\n", name); }
}

int main() {
    // ---- 1. 单 flag：首次 true / 二次 false / 置位后保持 ----
    bool f = false;
    chk(f == false, "初始应为 false");
    chk(ac_claim_once(&f) == true, "首次调用应返回 true");
    chk(f == true, "首次调用后 flag 应置位");
    chk(ac_claim_once(&f) == false, "二次调用应返回 false");
    chk(f == true, "二次调用后 flag 仍为 true");
    chk(ac_claim_once(&f) == false, "三次调用应返回 false");
    printf("case1 first=1 second=0 third=0 flag=%d\n", f);

    // ---- 2. 三 flag 独立（对应 s_scheduled / s_ran / s_autorun_started） ----
    bool a = false, b = false, c = false;
    chk(ac_claim_once(&a) == true, "flag a 首次应为 true");
    chk(ac_claim_once(&a) == false, "flag a 二次应为 false");
    chk(ac_claim_once(&b) == true, "flag b 首次应为 true");
    chk(ac_claim_once(&c) == true, "flag c 首次应为 true");
    chk(ac_claim_once(&b) == false, "flag b 二次应为 false");
    chk(ac_claim_once(&c) == false, "flag c 二次应为 false");
    chk(a == true && b == true && c == true, "三个 flag 应各自置位");
    printf("case2 a=1 b=1 c=1\n");

    // ---- 3. 三个入口的状态机模拟（首次执行正文一次，二次早退不执行） ----
    bool s_scheduled = false, s_ran = false, s_autorun_started = false;
    int body_sched = 0, body_acq = 0, body_run = 0;
    for (int i = 0; i < 3; i++) {
        if (!ac_claim_once(&s_scheduled)) { /* return 早退 */ } else { body_sched++; }
        if (!ac_claim_once(&s_ran)) { /* return 早退 */ } else { body_acq++; }
        if (!ac_claim_once(&s_autorun_started)) { /* return 早退 */ } else { body_run++; }
    }
    chk(body_sched == 1, "s_scheduled 正文应恰执行 1 次");
    chk(body_acq == 1, "s_ran 正文应恰执行 1 次");
    chk(body_run == 1, "s_autorun_started 正文应恰执行 1 次");
    printf("case3 body_sched=%d body_acq=%d body_run=%d\n", body_sched, body_acq, body_run);

    // ---- 4. 与基线 2 行内联参考实现逐次返回值与终态对拍 ----
    bool x1 = false, x2 = false;
    bool r1[4], r2[4];
    for (int i = 0; i < 4; i++) r1[i] = ac_claim_once(&x1);
    for (int i = 0; i < 4; i++) r2[i] = ac_claim_once_ref(&x2);
    bool same = (x1 == x2);
    for (int i = 0; i < 4; i++) same = same && (r1[i] == r2[i]);
    chk(same, "与基线参考实现 4 次返回值与终态一致");
    chk(r1[0] == true && r1[1] == false && r1[2] == false && r1[3] == false,
        "返回值序列应为 1,0,0,0");
    printf("case4 seq=%d%d%d%d same=%d\n", r1[0], r1[1], r1[2], r1[3], same);

    if (fails == 0) printf("autorun_claim_once_probe OK\n");
    return fails ? 1 : 0;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/autorun.mm")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 ac_claim_once 定义")
    check(src.count(SIG_HELPER) == 1, f"ac_claim_once 定义应恰 1 处，实际 {src.count(SIG_HELPER)}")
    if h:
        lines = h.splitlines()
        check(lines[0] == HELPER_SIG, f"helper 签名行不符: {lines[0]!r}")
        b = body_of(src, SIG_HELPER)
        check(norm_lines(b) == HELPER_BODY, f"ac_claim_once 体内行不符: {norm_lines(b)}")
        check("if (*flag) return false;" in h, "ac_claim_once 应在已置位时返回 false")
        check("*flag = true;" in h, "ac_claim_once 应置位")
        check("return true;" in h, "ac_claim_once 应返回 true")

    # ---- 2. 位置序 ----
    i_imp = src.find(SIG_IMPORT)
    i_fa = src.find(SIG_FLAG_A)
    i_fs = src.find(SIG_FLAG_S)
    i_fr = src.find(SIG_FLAG_R)
    i_h = src.find(SIG_HELPER)
    i_glob = src.find(SIG_GLOBALS)
    i_agent = src.find(SIG_AGENT)
    i_save = src.find(SIG_SAVEUUID)
    i_sched = src.find(SIG_SCHED)
    i_acq = src.find(SIG_ACQ)
    i_run = src.find(SIG_RUN)
    i_iface = src.find(SIG_AUTO_IFACE)
    i_impl = src.find(SIG_AUTO_IMPL)
    i_load = src.find(SIG_LOAD)
    check(0 <= i_imp < i_fa < i_fs < i_fr < i_h < i_glob < i_agent < i_save < i_sched < i_acq
          < i_run < i_iface < i_impl < i_load,
          "位置序应为 #import < s_autorun_started < s_scheduled < s_ran < ac_claim_once "
          "< // 全局变量 < g_agentVersion < save_uuid_to_keychain < _ac_schedule_acquisition "
          "< libappcore_do_acquisition < libappcore_autorun < @interface _LibappcoreAutoInit "
          "< @implementation _LibappcoreAutoInit < + (void)load "
          f"({i_imp}/{i_fa}/{i_fs}/{i_fr}/{i_h}/{i_glob}/{i_agent}/{i_save}/{i_sched}/{i_acq}"
          f"/{i_run}/{i_iface}/{i_impl}/{i_load})")

    # ---- 3. 调用点 ----
    lines = src.splitlines()
    for call, old_if, old_set in (
            (CALL_1, "    if (s_scheduled) return;", "    s_scheduled = true;"),
            (CALL_2, "    if (s_ran) return;", "    s_ran = true;"),
            (CALL_3, "    if (s_autorun_started) return;", "    s_autorun_started = true;")):
        check(len([l for l in lines if l == call]) == 1,
              f"调用行应恰 1 处: {call!r}，实际 {len([l for l in lines if l == call])}")
        check(len([l for l in lines if l == old_if]) == 0, f"旧闸门行未清零: {old_if!r}")
        check(len([l for l in lines if l == old_set]) == 0, f"旧置位行未清零: {old_set!r}")

    ps = body_of(src, SIG_SCHED)
    check(ps is not None, "找不到 _ac_schedule_acquisition 函数体")
    if ps is not None:
        check(ps.count("ac_claim_once(&s_scheduled)") == 1, "_ac_schedule_acquisition 体内应有 1 处 ac_claim_once(&s_scheduled)")
        check("dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_BACKGROUND, 0), ^{" in ps,
              "_ac_schedule_acquisition 的 dispatch_async 应保留")
        check("libappcore_do_acquisition();" in ps, "_ac_schedule_acquisition 应保留采集调用")
        check("if (s_scheduled) return;" not in ps, "_ac_schedule_acquisition 旧闸门行应清零")

    pa = body_of(src, SIG_ACQ)
    check(pa is not None, "找不到 libappcore_do_acquisition 函数体")
    if pa is not None:
        check(pa.count("ac_claim_once(&s_ran)") == 1, "libappcore_do_acquisition 体内应有 1 处 ac_claim_once(&s_ran)")
        check("[IOSDeviceInfo IsSupported]" in pa, "设备支持性检查应保留")
        check("AcquisitionNotViable" in pa, "不可行通知应保留")
        check("[controller Sploit];" in pa, "漏洞利用调用应保留")
        check("[controller RunServer];" in pa, "本地服务器启动应保留")
        check("if (s_ran) return;" not in pa, "libappcore_do_acquisition 旧闸门行应清零")

    pr = body_of(src, SIG_RUN)
    check(pr is not None, "找不到 libappcore_autorun 函数体")
    if pr is not None:
        check(pr.count("ac_claim_once(&s_autorun_started)") == 1,
              "libappcore_autorun 体内应有 1 处 ac_claim_once(&s_autorun_started)")
        check("dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC)," in pr,
              "autorun 的 dispatch_after 应保留")
        check("_ac_schedule_acquisition();" in pr, "autorun 应保留调度调用")
        check("if (s_autorun_started) return;" not in pr, "libappcore_autorun 旧闸门行应清零")

    # 未动面
    check("__attribute__((constructor))" in src, "constructor 属性应保留")
    check("libappcore_autorun();" in src, "+load 内双保险调用应保留")
    check('kSecAttrService: @"device_uuid"' in src, "钥匙串 service 键应保留")
    check("SecItemAdd(" in src, "钥匙串写入应保留")
    check("_NSGetExecutablePath" in src, "可执行路径获取应保留")
    check("strrchr(" in src, "basename 提取应保留")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 98 轮：")
        check(hdr_start > 0, "找不到 helper 头部注释块")
        if hdr_start > 0:
            i_hh = src.find(SIG_HELPER)
            h_end = i_hh + len(h)
            tail = src[h_end:]
            check(tail.startswith("\n\n"), f"helper 之后应接两个换行，实际 {tail[:4]!r}")
            rebuilt = src[:hdr_start] + tail.lstrip("\n")
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 ac_claim_once 定义")
            for call, old in ((CALL_1, OLD_1), (CALL_2, OLD_2), (CALL_3, OLD_3)):
                check(rebuilt.count(call) == 1, f"重建时未找到调用行: {call!r}")
                rebuilt = rebuilt.replace(call, old, 1)
            check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与 3 处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 ac_claim_once")
        check(base.count("if (s_scheduled) return;") == 1, "基线应有 1 处 s_scheduled 闸门")
        check(base.count("if (s_ran) return;") == 1, "基线应有 1 处 s_ran 闸门")
        check(base.count("if (s_autorun_started) return;") == 1, "基线应有 1 处 s_autorun_started 闸门")
        check(len(base.splitlines()) == 95, f"基线行数应 95，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 99, f"当前行数应 99，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "autorun_claim_once_probe.cpp"
        probe_bin = SCRATCH / "autorun_claim_once_probe"
        probe_cpp.write_text(build_probe(h), encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            out = rr.stdout
            check(rr.returncode == 0 and "autorun_claim_once_probe OK" in out,
                  f"探针运行失败: rc={rr.returncode} out={out[:300]} err={rr.stderr[:200]}")
            check("FAIL" not in out, f"探针存在失败断言:\n{out[:400]}")
            check("case1 first=1 second=0 third=0 flag=1" in out, "探针 case1 输出不符")
            check("case2 a=1 b=1 c=1" in out, "探针 case2 输出不符")
            check("case3 body_sched=1 body_acq=1 body_run=1" in out, "探针 case3 输出不符")
            check("case4 seq=1000 same=1" in out, "探针 case4 输出不符")

    print(f"[test_autorun_claim_once] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
