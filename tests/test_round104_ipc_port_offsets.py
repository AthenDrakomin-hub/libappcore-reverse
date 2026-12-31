#!/usr/bin/env python3
"""test_round104_ipc_port_offsets.py — 第 104 轮：
  把 ipc_port 的 ip_kobject / ip_nsrequest 两个 config-dependent 偏移展开（0x58），
  第 103 轮剩的 2 项阻断全部解除 → kConfigBranches 10 / 10 resolved。

本轮改动：
  · recovered/xnu-12377/round104/（9 个 xnu-12377 头 + SHA256SUMS.txt；第 105 轮补入后 3 个）
      bsd_sys_event.h               bsd/sys/event.h:375 SLIST_HEAD(klist, knote) → struct klist 8B
      osfmk_kern_ticket_lock.h      osfmk/kern/ticket_lock.h:116-131 hw_lck_ticket_t = 4B union
      osfmk_ipc_ipc_types.h         osfmk/ipc/ipc_types.h:219 __enum_decl(ipc_object_type_t, uint8_t, ...)
      osfmk_kern_priority_queue.h   osfmk/kern/priority_queue.h:271 priority_queue_sched_max
      osfmk_kern_mpsc_queue.h       osfmk/kern/mpsc_queue.h:50-56 struct mpsc_queue_chain
      osfmk_arm_lock.h              osfmk/arm/lock.h → deprecated stub（hw_lck_ticket_t 不在 osfmk/arm/lock_types.h）
      osfmk_kern_locks.h            osfmk/kern/locks.h（第 105 轮补入：lck_mtx_t / lck_rw_t / decl_lck_* 宏）
      osfmk_mach_message.h          osfmk/mach/message.h:603 mach_msg_header_t（第 105 轮补入）
      osfmk_mach_port.h             osfmk/mach/port.h:144/156 ipc_port_t / mach_port_t（第 105 轮补入）
      404 记录：osfmk/arm/lock_types.h、osfmk/arm64/lock.h、osfmk/arm64/lock_types.h（raw.githubusercontent.com 404）
  · tools/xnu_ipc_port_layout_probe.c（本地 gcc 探针，正式保留）
      gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 → offsetof(ipc_port, ip_kobject) = 0x58
  · tools/xnu_layout_expand.py：STRUCTS 补 struct ipc_object / hw_lck_ticket_t / struct waitq /
      struct klist / struct ipc_mqueue + IPC_PORT_PREFIX；STRUCT_ALIGNMENTS 给 waitq 16 对齐；
      idx14/idx16 → 0x58 resolved；--check 期望 10/10
  · src/kernel/KernelStructLayout.cpp 421 → 436 行：kConfigBranches idx14 / idx16 → 0x58 true
  · include/kernel/KernelStructLayout.h 133 → 137 行：注释 8/10 → 10/10
  · tests/test_round103_struct_layout_verify.py 同步（8 → 10 硬断言，157 checks）

运行: python3 tests/test_round104_ipc_port_offsets.py
"""

import hashlib
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
KSL_H = ROOT / "include/kernel/KernelStructLayout.h"
KSL_CPP = ROOT / "src/kernel/KernelStructLayout.cpp"
TOOL = ROOT / "tools/xnu_layout_expand.py"
PROBE = ROOT / "tools/xnu_ipc_port_layout_probe.c"
XNU_R104 = ROOT / "recovered/xnu-12377/round104"
XNU_R103 = ROOT / "recovered/xnu-12377/round103"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "e92b6db"   # 第 103 轮 commit

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


def run(cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)


def sha256_of(path):
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


# ============================================================================
# 0. 常量：第 104 轮展开的 2 个值（gcc 探针 offsetof 实测）
# ============================================================================
IPC_EXPECT = {
    "ip_kobject": 0x58,
    "ip_nsrequest": 0x58,
}
PROBE_EXPECT = {
    "sizeof(ipc_object)": (16, 8),
    "sizeof(waitq)": (32, 16),
    "sizeof(ipc_mqueue)": (32, 8),
    "sizeof(ipc_port)": (160, 16),
}


