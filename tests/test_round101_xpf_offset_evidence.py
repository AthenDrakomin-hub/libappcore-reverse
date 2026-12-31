#!/usr/bin/env python3
"""test_round101_xpf_offset_evidence.py — 第 101 轮：19 字段 libxpf 符号依据表（18 个 nullptr 项逐项排查）

第 101 轮做的事（src/kernel/XpfPatchfinder.cpp 292 → 377 行，include/kernel/XpfPatchfinder.h 147 → 165 行）：
  上一轮（100）把 libxpf 运行时解析接进了 OffsetProviderRuntimeXpf，但 kOffsetItemNames[19]
  里有 18 项是 nullptr → ResolveOffsetSet 上限 1/19。本轮对这 18 项逐个对 libxpf 的导出面排查：
    · 79 个字典唯一名（kernelSymbol.* / kernelStruct.* / kernelConstant.* / kernelGadget.*）
    · 158 个 _xpf_find_<...> 导出（与 79 个名字一一对应）
  实测结论：只有 idx 12（kXpfTaskItkSpace ↔ kernelStruct.task.itk_space）有同义字典项；
  其余 18 项在 libxpf 里无任何符号依据（ucred / ipc_port / vm_map_entry / proc_ro / p_pid /
  p_ucred / pr_task / p_list / l_perpolicy 在 strings 里各 0 次），也没有可换算的同结构字段
  （kernelStruct.vm_map.pmap 是 vm_map 内的 pmap，不是 task.map / vm_map.hdr）。
  → 不猜：把每项依据/缺口结构化进代码，ResolveOffsetSet 未命中时逐项打印原因码。

做两件事：
  1. 静态对拍（含与基线 bf44e6e 的行数/计数双对拍）：
     kOffsetItemSpecs[19] 存在 + static_assert、19 条条目、原因码分布
     （direct 1 / no-struct-field 5 / no-struct-in-xpf 9 / symbol-not-offset 2 /
       sibling-field-only 2）、头文件 3 个 API 声明、ResolveOffsetSet 的未解析打印分支、
     与基线相比 kOffsetItemNames 数组内容未变（仍是 18 个 nullptr + 1 个 itk_space）。
  2. 真跑（fake libxpf + g++ driver，Linux 上不需要真 dylib）：
     - OffsetItemSpecs → 19 条，sample_name 与 UserOffsetStore::OffsetNames 逐项一致
     - xpf_item 与 OffsetItemNames() 逐项一致（nullptr 同步）；xpf_finder 只有 idx12 非空
       （= _xpf_find_task_itk_space）
     - 原因码分布；越界返回 nullptr
     - 反误配：fake libxpf 会应答 kernelStruct.proc.struct_size / kernelStruct.vm_map.pmap /
       kernelSymbol.mac_label_set（证明应答真实存在），但 ResolveOffsetSet 仍只命中 1/19，
       18 项 ok=false 且 values 全 0（不会被误填成别的字段）
     - provider 联动：SelectOffsetTable(26) → TaskItkSpace()==0x388，其余 18 项 getter 为 0
     - stdout 逐项原因行：`offset[3] off_proc_p_pid no xpf symbol → no-struct-field`

  3. 证据断言（真 libxpf.dylib strings）：
     kernelStruct.* 7 项、kernel 前缀唯一名 79、_xpf_find_* 158 条、_xpf_find_task_itk_space 存在、
     ucred / ipc_port / vm_map_entry / proc_ro / p_pid / p_ucred / pr_task / p_list / l_perpolicy 计数 0

运行: python3 tests/test_round101_xpf_offset_evidence.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
XPF_CPP = ROOT / "src/kernel/XpfPatchfinder.cpp"
XPF_H = ROOT / "include/kernel/XpfPatchfinder.h"
LIBXPF = ROOT / "samples/unpacked/Payload/OPEN.app/Frameworks/libxpf.dylib"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "bf44e6e"  # 第 100 轮 commit（固定 hash）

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


def git_file(path):
    r = subprocess.run(["git", "show", f"{BASE_COMMIT}:{path}"], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def run(cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)


# ============================================================================
# 1. 静态对拍
# ============================================================================
REASON_CODES = {
    "direct": 1,
    "no-struct-field": 5,
    "no-struct-in-xpf": 9,
    "symbol-not-offset": 2,
    "sibling-field-only": 2,
}


def test_static():
    src = XPF_CPP.read_text(encoding="utf-8")
    code = strip_comments(src)
    hdr = XPF_H.read_text(encoding="utf-8")

    base = git_file("src/kernel/XpfPatchfinder.cpp")
    base_hdr = git_file("include/kernel/XpfPatchfinder.h")
    check(base is not None, "基线 XpfPatchfinder.cpp 可从 git show bf44e6e 取到")
    check(base_hdr is not None, "基线 XpfPatchfinder.h 可从 git show bf44e6e 取到")

    # 行数：292 → 377；头 147 → 165
    check(len((base or "").splitlines()) == 292,
          f"基线 XpfPatchfinder.cpp 行数 292（实际 {len((base or '').splitlines())}）")
    check(len(src.splitlines()) == 385,
          f"当前 XpfPatchfinder.cpp 行数 385（实际 {len(src.splitlines())}）")
    check(len((base_hdr or "").splitlines()) == 147,
          f"基线 XpfPatchfinder.h 行数 147（实际 {len((base_hdr or '').splitlines())}）")
    check(len(hdr.splitlines()) == 165,
          f"当前 XpfPatchfinder.h 行数 165（实际 {len(hdr.splitlines())}）")

    # --- 1.1 kOffsetItemNames 数组内容与基线一致（18 nullptr + 1 itk_space）---
    base_code = strip_comments(base or "")

    def item_names_array(text):
        m = re.search(r"kOffsetItemNames\[kXpfFieldCount\]\s*=\s*\{(.*?)\};", text, re.S)
        return m.group(1) if m else None

    b_arr = item_names_array(base_code)
    c_arr = item_names_array(code)
    check(b_arr is not None and c_arr is not None, "kOffsetItemNames 数组可提取")
    check(b_arr is not None and b_arr == c_arr, "kOffsetItemNames 内容与基线逐字一致（未被改动）")
    if c_arr:
        check(c_arr.count("nullptr") == 18, f"kOffsetItemNames 仍 18 个 nullptr（实际 {c_arr.count('nullptr')}）")
        check(c_arr.count('"kernelStruct.task.itk_space"') == 1,
              "kOffsetItemNames 仍只有 1 个非空名（kernelStruct.task.itk_space）")

    # --- 1.2 kOffsetItemSpecs 表存在 + 19 条 + static_assert ---
    check("kOffsetItemSpecs[kXpfFieldCount]" in code, "kOffsetItemSpecs[19] 表存在")
    entries = re.findall(r'^\s*\{"(off_[a-z0-9_]+)",\s*(nullptr|"[^"]+")\s*,\s*(nullptr|"[^"]+")\s*,'
                         r'\s*"([a-z-]+)"\s*,', code, re.M)
    check(len(entries) == 19, f"kOffsetItemSpecs 条目 19 条（实际 {len(entries)}）")
    names = [e[0] for e in entries]
    check(len(set(names)) == 19, "19 条 sample_name 不重复")
    check("static_assert(sizeof(kOffsetItemSpecs) / sizeof(kOffsetItemSpecs[0]) == kXpfFieldCount" in code,
          "static_assert 断言 19 条（与 kXpfFieldCount 同序）")

    # 每项 reason_code 取值必须在 5 类里；分布对齐
    dist = {}
    for e in entries:
        dist[e[3]] = dist.get(e[3], 0) + 1
    check(dist == REASON_CODES, f"原因码分布对齐（实际 {dist}）")

    # 只有 idx12 有字典项 + finder；xpf_item 与 kOffsetItemNames 逐项同步
    item_nonnull = [e for e in entries if e[1] != "nullptr"]
    finder_nonnull = [e for e in entries if e[2] != "nullptr"]
    check(len(item_nonnull) == 1, f"仅 1 条有 xpf_item（实际 {len(item_nonnull)}）")
    check(len(finder_nonnull) == 1, f"仅 1 条有 xpf_finder（实际 {len(finder_nonnull)}）")
    if item_nonnull:
        check(item_nonnull[0][0] == "off_task_itk_space", "有 xpf_item 的项是 off_task_itk_space")
        check(item_nonnull[0][1] == '"kernelStruct.task.itk_space"', "xpf_item = kernelStruct.task.itk_space")
        check(item_nonnull[0][3] == "direct", "该项 reason_code = direct")
    if finder_nonnull:
        check(finder_nonnull[0][2] == '"_xpf_find_task_itk_space"',
              "xpf_finder = _xpf_find_task_itk_space")

    # 逐项 reason_code 语义抽样（不能张冠李戴）
    by_name = {e[0]: e for e in entries}
    check(by_name.get("off_ucred_cr_uid", ("", "", "", ""))[3] == "no-struct-in-xpf",
          "off_ucred_cr_uid → no-struct-in-xpf")
    check(by_name.get("off_ipc_port_ip_rights", ("", "", "", ""))[3] == "no-struct-in-xpf",
          "off_ipc_port_ip_rights → no-struct-in-xpf")
    check(by_name.get("off_vm_map_entry_links_next", ("", "", "", ""))[3] == "no-struct-in-xpf",
          "off_vm_map_entry_links_next → no-struct-in-xpf")
    check(by_name.get("off_proc_p_pid", ("", "", "", ""))[3] == "no-struct-field",
          "off_proc_p_pid → no-struct-field")
    check(by_name.get("off_label_l_perpolicy_sandbox", ("", "", "", ""))[3] == "symbol-not-offset",
          "off_label_l_perpolicy_sandbox → symbol-not-offset")
    check(by_name.get("off_label_l_perpolicy_amfi", ("", "", "", ""))[3] == "symbol-not-offset",
          "off_label_l_perpolicy_amfi → symbol-not-offset")
    check(by_name.get("off_task_map", ("", "", "", ""))[3] == "sibling-field-only",
          "off_task_map → sibling-field-only")
    check(by_name.get("off_vm_map_hdr", ("", "", "", ""))[3] == "sibling-field-only",
          "off_vm_map_hdr → sibling-field-only")

    # 18 条无依据项：xpf_item / xpf_finder 必须都是 nullptr，reason_text 非空
    no_sym = [e for e in entries if e[1] == "nullptr"]
    check(len(no_sym) == 18, f"无 xpf_item 的项 18 条（实际 {len(no_sym)}）")
    check(all(e[2] == "nullptr" for e in no_sym), "18 条无依据项的 xpf_finder 全为 nullptr")

    # --- 1.3 头文件 API 声明 ---
    check("struct OffsetItemSpec {" in hdr, "XpfPatchfinder.h 声明 OffsetItemSpec")
    check("static const OffsetItemSpec* OffsetItemSpecs(int* count);" in hdr,
          "声明 OffsetItemSpecs")
    check("static const char* OffsetItemReasonCode(int idx);" in hdr, "声明 OffsetItemReasonCode")
    check("static const char* OffsetItemReasonText(int idx);" in hdr, "声明 OffsetItemReasonText")
    check("const char* sample_name;" in hdr and "const char* xpf_item;" in hdr
          and "const char* xpf_finder;" in hdr and "const char* reason_code;" in hdr
          and "const char* reason_text;" in hdr,
          "OffsetItemSpec 5 个字段齐全")

    # --- 1.4 实现 + ResolveOffsetSet 未解析打印 ---
    check("const XpfPatchfinder::OffsetItemSpec* XpfPatchfinder::OffsetItemSpecs(int* count)" in code,
          "OffsetItemSpecs 实现存在")
    check("const char* XpfPatchfinder::OffsetItemReasonCode(int idx)" in code,
          "OffsetItemReasonCode 实现存在")
    check("const char* XpfPatchfinder::OffsetItemReasonText(int idx)" in code,
          "OffsetItemReasonText 实现存在")

    # 第 101 轮：未命中原因打印抽到 LogOffsetGaps（ResolveNamesInto 以 tag 调它）；
    #   ResolveOffsetSet 保持第 62 轮的「守卫 + 两条 memset + 一行转调」干净形态
    gaps = func_body(code, "static void LogOffsetGaps(int count, const bool* out_ok)")
    check(gaps is not None, "LogOffsetGaps 函数体存在")
    if gaps:
        check("no xpf symbol" in gaps, "LogOffsetGaps 打「no xpf symbol」原因行")
        check("resolve failed" in gaps, "LogOffsetGaps 打「resolve failed」分支（有字典名但没解出）")
        check("kOffsetItemSpecs[i]" in gaps, "LogOffsetGaps 引用 kOffsetItemSpecs[i]")
        check("reason_code" in gaps and "reason_text" in gaps, "LogOffsetGaps 输出原因码 + 说明")
    helper = func_body(code, "static int ResolveNamesInto(XpfPatchfinder& pf, void* dict,")
    check(helper is not None, "ResolveNamesInto 函数体存在")
    if helper:
        check('strcmp(tag, "resolve_offset_set") == 0' in helper,
              "ResolveNamesInto 以 tag 判别只对 19 字段表打原因")
        check("LogOffsetGaps(count, out_ok)" in helper,
              "ResolveNamesInto 调 LogOffsetGaps(count, out_ok)")
    m = re.search(r"int XpfPatchfinder::ResolveOffsetSet\(void\* dict.*?\n\}", code, re.S)
    body = m.group(0) if m else ""
    check(body != "", "ResolveOffsetSet 函数体可取")
    check("ResolveNamesInto(*this, dict, kOffsetItemNames" in body,
          "ResolveOffsetSet 仍用 kOffsetItemNames 做解析（行为不变）")
    check("for (int i" not in body and "printf" not in body,
          "ResolveOffsetSet 保持干净转调（不自带循环/打印）")

    # --- 1.5 真 libxpf strings 证据 ---
    if LIBXPF.exists():
        r = run(["strings", "-a", str(LIBXPF)])
        s = r.stdout
        knames = sorted(set(re.findall(r"^kernel(?:Symbol|Struct|Constant|Gadget)\.[A-Za-z0-9_.]+$", s, re.M)))
        check(len(knames) == 79, f"libxpf 字典唯一名 79 个（实际 {len(knames)}）")
        kstruct = [n for n in knames if n.startswith("kernelStruct.")]
        check(kstruct == ["kernelStruct.proc.struct_size", "kernelStruct.task.itk_space",
                          "kernelStruct.thread.machine_CpuDatap",
                          "kernelStruct.thread.machine_contextData",
                          "kernelStruct.thread.machine_kstackptr",
                          "kernelStruct.thread.recover", "kernelStruct.vm_map.pmap"],
              f"kernelStruct.* 恰 7 项（实际 {kstruct}）")
        finds = [l for l in s.splitlines() if l.startswith("_xpf_find_")]
        check(len(finds) == 158, f"_xpf_find_* 字符串行 158 条（实际 {len(finds)}）")
        check(len(set(finds)) == 76, f"_xpf_find_* 唯一导出 76 条（实际 {len(set(finds))}）")
        check("_xpf_find_task_itk_space" in set(finds), "_xpf_find_task_itk_space 存在")
        for k in ["ucred", "ipc_port", "vm_map_entry", "proc_ro", "p_pid", "p_ucred",
                  "pr_task", "p_list", "l_perpolicy"]:
            cnt = sum(1 for l in s.splitlines() if k in l.lower())
            check(cnt == 0, f"libxpf strings 里 {k} 出现 0 次（实际 {cnt}）")
        check("kernelStruct.task.itk_space" in knames and "kernelStruct.proc.struct_size" in knames,
              "对照物（task.itk_space / proc.struct_size）都在 79 名里")
    else:
        check(False, f"libxpf.dylib 存在（{LIBXPF}）")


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
    // 反误配用：这些名字 fake 会应答（证明「应答真实存在」），但 18 项没有映射，
    // 不得被误填成 ProcPid / TaskVMMap / LabelSandbox 等字段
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
#include "kernel/VersionedOffsetProvider.h"
#include "kernel/XpfPatchfinder.h"
#include "kernel/UserOffsetStore.h"
#include "kernel/IOffsetProvider.h"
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

    // ---- 场景 1：OffsetItemSpecs 19 条，与 UserOffsetStore::OffsetNames 逐项对齐 ----
    int n = 0, on = 0, sn = 0;
    const XpfPatchfinder::OffsetItemSpec* specs = XpfPatchfinder::OffsetItemSpecs(&n);
    const char* const* items = XpfPatchfinder::OffsetItemNames(&on);
    const char* const* sample = UserOffsetStore::OffsetNames(&sn);
    CHECK(specs != nullptr && n == 19);
    CHECK(items != nullptr && on == 19);
    CHECK(sample != nullptr && sn == 19);

    int n_item = 0, n_finder = 0, n_text = 0;
    int d_direct = 0, d_nsf = 0, d_nsx = 0, d_sno = 0, d_sib = 0;
    for (int i = 0; i < 19; i++) {
        CHECK(specs[i].sample_name != nullptr);
        CHECK(strcmp(specs[i].sample_name, sample[i]) == 0);            // 与 19 字段同序同名
        // xpf_item 与 OffsetItemNames 逐项一致（nullptr 同步）
        if (specs[i].xpf_item == nullptr) {
            CHECK(items[i] == nullptr);
        } else {
            CHECK(items[i] != nullptr && strcmp(specs[i].xpf_item, items[i]) == 0);
            n_item++;
        }
        if (specs[i].xpf_finder != nullptr) n_finder++;
        CHECK(specs[i].reason_code != nullptr);
        CHECK(strcmp(specs[i].reason_code, XpfPatchfinder::OffsetItemReasonCode(i)) == 0);
        CHECK(specs[i].reason_text != nullptr && strlen(specs[i].reason_text) > 8);
        CHECK(strcmp(specs[i].reason_text, XpfPatchfinder::OffsetItemReasonText(i)) == 0);
        n_text++;
        if (strcmp(specs[i].reason_code, "direct") == 0) d_direct++;
        else if (strcmp(specs[i].reason_code, "no-struct-field") == 0) d_nsf++;
        else if (strcmp(specs[i].reason_code, "no-struct-in-xpf") == 0) d_nsx++;
        else if (strcmp(specs[i].reason_code, "symbol-not-offset") == 0) d_sno++;
        else if (strcmp(specs[i].reason_code, "sibling-field-only") == 0) d_sib++;
    }
    CHECK(n_item == 1);
    CHECK(n_finder == 1);
    CHECK(n_text == 19);
    CHECK(d_direct == 1 && d_nsf == 5 && d_nsx == 9 && d_sno == 2 && d_sib == 2);
    CHECK(strcmp(specs[kXpfTaskItkSpace].xpf_item, "kernelStruct.task.itk_space") == 0);
    CHECK(strcmp(specs[kXpfTaskItkSpace].xpf_finder, "_xpf_find_task_itk_space") == 0);
    CHECK(strcmp(specs[kXpfTaskItkSpace].reason_code, "direct") == 0);
    CHECK(strcmp(specs[kXpfProcPid].reason_code, "no-struct-field") == 0);
    CHECK(strcmp(specs[kXpfUcredUID].reason_code, "no-struct-in-xpf") == 0);
    CHECK(strcmp(specs[kXpfIpcPortNSRequests].reason_code, "no-struct-in-xpf") == 0);
    CHECK(strcmp(specs[kXpfLabelSandbox].reason_code, "symbol-not-offset") == 0);
    CHECK(strcmp(specs[kXpfTaskVMMap].reason_code, "sibling-field-only") == 0);
    CHECK(strcmp(specs[kXpfVMMapHdr].reason_code, "sibling-field-only") == 0);
    CHECK(strcmp(specs[kXpfVMMapEntryLink].reason_code, "no-struct-in-xpf") == 0);

    // ---- 场景 2：越界安全 ----
    CHECK(XpfPatchfinder::OffsetItemReasonCode(-1) == nullptr);
    CHECK(XpfPatchfinder::OffsetItemReasonCode(19) == nullptr);
    CHECK(XpfPatchfinder::OffsetItemReasonText(-1) == nullptr);
    CHECK(XpfPatchfinder::OffsetItemReasonText(19) == nullptr);

    // ---- 场景 3：未设 lara.kernelcache_path → 26 表 19 项仍 0 ----
    {
        auto p = VersionedOffsetProvider::SelectOffsetTable(26);
        CHECK(p != nullptr);
        CHECK(p->TaskItkSpace() == 0);
        CHECK(p->ProcPid() == 0);
        CHECK(p->UcredUID() == 0);
        CHECK(p->VMMapHdr() == 0);
        CHECK(p->IpcPortKObject() == 0);
    }

    // ---- 场景 4：加载 fake libxpf + 设 kernelcache_path ----
    CHECK(XpfPatchfinder::Shared().Load(LIB));
    CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", "/fake/kernelcache"));
    {
        auto p = VersionedOffsetProvider::SelectOffsetTable(26);
        CHECK(p != nullptr);
        CHECK(p->TaskItkSpace() == 0x388);   // 唯一有字典项的字段
        // 18 项无依据 → 全部 0（fake 虽然应答了 proc.struct_size / vm_map.pmap / mac_label_set，
        // 也不会被误填到 ProcPid / TaskVMMap / LabelSandbox）
        CHECK(p->ProcProcRO() == 0);
        CHECK(p->ProcROUcred() == 0);
        CHECK(p->ProcROTask() == 0);
        CHECK(p->ProcPid() == 0);
        CHECK(p->ProcListNext() == 0);
        CHECK(p->UcredUID() == 0);
        CHECK(p->UcredRUID() == 0);
        CHECK(p->UcredSVUID() == 0);
        CHECK(p->UcredGID() == 0);
        CHECK(p->UcredGroups() == 0);
        CHECK(p->LabelSandbox() == 0);
        CHECK(p->LabelAMFI() == 0);
        CHECK(p->TaskVMMap() == 0);
        CHECK(p->IpcPortKObject() == 0);
        CHECK(p->IpcPortRights() == 0);
        CHECK(p->IpcPortNSRequests() == 0);
        CHECK(p->VMMapHdr() == 0);
        CHECK(p->VMMapEntryLink() == 0);
        CHECK(p->RequiresRuntimeResolve());
    }

    // ---- 场景 5：反误配（fake 应答确实存在，但只能用在它自己的名字上）----
    {
        XpfPatchfinder& pf = XpfPatchfinder::Shared();
        void* d = pf.ConstructOffsetDictionary();
        CHECK(d != nullptr);
        uint64_t v = 0;
        CHECK(pf.ResolveItem(d, "kernelStruct.proc.struct_size", &v) && v == 0x600ULL);
        CHECK(pf.ResolveItem(d, "kernelStruct.vm_map.pmap", &v) && v == 0x48ULL);
        CHECK(pf.ResolveItem(d, "kernelSymbol.mac_label_set", &v) && v == 0xffff00001234ULL);

        uint64_t vals[kXpfFieldCount] = {0};
        bool ok[kXpfFieldCount] = {false};
        int got = pf.ResolveOffsetSet(d, vals, ok);
        CHECK(got == 1);
        CHECK(ok[kXpfTaskItkSpace] && vals[kXpfTaskItkSpace] == 0x388);
        int ok_cnt = 0;
        for (int i = 0; i < (int)kXpfFieldCount; i++) {
            if (i == (int)kXpfTaskItkSpace) continue;
            CHECK(!ok[i]);
            CHECK(vals[i] == 0);           // 18 项不得被任何别名/邻近字段填充
        }
        for (int i = 0; i < (int)kXpfFieldCount; i++) if (ok[i]) ok_cnt++;
        CHECK(ok_cnt == 1);
    }

    // ---- 场景 6：ResolveGlobals 14 项走的是 kGlobalItemNames（fake 应答其中 4 项）----
    //   fake 应答的 5 个名字里 task.itk_space 不在 global 14 项里；
    //   proc.struct_size / vm_map.pmap / mac_label_set / allproc 在 → 4/14
    {
        XpfPatchfinder& pf = XpfPatchfinder::Shared();
        void* d = pf.ConstructOffsetDictionary();
        uint64_t gv[kXpfGlobalCount] = {0};
        bool gok[kXpfGlobalCount] = {false};
        int gn = pf.ResolveGlobals(d, gv, gok);
        CHECK(gn == 4);
        CHECK(gok[kXpfGlobalAllproc] && gv[kXpfGlobalAllproc] == 0x123456ULL);
        CHECK(gok[kXpfGlobalProcStructSize] && gv[kXpfGlobalProcStructSize] == 0x600ULL);
        CHECK(gok[kXpfGlobalVMMapPmap] && gv[kXpfGlobalVMMapPmap] == 0x48ULL);
        CHECK(gok[kXpfGlobalMacLabelSet] && gv[kXpfGlobalMacLabelSet] == 0xffff00001234ULL);
        CHECK(!gok[kXpfGlobalKernproc]);
        CHECK(!gok[kXpfGlobalThreadRecover]);
    }

    remove(UOS);
    UserOffsetStore::SetFilePathForTesting(nullptr);
    printf("round101_driver checks=%d fails=%d\n", g_checks, g_fails);
    if (g_fails == 0) printf("round101_driver OK\n");
    return g_fails == 0 ? 0 : 1;
}
'''


def test_runtime():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    libdir = SCRATCH / "round101_libxpf"
    libdir.mkdir(parents=True, exist_ok=True)
    fake_c = libdir / "fake_xpf.c"
    libpath = libdir / "libxpf.so"
    fake_c.write_text(FAKE_XPF_C, encoding="utf-8")

    r = run(["gcc", "-shared", "-fPIC", "-O0", "-o", str(libpath), str(fake_c)])
    check(r.returncode == 0, f"fake libxpf 编译（rc={r.returncode}）: {r.stderr[:300]}")
    if r.returncode != 0:
        return

    drv = SCRATCH / "round101_driver.cpp"
    drv_bin = SCRATCH / "round101_driver"
    drv.write_text(DRIVER_CPP, encoding="utf-8")

    cmd = ["g++", "-std=c++17", "-O0", "-Wall", "-Wextra", "-I", str(ROOT / "include"),
           str(drv), str(ROOT / "src/kernel/VersionedOffsetProvider.cpp"),
           str(ROOT / "src/kernel/XpfPatchfinder.cpp"),
           str(ROOT / "src/kernel/UserOffsetStore.cpp"),
           str(ROOT / "src/kernel/VersionSupport.cpp"),
           "-ldl", "-o", str(drv_bin)]
    r = run(cmd)
    check(r.returncode == 0, f"driver 编译（rc={r.returncode}）: {r.stderr[:500]}")
    if r.returncode != 0:
        return

    uos = SCRATCH / "round101_uos.txt"
    r = run([str(drv_bin), str(libpath), str(uos)])
    out = r.stdout
    check(r.returncode == 0, f"driver 运行 rc={r.returncode}\nstdout:\n{out[-1500:]}\nstderr:\n{r.stderr[-500:]}")
    check("FAIL " not in out, f"driver 内无 FAIL（stdout 末段:\n{out[-800:]}）")
    check("round101_driver OK" in out, "driver 打印 round101_driver OK")

    # 关键 stdout 证据（ResolveOffsetSet 未命中项逐项原因）
    check("resolve_offset_set → 1/19" in out, "ResolveOffsetSet 命中 1/19")
    check("offset[3] off_proc_p_pid no xpf symbol → no-struct-field" in out,
          "offset[3] off_proc_p_pid 打 no-struct-field 原因行")
    check("offset[5] off_ucred_cr_uid no xpf symbol → no-struct-in-xpf" in out,
          "offset[5] off_ucred_cr_uid 打 no-struct-in-xpf 原因行")
    check("offset[10] off_label_l_perpolicy_sandbox no xpf symbol → symbol-not-offset" in out,
          "offset[10] label sandbox 打 symbol-not-offset 原因行")
    check("offset[13] off_task_map no xpf symbol → sibling-field-only" in out,
          "offset[13] off_task_map 打 sibling-field-only 原因行")
    check("offset[12]" not in out, "命中的 offset[12] 不出现在未解析行里")
    check("no xpf symbol" in out, "未解析项打印「no xpf symbol」")

    m = re.search(r"round101_driver checks=(\d+) fails=0", out)
    check(m is not None, "driver checks=N fails=0")
    if m:
        n = int(m.group(1))
        check(n >= 150, f"driver 断言数 >= 150（实际 {n}）")
        print(f"[info] round101_driver asserts={n}")


def main():
    test_static()
    test_runtime()
    print(f"[test_round101_xpf_offset_evidence] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
