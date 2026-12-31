#!/usr/bin/env python3
"""test_round103_struct_layout_verify.py — 第 103 轮：
  (1) 5 个 ucred 候选偏移接进 provider（未校验状态 + 锚点校验接口；未校验不计入 VerifiedCount）
  (2) 10 个 config-dependent 偏移：xnu 宏条件列出 + 手算/脚本展开
      （第 103 轮 8 项可定、2 项阻断；第 104 轮把 ipc_port 两项展开为 0x58 → 10/10，本测试同步更新）
  (3) KernelTextBase()/KernelSlide() 的依据查证（libxpf / xnu 头）→ 仍 0

本轮改动：
  · include/kernel/KernelStructLayout.h 77 → 133 行
      VerifyState（kVerifyNoCandidate/Unverified/Anchored/Conflict）+ VerifyStateName
      AnchorValue + AnchorCheck + VerifyStateOf + UnverifiedCount + ResetVerifyState
      ConfigBranch + ConfigBranches + ConfigResolved + ConfigResolvedCount + ConfigCondition
      VerifiedCount 语义：只数 state == kVerifyAnchored（默认 0）
  · src/kernel/KernelStructLayout.cpp 226 → 421 行
      VerifyStateTable / VState() / AnchorCheck 实现 / kConfigBranches[10]（第 104 轮起 10 resolved）
  · src/kernel/VersionedOffsetProvider.cpp 465 → 545 行
      CandidateFieldCount / CandidateOffset / CandidateState / CandidateStateName /
      UnverifiedCandidateCount / VerifiedCount / AnchorVerify / AnchorVerifyWithGlobals /
      AnchorVerifyWithStaticTable；KernelTextBase()/KernelSlide() 注释补 xnu 依据（仍 0）
  · 新增 tools/xnu_layout_expand.py（宏展开手算器，--tsv 与 C++ 表逐项对拍）
  · 新增 recovered/xnu-12377/round103/（17 个 xnu 头/源 + SHA256SUMS.txt）

运行: python3 tests/test_round103_struct_layout_verify.py
"""

import hashlib
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
VO_CPP = ROOT / "src/kernel/VersionedOffsetProvider.cpp"
KSL_H = ROOT / "include/kernel/KernelStructLayout.h"
KSL_CPP = ROOT / "src/kernel/KernelStructLayout.cpp"
XNU_R103 = ROOT / "recovered/xnu-12377/round103"
TOOL = ROOT / "tools/xnu_layout_expand.py"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "aa9590d"  # 第 102 轮 commit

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


def git_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def lines_of(path):
    return sum(1 for _ in path.open("rb"))


def run(cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)


# ============================================================================
# 0. 常量：10 个 config-dependent 偏移（第 103 轮 8 项 + 第 104 轮展开的 ipc_port 两项）
#    与 tools/xnu_layout_expand.py 对拍；第 104 轮起 CONFIG_BLOCKED 为空（全部 resolved）
# ============================================================================
CONFIG_EXPECT = {
    "off_proc_p_proc_ro": 0x18,
    "off_proc_ro_p_ucred": 0x28,
    "off_proc_ro_pr_task": 0x08,
    "off_proc_p_pid": 0x60,
    "off_proc_p_list_le_next": 0x00,
    "off_task_map": 0x28,
    "off_ipc_port_ip_kobject": 0x58,       # 第 104 轮（gcc 探针 offsetof）
    "off_ipc_port_ip_nsrequest": 0x58,     # 第 104 轮（同一 union，同偏移）
    "off_vm_map_hdr": 0x10,
    "off_vm_map_entry_links_next": 0x08,
}
CONFIG_BLOCKED = []
CONFIG_ORDER = [
    "off_proc_p_proc_ro", "off_proc_ro_p_ucred", "off_proc_ro_pr_task", "off_proc_p_pid",
    "off_proc_p_list_le_next", "off_task_map", "off_ipc_port_ip_kobject",
    "off_ipc_port_ip_nsrequest", "off_vm_map_hdr", "off_vm_map_entry_links_next",
]