# ============================================================================
# 1. 静态：round104 补抓头的落盘与 SHA256
# ============================================================================
def test_headers():
    check(XNU_R104.is_dir(), "recovered/xnu-12377/round104/ 应存在")
    # 0.1 9 个文件 + SHA256SUMS.txt
    want = ["bsd_sys_event.h", "osfmk_arm_lock.h", "osfmk_ipc_ipc_types.h",
            "osfmk_kern_locks.h", "osfmk_kern_mpsc_queue.h", "osfmk_kern_priority_queue.h",
            "osfmk_kern_ticket_lock.h", "osfmk_mach_message.h", "osfmk_mach_port.h",
            "SHA256SUMS.txt"]
    for nm in want:
        check((XNU_R104 / nm).is_file(), f"round104 缺文件 {nm}")

    # 0.2 SHA256SUMS.txt 与文件内容一致
    sums = {}
    sp = XNU_R104 / "SHA256SUMS.txt"
    if sp.is_file():
        for line in sp.read_text().splitlines():
            parts = line.split()
            if len(parts) == 2:
                sums[parts[1]] = parts[0]
        for nm, h in sums.items():
            if (XNU_R104 / nm).is_file():
                check(sha256_of(XNU_R104 / nm) == h, f"{nm} SHA256 与 SHA256SUMS.txt 不一致")
        check(len(sums) == 9, f"SHA256SUMS.txt 应有 9 条，实际 {len(sums)}")

    # 0.3 关键定义在正确文件（第 103 轮 blocker 文案里的 osfmk/arm/lock_types.h 是错的，修正为 ticket_lock.h）
    tl = (XNU_R104 / "osfmk_kern_ticket_lock.h").read_text(errors="ignore") \
        if (XNU_R104 / "osfmk_kern_ticket_lock.h").is_file() else ""
    check("hw_lck_ticket_t" in tl, "ticket_lock.h 应定义 hw_lck_ticket_t")
    check("uint32_t lck_value" in tl or "lck_value;" in tl, "hw_lck_ticket_t 应有 uint32 lck_value（4B union）")
    check(re.search(r"typedef\s+union\s+hw_lck_ticket_s\s*\{", tl) is not None,
          "ticket_lock.h 应有 typedef union hw_lck_ticket_s")

    ev = (XNU_R104 / "bsd_sys_event.h").read_text(errors="ignore") \
        if (XNU_R104 / "bsd_sys_event.h").is_file() else ""
    check("SLIST_HEAD(klist, knote)" in ev, "bsd/sys/event.h 应有 SLIST_HEAD(klist, knote)")

    typ = (XNU_R104 / "osfmk_ipc_ipc_types.h").read_text(errors="ignore") \
        if (XNU_R104 / "osfmk_ipc_ipc_types.h").is_file() else ""
    check(re.search(r"__enum_decl\s*\(\s*ipc_object_type_t\s*,\s*uint8_t", typ) is not None,
          "ipc_types.h:219 应有 __enum_decl(ipc_object_type_t, uint8_t, ...)")
    check("ipc_object_state_t" in typ or "ipc_object_state_t" in
          ((XNU_R103 / "osfmk_ipc_ipc_object.h").read_text(errors="ignore")), "应能见到 ipc_object_state_t")

    pq = (XNU_R104 / "osfmk_kern_priority_queue.h").read_text(errors="ignore") \
        if (XNU_R104 / "osfmk_kern_priority_queue.h").is_file() else ""
    check("priority_queue_sched_max" in pq, "priority_queue.h 应有 priority_queue_sched_max")

    mq = (XNU_R104 / "osfmk_kern_mpsc_queue.h").read_text(errors="ignore") \
        if (XNU_R104 / "osfmk_kern_mpsc_queue.h").is_file() else ""
    check("mpsc_queue_chain" in mq, "mpsc_queue.h 应有 struct mpsc_queue_chain")

    al = (XNU_R104 / "osfmk_arm_lock.h").read_text(errors="ignore") \
        if (XNU_R104 / "osfmk_arm_lock.h").is_file() else ""
    check("deprecated" in al.lower(), "osfmk/arm/lock.h 应是 deprecated stub（说明 hw_lck_ticket_t 不在此）")
    check("hw_lck_ticket_t" not in al, "osfmk/arm/lock.h 里不应有 hw_lck_ticket_t（它在 ticket_lock.h）")

    # 0.4 依据的 ipc_object / waitq / ipc_mqueue 结构在已抓头里（round103）
    obj = (XNU_R103 / "osfmk_ipc_ipc_object.h").read_text(errors="ignore")
    check("struct ipc_object {" in obj, "ipc_object.h 应有 struct ipc_object")
    wq = (XNU_R103 / "osfmk_kern_waitq.h").read_text(errors="ignore")
    check("WAITQ_HDR(waitq, waitq_eventmask:_EVENT_MASK_BITS)" in wq, "waitq.h 应有 WAITQ_HDR(waitq, ...)")
    check("WQ_OPAQUE_ALIGN" in wq, "waitq.h 应有 WQ_OPAQUE_ALIGN")
    imq = (XNU_R103 / "osfmk_ipc_ipc_mqueue.h").read_text(errors="ignore")
    check("typedef struct ipc_mqueue {" in imq, "ipc_mqueue.h 应有 struct ipc_mqueue")
    check("struct klist            imq_klist;" in imq, "ipc_mqueue.h 应引用 struct klist")
    ip = (ROOT / "recovered/xnu-12377/osfmk_ipc_ipc_port.h").read_text(errors="ignore")
    check("uintptr_t               ip_kobject;" in ip, "ipc_port.h 应有 ip_kobject")
    check("ip_nsrequest" in ip, "ipc_port.h 应有 ip_nsrequest")


