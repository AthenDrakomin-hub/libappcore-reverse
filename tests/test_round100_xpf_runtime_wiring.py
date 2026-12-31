#!/usr/bin/env python3
"""test_round100_xpf_runtime_wiring.py — 第 100 轮：iOS 26 内核偏移 libxpf 运行时解析链路接线验证

第 100 轮做的事（src/kernel/VersionedOffsetProvider.cpp，316 → 407 行）：
  接线前：XpfPatchfinder 全仓只在 VersionedOffsetProvider.cpp:6 被 #include，零调用点
          → OffsetProviderRuntimeXpf（iOS 17/18/26）的 19 个偏移字段除 lara.offset.* 用户覆盖外恒 0，
            「运行时解析」只是注释，是占位。
  接线后：新增匿名命名空间 XpfResolveCache / XpfCache() / EnsureXpfResolved()，
          OffsetProviderRuntimeXpf 构造时真跑：
            XpfPatchfinder::StoredKernelPath（lara.kernelcache_path 未设 → 跳过，不 dlopen、不锁死）
            → StartWithStoredKernelPath()（dlopen libxpf + _xpf_start_with_kernel_path）
            → ConstructOffsetDictionary()
            → ResolveOffsetSet(dict, values, ok)（kOffsetItemNames 19 项里仅 1 项有字典名）
          进程级缓存；用户覆盖（lara.offset.*）优先，解析值只填 fields_[i] == 0 的空位。
          新增诊断 getter：XpfStarted() / XpfResolvedCount() / XpfAppliedCount()。

做两件事：
  1. 静态对拍（含与基线 5097dd2 的计数双对拍）：helper 形态、构造体内接线行、
     位置序（在 OffsetProviderRuntimeXpf 之前 / 在 kIosOffsetTables 之后）、getter / 成员、
     RequiresRuntimeResolve 仍为 true、kOffsetItemNames 19 项仅 1 项非空、
     调用点计数从 0 → 非 0（git show 基线对照）。
  2. 真跑（fake libxpf.dylib + g++ driver，Linux 上不需要真 dylib）：
     - 未设 lara.kernelcache_path → XpfStarted()==false（stdout 打 skip），fields 全 0
     - 设了 lara.offset.off_task_itk_space=0x111 后再设 kernelcache_path → 用户覆盖优先，
       applied=0，TaskItkSpace()==0x111
     - 清掉用户覆盖 → 缓存命中，applied=1，TaskItkSpace()==0x388（fake 解析值），ProcPid()==0
     - 17 / 18 / 26 共用缓存；iOS 14 硬编码表不受影响（TaskItkSpace 0x380，RequiresRuntimeResolve false）
     - ResolveOffsetSet 命中数 == 1（19 项中只有 kernelStruct.task.itk_space 有字典名）

运行: python3 tests/test_round100_xpf_runtime_wiring.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
VOP = ROOT / "src/kernel/VersionedOffsetProvider.cpp"
XPF = ROOT / "src/kernel/XpfPatchfinder.cpp"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "5097dd2"  # 第 99 轮 commit（固定 hash）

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


# ============================================================================
# 1. 静态对拍
# ============================================================================
def test_static():
    src = VOP.read_text(encoding="utf-8")
    code = strip_comments(src)
    base = git_file("src/kernel/VersionedOffsetProvider.cpp")
    check(base is not None, "基线文件可从 git show 5097dd2 取到")
    base_code = strip_comments(base or "")

    # 行数：316 → 407（第 102 轮接 ResolveGlobals 后 407 → 465）
    check(len(base.splitlines()) == 316, f"基线行数 316（实际 {len(base.splitlines())}）")
    check(len(src.splitlines()) == 545, f"当前行数 545（第103轮后；实际 {len(src.splitlines())}）")

    # --- 1.1 helper 存在 + 形态 ---
    check("struct XpfResolveCache {" in code, "XpfResolveCache 结构体存在")
    check("XpfResolveCache& XpfCache() {" in code, "XpfCache() 存在")
    check("static XpfResolveCache cache;" in code, "XpfCache() 用函数内 static 进程级缓存")
    check("bool EnsureXpfResolved() {" in code, "EnsureXpfResolved() 存在")

    cache_body = body_of(code, "struct XpfResolveCache {")
    check(cache_body is not None, "XpfResolveCache 体可取")
    for member in ["bool attempted = false;", "bool started = false;", "void* dict = nullptr;",
                   "int resolved = 0;", "uint64_t values[kXpfFieldCount] = {0};",
                   "bool ok[kXpfFieldCount] = {false};"]:
        check(member in cache_body, f"XpfResolveCache 成员 {member}")

    ensure = body_of(code, "bool EnsureXpfResolved() {")
    check(ensure is not None, "EnsureXpfResolved 体可取")
    ensure_lines = norm_lines(ensure)

    # 路径检查 → attempted 置位：attempted 守卫必须在 StoredKernelPath 检查之后
    idx_path = next((i for i, l in enumerate(ensure_lines) if "StoredKernelPath(" in l), -1)
    idx_att_guard = next((i for i, l in enumerate(ensure_lines)
                          if "if (c.attempted) return false;" in l), -1)
    idx_att_set = next((i for i, l in enumerate(ensure_lines)
                        if "c.attempted = true;" in l), -1)
    check(idx_path >= 0, "EnsureXpfResolved 调 StoredKernelPath")
    check(idx_att_guard > idx_path, "attempted 守卫在 StoredKernelPath 检查之后（未设路径不锁死）")
    check(idx_att_set > idx_att_guard, "c.attempted = true 在守卫之后")

    # 四步链路调用齐
    for call in ["XpfPatchfinder::Shared()", "StartWithStoredKernelPath()",
                 "ConstructOffsetDictionary()", "ResolveOffsetSet(c.dict, c.values, c.ok)"]:
        check(call in ensure, f"EnsureXpfResolved 调用 {call}")

    # 失败分支文案（三处 printf）
    check("lara.kernelcache_path not set; skip libxpf runtime resolve" in ensure,
          "未设路径跳过分支 printf 保留")
    check("libxpf start failed" in ensure, "start 失败分支 printf")
    check("libxpf offset dictionary is null" in ensure, "字典为空分支 printf")
    check("libxpf resolved %d/%d offset field(s)" in ensure, "解析结果 printf")

    # --- 1.2 位置序：helper 在 OffsetProviderRuntimeXpf 类之前、在 kIosOffsetTables 之后 ---
    i_tables = code.find("const IosOffsetTable kIosOffsetTables[] = {")
    i_ensure = code.find("bool EnsureXpfResolved() {")
    i_cls = code.find("class OffsetProviderRuntimeXpf : public IOffsetProvider {")
    check(i_tables >= 0 and i_ensure > i_tables, "EnsureXpfResolved 在 kIosOffsetTables 之后")
    check(i_cls > i_ensure > 0, "EnsureXpfResolved 在 OffsetProviderRuntimeXpf 类之前")

    # --- 1.3 构造体接线 ---
    ctor = body_of(code, "explicit OffsetProviderRuntimeXpf(int major) : major_(major) {")
    check(ctor is not None, "OffsetProviderRuntimeXpf 构造体可取")
    ctor_lines = norm_lines(ctor)
    check("xpf_started_ = EnsureXpfResolved();" in ctor_lines, "构造体调 EnsureXpfResolved")
    idx_override_load = next((i for i, l in enumerate(ctor_lines)
                              if "user_override_count_ = UserOffsetStore::LoadAll" in l), -1)
    idx_xpf = next((i for i, l in enumerate(ctor_lines)
                    if l == "xpf_started_ = EnsureXpfResolved();"), -1)
    idx_sample = next((i for i, l in enumerate(ctor_lines)
                       if "sample_override_count_ = UserOffsetStore::LoadSampleOffsets" in l), -1)
    check(idx_override_load >= 0 and idx_xpf > idx_override_load,
          "libxpf 接线在用户覆盖加载之后（用户覆盖优先）")
    check(idx_sample > idx_xpf, "libxpf 接线在 80 项样本表加载之前")
    check("xpf_resolved_count_ = xc.resolved;" in ctor_lines, "构造体写 xpf_resolved_count_")
    check("if (xc.ok[i] && fields_[i] == 0) {" in ctor_lines, "解析值只填 fields_[i] == 0 的空位")
    check("fields_[i] = xc.values[i];" in ctor_lines, "构造体把解析值写进 fields_")
    check("xpf_applied_count_++;" in ctor_lines, "构造体累计 xpf_applied_count_")
    check("applied %d libxpf-resolved offset(s)" in ctor, "applied>0 时 printf")

    # 构造体里 EnsureXpfResolved 只调一次
    check(code.count("xpf_started_ = EnsureXpfResolved();") == 1,
          "xpf_started_ = EnsureXpfResolved() 全文件 1 处")
    check(code.count("EnsureXpfResolved(") == 2,
          "EnsureXpfResolved 全文件 2 处（定义 + 调用）")

    # --- 1.4 getter / 成员 ---
    check("bool XpfStarted() const { return xpf_started_; }" in code, "XpfStarted() getter")
    check("int XpfResolvedCount() const { return xpf_resolved_count_; }" in code,
          "XpfResolvedCount() getter")
    check("int XpfAppliedCount() const { return xpf_applied_count_; }" in code,
          "XpfAppliedCount() getter")
    for member in ["bool xpf_started_ = false;", "int xpf_resolved_count_ = 0;",
                   "int xpf_applied_count_ = 0;"]:
        check(member in code, f"私有成员 {member}")

    # --- 1.5 RequiresRuntimeResolve 仍是 true ---
    check("bool RequiresRuntimeResolve() const override { return true; }" in code,
          "OffsetProviderRuntimeXpf::RequiresRuntimeResolve 仍 return true")
    check(base_code.count("RequiresRuntimeResolve() const override { return true; }") == 1,
          "基线里 RequiresRuntimeResolve 也是 return true（本轮未改其语义）")

    # --- 1.6 调用点从 0 → 非 0（本轮的核心：占位 → 真调用）---
    CALLS = ["XpfPatchfinder::Shared()", "StartWithStoredKernelPath()",
             "ConstructOffsetDictionary()", "ResolveOffsetSet(", "StoredKernelPath("]
    for c in CALLS:
        b = base_code.count(c)
        n = code.count(c)
        check(b == 0, f"基线中 {c} 计数 0（实际 {b}）")
        check(n >= 1, f"当前 {c} 调用点出现（实际 {n}）")

    # 基线里 XpfPatchfinder 只有 include（按 `XpfPatchfinder::` 命名空间限定形式计）
    check(base_code.count("XpfPatchfinder::") == 0, "基线 VOP 去掉注释后无 XpfPatchfinder:: 调用")
    check(code.count("XpfPatchfinder::") == 3,
          f"当前 VOP 有 3 处 XpfPatchfinder::（StoredKernelPath + Shared + 第102轮 GlobalItemNames）（实际 {code.count('XpfPatchfinder::')}）")
    check("#include \"kernel/XpfPatchfinder.h\"" in src, "当前保留 XpfPatchfinder.h include")

    # --- 1.7 kOffsetItemNames 19 项仅 1 项非空 ---
    xsrc = XPF.read_text(encoding="utf-8")
    xcode = strip_comments(xsrc)
    arr = xcode[xcode.find("kOffsetItemNames[kXpfFieldCount] = {"):]
    arr = arr[:arr.find("};")]
    non_null = re.findall(r'"([^"]+)"', arr)
    null_count = len(re.findall(r'\bnullptr\b', arr))
    check(non_null == ["kernelStruct.task.itk_space"],
          f"kOffsetItemNames 仅 kernelStruct.task.itk_space 非空（实际 {non_null}）")
    check(null_count == 18, f"kOffsetItemNames nullptr 计 18（实际 {null_count}）")
    check(len(non_null) + null_count == 19, "kOffsetItemNames 共 19 项")

    # ResolveNamesInto 对 nullptr 跳过（19 项里 18 项走这里）
    check("if (!name) continue;" in xcode, "ResolveNamesInto 跳过 nullptr 项")


# ============================================================================
# 2. 真跑：fake libxpf.dylib + g++ driver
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
#include <memory>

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

    // ---- 场景 1：未设 lara.kernelcache_path → 不走 libxpf，fields 全 0，且不锁死 ----
    {
        auto p = VersionedOffsetProvider::SelectOffsetTable(26);
        CHECK(p != nullptr);
        CHECK(p->MajorVersion() == 26);
        CHECK(p->RequiresRuntimeResolve());
        CHECK(p->TaskItkSpace() == 0);
        CHECK(p->ProcPid() == 0);
        CHECK(strstr(p->VersionString(), "26") != nullptr);
    }

    // ---- 场景 2：用户覆盖优先（lara.offset.off_task_itk_space=0x111，仍未设 kernelcache_path）----
    CHECK(UserOffsetStore::Save("off_task_itk_space", 0x111));
    {
        auto p = VersionedOffsetProvider::SelectOffsetTable(26);
        CHECK(p != nullptr);
        CHECK(p->TaskItkSpace() == 0x111);
        CHECK(p->ProcPid() == 0);
    }

    // ---- 场景 3：显式 Load(fake libxpf) + 设 lara.kernelcache_path ----
    // 用户覆盖还在 → applied 应为 0，TaskItkSpace 保持 0x111
    CHECK(XpfPatchfinder::Shared().Load(LIB));
    CHECK(XpfPatchfinder::Shared().IsLoaded());
    CHECK(UserOffsetStore::SaveStringRaw("lara.kernelcache_path", "/fake/kernelcache"));
    {
        auto p = VersionedOffsetProvider::SelectOffsetTable(26);
        CHECK(p != nullptr);
        CHECK(p->TaskItkSpace() == 0x111);   // 用户覆盖优先于 libxpf 解析值 0x388
        CHECK(p->ProcPid() == 0);
        CHECK(p->RequiresRuntimeResolve());
    }

    // ---- 场景 4：清掉用户覆盖 → 进程级缓存命中，libxpf 解析值填进空位 ----
    CHECK(UserOffsetStore::Remove("off_task_itk_space"));
    {
        auto p = VersionedOffsetProvider::SelectOffsetTable(26);
        CHECK(p != nullptr);
        CHECK(p->TaskItkSpace() == 0x388);   // fake libxpf 的 kernelStruct.task.itk_space
        CHECK(p->ProcPid() == 0);            // 其余 18 项无字典名 → 仍 0
        CHECK(p->UcredUID() == 0);
        CHECK(p->VMMapEntryLink() == 0);
    }

    // ---- 场景 5：17 / 18 与 26 共用同一张运行时表（同一缓存）----
    {
        auto p17 = VersionedOffsetProvider::SelectOffsetTable(17);
        CHECK(p17 != nullptr && p17->MajorVersion() == 17);
        CHECK(p17->TaskItkSpace() == 0x388);
        CHECK(p17->RequiresRuntimeResolve());
        auto p18 = VersionedOffsetProvider::SelectOffsetTable(18);
        CHECK(p18 != nullptr && p18->MajorVersion() == 18);
        CHECK(p18->TaskItkSpace() == 0x388);
        CHECK(p18->RequiresRuntimeResolve());
    }

    // ---- 场景 6：iOS 14 硬编码表不受运行时解析影响 ----
    {
        auto p14 = VersionedOffsetProvider::SelectOffsetTable(14);
        CHECK(p14 != nullptr && p14->MajorVersion() == 14);
        CHECK(p14->TaskItkSpace() == 0x380);          // kIosOffsetTables 里的 14 表
        CHECK(!p14->RequiresRuntimeResolve());
        CHECK(p14->ProcPid() == 0x60);
    }

    // ---- 场景 7：ResolveOffsetSet 19 项最多命中 1 项（直接调 Shared 复核）----
    {
        XpfPatchfinder& pf = XpfPatchfinder::Shared();
        void* d = pf.ConstructOffsetDictionary();
        CHECK(d != nullptr);
        uint64_t vals[kXpfFieldCount] = {0};
        bool ok[kXpfFieldCount] = {false};
        int n = pf.ResolveOffsetSet(d, vals, ok);
        CHECK(n == 1);
        CHECK(ok[kXpfTaskItkSpace] && vals[kXpfTaskItkSpace] == 0x388);
        int ok_count = 0;
        for (int i = 0; i < (int)kXpfFieldCount; i++) if (ok[i]) ok_count++;
        CHECK(ok_count == 1);
    }

    // ---- 场景 8：ResolveGlobals 14 项里 fake 只回了 allproc 1 项 ----
    {
        XpfPatchfinder& pf = XpfPatchfinder::Shared();
        void* d = pf.ConstructOffsetDictionary();
        uint64_t gv[kXpfGlobalCount] = {0};
        bool gok[kXpfGlobalCount] = {false};
        int gn = pf.ResolveGlobals(d, gv, gok);
        CHECK(gn == 1);
        CHECK(gok[kXpfGlobalAllproc] && gv[kXpfGlobalAllproc] == 0x123456ULL);
        CHECK(!gok[kXpfGlobalKernproc]);
    }

    remove(UOS);
    UserOffsetStore::SetFilePathForTesting(nullptr);
    printf("round100_driver checks=%d fails=%d\n", g_checks, g_fails);
    if (g_fails == 0) printf("round100_driver OK\n");
    return g_fails == 0 ? 0 : 1;
}
'''


def run(cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)


def test_runtime():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    libdir = SCRATCH / "round100_libxpf"
    libdir.mkdir(parents=True, exist_ok=True)
    fake_c = libdir / "fake_xpf.c"
    libpath = libdir / "libxpf.so"
    fake_c.write_text(FAKE_XPF_C, encoding="utf-8")

    r = run(["gcc", "-shared", "-fPIC", "-O0", "-o", str(libpath), str(fake_c)])
    check(r.returncode == 0, f"fake libxpf 编译（rc={r.returncode}): {r.stderr[:300]}")
    if r.returncode != 0:
        return

    drv = SCRATCH / "round100_driver.cpp"
    drv_bin = SCRATCH / "round100_driver"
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

    uos = SCRATCH / "round100_uos.txt"
    r = run([str(drv_bin), str(libpath), str(uos)])
    out = r.stdout
    check(r.returncode == 0, f"driver 运行 rc={r.returncode}\nstdout:\n{out[-1500:]}\nstderr:\n{r.stderr[-500:]}")
    check("FAIL " not in out, f"driver 内无 FAIL（stdout 末段:\n{out[-800:]}）")
    check("round100_driver OK" in out, "driver 打印 round100_driver OK")

    # 关键 stdout 证据
    check("RuntimeXpf: lara.kernelcache_path not set; skip libxpf runtime resolve" in out,
          "未设路径时打印 skip 分支")
    check("RuntimeXpf: user-set offset off_task_itk_space = 0x111" in out,
          "用户覆盖 0x111 被读回")
    check("XpfPatchfinder: loaded" in out, "libxpf 被 dlopen 加载")
    check("XpfPatchfinder: start_with_kernel_path(/fake/kernelcache) → 0" in out,
          "_xpf_start_with_kernel_path 返回 0（started）")
    check("RuntimeXpf: libxpf resolved 1/19 offset field(s)" in out,
          "ResolveOffsetSet 命中 1/19")
    check("RuntimeXpf: libxpf field[12] = 0x388" in out,
          "field[12]（TaskItkSpace）= 0x388")
    check("RuntimeXpf: applied 1 libxpf-resolved offset(s)" in out,
          "applied 1（清覆盖后填进空位）")

    # driver 自身 check 数（8 场景合计）
    m = re.search(r"round100_driver checks=(\d+) fails=0", out)
    check(m is not None, "driver checks=N fails=0")
    if m:
        n = int(m.group(1))
        check(n >= 35, f"driver 断言数 >= 35（实际 {n}）")
        print(f"[info] round100_driver asserts={n}")


def main():
    test_static()
    test_runtime()
    print(f"[test_round100_xpf_runtime_wiring] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