# ============================================================================
# 1. 静态对拍
# ============================================================================
def test_static():
    h = KSL_H.read_text()
    c = KSL_CPP.read_text()
    v = VO_CPP.read_text()

    # ---- 1.1 行数 ----
    check(lines_of(KSL_H) == 137, f"KernelStructLayout.h 行数 {lines_of(KSL_H)} != 137")
    check(lines_of(KSL_CPP) == 438, f"KernelStructLayout.cpp 行数 {lines_of(KSL_CPP)} != 438")
    check(lines_of(VO_CPP) == 545, f"VersionedOffsetProvider.cpp 行数 {lines_of(VO_CPP)} != 545")
    base_h = git_file("include/kernel/KernelStructLayout.h")
    base_c = git_file("src/kernel/KernelStructLayout.cpp")
    check(base_h is not None and len(base_h.splitlines()) == 77,
          "基线 KernelStructLayout.h 行数应为 77（a4d4857/aa9590d 之前）")
    check(base_c is not None and len(base_c.splitlines()) == 226,
          "基线 KernelStructLayout.cpp 行数应为 226")

    # ---- 1.2 头文件 API 声明 ----
    for sym in ["enum VerifyState", "kVerifyNoCandidate = 0", "kVerifyUnverified = 1",
                "kVerifyAnchored = 2", "kVerifyConflict = 3",
                "static const char* VerifyStateName(int state);",
                "struct AnchorValue", "static int AnchorCheck(const AnchorValue* anchors, int n, int* out_states);",
                "static int VerifyStateOf(int field_index);",
                "static int UnverifiedCount();", "static void ResetVerifyState();",
                "struct ConfigBranch", "static const ConfigBranch* ConfigBranches(int* count);",
                "static const int kConfigBranchCount = 10;",
                "static bool ConfigResolved(int field_index, uint64_t* out_value);",
                "static int ConfigResolvedCount();",
                "static const char* ConfigCondition(int field_index);"]:
        check(sym in h, f"头文件缺声明: {sym}")
    check("static int VerifiedCount();" in h, "头文件应有 VerifiedCount()")

    # ---- 1.3 kConfigBranches：10 条，顺序 == CONFIG_ORDER，10 resolved / 0 blocked ----
    m = re.search(r"kConfigBranches\[KernelStructLayout::kConfigBranchCount\]\s*=\s*\{(.*?)\n\};",
                  c, flags=re.S)
    check(m is not None, "cpp 里找不到 kConfigBranches[] 表")
    tbl = m.group(1) if m else ""
    names = re.findall(r'\{"(off_[a-z0-9_]+)",\n', tbl)
    check(names == CONFIG_ORDER, f"kConfigBranches 顺序/项数不对: {names}")
    check("static_assert(sizeof(kConfigBranches) / sizeof(kConfigBranches[0]) ==\n"
          "              KernelStructLayout::kConfigBranchCount," in c,
          "kConfigBranches 应有 static_assert(== kConfigBranchCount)")

    # 每条：找 {"name", ... , 0xNN, true, 或 0, false,
    for nm in CONFIG_ORDER:
        pat = re.compile(r'\{"' + re.escape(nm) + r'",\n(.*?)\n(\s*)(0x[0-9a-f]+|0), (true|false),',
                         flags=re.S)
        mm = pat.search(tbl)
        check(mm is not None, f"kConfigBranches 缺 {nm} 条目 / 缺 value+resolved 行")
        if not mm:
            continue
        val = int(mm.group(3), 16) if mm.group(3).startswith("0x") else 0
        resolved = mm.group(4) == "true"
        if nm in CONFIG_EXPECT:
            check(resolved is True, f"{nm} 应 resolved=true")
            check(val == CONFIG_EXPECT[nm], f"{nm} value 0x{val:x} != 0x{CONFIG_EXPECT[nm]:x}")
        else:
            check(resolved is False, f"{nm} 应 resolved=false（阻断）")
            check(val == 0, f"{nm} 阻断项 value 应为 0")

    # ---- 1.4 tools/xnu_layout_expand.py --tsv 与 C++ 表逐项对拍 ----
    r = run(["python3", str(TOOL), "--tsv"])
    check(r.returncode == 0, f"xnu_layout_expand.py --tsv 退出码 {r.returncode}")
    tsv = {}
    for line in r.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 4:
            tsv[parts[0]] = (parts[1], parts[2] == "1")
    for nm in CONFIG_ORDER:
        check(nm in tsv, f"脚本 --tsv 缺 {nm}")
    for nm, exp in CONFIG_EXPECT.items():
        if nm in tsv:
            check(tsv[nm][0] == "0x%x" % exp, f"脚本 {nm} = {tsv[nm][0]} != 0x{exp:x}")
            check(tsv[nm][1] is True, f"脚本 {nm} 应 resolved")
    for nm in CONFIG_BLOCKED:
        if nm in tsv:
            check(tsv[nm][0] == "-" and tsv[nm][1] is False, f"脚本 {nm} 应为阻断项")
    r2 = run(["python3", str(TOOL), "--check"])
    check(r2.returncode == 0, "xnu_layout_expand.py --check 应返回 0")
    check("resolved 10 / 10" in r2.stdout, "脚本应打印 resolved 10 / 10")

    # ---- 1.5 宏展开依据：脚本里必须点名的宏 ----
    tsrc = TOOL.read_text()
    for kw in ["LCK_MTX_USE_ARCH", "lck_mtx_t", "lck_rw_t", "os_refcnt_t", "__xnu_struct_group",
               "SMR_POINTER", "LIST_ENTRY", "DEVELOPMENT || DEBUG", "OS_REFCNT_DEBUG",
               "WQ_OPAQUE_SIZE", "VM_MAP_STORE_USE_RB"]:
        check(kw in tsrc, f"xnu_layout_expand.py 缺宏名 {kw}")

    # ---- 1.6 recovered/xnu-12377/round103：17 文件 + SHA256SUMS + 关键行 ----
    files = sorted(p.name for p in XNU_R103.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    check(len(files) == 17, f"round103 目录文件数 {len(files)} != 17")
    sums = (XNU_R103 / "SHA256SUMS.txt").read_text()
    for fn in files:
        hh = hashlib.sha256((XNU_R103 / fn).read_bytes()).hexdigest()
        check(f"{hh}  {fn}" in sums, f"SHA256SUMS 缺/不匹配 {fn}")
    # 依据行现场复核
    lmtx = (XNU_R103 / "osfmk_kern_lock_mtx.h").read_text()
    check("uint32_t                lck_mtx_tsid : 24;" in lmtx and
          "lck_mtx_state_t         lck_mtx;" in lmtx, "lock_mtx.h 应含 lck_mtx_s 定义")
    check("#define decl_lck_mtx_data(class, name)     class lck_mtx_t name" in lmtx,
          "lock_mtx.h 应含 decl_lck_mtx_data 宏")
    ltypes = (XNU_R103 / "osfmk_kern_lock_types.h").read_text()
    check("#if __x86_64__\n#define LCK_MTX_USE_ARCH 1\n#else\n#define LCK_MTX_USE_ARCH 0" in ltypes,
          "lock_types.h 应含 LCK_MTX_USE_ARCH 的 __x86_64__ 分支")
    lrw = (XNU_R103 / "osfmk_kern_lock_rw.h").read_text()
    check("} lck_rw_t;     /* arm: 8  arm64: 16 x86: 16 */" in lrw, "lock_rw.h 应有 arm64:16 注释")
    rc = (XNU_R103 / "libkern_os_refcnt_internal.h").read_text()
    check("struct os_refcnt {\n\tos_ref_atomic_t ref_count;" in rc, "refcnt_internal.h 应有 os_refcnt 定义")
    cd = (XNU_R103 / "bsd_sys_cdefs.h").read_text()
    check("#ifdef __cplusplus\n#define __xnu_struct_group(group_type, group_name, ...) \\\n\tstruct group_type __VA_ARGS__; \\\n\tunion { \\\n\t    struct __VA_ARGS__; \\\n\t    struct group_type group_name; \\\n\t}" in cd,
          "cdefs.h 应有 __xnu_struct_group 的 C++ 分支")
    smr = (XNU_R103 / "osfmk_kern_smr_types.h").read_text()
    check("#define SMR_POINTER_DECL(name, type_t)" in smr and "#define SMR_POINTER(type_t)" in smr,
          "smr_types.h 应含 SMR_POINTER 宏")
    wq = (XNU_R103 / "osfmk_kern_waitq.h").read_text()
    check("#define WQ_OPAQUE_SIZE   40" in wq and "#define WAITQ_HDR(prefix, ...)" in wq,
          "waitq.h 应含 WQ_OPAQUE_SIZE 40 / WAITQ_HDR")
    vmst = (XNU_R103 / "osfmk_vm_vm_map_store_internal.h").read_text()
    check("uintptr_t prev : VM_ENTRY_PACKED_PTR_BITS;" in vmst and
          "struct vm_map_entry     *next;" in vmst, "vm_map_store_internal.h 应含 vm_map_links")
    avi = (XNU_R103 / "osfmk_arm64_arm_vm_init.c").read_text()
    check("SECURITY_READ_ONLY_LATE(unsigned long) gVirtBase;" in avi and
          "SECURITY_READ_ONLY_LATE(unsigned long) gPhysBase;" in avi,
          "arm_vm_init.c 应含 gVirtBase/gPhysBase 定义")
    check("SECURITY_READ_ONLY_LATE(vm_offset_t) vm_kernel_slide;" in avi,
          "arm_vm_init.c 应含 vm_kernel_slide 定义")
    check("gVirtBase = args->virtBase;" in avi and "gPhysBase = args->physBase;" in avi,
          "arm_vm_init.c 应含 gVirtBase/gPhysBase 赋值")
    mr = (XNU_R103 / "osfmk_arm64_machine_routines.c").read_text()
    check("slid_vaddr = vaddr + vm_kernel_slide;" in mr, "machine_routines.c 应含 vaddr + vm_kernel_slide")

    # ---- 1.7 provider 注释：KernelTextBase / KernelSlide 的 xnu 依据已写进注释 ----
    for kw in ["vm_kernel_slide", "gVirtBase", "phystokv", "kernelSymbol.gVirtBase",
               "KernelTextBase()", "KernelSlide()"]:
        check(kw in v, f"VersionedOffsetProvider.cpp 注释缺 {kw}")
    check(v.count("uint64_t KernelTextBase() const override { return 0; }") >= 2,
          "两处 KernelTextBase 仍应 return 0")
    check(v.count("uint64_t KernelSlide() const override { return 0; }") >= 2,
          "两处 KernelSlide 仍应 return 0")

    # ---- 1.8 候选不写进 fields_（未校验不外用）----
    check("KernelStructLayout::Candidate(" in v, "provider 应通过 Candidate() 读候选")
    check("fields_[i] = KernelStructLayout::Candidate" not in v and
          "Candidate(" in v, "候选不得写进 fields_")
    # 19 个 getter 里 ucred 5 项仍读 fields_
    for g in ["uint32_t UcredUID() const override { return (uint32_t)fields_[kXpfUcredUID]; }",
              "uint32_t UcredGID() const override { return (uint32_t)fields_[kXpfUcredGID]; }"]:
        check(g in v, f"ucred getter 应仍读 fields_: {g[:40]}")

    # ---- 1.9 静态文本重建：注释剥离后旧 API 未被破坏 ----
    base_v = git_file("src/kernel/VersionedOffsetProvider.cpp")
    if base_v:
        b = strip_comments(base_v)
        n = strip_comments(v)
        for keep in ["int XpfResolvedCount() const { return xpf_resolved_count_; }",
                     "int XpfGlobalResolvedCount() const { return xpf_global_resolved_count_; }",
                     "uint64_t Allproc() const override { return global_fields_[kXpfGlobalAllproc]; }",
                     "bool RequiresRuntimeResolve() const override { return true; }"]:
            check(keep in b and keep in n, f"既有成员被破坏: {keep}")
    bc = git_file("src/kernel/KernelStructLayout.cpp")
    if bc:
        for keep in ["const KernelStructLayout::FieldSource* KernelStructLayout::FieldSources(int* count) {",
                     "bool KernelStructLayout::ComputeOffsets(const uint16_t* sizes,",
                     "int KernelStructLayout::CandidateCount() {",
                     "const char* KernelStructLayout::Status(int field_index) {"]:
            check(keep in c, f"KernelStructLayout.cpp 既有实现丢失: {keep[-40:]}")


# ============================================================================
# 2. 运行时：g++ driver（把 KernelStructLayout + PositionProvider 真编真跑）
# ============================================================================
DRIVER = r'''
#include <cstdio>
#include <cstring>
#include "kernel/KernelStructLayout.h"
#include "kernel/VersionedOffsetProvider.h"
#include "../src/kernel/VersionedOffsetProvider.cpp"

using namespace kernel;

static int g_checks = 0, g_fails = 0;
#define CHECK(x) do { g_checks++; if (!(x)) { g_fails++; printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #x); } } while (0)

int main() {
    // ---- A. 候选 / 验证状态（第 103 轮任务 1）----
    CHECK(KernelStructLayout::CandidateCount() == 5);
    CHECK(KernelStructLayout::VerifiedCount() == 0);
    CHECK(KernelStructLayout::UnverifiedCount() == 5);
    CHECK(KernelStructLayout::VerifyStateOf(kXpfUcredUID) == KernelStructLayout::kVerifyUnverified);
    CHECK(KernelStructLayout::VerifyStateOf(kXpfProcProcRO) == KernelStructLayout::kVerifyNoCandidate);
    CHECK(KernelStructLayout::VerifyStateOf(-1) == KernelStructLayout::kVerifyNoCandidate);
    CHECK(KernelStructLayout::VerifyStateOf(19) == KernelStructLayout::kVerifyNoCandidate);
    CHECK(strcmp(KernelStructLayout::VerifyStateName(KernelStructLayout::kVerifyUnverified), "unverified") == 0);
    CHECK(strcmp(KernelStructLayout::VerifyStateName(KernelStructLayout::kVerifyAnchored), "anchored") == 0);
    CHECK(strcmp(KernelStructLayout::VerifyStateName(KernelStructLayout::kVerifyConflict), "conflict") == 0);
    CHECK(strcmp(KernelStructLayout::VerifyStateName(KernelStructLayout::kVerifyNoCandidate), "no-candidate") == 0);
    CHECK(KernelStructLayout::VerifyStateName(99) == nullptr);

    KernelStructLayout::AnchorValue anchors[5] = {
        {"off_ucred_cr_uid", 0x18},
        {"off_ucred_cr_ruid", 0x1c},
        {"off_ucred_cr_svuid", 0x20},
        {"off_ucred_cr_gid", 0x24},
        {"off_ucred_cr_groups", 0x28},
    };
    int states[19];
    int anchored = KernelStructLayout::AnchorCheck(anchors, 5, states);
    printf("anchored=%d\n", anchored);
    CHECK(anchored == 4);
    CHECK(states[kXpfUcredUID] == KernelStructLayout::kVerifyAnchored);
    CHECK(states[kXpfUcredRUID] == KernelStructLayout::kVerifyAnchored);
    CHECK(states[kXpfUcredSVUID] == KernelStructLayout::kVerifyAnchored);
    CHECK(states[kXpfUcredGroups] == KernelStructLayout::kVerifyAnchored);
    CHECK(states[kXpfUcredGID] == KernelStructLayout::kVerifyConflict);
    CHECK(states[kXpfProcProcRO] == KernelStructLayout::kVerifyNoCandidate);
    CHECK(KernelStructLayout::VerifiedCount() == 4);
    CHECK(KernelStructLayout::UnverifiedCount() == 0);
    // out_states 可为 nullptr
    int a2 = KernelStructLayout::AnchorCheck(anchors, 5, nullptr);
    CHECK(a2 == 4);
    // 空锚点 → 重置
    CHECK(KernelStructLayout::AnchorCheck(nullptr, 0, nullptr) == 0);
    CHECK(KernelStructLayout::VerifiedCount() == 0);
    CHECK(KernelStructLayout::UnverifiedCount() == 5);
    KernelStructLayout::ResetVerifyState();
    CHECK(KernelStructLayout::VerifiedCount() == 0);
    CHECK(KernelStructLayout::UnverifiedCount() == 5);

    // ---- B. ConfigBranch（第 103 轮任务 2）----
    int cn = 0;
    const KernelStructLayout::ConfigBranch* cb = KernelStructLayout::ConfigBranches(&cn);
    CHECK(cb != nullptr && cn == 10);
    CHECK(KernelStructLayout::kConfigBranchCount == 10);
    CHECK(KernelStructLayout::ConfigResolvedCount() == 10);   // 第 104 轮：10/10
    int n_res = 0, n_blk = 0;
    for (int i = 0; i < cn; i++) {
        CHECK(cb[i].sample_name != nullptr && strlen(cb[i].sample_name) > 4);
        CHECK(cb[i].condition != nullptr && strlen(cb[i].condition) > 4);
        CHECK(cb[i].basis != nullptr && strlen(cb[i].basis) > 8);
        if (cb[i].resolved) { n_res++; CHECK(cb[i].value != 0 || strcmp(cb[i].sample_name, "off_proc_p_list_le_next") == 0); }
        else { n_blk++; CHECK(cb[i].value == 0); }
    }
    CHECK(n_res == 10);
    CHECK(n_blk == 0);

    uint64_t v = 0;
    // 按 19 项下标（kFieldSources 顺序）取 config-dependent 值
    CHECK(KernelStructLayout::ConfigResolved(kXpfProcProcRO, &v) && v == 0x18ULL);      // idx0
    CHECK(KernelStructLayout::ConfigResolved(kXpfProcROUcred, &v) && v == 0x28ULL);      // idx1
    CHECK(KernelStructLayout::ConfigResolved(kXpfProcROTask, &v) && v == 0x08ULL);       // idx2
    CHECK(KernelStructLayout::ConfigResolved(kXpfProcPid, &v) && v == 0x60ULL);          // idx3
    CHECK(KernelStructLayout::ConfigResolved(kXpfProcListNext, &v) && v == 0x00ULL);     // idx4
    CHECK(KernelStructLayout::ConfigResolved(kXpfTaskVMMap, &v) && v == 0x28ULL);        // idx13
    CHECK(KernelStructLayout::ConfigResolved(kXpfVMMapHdr, &v) && v == 0x10ULL);         // idx17
    CHECK(KernelStructLayout::ConfigResolved(kXpfVMMapEntryLink, &v) && v == 0x08ULL);   // idx18
    // 第 104 轮展开的 ipc_port 两项 → true，值 0x58（gcc 探针 offsetof 实测）
    CHECK(KernelStructLayout::ConfigResolved(kXpfIpcPortKObject, &v) && v == 0x58ULL);   // idx14
    CHECK(KernelStructLayout::ConfigResolved(kXpfIpcPortNSRequests, &v) && v == 0x58ULL);// idx16
    // 非 config-dependent（candidate / direct / index-not-in-header / field-not-in-header）→ false
    CHECK(!KernelStructLayout::ConfigResolved(kXpfUcredUID, &v));
    CHECK(!KernelStructLayout::ConfigResolved(kXpfTaskItkSpace, &v));
    CHECK(!KernelStructLayout::ConfigResolved(kXpfLabelSandbox, &v));
    CHECK(!KernelStructLayout::ConfigResolved(kXpfIpcPortRights, &v));
    CHECK(!KernelStructLayout::ConfigResolved(-1, &v));
    CHECK(!KernelStructLayout::ConfigResolved(19, &v));
    // out_value 可为 nullptr
    CHECK(KernelStructLayout::ConfigResolved(kXpfVMMapHdr, nullptr));

    // condition 串：config-dependent 项非空、其它项 nullptr
    for (int i = 0; i < 19; i++) {
        const char* cond = KernelStructLayout::ConfigCondition(i);
        const char* st = KernelStructLayout::Status(i);
        if (strcmp(st, "config-dependent") == 0) CHECK(cond != nullptr && strlen(cond) > 4);
        else CHECK(cond == nullptr);
    }
    CHECK(KernelStructLayout::ConfigCondition(-1) == nullptr);
    CHECK(KernelStructLayout::ConfigCondition(19) == nullptr);
    // ConfigBranch 的 sample_name 与 19 项中 config-dependent 的 name 同名同序
    {
        int k = 0;
        for (int i = 0; i < 19; i++) {
            if (strcmp(KernelStructLayout::Status(i), "config-dependent") != 0) continue;
            CHECK(k < cn);
            if (k < cn) {
                const KernelStructLayout::FieldSource* fs = KernelStructLayout::FieldSources(nullptr);
                CHECK(strcmp(fs[i].sample_name, cb[k].sample_name) == 0);
            }
            k++;
        }
        CHECK(k == 10);
    }

    // ---- C. provider（任务 1 接线 + 任务 2 不动 19 getter）----
    auto p = VersionedOffsetProvider::SelectOffsetTable(26);
    auto* q = dynamic_cast<OffsetProviderRuntimeXpf*>(p.get());
    CHECK(q != nullptr);
    CHECK(q->CandidateFieldCount() == 5);
    CHECK(q->CandidateOffset(kXpfUcredUID, &v) && v == 0x18);
    CHECK(q->CandidateOffset(kXpfUcredGroups, &v) && v == 0x28);
    CHECK(q->CandidateState(kXpfUcredUID) == KernelStructLayout::kVerifyUnverified);
    CHECK(strcmp(q->CandidateStateName(kXpfUcredUID), "unverified") == 0);
    CHECK(q->UnverifiedCandidateCount() == 5);
    CHECK(q->VerifiedCount() == 0);
    CHECK(q->UcredUID() == 0);
    CHECK(q->UcredRUID() == 0);
    CHECK(q->UcredSVUID() == 0);
    CHECK(q->UcredGID() == 0);
    CHECK(q->UcredGroups() == 0);
    int a15 = q->AnchorVerifyWithStaticTable(15);
    printf("static15 anchored=%d verified=%d\n", a15, q->VerifiedCount());
    CHECK(a15 == 4);
    CHECK(q->VerifiedCount() == 4);
    CHECK(q->CandidateState(kXpfUcredGID) == KernelStructLayout::kVerifyConflict);
    int ag = q->AnchorVerify(anchors, 5);
    CHECK(ag == 4);
    KernelStructLayout::ResetVerifyState();
    int agg = q->AnchorVerifyWithGlobals();
    printf("globals anchored=%d\n", agg);
    CHECK(agg == 0);
    CHECK(q->VerifiedCount() == 0);
    CHECK(q->UnverifiedCandidateCount() == 5);
    // 未知 major → 重置 0
    CHECK(q->AnchorVerifyWithStaticTable(11) == 0);   // 11 非 kIosOffsetTables(12-16) 之列 → nullptr

    // ---- D. KernelTextBase / KernelSlide 仍 0（第 103 轮查证结论）----
    CHECK(q->KernelTextBase() == 0);
    CHECK(q->KernelSlide() == 0);
    auto p14 = VersionedOffsetProvider::SelectOffsetTable(14);
    CHECK(p14 != nullptr);
    CHECK(p14->KernelTextBase() == 0);
    CHECK(p14->KernelSlide() == 0);

    printf("round103_driver checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
'''


def test_runtime():
    SCRATCH.mkdir(exist_ok=True)
    drv_src = SCRATCH / "round103_driver.cpp"
    drv_bin = SCRATCH / "round103_driver"
    drv_src.write_text(DRIVER)
    cmd = ["g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-I", str(ROOT / "include"),
           str(drv_src), str(ROOT / "src/kernel/XpfPatchfinder.cpp"),
           str(ROOT / "src/kernel/UserOffsetStore.cpp"),
           str(ROOT / "src/kernel/VersionSupport.cpp"),
           str(ROOT / "src/kernel/KernelStructLayout.cpp"),
           "-ldl", "-o", str(drv_bin)]
    r = run(cmd)
    if r.returncode != 0:
        check(False, f"driver 编译失败: {r.stderr[:400]}")
        return
    r = run([str(drv_bin)], timeout=120)
    out = r.stdout + r.stderr
    if r.returncode != 0:
        check(False, f"driver 运行失败 rc={r.returncode}: {out[:600]}")
        return
    check("round103_driver checks=" in out, "driver 未打印汇总行")
    m = re.search(r"round103_driver checks=(\d+) fails=(\d+)", out)
    if m:
        n, f = int(m.group(1)), int(m.group(2))
        check(f == 0, f"driver fails={f}")
        print(f"[info] round103_driver asserts={n} fails={f}")
    check("anchored=4" in out, "driver stdout 应含 anchored=4")
    check("static15 anchored=4 verified=4" in out, "driver stdout 应含 static15 anchored=4 verified=4")
    check("globals anchored=0" in out, "driver stdout 应含 globals anchored=0")

    # 编译期零警告（-Wall -Wextra）
    check("warning:" not in (r.stderr or ""), f"driver 编译/运行有警告: {r.stderr[:200]}")


def main():
    test_static()
    test_runtime()
    print(f"[test_round103_struct_layout_verify] checks={checks} fails={len(fails)}")
    if fails:
        for f in fails:
            print("  - " + f)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