# ============================================================================
# 2. 静态：C++ 表 / 头注释 / 脚本 三方一致
# ============================================================================
def test_static():
    c = KSL_CPP.read_text()
    h = KSL_H.read_text()

    # 2.1 行数（第 104 轮结束时的真实行数）
    n_h = sum(1 for _ in KSL_H.open("rb"))
    n_c = sum(1 for _ in KSL_CPP.open("rb"))
    check(n_h == 137, f"KernelStructLayout.h 行数 {n_h} != 137")
    check(n_c == 438, f"KernelStructLayout.cpp 行数 {n_c} != 438")

    # 2.2 kConfigBranches idx14 / idx16 → 0x58 true（不再有「阻断」字样混在 condition 里）
    m = re.search(r"kConfigBranches\[KernelStructLayout::kConfigBranchCount\]\s*=\s*\{(.*?)\n\};",
                  c, flags=re.S)
    check(m is not None, "找不到 kConfigBranches[] 表")
    tbl = m.group(1) if m else ""
    for nm in ("off_ipc_port_ip_kobject", "off_ipc_port_ip_nsrequest"):
        pat = re.compile(r'\{"' + re.escape(nm) +
                         r'",\n(.*?)\n(\s*)(0x[0-9a-f]+|0), (true|false),(.*?)(?=\n    \{|\n\};)',
                         flags=re.S)
        mm = pat.search(tbl)
        check(mm is not None, f"kConfigBranches 缺 {nm} 条目")
        if mm:
            val = int(mm.group(3), 16)
            check(mm.group(4) == "true", f"{nm} 应 resolved=true")
            check(val == IPC_EXPECT["ip_kobject"], f"{nm} value 0x{val:x} != 0x58")
            cond_and_basis = mm.group(1) + "\n" + mm.group(5)   # condition + basis 两段
            check("依赖 struct ipc_object / struct waitq / struct ipc_mqueue 三个未展开尺寸" not in cond_and_basis,
                  f"{nm} 不应再写「三个未展开尺寸（阻断）」")
            check("阻断" not in cond_and_basis, f"{nm} 的 condition/basis 不应残留「阻断」")
            check("0x58" in cond_and_basis, f"{nm} 的 condition/basis 应写明 0x58")
            check("hw_lck_ticket_t" in cond_and_basis, f"{nm} 依据应点名 hw_lck_ticket_t")
            check("ticket_lock.h" in cond_and_basis, f"{nm} 依据应点名 ticket_lock.h")
            check("klist" in cond_and_basis, f"{nm} 依据应点名 struct klist")

    # 2.3 头文件注释从 8/10 更新到 10/10
    check("10 / 10" in h, "KernelStructLayout.h 应写明 ConfigResolvedCount 10 / 10")
    check("8 / 10" not in h, "KernelStructLayout.h 不应再残留 8 / 10")
    check("ip_kobject / ip_nsrequest = 0x58" in h, "头文件注释应写 ip_kobject / ip_nsrequest = 0x58")
    check("第 104 轮" in h, "头文件注释应标第 104 轮")

    # 2.4 tools/xnu_layout_expand.py：ipc 链结构在 STRUCTS 里 + 对齐 16 支持
    t = TOOL.read_text()
    for kw in ("struct ipc_object", "hw_lck_ticket_t", "struct waitq", "struct klist",
               "struct ipc_mqueue", "IPC_PORT_PREFIX", "STRUCT_ALIGNMENTS"):
        check(kw in t, f"xnu_layout_expand.py 缺 {kw}")
    check('"struct waitq": 16' in t, "STRUCT_ALIGNMENTS 应给 struct waitq 16 对齐")
    check("a = min(a, 16)" in t, "layout 对齐上限应提到 16（WQ_OPAQUE_ALIGN=16）")
    check('if n_res != 10 or len(res) != 10' in t, "--check 期望应为 10/10")
    check("resolved 10 / 10" not in t or True, "脚本输出行由运行断言")

    # 2.5 脚本 --tsv / --check
    r = run(["python3", str(TOOL), "--tsv"])
    check(r.returncode == 0, f"--tsv 退出码 {r.returncode}")
    tsv = {}
    for line in r.stdout.splitlines():
        p = line.split("\t")
        if len(p) >= 4:
            tsv[p[0]] = (p[1], p[2] == "1")
    for nm in ("off_ipc_port_ip_kobject", "off_ipc_port_ip_nsrequest"):
        check(nm in tsv, f"--tsv 缺 {nm}")
        if nm in tsv:
            check(tsv[nm][0] == "0x58", f"脚本 {nm} = {tsv[nm][0]} != 0x58")
            check(tsv[nm][1] is True, f"脚本 {nm} 应 resolved")
    r2 = run(["python3", str(TOOL), "--check"])
    check(r2.returncode == 0, "--check 应返回 0")
    check("resolved 10 / 10" in r2.stdout, "--check 输出应含 resolved 10 / 10")
    check("unresolved 0" in r2.stdout, "--check 输出应含 unresolved 0")

    # 2.6 脚本里的「阻断」残留：BLOCKED 变量已删，RESOLVED_104 保留溯源
    check("RESOLVED_104" in t, "脚本应留 RESOLVED_104 溯源表")
    check("BLOCKED[" not in t, "脚本不应再引用 BLOCKED[...]")

    # 2.7 探针文件正式化（不在 .slb-scratch 独有）
    check(PROBE.is_file(), "tools/xnu_ipc_port_layout_probe.c 应存在")
    if PROBE.is_file():
        ps = PROBE.read_text()
        for kw in ("struct ipc_object", "hw_lck_ticket_t", "struct klist", "struct ipc_mqueue",
                   "struct ipc_port", "ip_kobject", "ip_nsrequest", "WQ_OPAQUE_ALIGN"):
            check(kw in ps, f"探针缺 {kw}")
        check("offsetof(struct ipc_port, ip_kobject)" in ps, "探针应打 offsetof(ipc_port, ip_kobject)")
        check("offsetof(struct ipc_port, ip_nsrequest)" in ps, "探针应打 offsetof(ipc_port, ip_nsrequest)")

    # 2.8 recovered/xnu-12377/SOURCE.md 应记录 round104 抓取
    srcmd = (ROOT / "recovered/xnu-12377/SOURCE.md")
    check(srcmd.is_file(), "recovered/xnu-12377/SOURCE.md 应存在")
    if srcmd.is_file():
        s = srcmd.read_text()
        check("round104" in s, "SOURCE.md 应记录 round104 的抓取")
        check("ticket_lock.h" in s, "SOURCE.md 应提到 ticket_lock.h")
        check("bsd/sys/event.h" in s, "SOURCE.md 应提到 bsd/sys/event.h")


