#!/usr/bin/env python3
"""test_macdirtycow_helpers.py — 第 59 轮：MacDirtyCowPatcher.cpp 两处收口对拍

做五件事：
  1. 断言匿名命名空间里 remap_entry / release_race_context 两个 helper 的形态与签名
  2. 断言 3 处 vm_map 全部收口到 remap_entry（全文件 vm_map( 只剩 helper 内 1 处）：
       switcheroo_thread 的 RW / RO 切换各 1 处、OverwriteReadOnlyPage 第二页只读映射 1 处
  3. 断言 OverwriteReadOnlyPage 的 4 个失败返回点 + 收尾清理共 5 处走 release_race_context，
     has_ro / has_rw 逐点断言（RO 未建 → false,false；RO 已建 → true,false；RW 已建 → true,true），
     且释放顺序仍是 rw → ro → e5
  4. 反向断言：全文件 mach_port_deallocate 只剩 helper 内 2 处、e5 的 vm_deallocate 只剩 helper 内 1 处；
     tmp_addr / e2 / e2_fixed 的释放一个不少（原样保留）
  5. Linux 探针：抽 helper 原文 + 自写 Mach stub 头真编译真跑，验证
       remap_entry 的 vm_map 11 个实参（flags / object / prot 三重）
       release_race_context 的 4 种 (has_ro, has_rw) 组合释放序列 = rw → ro → e5

该文件依赖 <mach/mach.h> / <dispatch/dispatch.h>，Linux 上无法整体编译，故主体为源码级静态对拍 + 片段探针。

运行: python3 tests/test_macdirtycow_helpers.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/permissions/MacDirtyCowPatcher.cpp"
HEADER = ROOT / "include/permissions/MacDirtyCowPatcher.h"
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


def func_block(src, sig):
    """从 sig 起截到配对的花括号结束（含 { ... }）。"""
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


REMAP_SIG = ("static kern_return_t remap_entry(vm_address_t* e0, vm_size_t obj_size,\n"
             "                                 mach_port_t mem_entry, vm_prot_t prot) {")

RELEASE_SIG = ("static void release_race_context(RaceContext& ctx, vm_address_t e5,\n"
               "                                 bool has_ro, bool has_rw) {")


def main():
    src = CPP.read_text(encoding="utf-8")
    code = strip_comments(src)
    hdr = HEADER.read_text(encoding="utf-8")

    # ---------- 0. 前提：文件与依赖仍完整 ----------
    check(CPP.exists(), "MacDirtyCowPatcher.cpp 存在")
    check("#include <mach/mach.h>" in code, "仍 include <mach/mach.h>")
    check("#include <dispatch/dispatch.h>" in code, "仍 include <dispatch/dispatch.h>")
    check("struct RaceContext {" in code, "RaceContext 仍定义在匿名命名空间内")
    check("mem_entry_ro" in code and "mem_entry_rw" in code,
          "RaceContext 仍有 mem_entry_ro / mem_entry_rw")
    check("class MacDirtyCowPatcher" in hdr, "头文件仍声明 MacDirtyCowPatcher")

    # ---------- 1. helper 定义形态 ----------
    remap_blk = func_block(code, REMAP_SIG)
    check(remap_blk is not None, "remap_entry 定义存在且签名形态一致（4 参数）")
    rel_blk = func_block(code, RELEASE_SIG)
    check(rel_blk is not None, "release_race_context 定义存在且签名形态一致（4 参数）")

    if remap_blk:
        rb = remap_blk
        check("return vm_map(mach_task_self()," in rb, "remap_entry 体内直接 return vm_map(...)")
        for frag, name in [
            ("e0,", "e0 地址参数"),
            ("obj_size,", "obj_size 大小参数"),
            ("VM_FLAGS_FIXED | VM_FLAGS_OVERWRITE", "flags 固定为 FIXED|OVERWRITE"),
            ("mem_entry,", "mem_entry 透传"),
            ("VM_INHERIT_DEFAULT", "inheritance=VM_INHERIT_DEFAULT"),
        ]:
            check(frag in rb, f"remap_entry 体内含 {name}")
        check(re.search(r"\b0,\s*\n\s*FALSE,", rb) is not None,
              "remap_entry 体内含 offset=0 后接 copy=FALSE")
        check(re.search(r"\bprot,\s*\n\s*prot,", rb) is not None,
              "remap_entry 体内含 cur/max protection 同为 prot")
        # vm_map 的 11 个实参逐项（按逗号切）
        m = re.search(r"vm_map\((.*?)\);", rb, flags=re.S)
        if m:
            args = [a.strip() for a in m.group(1).split(",")]
            check(len(args) == 11, f"remap_entry 的 vm_map 实参个数 == 11（实际 {len(args)}）")
            if len(args) == 11:
                check(args[0] == "mach_task_self()", "第 1 实参 = mach_task_self()")
                check(args[1] == "e0", "第 2 实参 = e0")
                check(args[2] == "obj_size", "第 3 实参 = obj_size")
                check(args[3] == "0", "第 4 实参 mask = 0")
                check(args[4] == "VM_FLAGS_FIXED | VM_FLAGS_OVERWRITE", "第 5 实参 flags")
                check(args[5] == "mem_entry", "第 6 实参 = mem_entry")
                check(args[6] == "0", "第 7 实参 offset = 0")
                check(args[7] == "FALSE", "第 8 实参 copy = FALSE")
                check(args[8] == "prot", "第 9 实参 cur_prot = prot")
                check(args[9] == "prot", "第 10 实参 max_prot = prot")
                check(args[10] == "VM_INHERIT_DEFAULT", "第 11 实参 inheritance")
        else:
            check(False, "remap_entry 体内能切出 vm_map(...) 实参表")

    if rel_blk:
        rl = rel_blk
        check("if (has_rw) mach_port_deallocate(mach_task_self(), ctx.mem_entry_rw);" in rl,
              "helper: has_rw 时 deallocate mem_entry_rw")
        check("if (has_ro) mach_port_deallocate(mach_task_self(), ctx.mem_entry_ro);" in rl,
              "helper: has_ro 时 deallocate mem_entry_ro")
        check("if (e5) vm_deallocate(mach_task_self(), e5, ctx.obj_size);" in rl,
              "helper: e5 非 0 时 vm_deallocate(e5, obj_size)")
        # 顺序 rw → ro → e5
        i_rw = rl.find("ctx.mem_entry_rw")
        i_ro = rl.find("ctx.mem_entry_ro")
        i_e5 = rl.find("e5, ctx.obj_size")
        check(0 <= i_rw < i_ro < i_e5, "helper 释放顺序 = rw → ro → e5（与改前各点一致）")

    # ---------- 2. vm_map 三处收口 ----------
    check(code.count("vm_map(") == 1, f"全文件 vm_map( 只剩 1 处（实际 {code.count('vm_map(')}）")
    check(code.count("remap_entry(") == 4,
          f"remap_entry( 出现 4 次 = 1 定义 + 3 调用（实际 {code.count('remap_entry(')}）")
    check(code.count("release_race_context(") == 6,
          f"release_race_context( 出现 6 次 = 1 定义 + 5 调用（实际 {code.count('release_race_context(')}）")

    sw = func_block(code, "static void* switcheroo_thread(void* arg) {")
    check(sw is not None, "switcheroo_thread 定义仍在")
    if sw:
        check(sw.count("remap_entry(") == 2,
              f"switcheroo_thread 内 2 处 remap_entry(（实际 {sw.count('remap_entry(')}）")
        check(sw.count("vm_map(") == 0, "switcheroo_thread 内 vm_map( 已清零")
        check("remap_entry(&ctx->e0, ctx->obj_size, ctx->mem_entry_rw,\n"
              "                         VM_PROT_READ | VM_PROT_WRITE)" in sw,
              "switcheroo RW 切换：mem_entry_rw + (READ|WRITE)")
        check("remap_entry(&ctx->e0, ctx->obj_size, ctx->mem_entry_ro, VM_PROT_READ)" in sw,
              "switcheroo RO 切换：mem_entry_ro + READ")
        check(sw.count("vm_map RW failed") == 1, "switcheroo RW 失败日志保留")
        check(sw.count("vm_map RO failed") == 1, "switcheroo RO 失败日志保留")
        check("usleep(100);" in sw, "switcheroo 两处 usleep(100) 仍在")

    ow = func_block(code, "bool MacDirtyCowPatcher::OverwriteReadOnlyPage(uint64_t target,")
    check(ow is not None, "OverwriteReadOnlyPage 定义仍在")
    if ow:
        check(ow.count("remap_entry(") == 1,
              f"OverwriteReadOnlyPage 内 1 处 remap_entry(（实际 {ow.count('remap_entry(')}）")
        check(ow.count("vm_map(") == 0, "OverwriteReadOnlyPage 内 vm_map( 已清零")
        check("ctx.e0 = e2_fixed + ctx.obj_size;" in ow,
              "第二页地址 e0 = e2_fixed + obj_size 计算保留")
        check("remap_entry(&ctx.e0, ctx.obj_size, ctx.mem_entry_ro, VM_PROT_READ)" in ow,
              "第二页只读映射走 remap_entry(mem_entry_ro, READ)")

        # ---------- 3. 释放序列 5 处 ----------
        check(ow.count("release_race_context(") == 5,
              f"OverwriteReadOnlyPage 内 release_race_context( 5 处（实际 {ow.count('release_race_context(')}）")
        check("release_race_context(ctx, e5, false, false);" in ow,
              "RO entry 创建失败点：has_ro=false, has_rw=false")
        check(ow.count("release_race_context(ctx, e5, true, false);") == 2,
              f"RO 已建 / RW 未建 2 处（vm_allocate tmp 失败 + RW entry 失败），实际 "
              f"{ow.count('release_race_context(ctx, e5, true, false);')}")
        check(ow.count("release_race_context(ctx, e5, true, true);") == 2,
              f"rw+ro 均建 2 处（pthread_create 失败 + 收尾），实际 "
              f"{ow.count('release_race_context(ctx, e5, true, true);')}")

        # 各点与 printf 的配对（printf 的下一行就是 helper 调用，紧邻关系）
        for tag, call in [
            ("make_mem_entry RO failed", "release_race_context(ctx, e5, false, false);"),
            ("vm_allocate tmp failed", "release_race_context(ctx, e5, true, false);"),
            ("pthread_create failed", "release_race_context(ctx, e5, true, true);"),
        ]:
            m = re.search(r'printf\("\[-\] ' + re.escape(tag) + r'.*?\n\s*(.*?)\n', ow)
            check(m is not None and call in m.group(1),
                  f"{tag} 的下一行 = {call}（实际 {m.group(1).strip() if m else 'N/A'}）")

        # RW entry 失败点：tmp_addr 的 vm_deallocate 保留在 helper 之前
        m = re.search(r'make_mem_entry RW failed.*?\n(.*?)\n\s*return false;', ow, flags=re.S)
        check(m is not None, "能切出 RW entry 失败分支体")
        if m:
            body = m.group(1)
            check("vm_deallocate(mach_task_self(), tmp_addr, ctx.obj_size);" in body,
                  "RW entry 失败分支仍先 vm_deallocate(tmp_addr)")
            check("release_race_context(ctx, e5, true, false);" in body,
                  "RW entry 失败分支随后 release_race_context(true,false)")

        # 原样保留的释放（不该被收口带走）
        check(ow.count("vm_deallocate(mach_task_self(), tmp_addr, ctx.obj_size);") == 2,
              "tmp_addr 释放 2 处（RW 失败分支 + 成功后的容器释放）")
        check(ow.count("vm_deallocate(mach_task_self(), e2, 2 * ctx.obj_size);") == 2,
              "e2 两页释放 2 处（e2_fixed 分配失败 + remap_entry 失败）")
        check(ow.count("vm_deallocate(mach_task_self(), e2_fixed, ctx.obj_size);") == 1,
              "循环内 e2_fixed 释放 1 处")
        check(ow.count("vm_deallocate(mach_task_self(), ctx.e0, ctx.obj_size);") == 1,
              "循环内 ctx.e0 释放 1 处")
        check("vm_deallocate(mach_task_self(), e5, ctx.obj_size);" not in ow,
              "OverwriteReadOnlyPage 内不再直调 e5 的 vm_deallocate（收口到 helper）")
        check("mach_port_deallocate" not in ow,
              "OverwriteReadOnlyPage 内不再直调 mach_port_deallocate（收口到 helper）")

    # ---------- 4. 反向断言（全文件级） ----------
    check(code.count("mach_port_deallocate(") == 2,
          f"全文件 mach_port_deallocate 只剩 helper 内 2 处（实际 {code.count('mach_port_deallocate(')}）")
    check(code.count("vm_deallocate(mach_task_self(), e5") == 1,
          f"全文件 e5 的 vm_deallocate 只剩 helper 内 1 处（实际 "
          f"{code.count('vm_deallocate(mach_task_self(), e5')}）")
    check("mach_port_deallocate" not in src.replace(rel_blk or "", ""),
          "剥掉 helper 定义后全文件无 mach_port_deallocate 残留")
    # 其余函数体没被误改：OverwriteFile / Patch / IsSupported 仍在
    for frag in ["bool MacDirtyCowPatcher::OverwriteFile(",
                 "bool MacDirtyCowPatcher::IsSupported()",
                 "bool MacDirtyCowPatcher::Patch(uint64_t target,",
                 "void SandboxExtPatcher::Patch(",
                 "void SandboxExtPatcher::PatchAMFI("]:
        check(frag in code, f"{frag.split('(')[0]} 仍在")
    # helper 定义位于 switcheroo_thread 与 OverwriteReadOnlyPage 之前
    i_remap = code.find(REMAP_SIG)
    i_rel = code.find(RELEASE_SIG)
    i_sw = code.find("static void* switcheroo_thread(void* arg)")
    i_ow = code.find("bool MacDirtyCowPatcher::OverwriteReadOnlyPage(")
    check(0 <= i_remap < i_rel < i_sw < i_ow,
          "定义顺序：remap_entry → release_race_context → switcheroo_thread → OverwriteReadOnlyPage")

    # ---------- 5. Linux 探针（真编译真跑） ----------
    if remap_blk and rel_blk:
        probe = SCRATCH / "macdirtycow_helpers_probe.cpp"
        SCRATCH.mkdir(parents=True, exist_ok=True)
        probe_src = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstddef>

typedef uint32_t mach_port_t;
typedef uint64_t vm_address_t;
typedef uint64_t vm_size_t;
typedef int kern_return_t;
typedef int vm_prot_t;
typedef int boolean_t;

#define KERN_SUCCESS 0
#define VM_PROT_READ 0x1
#define VM_PROT_WRITE 0x2
#define VM_FLAGS_FIXED 0x10
#define VM_FLAGS_OVERWRITE 0x20
#define VM_INHERIT_DEFAULT 1
#define FALSE 0
#define MACH_PORT_NULL 0

static mach_port_t mach_task_self(void) { return 0x1234; }

struct VmMapCall {
    mach_port_t task; vm_address_t* addr; vm_size_t size; vm_size_t mask;
    int flags; mach_port_t object; uint64_t offset; boolean_t copy;
    vm_prot_t cur, max; int inherit;
};
static int g_vm_map_n = 0;
static VmMapCall g_vm_map[8];
static kern_return_t vm_map(mach_port_t task, vm_address_t* addr, vm_size_t size,
                            vm_size_t mask, int flags, mach_port_t object,
                            uint64_t offset, boolean_t copy,
                            vm_prot_t cur, vm_prot_t max, int inherit) {
    if (g_vm_map_n < 8) {
        g_vm_map[g_vm_map_n++] = VmMapCall{task, addr, size, mask, flags, object,
                                           offset, copy, cur, max, inherit};
    }
    return KERN_SUCCESS;
}

static int g_dealloc_n = 0;
static char g_dealloc_log[256];
static void log_dealloc(const char* s) {
    strncat(g_dealloc_log, s, sizeof(g_dealloc_log) - strlen(g_dealloc_log) - 1);
}
static kern_return_t mach_port_deallocate(mach_port_t task, mach_port_t port) {
    (void)task;
    char buf[64];
    snprintf(buf, sizeof(buf), "port:0x%x;", port);
    log_dealloc(buf);
    ++g_dealloc_n;
    return KERN_SUCCESS;
}
static kern_return_t vm_deallocate(mach_port_t task, vm_address_t addr, vm_size_t size) {
    (void)task; (void)size;
    char buf[64];
    snprintf(buf, sizeof(buf), "vm:0x%llx;", (unsigned long long)addr);
    log_dealloc(buf);
    ++g_dealloc_n;
    return KERN_SUCCESS;
}

// —— 与 RaceContext 同形的最小结构（仅用到的字段）——
struct RaceContext {
    vm_size_t obj_size;
    vm_address_t e0;
    mach_port_t mem_entry_ro;
    mach_port_t mem_entry_rw;
};

// ==== 以下两段由测试脚本从 MacDirtyCowPatcher.cpp 原文抽出 ====
''' + remap_blk + "\n\n" + rel_blk + r'''
// ==== 抽出结束 ====

static int fails = 0;
static void chk(bool c, const char* msg) {
    if (!c) { ++fails; printf("PROBE-FAIL %s\n", msg); }
}
static void reset(void) { g_vm_map_n = 0; g_dealloc_n = 0; g_dealloc_log[0] = 0; }

int main(void) {
    // 1) remap_entry: 11 个实参逐项
    vm_address_t addr = 0xdead0000ULL;
    reset();
    kern_return_t kr = remap_entry(&addr, 4096, 0x77, VM_PROT_READ);
    chk(kr == KERN_SUCCESS, "remap_entry 返回 vm_map 的返回码");
    chk(g_vm_map_n == 1, "remap_entry 只调 1 次 vm_map");
    if (g_vm_map_n == 1) {
        VmMapCall& c = g_vm_map[0];
        chk(c.task == 0x1234, "task == mach_task_self()");
        chk(c.addr == &addr, "addr == e0 实参地址");
        chk(c.size == 4096, "size == obj_size");
        chk(c.mask == 0, "mask == 0");
        chk(c.flags == (VM_FLAGS_FIXED | VM_FLAGS_OVERWRITE), "flags == FIXED|OVERWRITE");
        chk(c.object == 0x77, "object == mem_entry");
        chk(c.offset == 0, "offset == 0");
        chk(c.copy == FALSE, "copy == FALSE");
        chk(c.cur == VM_PROT_READ && c.max == VM_PROT_READ, "cur/max == prot");
        chk(c.inherit == VM_INHERIT_DEFAULT, "inherit == VM_INHERIT_DEFAULT");
    }
    reset();
    kr = remap_entry(&addr, 4096, 0x88, VM_PROT_READ | VM_PROT_WRITE);
    chk(g_vm_map_n == 1, "remap_entry RW 也调 1 次 vm_map");
    if (g_vm_map_n == 1) {
        VmMapCall& c = g_vm_map[0];
        chk(c.object == 0x88, "RW: object == mem_entry_rw");
        chk(c.cur == (VM_PROT_READ | VM_PROT_WRITE) &&
            c.max == (VM_PROT_READ | VM_PROT_WRITE), "RW: cur/max == READ|WRITE");
    }

    // 2) release_race_context 的 4 种组合
    RaceContext ctx;
    memset(&ctx, 0, sizeof(ctx));
    ctx.obj_size = 4096;
    ctx.mem_entry_ro = 0xaa;
    ctx.mem_entry_rw = 0xbb;

    // (false,false) → 只释放 e5
    reset();
    release_race_context(ctx, 0x5555, false, false);
    chk(strcmp(g_dealloc_log, "vm:0x5555;") == 0, "false,false → 仅 vm:e5");
    chk(g_dealloc_n == 1, "false,false → 调用次数 1");

    // (true,false) → 只释放 ro + e5（顺序 ro → e5）
    reset();
    release_race_context(ctx, 0x5555, true, false);
    chk(strcmp(g_dealloc_log, "port:0xaa;vm:0x5555;") == 0, "true,false → ro → e5");
    chk(g_dealloc_n == 2, "true,false → 调用次数 2");

    // (true,true) → rw → ro → e5
    reset();
    release_race_context(ctx, 0x5555, true, true);
    chk(strcmp(g_dealloc_log, "port:0xbb;port:0xaa;vm:0x5555;") == 0,
        "true,true → rw → ro → e5");
    chk(g_dealloc_n == 3, "true,true → 调用次数 3");

    // (false,true) → 理论上不会用到，但 helper 语义应为 仅 rw + e5
    reset();
    release_race_context(ctx, 0x5555, false, true);
    chk(strcmp(g_dealloc_log, "port:0xbb;vm:0x5555;") == 0, "false,true → rw → e5");

    // e5 == 0 时不调 vm_deallocate
    reset();
    release_race_context(ctx, 0, true, true);
    chk(strcmp(g_dealloc_log, "port:0xbb;port:0xaa;") == 0, "e5==0 时不 vm_deallocate");
    chk(g_dealloc_n == 2, "e5==0 → 只释放 2 个 port");

    // e5 == 0 且两个 flag 都 false → 一次调用都不发生
    reset();
    release_race_context(ctx, 0, false, false);
    chk(g_dealloc_n == 0, "全 false 且 e5==0 → 0 次释放");

    printf("macdirtycow_helpers_probe %s (fails=%d)\n", fails ? "FAIL" : "OK", fails);
    return fails ? 1 : 0;
}
'''
        probe.write_text(probe_src, encoding="utf-8")
        exe = SCRATCH / "macdirtycow_helpers_probe"
        r = subprocess.run(["g++", "-std=c++17", "-O0", "-Wall", "-Wextra",
                            str(probe), "-o", str(exe)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"探针编译通过（rc={r.returncode}）\n{r.stderr[:800]}")
        if r.returncode == 0:
            rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
            check("macdirtycow_helpers_probe OK" in rr.stdout,
                  f"探针运行 OK（out={rr.stdout[-400:]}）")
            check("PROBE-FAIL" not in rr.stdout,
                  f"探针无 PROBE-FAIL（out={rr.stdout[-400:]}）")
            check(rr.returncode == 0, f"探针退出码 0（实际 {rr.returncode}）")
    else:
        check(False, "helper 块抽取失败，探针未执行")

    print(f"checks={checks} fails={len(fails)}")
    if fails:
        print("RESULT: FAIL")
        for f in fails:
            print(" -", f)
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
