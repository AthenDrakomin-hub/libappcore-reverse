#!/usr/bin/env python3
"""test_round102_globals_struct_layout.py — 第 102 轮：
  (1) ResolveGlobals 14 项接进 VersionedOffsetProvider（全局符号/结构尺寸）
  (2) 18 个 libxpf 无依据偏移换路子：从 XNU struct 布局反推字段偏移（能做多少做多少，
      做不了的写明原因；不猜）

本轮改动：
  · src/kernel/VersionedOffsetProvider.cpp 407 → 465 行
      XpfResolveCache 增 global_resolved / global_values[14] / global_ok[14]
      EnsureXpfResolved() 末尾调 pf.ResolveGlobals(...) + 打印
      OffsetProviderRuntimeXpf 构造体把 global_ok 项落进 global_fields_（+ global_found_）
      Allproc() 从 0 → global_fields_[kXpfGlobalAllproc]
      新增 getter：XpfGlobalResolvedCount / XpfGlobalAppliedCount / GlobalField / GlobalFieldFound
      KernelTextBase() / KernelSlide() 仍 0（14 项里没有 text base / slide 项）
  · 新增 include/kernel/KernelStructLayout.h（77 行）+ src/kernel/KernelStructLayout.cpp（226 行）
      19 条 FieldSource（sample_name / xnu_struct / xnu_field / header:line / status / note）
      ComputeOffsets（AAPCS64 布局计算）/ Candidate（5 项 ucred 候选）
      CandidateCount / Status / VerifiedCount（本机无 kernelcache → 0）
  · 新增 recovered/xnu-12377/（10 个头文件 + SOURCE.md，SHA256 见 SOURCE.md）
  · CMakeLists.txt 加 src/kernel/KernelStructLayout.cpp

运行: python3 tests/test_round102_globals_struct_layout.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
VO_CPP = ROOT / "src/kernel/VersionedOffsetProvider.cpp"
KSL_H = ROOT / "include/kernel/KernelStructLayout.h"
KSL_CPP = ROOT / "src/kernel/KernelStructLayout.cpp"
XNU_DIR = ROOT / "recovered/xnu-12377"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "a4d4857"  # 第 101 轮 commit（固定 hash）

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


def run(cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)


# ============================================================================
# 1. 静态对拍
# ============================================================================
STATUS_COUNTS = {
    "candidate": 5,
    "config-dependent": 10,
    "index-not-in-header": 2,
    "field-not-in-header": 1,
    "direct": 1,
}

XNU_FILES = [
    "bsd_sys_proc_internal.h", "bsd_sys_proc_ro.h", "bsd_sys_ucred.h",
    "osfmk_kern_task.h", "osfmk_kern_thread.h", "osfmk_ipc_ipc_port.h",
    "osfmk_vm_vm_map.h", "osfmk_vm_vm_map_xnu.h", "security_label.h",
    "security_mac_internal.h",
]

FIELD_NAMES = [
    "off_proc_p_proc_ro", "off_proc_ro_p_ucred", "off_proc_ro_pr_task",
    "off_proc_p_pid", "off_proc_p_list_le_next",
    "off_ucred_cr_uid", "off_ucred_cr_ruid", "off_ucred_cr_svuid",
    "off_ucred_cr_gid", "off_ucred_cr_groups",
    "off_label_l_perpolicy_sandbox", "off_label_l_perpolicy_amfi",
    "off_task_itk_space", "off_task_map",
    "off_ipc_port_ip_kobject", "off_ipc_port_ip_rights", "off_ipc_port_ip_nsrequest",
    "off_vm_map_hdr", "off_vm_map_entry_links_next",
]


def test_static():
    src = VO_CPP.read_text(encoding="utf-8")
    code = strip_comments(src)
    h = KSL_H.read_text(encoding="utf-8")
    kcpp = KSL_CPP.read_text(encoding="utf-8")
    kcode = strip_comments(kcpp)

    base = git_file("src/kernel/VersionedOffsetProvider.cpp")
    check(base is not None, "基线 VersionedOffsetProvider.cpp 可从 git show a4d4857 取到")
    check(len((base or "").splitlines()) == 407,
          f"基线 VersionedOffsetProvider.cpp 行数 407（实际 {len((base or '').splitlines())}）")
    check(len(src.splitlines()) == 545,
          f"当前 VersionedOffsetProvider.cpp 行数 545（第103轮后；实际 {len(src.splitlines())}）")
    check(len(h.splitlines()) == 137, f"KernelStructLayout.h 行数 137（第104轮后；实际 {len(h.splitlines())}）")
    check(len(kcpp.splitlines()) == 438, f"KernelStructLayout.cpp 行数 438（第104轮后；实际 {len(kcpp.splitlines())}）")

    # --- 1.1 ResolveGlobals 14 项接线（静态）---
    check("int global_resolved = 0;" in code, "XpfResolveCache 增 global_resolved")
    check("uint64_t global_values[kXpfGlobalCount] = {0};" in code, "XpfResolveCache 增 global_values[14]")
    check("bool global_ok[kXpfGlobalCount] = {false};" in code, "XpfResolveCache 增 global_ok[14]")
    check("pf.ResolveGlobals(c.dict, c.global_values, c.global_ok)" in code,
          "EnsureXpfResolved 调 ResolveGlobals(c.dict, global_values, global_ok)")
    check("xpf_global_resolved_count_ = xc.global_resolved;" in code,
          "构造体把 global_resolved 落进 xpf_global_resolved_count_")
    check("global_fields_[i] = xc.global_values[i];" in code,
          "构造体把 global_values[i] 落进 global_fields_[i]")
    check("global_found_[i] = true;" in code, "构造体置 global_found_[i] = true")
    check("uint64_t Allproc() const override { return global_fields_[kXpfGlobalAllproc]; }" in code,
          "Allproc() 返回 global_fields_[kXpfGlobalAllproc]")
    check("uint64_t KernelTextBase() const override { return 0; }" in code,
          "KernelTextBase() 仍 0（14 项里无 text base）")
    check("uint64_t KernelSlide() const override { return 0; }" in code,
          "KernelSlide() 仍 0（14 项里无 slide）")
    check("int XpfGlobalResolvedCount() const { return xpf_global_resolved_count_; }" in code,
          "XpfGlobalResolvedCount() getter")
    check("int XpfGlobalAppliedCount() const { return xpf_global_applied_count_; }" in code,
          "XpfGlobalAppliedCount() getter")
    check("uint64_t GlobalField(int idx) const" in code, "GlobalField(idx) getter")
    check("bool GlobalFieldFound(int idx) const" in code, "GlobalFieldFound(idx) getter")
    check("global_found_[idx]" in code, "GlobalFieldFound 读 global_found_[idx]")
    check("kXpfGlobalCount" in code and "uint64_t global_fields_[kXpfGlobalCount] = {0};" in code,
          "成员 global_fields_[kXpfGlobalCount]")
    check("bool global_found_[kXpfGlobalCount] = {false};" in code,
          "成员 global_found_[kXpfGlobalCount]")

    # --- 1.2 KernelStructLayout 头文件 API ---
    for api in ["static const FieldSource* FieldSources(int* count);",
                "static bool ComputeOffsets(",
                "static bool Candidate(int field_index, uint64_t* out_value);",
                "static int CandidateCount();",
                "static const char* Status(int field_index);",
                "static int VerifiedCount();",
                "static const int kFieldSourceCount = 19;"]:
        check(api in h, f"KernelStructLayout.h 含声明: {api}")

    # --- 1.3 FieldSource 19 条 + 与 OffsetNames 同序同名 ---
    m = re.search(r"kFieldSources\[KernelStructLayout::kFieldSourceCount\]\s*=\s*\{(.*?)\n\};",
                  kcode, re.S)
    body = m.group(1) if m else ""
    check(body != "", "kFieldSources 表可取到")
    names = re.findall(r'\{"(off_[a-z0-9_]+)"', body)
    check(names == FIELD_NAMES,
          f"kFieldSources 的 sample_name 19 项与 UserOffsetStore::OffsetNames 同序（实际 {names[:5]}…）")
    check("static_assert(sizeof(kFieldSources) / sizeof(kFieldSources[0]) ==" in kcode,
          "kFieldSources 有 static_assert 19 条")
    # 每条都带 recovered/xnu-12377/<file>:<line>
    refs = re.findall(r'"(recovered/xnu-12377/[A-Za-z0-9_.]+\.h):(\d+)"', body)
    check(len(refs) == 19, f"19 条都带 header:line 引用（实际 {len(refs)}）")
    for fn, ln in refs:
        p = ROOT / fn
        check(p.exists(), f"引用的头文件存在: {fn}")
        if p.exists():
            total = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
            check(0 < int(ln) <= total, f"{fn}:{ln} 行号不超过文件行数 {total}")

    # status 分布
    statuses = re.findall(r'"(candidate|config-dependent|index-not-in-header|field-not-in-header|direct)"',
                          body)
    got = {}
    for s in statuses:
        got[s] = got.get(s, 0) + 1
    check(got == STATUS_COUNTS, f"status 分布 == {STATUS_COUNTS}（实际 {got}）")

    # --- 1.4 证据头文件 + SOURCE.md + CMakeLists ---
    for f in XNU_FILES:
        check((XNU_DIR / f).exists(), f"recovered/xnu-12377/{f} 存在")
    check((XNU_DIR / "SOURCE.md").exists(), "recovered/xnu-12377/SOURCE.md 存在")
    so = (XNU_DIR / "SOURCE.md").read_text(encoding="utf-8") if (XNU_DIR / "SOURCE.md").exists() else ""
    check("xnu-12377.121.6" in so, "SOURCE.md 记录 xnu tag xnu-12377.121.6")
    check("apple-oss-distributions/xnu" in so, "SOURCE.md 记录 xnu 仓库 URL")
    for f in XNU_FILES:
        check(f in so, f"SOURCE.md 列了 {f}")
    cm = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
    check("src/kernel/KernelStructLayout.cpp" in cm, "CMakeLists 加 KernelStructLayout.cpp")

    # --- 1.5 关键行号对照（防止头文件内容换版本后引用漂移）---
    def line_at(path, n):
        lines = (ROOT / path).read_text(encoding="utf-8", errors="replace").splitlines()
        return lines[n - 1] if 0 < n <= len(lines) else ""

    check("cr_uid" in line_at("recovered/xnu-12377/bsd_sys_ucred.h", 160), "ucred.h:160 是 cr_uid")
    check("cr_ruid" in line_at("recovered/xnu-12377/bsd_sys_ucred.h", 161), "ucred.h:161 是 cr_ruid")
    check("cr_svuid" in line_at("recovered/xnu-12377/bsd_sys_ucred.h", 162), "ucred.h:162 是 cr_svuid")
    check("cr_groups" in line_at("recovered/xnu-12377/bsd_sys_ucred.h", 167), "ucred.h:167 是 cr_groups")
    check("#define cr_gid cr_groups[0]" in line_at("recovered/xnu-12377/bsd_sys_ucred.h", 211),
          "ucred.h:211 是 #define cr_gid cr_groups[0]")
    check("l_perpolicy" in line_at("recovered/xnu-12377/security_label.h", 88), "label.h:88 是 l_perpolicy")
    check("itk_space" in line_at("recovered/xnu-12377/osfmk_kern_task.h", 305), "task.h:305 是 itk_space")
    check("vm_map_t" in line_at("recovered/xnu-12377/osfmk_kern_task.h", 243), "task.h:243 是 map")
    check("ip_kobject" in line_at("recovered/xnu-12377/osfmk_ipc_ipc_port.h", 164), "ipc_port.h:164 是 ip_kobject")
    check("ip_nsrequest" in line_at("recovered/xnu-12377/osfmk_ipc_ipc_port.h", 165),
          "ipc_port.h:165 是 ip_nsrequest")
    check("ip_srights" in line_at("recovered/xnu-12377/osfmk_ipc_ipc_port.h", 192),
          "ipc_port.h:192 是 ip_srights（无 ip_rights 字段）")
    check("struct _vm_map" in line_at("recovered/xnu-12377/osfmk_vm_vm_map_xnu.h", 378),
          "vm_map_xnu.h:378 是 struct _vm_map")
    check("struct vm_map_header    hdr;" in line_at("recovered/xnu-12377/osfmk_vm_vm_map_xnu.h", 380),
          "vm_map_xnu.h:380 是 hdr")
    check("struct vm_map_entry {" in line_at("recovered/xnu-12377/osfmk_vm_vm_map_xnu.h", 168),
          "vm_map_xnu.h:168 是 struct vm_map_entry")
    check("links" in line_at("recovered/xnu-12377/osfmk_vm_vm_map_xnu.h", 169),
          "vm_map_xnu.h:169 是 links")

    # ip_rights 在 ipc_port.h 里确实不存在（field-not-in-header 依据）
    ipc_h = (XNU_DIR / "osfmk_ipc_ipc_port.h").read_text(encoding="utf-8", errors="replace")
    check(strip_comments(ipc_h).count("ip_rights") == 0,
          "ipc_port.h 代码里无 ip_rights 字段（只有 ip_srights/ip_sorights）")


# ============================================================================
# 2. 真跑：fake libxpf + g++ driver
# ============================================================================
FAKE_XPF_C = r'''
#include <stdint.h>
#include <string.h>

static int g_dict_token = 0x1234;

int _xpf_start_with_kernel_path(const char* path) {
    if (!path || !path[0]) return -1;
    if (strcmp(path, "/fake/kernelcache") != 0) return -1;
    return 0;
}

void* _xpf_construct_offset_dictionary(void) {
    return &g_dict_token;
}

int _xpf_item_resolve(void* dict, const char* name, void* out) {
    if (!dict || !name || !out) return -1;
    if (strcmp(name, "kernelStruct.task.itk_space") == 0) {
        *(uint64_t*)out = 0x388ULL;
        return 0;
    }
    if (strcmp(name, "kernelStruct.proc.struct_size") == 0) {
        *(uint64_t*)out = 0x600ULL;
        return 0;
    }
    if (strcmp(name, "kernelStruct.vm_map.pmap") == 0) {
        *(uint64_t*)out = 0x48ULL;
        return 0;
    }
    if (strcmp(name, "kernelSymbol.mac_label_set") == 0) {
        *(uint64_t*)out = 0xffff00001234ULL;
        return 0;
    }
    if (strcmp(name, "kernelSymbol.allproc") == 0) {
        *(uint64_t*)out = 0x123456ULL;
        return 0;
    }
    return -1;
}

int _xpf_set_is_supported(void) { return 1; }
const char* _xpf_get_error(void) { return "fake libxpf ok"; }
void _xpf_stop(void) {}
'''

DRIVER_CPP = r'''
#include "../src/kernel/VersionedOffsetProvider.cpp"
#include "kernel/KernelStructLayout.h"
#include "kernel/UserOffsetStore.h"
#include <cstdio>
#include <cstring>

using namespace kernel;

static int g_fails = 0;
static int g_checks = 0;

#define CHECK(cond)                                                            \
    do {                                                                       \
        g_checks++;                                                            \
        if (!(cond)) {                                                         \
            printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond);             \
            g_fails++;                                                         \
        }                                                                      \
    } while (0)

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage: driver <libxpf.so> <uos.txt>\n"); return 2; }
    const char* LIB = argv[1];
    const char* UOS = argv[2];
    remove(UOS);
    UserOffsetStore::SetFilePathForTesting(UOS);

    // ---- 场景 1：FieldSources 19 条，与 UserOffsetStore::OffsetNames 同序同名 ----
    int n = 0, on = 0;
    const KernelStructLayout::FieldSource* fs = KernelStructLayout::FieldSources(&n);
    const char* const* sample = UserOffsetStore::OffsetNames(&on);
    CHECK(fs != nullptr);
    CHECK(n == 19);
    CHECK(KernelStructLayout::kFieldSourceCount == 19);
    CHECK(sample != nullptr && on == 19);

    int c_cand = 0, c_cd = 0, c_index = 0, c_field = 0, c_direct = 0;
    for (int i = 0; i < 19; i++) {
        CHECK(fs[i].sample_name != nullptr);
        CHECK(strcmp(fs[i].sample_name, sample[i]) == 0);
        CHECK(fs[i].xnu_struct != nullptr && strlen(fs[i].xnu_struct) > 0);
        CHECK(fs[i].xnu_field != nullptr && strlen(fs[i].xnu_field) > 0);
        CHECK(fs[i].header != nullptr && strncmp(fs[i].header, "recovered/xnu-12377/", 20) == 0);
        CHECK(fs[i].note != nullptr && strlen(fs[i].note) > 8);
        CHECK(fs[i].status != nullptr && strcmp(fs[i].status, KernelStructLayout::Status(i)) == 0);
        if (strcmp(fs[i].status, "candidate") == 0) c_cand++;
        else if (strcmp(fs[i].status, "config-dependent") == 0) c_cd++;
        else if (strcmp(fs[i].status, "index-not-in-header") == 0) c_index++;
        else if (strcmp(fs[i].status, "field-not-in-header") == 0) c_field++;
        else if (strcmp(fs[i].status, "direct") == 0) c_direct++;
    }
    CHECK(c_cand == 5);
    CHECK(c_cd == 10);
    CHECK(c_index == 2);
    CHECK(c_field == 1);
    CHECK(c_direct == 1);
    // 关键项 status
    CHECK(strcmp(KernelStructLayout::Status(kXpfProcProcRO), "config-dependent") == 0);
    CHECK(strcmp(KernelStructLayout::Status(kXpfUcredUID), "candidate") == 0);
    CHECK(strcmp(KernelStructLayout::Status(kXpfUcredGroups), "candidate") == 0);
    CHECK(strcmp(KernelStructLayout::Status(kXpfLabelSandbox), "index-not-in-header") == 0);
    CHECK(strcmp(KernelStructLayout::Status(kXpfLabelAMFI), "index-not-in-header") == 0);
    CHECK(strcmp(KernelStructLayout::Status(kXpfTaskItkSpace), "direct") == 0);
    CHECK(strcmp(KernelStructLayout::Status(kXpfIpcPortRights), "field-not-in-header") == 0);
    CHECK(strcmp(KernelStructLayout::Status(kXpfIpcPortNSRequests), "config-dependent") == 0);
    CHECK(strcmp(KernelStructLayout::Status(kXpfVMMapEntryLink), "config-dependent") == 0);
    CHECK(KernelStructLayout::Status(-1) == nullptr);
    CHECK(KernelStructLayout::Status(19) == nullptr);

    // ---- 场景 2：Candidate 5 项（ucred 布局真算）----
    uint64_t v = 0;
    CHECK(KernelStructLayout::CandidateCount() == 5);
    CHECK(KernelStructLayout::Candidate(kXpfUcredUID, &v) && v == 0x18ULL);
    CHECK(KernelStructLayout::Candidate(kXpfUcredRUID, &v) && v == 0x1cULL);
    CHECK(KernelStructLayout::Candidate(kXpfUcredSVUID, &v) && v == 0x20ULL);
    CHECK(KernelStructLayout::Candidate(kXpfUcredGID, &v) && v == 0x28ULL);
    CHECK(KernelStructLayout::Candidate(kXpfUcredGroups, &v) && v == 0x28ULL);
    // 非 candidate（含 direct / config-dependent / index-not-in-header）→ false
    CHECK(!KernelStructLayout::Candidate(kXpfProcProcRO, &v));
    CHECK(!KernelStructLayout::Candidate(kXpfLabelSandbox, &v));
    CHECK(!KernelStructLayout::Candidate(kXpfTaskItkSpace, &v));
    CHECK(!KernelStructLayout::Candidate(kXpfIpcPortKObject, &v));
    CHECK(!KernelStructLayout::Candidate(kXpfVMMapHdr, &v));
    CHECK(!KernelStructLayout::Candidate(-1, &v));
    CHECK(!KernelStructLayout::Candidate(19, &v));
    // out_value 可为 nullptr（只看是否命中）
    CHECK(KernelStructLayout::Candidate(kXpfUcredUID, nullptr));

    // ---- 场景 3：ComputeOffsets（AAPCS64 布局）----
    {
        const uint16_t sz[14] = {8, 8, 8, 4, 4, 4, 2, 2, 64, 4, 4, 4, 4, 8};
        const uint16_t al[14] = {8, 8, 8, 4, 4, 4, 2, 2, 4, 4, 4, 4, 4, 8};
        uint32_t offs[14] = {0};
        uint32_t total = 0;
        CHECK(KernelStructLayout::ComputeOffsets(sz, al, 14, offs, &total));
        CHECK(offs[0] == 0);
        CHECK(offs[1] == 8);
        CHECK(offs[2] == 16);
        CHECK(offs[3] == 0x18);
        CHECK(offs[4] == 0x1c);
        CHECK(offs[5] == 0x20);
        CHECK(offs[6] == 0x24);
        CHECK(offs[7] == 0x26);
        CHECK(offs[8] == 0x28);
        CHECK(offs[9] == 0x68);     // cr_rgid = 0x28 + 64
        CHECK(offs[10] == 0x6c);
        CHECK(offs[11] == 0x70);
        CHECK(offs[12] == 0x74);
        CHECK(offs[13] == 0x78);    // cr_label = 120
        CHECK(total == 128);
        // 对齐：2B 字段后接 8B 字段要补到 8 边界
        const uint16_t sz2[3] = {2, 8, 4};
        const uint16_t al2[3] = {2, 8, 4};
        uint32_t o2[3] = {0}, t2 = 0;
        CHECK(KernelStructLayout::ComputeOffsets(sz2, al2, 3, o2, &t2));
        CHECK(o2[0] == 0 && o2[1] == 8 && o2[2] == 16 && t2 == 24);
        // 参数校验
        CHECK(KernelStructLayout::ComputeOffsets(nullptr, al, 1, offs, &total) == false);
        CHECK(KernelStructLayout::ComputeOffsets(sz, nullptr, 1, offs, &total) == false);
        CHECK(KernelStructLayout::ComputeOffsets(sz, al, 1, nullptr, &total) == false);
        CHECK(KernelStructLayout::ComputeOffsets(sz, al, 1, offs, nullptr) == false);
        CHECK(KernelStructLayout::ComputeOffsets(sz, al, 0, offs, &total));
        CHECK(total == 0);
    }

    // ---- 场景 4：VerifiedCount（无 kernelcache → 0）----
    CHECK(KernelStructLayout::VerifiedCount() == 0);

    // ---- 场景 5：provider 未设 kernelcache_path → globals 全 0 ----
    {
        auto p = VersionedOffsetProvider::SelectOffsetTable(26);
        auto* q = dynamic_cast<OffsetProviderRuntimeXpf*>(p.get());
        CHECK(q != nullptr);
        CHECK(!q->XpfStarted());
        CHECK(q->XpfGlobalResolvedCount() == 0);
        CHECK(q->XpfGlobalAppliedCount() == 0);
        CHECK(q->Allproc() == 0);
        CHECK(q->GlobalField(kXpfGlobalAllproc) == 0);
        CHECK(!q->GlobalFieldFound(kXpfGlobalAllproc));
        CHECK(q->KernelTextBase() == 0);
        CHECK(q->KernelSlide() == 0);
    }

    // ---- 场景 6：fake libxpf + 设 lara.kernelcache_path → 4/14 globals ----
    CHECK(XpfPatchfinder::Shared().Load(LIB));
    CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", "/fake/kernelcache"));
    {
        auto p = VersionedOffsetProvider::SelectOffsetTable(26);
        auto* q = dynamic_cast<OffsetProviderRuntimeXpf*>(p.get());
        CHECK(q != nullptr);
        CHECK(q->XpfStarted());
        CHECK(q->XpfResolvedCount() == 1);        // 19 字段仍只 1 项（第 101 轮结论）
        CHECK(q->XpfAppliedCount() == 1);
        CHECK(q->XpfGlobalResolvedCount() == 4);  // allproc / proc.struct_size / vm_map.pmap / mac_label_set
        CHECK(q->XpfGlobalAppliedCount() == 4);
        CHECK(q->Allproc() == 0x123456ULL);
        CHECK(q->GlobalField(kXpfGlobalAllproc) == 0x123456ULL);
        CHECK(q->GlobalFieldFound(kXpfGlobalAllproc));
        CHECK(q->GlobalField(kXpfGlobalProcStructSize) == 0x600ULL);
        CHECK(q->GlobalFieldFound(kXpfGlobalProcStructSize));
        CHECK(q->GlobalField(kXpfGlobalVMMapPmap) == 0x48ULL);
        CHECK(q->GlobalFieldFound(kXpfGlobalVMMapPmap));
        CHECK(q->GlobalField(kXpfGlobalMacLabelSet) == 0xffff00001234ULL);
        CHECK(q->GlobalFieldFound(kXpfGlobalMacLabelSet));
        // 未命中项：0 且 found=false
        CHECK(q->GlobalField(kXpfGlobalKernproc) == 0);
        CHECK(!q->GlobalFieldFound(kXpfGlobalKernproc));
        CHECK(q->GlobalField(kXpfGlobalRootvnode) == 0);
        CHECK(!q->GlobalFieldFound(kXpfGlobalRootvnode));
        CHECK(q->GlobalField(kXpfGlobalThreadRecover) == 0);
        CHECK(!q->GlobalFieldFound(kXpfGlobalThreadRecover));
        // 越界
        CHECK(q->GlobalField(-1) == 0);
        CHECK(q->GlobalField((int)kXpfGlobalCount) == 0);
        CHECK(!q->GlobalFieldFound(-1));
        CHECK(!q->GlobalFieldFound((int)kXpfGlobalCount));
        // 19 字段不受 globals 影响；布局候选也不写进 provider
        CHECK(q->TaskItkSpace() == 0x388);
        CHECK(q->UcredUID() == 0);
        CHECK(q->UcredGroups() == 0);
        CHECK(q->ProcPid() == 0);
        CHECK(q->KernelTextBase() == 0);
        CHECK(q->KernelSlide() == 0);
        // 候选 ucred 值只存在于 KernelStructLayout，未应用到 provider
        uint64_t cand = 0;
        CHECK(KernelStructLayout::Candidate(kXpfUcredUID, &cand) && cand == 0x18ULL);
        CHECK((uint64_t)q->UcredUID() != cand);
    }

    // ---- 场景 7：17 / 18 / 26 共用同一缓存（globals 同样生效）----
    {
        auto p17 = VersionedOffsetProvider::SelectOffsetTable(17);
        auto p18 = VersionedOffsetProvider::SelectOffsetTable(18);
        auto p26 = VersionedOffsetProvider::SelectOffsetTable(26);
        CHECK(p17 && p18 && p26);
        auto* q17 = dynamic_cast<OffsetProviderRuntimeXpf*>(p17.get());
        auto* q18 = dynamic_cast<OffsetProviderRuntimeXpf*>(p18.get());
        auto* q26 = dynamic_cast<OffsetProviderRuntimeXpf*>(p26.get());
        CHECK(q17 && q18 && q26);
        CHECK(q17->XpfGlobalAppliedCount() == 4);
        CHECK(q18->XpfGlobalAppliedCount() == 4);
        CHECK(q26->XpfGlobalAppliedCount() == 4);
        CHECK(q17->Allproc() == 0x123456ULL);
        CHECK(q18->Allproc() == 0x123456ULL);
        CHECK(q26->Allproc() == 0x123456ULL);
    }

    // ---- 场景 8：iOS 14 硬编码表不受影响（静态 provider：Allproc 仍 0）----
    {
        auto p14 = VersionedOffsetProvider::SelectOffsetTable(14);
        CHECK(p14 != nullptr);
        CHECK(!p14->RequiresRuntimeResolve());
        CHECK(p14->Allproc() == 0);
        CHECK(p14->TaskItkSpace() == 0x380);
        CHECK(p14->UcredUID() == 0x18);
        CHECK(p14->UcredGID() == 0x24);     // 硬编码表 gid 与 xnu-12377 头算的 0x28 不同（报告已注明）
        CHECK(p14->KernelTextBase() == 0);
        CHECK(p14->KernelSlide() == 0);
    }

    remove(UOS);
    UserOffsetStore::SetFilePathForTesting(nullptr);
    printf("round102_driver checks=%d fails=%d\n", g_checks, g_fails);
    if (g_fails == 0) printf("round102_driver OK\n");
    return g_fails == 0 ? 0 : 1;
}
'''


def test_runtime():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    libdir = SCRATCH / "round102_libxpf"
    libdir.mkdir(parents=True, exist_ok=True)
    fake_c = libdir / "fake_xpf.c"
    libpath = libdir / "libxpf.so"
    fake_c.write_text(FAKE_XPF_C, encoding="utf-8")

    r = run(["gcc", "-shared", "-fPIC", "-O0", "-o", str(libpath), str(fake_c)])
    check(r.returncode == 0, f"fake libxpf 编译（rc={r.returncode}）: {r.stderr[:300]}")
    if r.returncode != 0:
        return

    drv = SCRATCH / "round102_driver.cpp"
    drv_bin = SCRATCH / "round102_driver"
    drv.write_text(DRIVER_CPP, encoding="utf-8")

    # driver #include 了 VersionedOffsetProvider.cpp，所以编译命令里不再单独传该文件
    cmd = ["g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-I", str(ROOT / "include"),
           str(drv),
           str(ROOT / "src/kernel/XpfPatchfinder.cpp"),
           str(ROOT / "src/kernel/UserOffsetStore.cpp"),
           str(ROOT / "src/kernel/VersionSupport.cpp"),
           str(ROOT / "src/kernel/KernelStructLayout.cpp"),
           "-ldl", "-o", str(drv_bin)]
    r = run(cmd)
    check(r.returncode == 0, f"driver 编译（rc={r.returncode}）: {r.stderr[:800]}")
    if r.returncode != 0:
        return

    uos = SCRATCH / "round102_uos.txt"
    r = run([str(drv_bin), str(libpath), str(uos)])
    out = r.stdout
    check(r.returncode == 0,
          f"driver 运行 rc={r.returncode}\nstdout:\n{out[-1500:]}\nstderr:\n{r.stderr[-500:]}")
    check("FAIL " not in out, f"driver 内无 FAIL（stdout 末段:\n{out[-800:]}）")
    check("round102_driver OK" in out, "driver 打印 round102_driver OK")

    # stdout 关键证据
    check("libxpf resolved 4/14 global item(s)" in out,
          "stdout: libxpf resolved 4/14 global item(s)")
    check("libxpf global[0] = 0x123456" in out, "stdout: libxpf global[0] = 0x123456")
    check("applied 4 libxpf-resolved global item(s)" in out,
          "stdout: applied 4 libxpf-resolved global item(s)")

    m = re.search(r"round102_driver checks=(\d+) fails=0", out)
    check(m is not None, "driver checks=N fails=0")
    if m:
        n = int(m.group(1))
        check(n >= 120, f"driver 断言数 >= 120（实际 {n}）")
        print(f"[info] round102_driver asserts={n}")


def main():
    test_static()
    test_runtime()
    print(f"[test_round102_globals_struct_layout] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