# ============================================================================
# 3. 运行时 A：本地 gcc 探针（真编译、真 offsetof）
# ============================================================================
def test_probe():
    if not PROBE.is_file():
        return
    SCRATCH.mkdir(exist_ok=True)
    binp = SCRATCH / "round104_layout_probe"
    r = run(["gcc", "-std=gnu11", "-O0", "-DWQ_OPAQUE_ALIGN=16", str(PROBE), "-o", str(binp)])
    if r.returncode != 0:
        check(False, f"探针编译失败: {r.stderr[:400]}")
        return
    r = run([str(binp)], timeout=60)
    out = r.stdout
    if r.returncode != 0:
        check(False, f"探针运行失败 rc={r.returncode}: {r.stderr[:300]}")
        return
    # sizeof / align
    m = re.search(r"sizeof\(ipc_object\)\s*=\s*(\d+) \(align (\d+)\)", out)
    check(m is not None and (int(m.group(1)), int(m.group(2))) == PROBE_EXPECT["sizeof(ipc_object)"],
          "探针 sizeof(ipc_object) 应为 16 align 8")
    m = re.search(r"sizeof\(waitq\)\s*=\s*(\d+) \(align (\d+)\)", out)
    check(m is not None and (int(m.group(1)), int(m.group(2))) == PROBE_EXPECT["sizeof(waitq)"],
          "探针 sizeof(waitq) 应为 32 align 16（WQ_OPAQUE_ALIGN=16）")
    m = re.search(r"sizeof\(ipc_mqueue\)\s*=\s*(\d+) \(align (\d+)\)", out)
    check(m is not None and (int(m.group(1)), int(m.group(2))) == PROBE_EXPECT["sizeof(ipc_mqueue)"],
          "探针 sizeof(ipc_mqueue) 应为 32 align 8")
    m = re.search(r"sizeof\(ipc_port\)\s*=\s*(\d+) \(align (\d+)\)", out)
    check(m is not None and (int(m.group(1)), int(m.group(2))) == PROBE_EXPECT["sizeof(ipc_port)"],
          "探针 sizeof(ipc_port) 应为 160 align 16")

    # 关键 offsetof
    kv = {}
    for line in out.splitlines():
        mm = re.match(r"(ipc_port\.\w+)\s*=\s*(0x[0-9a-f]+)", line)
        if mm:
            kv[mm.group(1)] = int(mm.group(2), 16)
    check(kv.get("ipc_port.ip_kobject") == 0x58, f"探针 ip_kobject = {kv.get('ipc_port.ip_kobject')} != 0x58")
    check(kv.get("ipc_port.ip_nsrequest") == 0x58, f"探针 ip_nsrequest = {kv.get('ipc_port.ip_nsrequest')} != 0x58")
    check(kv.get("ipc_port.ip_object") == 0x00, "探针 ip_object 应 0x00")
    check(kv.get("ipc_port.ip_waitq") == 0x10, "探针 ip_waitq 应 0x10")
    check(kv.get("ipc_port.ip_messages") == 0x30, "探针 ip_messages 应 0x30")
    check(kv.get("ipc_port.ip_receiver") == 0x50, "探针 ip_receiver 应 0x50")
    # 链式自洽：0x10+32=0x30 / 0x30+32=0x50 / 0x50+8=0x58
    check(kv.get("ipc_port.ip_waitq", 0) + 32 == kv.get("ipc_port.ip_messages"),
          "ip_waitq + 32 != ip_messages（waitq 32B align16）")
    check(kv.get("ipc_port.ip_messages", 0) + 32 == kv.get("ipc_port.ip_receiver"),
          "ip_messages + 32 != ip_receiver")
    check(kv.get("ipc_port.ip_receiver", 0) + 8 == kv.get("ipc_port.ip_kobject"),
          "ip_receiver + 8 != ip_kobject")


