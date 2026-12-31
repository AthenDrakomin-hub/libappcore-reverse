#!/usr/bin/env python3
"""test_securityd_sbrc_plan.py — 第 71 轮：SecuritydFirstPath.cpp SpringBoard RC 未就绪计划收口对拍

第 71 轮把 src/permissions/SecuritydFirstPath.cpp 里两处逐字符同形的
  return make_plan(SecuritydPhase::kSpringBoardRc, SecuritydBlock::kSbRcNotReady,
                   "securityd copy skipped: SpringBoard RemoteCall not ready", 2399);
收口为文件内静态 helper：
  static SecuritydCopyPlan SbRcNotReadyPlan()
两处调用点：
  ① iOS 18 / 26 minimal_helper_only 分支：helper_failed && !st.sb_rc_ready
  ② iOS 17 securityd_first 分支：!st.sb_rc_ready

做四件事：
  1. 断言 helper 签名 / 体内形态（make_plan(kSpringBoardRc, kSbRcNotReady, 字面量, 2399)）
  2. 断言两处调用点改为 `return SbRcNotReadyPlan();` 且在各自分支块内；原字面量只剩 1 处
  3. 计数与位置：make_plan( == 13、SbRcNotReadyPlan == 3（1 定义 + 2 调用）、
     kSbRcNotReady 在 .cpp 里 2 处（helper + BlockName case）、位置序
     make_plan 定义 < SbRcNotReadyPlan < PlanForVersion
  4. C++ 探针（真编译 SecuritydFirstPath.cpp + VersionSupport.cpp + 探针 main）：
     - iOS 18 ("18.4") / 26 ("26.0.1")：helper_failed=false → kIos18HelperFirst :2206
       helper_failed=true 且 sb_rc_ready=false → kSpringBoardRc / kSbRcNotReady / 2399
       helper_failed=true 且 sb_rc_ready=true → kSecuritydAttach :2774
     - iOS 17 ("17.3.1")：sb_rc_ready=false → kSpringBoardRc / kSbRcNotReady / 2399
       sb_rc_ready=true → kSecuritydAttach :2773
     - iOS 16 / 15 / nullptr：不管 sb_rc_ready → kLegacyInProcess :2138
     - iOS 17 与 iOS 18(helper_failed) 在 sb_rc_ready=false 时返回同一份计划（同 reason 指针 / 同 2399）
     - 前置阻塞优先于版本分支（exploit / v_Data / keychainRemoteSkip / poisoned / succeeded / prepare / max）
     - PhaseName(kSpringBoardRc)=="springboard-rc"、BlockName(kSbRcNotReady)=="sb-rc-not-ready"

运行: python3 tests/test_securityd_sbrc_plan.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/permissions/SecuritydFirstPath.cpp"
SCRATCH = ROOT / ".slb-scratch"
SCRATCH.mkdir(exist_ok=True)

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


def block_after(src, anchor, brace_open_from=None):
    """从 anchor 之后的第一个 '{' 起做花括号配平，返回块体（含外层 {}）"""
    i = src.find(anchor)
    if i < 0:
        return None
    start = brace_open_from if brace_open_from is not None else i
    j = src.find("{", start)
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


PROBE_MAIN = r'''
#include "permissions/SecuritydFirstPath.h"
#include <cstdio>
#include <cstring>

using namespace permissions;

static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}

static const char* kReason = "securityd copy skipped: SpringBoard RemoteCall not ready";

int main() {
    SecuritydCopyState st;

    // ---- 基线：exploit 未就绪 → 先被挡（版本无关） ----
    {
        SecuritydCopyPlan p = PlanForVersion(st, "17.3.1");
        chk(p.next == SecuritydPhase::kBlocked, "exploit_ready=false 应 kBlocked");
        chk(p.block == SecuritydBlock::kExploitNotReady, "exploit_ready=false 应 kExploitNotReady");
        chk(p.evidence_line == 2393, "exploit-not-ready 行号应为 2393");
        SecuritydCopyPlan p18 = PlanForVersion(st, "18.4");
        chk(p18.block == SecuritydBlock::kExploitNotReady, "iOS18 + exploit 未就绪 应 kExploitNotReady");
        chk(p18.evidence_line == 2393, "iOS18 exploit-not-ready 行号应 2393");
    }
    st.exploit_ready = true;

    // ---- iOS 18 ("18.4") ----
    {
        SecuritydCopyState s = st;
        s.helper_failed = false;
        s.sb_rc_ready = false;
        SecuritydCopyPlan p = PlanForVersion(s, "18.4");
        chk(p.next == SecuritydPhase::kIos18HelperFirst, "18.4 helper_failed=false → kIos18HelperFirst");
        chk(p.block == SecuritydBlock::kNone, "18.4 helper-first block 应 kNone");
        chk(p.evidence_line == 2206, "18.4 helper-first 行号应 2206");

        s.helper_failed = true;
        s.sb_rc_ready = false;
        p = PlanForVersion(s, "18.4");
        chk(p.next == SecuritydPhase::kSpringBoardRc, "18.4 helper_failed && !sb_rc_ready → kSpringBoardRc");
        chk(p.block == SecuritydBlock::kSbRcNotReady, "18.4 helper_failed && !sb_rc_ready → kSbRcNotReady");
        chk(p.evidence_line == 2399, "iOS18 sb-rc-not-ready 行号应 2399");
        chk(p.reason != nullptr && strcmp(p.reason, kReason) == 0, "iOS18 reason 串不符");
        const char* r18 = p.reason;

        s.sb_rc_ready = true;
        p = PlanForVersion(s, "18.4");
        chk(p.next == SecuritydPhase::kSecuritydAttach, "18.4 helper_failed && sb_rc_ready → kSecuritydAttach");
        chk(p.block == SecuritydBlock::kNone, "18.4 attach block 应 kNone");
        chk(p.evidence_line == 2774, "18.4 attach 行号应 2774");

        // ---- iOS 17 在 sb_rc_ready=false 时给的计划与 iOS 18 完全同形 ----
        SecuritydCopyState s17 = st;
        s17.sb_rc_ready = false;
        SecuritydCopyPlan p17 = PlanForVersion(s17, "17.3.1");
        chk(p17.next == SecuritydPhase::kSpringBoardRc, "17.3.1 !sb_rc_ready → kSpringBoardRc");
        chk(p17.block == SecuritydBlock::kSbRcNotReady, "17.3.1 !sb_rc_ready → kSbRcNotReady");
        chk(p17.evidence_line == 2399, "17.3.1 sb-rc-not-ready 行号应 2399");
        chk(p17.reason == r18, "iOS17 / iOS18 sb-rc 计划应共用同一 reason 指针");
        chk(p17.reason != nullptr && strcmp(p17.reason, kReason) == 0, "iOS17 reason 串不符");

        s17.sb_rc_ready = true;
        p17 = PlanForVersion(s17, "17.3.1");
        chk(p17.next == SecuritydPhase::kSecuritydAttach, "17.3.1 sb_rc_ready → kSecuritydAttach");
        chk(p17.block == SecuritydBlock::kNone, "17.3.1 attach block 应 kNone");
        chk(p17.evidence_line == 2773, "17.3.1 attach 行号应 2773");
    }

    // ---- iOS 26.0.1（18 族） ----
    {
        SecuritydCopyState s = st;
        s.helper_failed = false;
        SecuritydCopyPlan p = PlanForVersion(s, "26.0.1");
        chk(p.next == SecuritydPhase::kIos18HelperFirst, "26.0.1 helper_failed=false → kIos18HelperFirst");
        chk(p.evidence_line == 2206, "26.0.1 helper-first 行号应 2206");

        s.helper_failed = true;
        s.sb_rc_ready = false;
        p = PlanForVersion(s, "26.0.1");
        chk(p.next == SecuritydPhase::kSpringBoardRc && p.block == SecuritydBlock::kSbRcNotReady,
            "26.0.1 helper_failed && !sb_rc_ready → kSpringBoardRc/kSbRcNotReady");
        chk(p.evidence_line == 2399, "26.0.1 sb-rc 行号应 2399");

        s.sb_rc_ready = true;
        p = PlanForVersion(s, "26.0.1");
        chk(p.next == SecuritydPhase::kSecuritydAttach && p.evidence_line == 2774,
            "26.0.1 sb_rc_ready → kSecuritydAttach :2774");
    }

    // ---- iOS 16 / 15 / nullptr：老路径，不看 sb_rc_ready ----
    {
        SecuritydCopyState s = st;
        s.sb_rc_ready = false;
        const char* vers[] = {"16.6.1", "15.8.6", nullptr, ""};
        for (int i = 0; i < 4; i++) {
            SecuritydCopyPlan p = PlanForVersion(s, vers[i]);
            chk(p.next == SecuritydPhase::kLegacyInProcess, "老版本应 kLegacyInProcess");
            chk(p.block == SecuritydBlock::kNone, "老版本 block 应 kNone");
            chk(p.evidence_line == 2138, "老版本行号应 2138");
        }
        s.sb_rc_ready = true;
        SecuritydCopyPlan p = PlanForVersion(s, "16.6.1");
        chk(p.next == SecuritydPhase::kLegacyInProcess, "16.6.1 sb_rc_ready 仍 kLegacyInProcess");
    }

    // ---- 前置阻塞优先于版本分支（iOS 17 + !sb_rc_ready 也先被挡） ----
    {
        SecuritydCopyState s = st;
        s.sb_rc_ready = false;
        s.vdata_final_local_only = true;
        SecuritydCopyPlan p = PlanForVersion(s, "17.3.1");
        chk(p.next == SecuritydPhase::kBlocked && p.block == SecuritydBlock::kVDataFinalLocalOnly,
            "vdata_final_local_only 应优先于 sb-rc-not-ready");
        chk(p.evidence_line == 2755, "vdata_final_local_only 行号应 2755");

        s = st; s.sb_rc_ready = false; s.keychain_remote_skip_securityd = true;
        p = PlanForVersion(s, "18.4");
        chk(p.block == SecuritydBlock::kKeychainRemoteSkip && p.evidence_line == 2400,
            "keychain_remote_skip 应优先于 helper-first");

        s = st; s.sb_rc_ready = false; s.poisoned_this_boot = true;
        p = PlanForVersion(s, "17.3.1");
        chk(p.block == SecuritydBlock::kPoisonedThisBoot && p.evidence_line == 2401,
            "poisoned_this_boot 应优先于 sb-rc-not-ready");

        s = st; s.sb_rc_ready = false; s.succeeded_this_boot = true;
        p = PlanForVersion(s, "17.3.1");
        chk(p.next == SecuritydPhase::kDone && p.evidence_line == 2391,
            "succeeded_this_boot → kDone :2391");

        s = st; s.sb_rc_ready = false; s.prepare_done_this_boot = true;
        p = PlanForVersion(s, "17.3.1");
        chk(p.block == SecuritydBlock::kPrepareDoneThisBoot && p.evidence_line == 2392,
            "prepare_done_this_boot 优先");

        s = st; s.sb_rc_ready = false; s.attach_attempts = 3; s.max_attach_per_upload = 3;
        p = PlanForVersion(s, "17.3.1");
        chk(p.block == SecuritydBlock::kMaxAttachReached && p.evidence_line == 2398,
            "attach_attempts>=max 优先");
        s.attach_attempts = 2;
        p = PlanForVersion(s, "17.3.1");
        chk(p.block == SecuritydBlock::kSbRcNotReady, "attach_attempts<max 才轮到 sb-rc");
    }

    // ---- 名字表 ----
    chk(strcmp(PhaseName(SecuritydPhase::kSpringBoardRc), "springboard-rc") == 0,
        "PhaseName(kSpringBoardRc) 应为 springboard-rc");
    chk(strcmp(BlockName(SecuritydBlock::kSbRcNotReady), "sb-rc-not-ready") == 0,
        "BlockName(kSbRcNotReady) 应为 sb-rc-not-ready");
    chk(strcmp(PhaseName(SecuritydPhase::kSecuritydAttach), "securityd-attach") == 0,
        "PhaseName(kSecuritydAttach) 应为 securityd-attach");

    printf("securityd_sbrc_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''


def main():
    src = CPP.read_text(encoding="utf-8", errors="replace")
    code = strip_comments(src)

    # ---- 1. helper 形态 ----
    helper = func_full(code, "static SecuritydCopyPlan SbRcNotReadyPlan()")
    check(helper is not None, "找不到 SbRcNotReadyPlan 定义")
    if helper:
        check("return make_plan(" in helper, "helper 体内未调用 make_plan")
        check("SecuritydPhase::kSpringBoardRc" in helper, "helper 缺 kSpringBoardRc")
        check("SecuritydBlock::kSbRcNotReady" in helper, "helper 缺 kSbRcNotReady")
        check("2399" in helper, "helper 缺行号 2399")
        check('"securityd copy skipped: SpringBoard RemoteCall not ready"' in helper,
              "helper 缺样本原串")
        # 一行都不该多出别的分支
        check(helper.count("make_plan(") == 1, "helper 内 make_plan 调用应恰 1 处")
        check(helper.count("return ") == 1, "helper 内 return 应恰 1 处")

    # ---- 2. 两处调用点在各自分支块内 ----
    plan_fn = func_full(code, "SecuritydCopyPlan PlanForVersion(")
    check(plan_fn is not None, "找不到 PlanForVersion")
    if plan_fn:
        check(plan_fn.count("SbRcNotReadyPlan()") == 2,
              f"PlanForVersion 内 SbRcNotReadyPlan() 应 2 处，实际 {plan_fn.count('SbRcNotReadyPlan()')}")
        marker = 'return SbRcNotReadyPlan();'
        check(plan_fn.count(marker) == 2, f"`{marker}` 应 2 处")

        # iOS 18 分支：if (beh.minimal_helper_only) { ... if (!st.sb_rc_ready) return SbRcNotReadyPlan(); ... }
        b18 = block_after(plan_fn, "if (beh.minimal_helper_only)")
        check(b18 is not None, "找不到 minimal_helper_only 分支块")
        if b18:
            check("SbRcNotReadyPlan()" in b18, "minimal_helper_only 分支内未调用 SbRcNotReadyPlan")
            check("if (!st.sb_rc_ready)" in b18, "minimal_helper_only 分支缺 !st.sb_rc_ready 判空")
            check("if (!st.helper_failed)" in b18, "minimal_helper_only 分支缺 helper_failed 前置")
            # 顺序：helper_failed 判断 → sb_rc_ready 判断 → attach
            check(b18.find("if (!st.helper_failed)") < b18.find("if (!st.sb_rc_ready)") <
                  b18.find("SecuritydPhase::kSecuritydAttach"),
                  "iOS 18 分支顺序应为 helper_failed → sb_rc_ready → kSecuritydAttach")

        # iOS 17 分支：if (beh.securityd_first) { if (!st.sb_rc_ready) return SbRcNotReadyPlan(); ... }
        b17 = block_after(plan_fn, "if (beh.securityd_first)")
        check(b17 is not None, "找不到 securityd_first 分支块")
        if b17:
            check("SbRcNotReadyPlan()" in b17, "securityd_first 分支内未调用 SbRcNotReadyPlan")
            check("if (!st.sb_rc_ready)" in b17, "securityd_first 分支缺 !st.sb_rc_ready 判空")
            check(b17.find("if (!st.sb_rc_ready)") < b17.find("SecuritydPhase::kSecuritydAttach"),
                  "iOS 17 分支顺序应为 sb_rc_ready → kSecuritydAttach")
            check(b17.find("if (!st.sb_rc_ready)") < b17.find("return SbRcNotReadyPlan();"),
                  "iOS 17 分支应在 !sb_rc_ready 后返回 SbRcNotReadyPlan")

    # ---- 3. 计数与位置 ----
    check(src.count("make_plan(") == 13,
          f"make_plan( 应 13 处（1 定义 + 1 helper + 11 调用），实际 {src.count('make_plan(')}")
    check(src.count("SbRcNotReadyPlan") == 3,
          f"SbRcNotReadyPlan 应 3 处（1 定义 + 2 调用），实际 {src.count('SbRcNotReadyPlan')}")
    check(src.count('"securityd copy skipped: SpringBoard RemoteCall not ready"') == 1,
          "样本原串应只在 helper 内 1 处")
    check(code.count("2399") == 1,
          f"代码里 2399 应只在 helper 内 1 处，实际 {code.count('2399')}")
    check(code.count("SecuritydPhase::kSpringBoardRc") == 2,
          f"SecuritydPhase::kSpringBoardRc 应 2 处（helper + PhaseName case），实际 {code.count('SecuritydPhase::kSpringBoardRc')}")
    check(code.count("SecuritydBlock::kSbRcNotReady") == 2,
          f"SecuritydBlock::kSbRcNotReady 应 2 处（helper + BlockName case），实际 {code.count('SecuritydBlock::kSbRcNotReady')}")
    check(code.count("kSbRcNotReady") == 2,
          f"kSbRcNotReady 全文件应 2 处（helper + BlockName case），实际 {code.count('kSbRcNotReady')}")
    check(src.count("} // namespace permissions") == 1, "结尾 namespace 注释丢失")

    i_def = src.find("static SecuritydCopyPlan make_plan(")
    i_helper = src.find("static SecuritydCopyPlan SbRcNotReadyPlan()")
    i_plan = src.find("SecuritydCopyPlan PlanForVersion(")
    check(i_def >= 0 and i_helper > i_def and i_plan > i_helper,
          f"位置序应为 make_plan 定义 < SbRcNotReadyPlan < PlanForVersion（{i_def}/{i_helper}/{i_plan}）")

    # ---- 4. C++ 探针（整文件编译） ----
    probe = SCRATCH / "securityd_sbrc_probe.cpp"
    probe.write_text(PROBE_MAIN, encoding="utf-8")
    exe = SCRATCH / "securityd_sbrc_probe"
    cmd = ["g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-Iinclude",
           str(probe.relative_to(ROOT)),
           "src/permissions/SecuritydFirstPath.cpp",
           "src/kernel/VersionSupport.cpp",
           "-o", str(exe.relative_to(ROOT))]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    check(r.returncode == 0, f"C++ 探针编译失败: {r.stderr[:600]}")
    if r.returncode == 0:
        rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
        out = rr.stdout + rr.stderr
        check("PROBE-FAIL" not in out, f"探针失败: {out[:600]}")
        check("securityd_sbrc_probe OK" in out, f"探针未输出 OK: {out[:400]}")
        print(out.strip())

    print(f"[test_securityd_sbrc_plan] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