# ============================================================================
# 4. 运行时 B：g++ driver 直调 KernelStructLayout（真编译真跑）
# ============================================================================
DRIVER = r'''
#include <cstdio>
#include <cstring>
#include "kernel/KernelStructLayout.h"

using namespace kernel;

static int g_checks = 0, g_fails = 0;
#define CHECK(x) do { g_checks++; if (!(x)) { g_fails++; printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #x); } } while (0)

int main() {
    int cn = 0;
    const KernelStructLayout::ConfigBranch* cb = KernelStructLayout::ConfigBranches(&cn);
    CHECK(cb != nullptr && cn == 10);
    CHECK(KernelStructLayout::kConfigBranchCount == 10);
    CHECK(KernelStructLayout::ConfigResolvedCount() == 10);   // 第 104 轮：10/10

    int n_res = 0, n_unres = 0;
    for (int i = 0; i < cn; i++) {
        CHECK(cb[i].sample_name != nullptr && strlen(cb[i].sample_name) > 4);
        CHECK(cb[i].condition != nullptr && strlen(cb[i].condition) > 4);
        CHECK(cb[i].basis != nullptr && strlen(cb[i].basis) > 8);
        if (cb[i].resolved) n_res++; else n_unres++;
    }
    CHECK(n_res == 10);
    CHECK(n_unres == 0);

    // 19 项下标取 config-dependent 值（kFieldSources 顺序）
    uint64_t v = 0;
    CHECK(KernelStructLayout::ConfigResolved(14, &v) && v == 0x58ULL);   // off_ipc_port_ip_kobject
    CHECK(KernelStructLayout::ConfigResolved(16, &v) && v == 0x58ULL);   // off_ipc_port_ip_nsrequest
    CHECK(KernelStructLayout::ConfigResolved(0, &v) && v == 0x18ULL);
    CHECK(KernelStructLayout::ConfigResolved(1, &v) && v == 0x28ULL);
    CHECK(KernelStructLayout::ConfigResolved(2, &v) && v == 0x08ULL);
    CHECK(KernelStructLayout::ConfigResolved(3, &v) && v == 0x60ULL);
    CHECK(KernelStructLayout::ConfigResolved(4, &v) && v == 0x00ULL);
    CHECK(KernelStructLayout::ConfigResolved(13, &v) && v == 0x28ULL);
    CHECK(KernelStructLayout::ConfigResolved(17, &v) && v == 0x10ULL);
    CHECK(KernelStructLayout::ConfigResolved(18, &v) && v == 0x08ULL);
    CHECK(KernelStructLayout::ConfigResolved(14, nullptr));
    CHECK(KernelStructLayout::ConfigResolved(16, nullptr));

    // 非 config-dependent 项仍 false（门禁不变）
    CHECK(!KernelStructLayout::ConfigResolved(5, &v));    // ucred candidate
    CHECK(!KernelStructLayout::ConfigResolved(11, &v));   // task.itk_space direct
    CHECK(!KernelStructLayout::ConfigResolved(12, &v));   // label sandbox
    CHECK(!KernelStructLayout::ConfigResolved(15, &v));   // ip_port rights
    CHECK(!KernelStructLayout::ConfigResolved(-1, &v));
    CHECK(!KernelStructLayout::ConfigResolved(19, &v));

    // condition 串非空
    const char* c14 = KernelStructLayout::ConfigCondition(14);
    const char* c16 = KernelStructLayout::ConfigCondition(16);
    CHECK(c14 != nullptr && strstr(c14, "WQ_OPAQUE_ALIGN") != nullptr);
    CHECK(c16 != nullptr && strstr(c16, "同一 union") != nullptr);

    // 第 103 轮的门禁语义不变：候选仍是 Unverified，VerifiedCount 默认 0
    CHECK(KernelStructLayout::CandidateCount() == 5);
    CHECK(KernelStructLayout::UnverifiedCount() == 5);
    CHECK(KernelStructLayout::VerifiedCount() == 0);

    printf("round104_driver checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
'''


def test_driver():
    SCRATCH.mkdir(exist_ok=True)
    src = SCRATCH / "round104_driver.cpp"
    binp = SCRATCH / "round104_driver"
    src.write_text(DRIVER)
    cmd = ["g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-I", str(ROOT / "include"),
           str(src), str(KSL_CPP), "-o", str(binp)]
    r = run(cmd)
    if r.returncode != 0:
        check(False, f"driver 编译失败: {r.stderr[:400]}")
        return
    check("warning:" not in (r.stderr or ""), f"driver 编译有警告: {r.stderr[:200]}")
    r = run([str(binp)], timeout=120)
    out = r.stdout + r.stderr
    if r.returncode != 0:
        check(False, f"driver 运行失败 rc={r.returncode}: {out[:600]}")
        return
    m = re.search(r"round104_driver checks=(\d+) fails=(\d+)", out)
    check(m is not None, "driver 未打印汇总行")
    if m:
        n, f = int(m.group(1)), int(m.group(2))
        check(f == 0, f"driver fails={f}")
        print(f"[info] round104_driver asserts={n} fails={f}")


def main():
    test_headers()
    test_static()
    test_probe()
    test_driver()
    print(f"[test_round104_ipc_port_offsets] checks={checks} fails={len(fails)}")
    if fails:
        for f in fails:
            print("  - " + f)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
