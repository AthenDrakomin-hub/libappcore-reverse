#!/usr/bin/env python3
"""test_user_offset_store_refactor.py — 第 58 轮：UserOffsetStore.cpp 两处收口对拍

做四件事：
  1. 断言 FormatKey helper 形态；Load / Save / Remove 三处走它，且体内不再直写 snprintf / KeyPrefix
  2. 断言 LoadOneRaw / SaveOneRaw 两条 helper 形态
  3. 断言 LoadLaraGlobals(6) / SaveLaraGlobals(6) / LoadExtraGlobals(4) / SaveExtraGlobals(4)
     逐项走 helper、名字下标与字段对得上；反向断言 4 个函数体内不再直调 LoadRaw / SaveRaw
  4. Linux 真编译真跑探针：UserOffsetStore.cpp 在 Linux 可编（__APPLE__ 分支跳过），
     实测 FormatKey 前缀拼接（文件内容带 lara.offset.）、Load/Save/Remove/Has、全局键 6+4
     全量与部分 has、nullptr 守卫，结果与原语义逐项一致

运行: python3 tests/test_user_offset_store_refactor.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/kernel/UserOffsetStore.cpp"
SCRATCH = ROOT / ".slb-scratch"

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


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


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


LARA_FIELDS = ["kernprocoff", "allprocoff", "rootvnodeoff",
               "kernproc_size", "mac_proc_enforce_off", "t1sz_boot"]
EXTRA_FIELDS = ["t1sz_boot", "smr_base", "sizeof_ipc_entry", "pac_mask"]


def main():
    src = CPP.read_text(encoding="utf-8")
    code_all = strip_comments(src)

    # ---- 1. FormatKey ----
    fk = func_body(src, "static void FormatKey(const char* key, char* out, size_t out_size)")
    check(fk is not None, "缺 FormatKey(key, out, out_size) helper")
    if fk:
        check('snprintf(out, out_size, "%s%s", UserOffsetStore::KeyPrefix(), key);' in fk,
              "FormatKey 体内拼接式不是 %s%s + KeyPrefix() + key")
    check(src.find("static void FormatKey(") > src.find("const char* UserOffsetStore::KeyPrefix()"),
          "FormatKey 应定义在 KeyPrefix 之后")

    for name in ("Load", "Save", "Remove"):
        sig = f"bool UserOffsetStore::{name}(const char* key"
        b = func_body(src, sig)
        check(b is not None, f"取不到 UserOffsetStore::{name} 函数体")
        b = b or ""
        check("FormatKey(key, full_key, sizeof(full_key));" in b,
              f"{name} 未走 FormatKey(key, full_key, sizeof(full_key))")
        code = strip_comments(b)
        check("snprintf(full_key" not in code, f"{name} 仍直接 snprintf(full_key, ...)")
        check("KeyPrefix()" not in code, f"{name} 仍直接调 KeyPrefix()")

    check(code_all.count("snprintf(full_key") == 0,
          "全文件仍残留 snprintf(full_key, ...)")
    check(code_all.count("FormatKey(") == 4,
          f"全文件 FormatKey 引用应 3 调用 + 1 定义 = 4，实测 {code_all.count('FormatKey(')}")

    # ---- 2. LoadOneRaw / SaveOneRaw ----
    lo = func_body(src, "static void LoadOneRaw(const char* name, uint64_t* field, bool* has_flag, int* hit)")
    so = func_body(src, "static void SaveOneRaw(const char* name, uint64_t value, bool has_flag, int* saved)")
    check(lo is not None, "缺 LoadOneRaw helper")
    check(so is not None, "缺 SaveOneRaw helper")
    if lo:
        check("uint64_t v = 0;" in lo, "LoadOneRaw 未把 v 每次重置为 0")
        check("*has_flag = UserOffsetStore::LoadRaw(name, &v, 0);" in lo,
              "LoadOneRaw 未先 LoadRaw 并写 has_flag")
        check("*field = v;" in lo, "LoadOneRaw 未把 v 写入 field")
        check("if (*has_flag) (*hit)++;" in lo, "LoadOneRaw 未按命中累加 hit")
    if so:
        check("if (has_flag && UserOffsetStore::SaveRaw(name, value)) (*saved)++;" in so,
              "SaveOneRaw 判定式与原式不一致")

    # ---- 3. 4 个全局键函数逐项走 helper ----
    def check_globals(func_sig, fn_short, names_arr, fields, is_load):
        b = func_body(src, func_sig)
        check(b is not None, f"取不到 {func_sig} 函数体")
        if not b:
            return
        code = strip_comments(b)
        for i, f in enumerate(fields):
            if is_load:
                want = f"LoadOneRaw({names_arr}[{i}], &out->{f}, &out->has_{f}, &hit);"
            else:
                want = f"SaveOneRaw({names_arr}[{i}], in.{f}, in.has_{f}, &saved);"
            check(want in code, f"{fn_short} 缺: {want}")
        if is_load:
            check("LoadRaw(" not in code, f"{fn_short} 仍直调 LoadRaw")
            check("uint64_t v = 0;" not in code, f"{fn_short} 仍残留局部 v")
        else:
            check("SaveRaw(" not in code, f"{fn_short} 仍直调 SaveRaw")

    check_globals("int UserOffsetStore::LoadLaraGlobals(LaraGlobals* out)",
                  "LoadLaraGlobals", "kLaraGlobalNames", LARA_FIELDS, True)
    check_globals("int UserOffsetStore::SaveLaraGlobals(const LaraGlobals& in)",
                  "SaveLaraGlobals", "kLaraGlobalNames", LARA_FIELDS, False)
    check_globals("int UserOffsetStore::LoadExtraGlobals(ExtraGlobals* out)",
                  "LoadExtraGlobals", "kExtraGlobalNames", EXTRA_FIELDS, True)
    check_globals("int UserOffsetStore::SaveExtraGlobals(const ExtraGlobals& in)",
                  "SaveExtraGlobals", "kExtraGlobalNames", EXTRA_FIELDS, False)

    # 生成 helper 的出现次数：6+4=10 每次（调用），外加定义 2 处
    check(code_all.count("LoadOneRaw(") == 10 + 1, f"LoadOneRaw 引用应为 10+1，实测 {code_all.count('LoadOneRaw(')}")
    check(code_all.count("SaveOneRaw(") == 10 + 1, f"SaveOneRaw 引用应为 10+1，实测 {code_all.count('SaveOneRaw(')}")

    # ---- 4. Linux 探针：真编译真跑 ----
    SCRATCH.mkdir(exist_ok=True)
    probe = SCRATCH / "user_offset_store_refactor_probe.cpp"
    probe.write_text(r'''
#include "kernel/UserOffsetStore.h"
#include <cstdio>
#include <cstring>
using kernel::UserOffsetStore;
static int fails = 0;
#define CHK(c, m) do { if (!(c)) { printf("FAIL %s\n", m); fails++; } } while (0)
int main() {
    const char* TMP = ".slb-scratch/uos_refactor_tmp.txt";
    std::remove(TMP);
    UserOffsetStore::SetFilePathForTesting(TMP);

    // 1) FormatKey 前缀拼接 + Load/Save/Remove/Has
    CHK(UserOffsetStore::Save("probe_x", 0x1234), "Save failed");
    uint64_t v = 0;
    CHK(UserOffsetStore::Load("probe_x", &v, 0) && v == 0x1234, "Load mismatch");
    CHK(UserOffsetStore::Has("probe_x"), "Has false");
    {
        FILE* f = std::fopen(TMP, "r");
        char line[256] = {0};
        if (f) { if (std::fgets(line, sizeof(line), f)) {} std::fclose(f); }
        CHK(std::strstr(line, "lara.offset.probe_x=0x1234") != nullptr, "file key prefix mismatch");
    }
    CHK(UserOffsetStore::Remove("probe_x"), "Remove failed");
    CHK(!UserOffsetStore::Has("probe_x"), "Has after Remove still true");
    v = 0;
    CHK(!UserOffsetStore::Load("probe_x", &v, 0x77) && v == 0x77, "Load fallback after remove");

    // 2) LaraGlobals 6 项全量进出
    std::remove(TMP);
    UserOffsetStore::LaraGlobals lg;
    lg.kernprocoff = 0x1111; lg.has_kernprocoff = true;
    lg.allprocoff = 0x2222; lg.has_allprocoff = true;
    lg.rootvnodeoff = 0x3333; lg.has_rootvnodeoff = true;
    lg.kernproc_size = 0x4444; lg.has_kernproc_size = true;
    lg.mac_proc_enforce_off = 0x5555; lg.has_mac_proc_enforce_off = true;
    lg.t1sz_boot = 0x6666; lg.has_t1sz_boot = true;
    CHK(UserOffsetStore::SaveLaraGlobals(lg) == 6, "SaveLaraGlobals != 6");
    UserOffsetStore::LaraGlobals lg2;
    CHK(UserOffsetStore::LoadLaraGlobals(&lg2) == 6, "LoadLaraGlobals != 6");
    CHK(lg2.kernprocoff == 0x1111 && lg2.has_kernprocoff, "kernprocoff roundtrip");
    CHK(lg2.allprocoff == 0x2222 && lg2.has_allprocoff, "allprocoff roundtrip");
    CHK(lg2.rootvnodeoff == 0x3333 && lg2.has_rootvnodeoff, "rootvnodeoff roundtrip");
    CHK(lg2.kernproc_size == 0x4444 && lg2.has_kernproc_size, "kernproc_size roundtrip");
    CHK(lg2.mac_proc_enforce_off == 0x5555 && lg2.has_mac_proc_enforce_off, "mac_proc_enforce_off roundtrip");
    CHK(lg2.t1sz_boot == 0x6666 && lg2.has_t1sz_boot, "t1sz_boot roundtrip");

    // 3) 部分 has（只写 2 项，其余读出为 false + 0）
    std::remove(TMP);
    UserOffsetStore::LaraGlobals lg3;
    lg3.has_allprocoff = true; lg3.allprocoff = 0xAAAA;
    lg3.has_t1sz_boot = true; lg3.t1sz_boot = 0xBBBB;
    CHK(UserOffsetStore::SaveLaraGlobals(lg3) == 2, "partial SaveLaraGlobals != 2");
    UserOffsetStore::LaraGlobals lg4;
    CHK(UserOffsetStore::LoadLaraGlobals(&lg4) == 2, "partial LoadLaraGlobals != 2");
    CHK(lg4.has_allprocoff && lg4.allprocoff == 0xAAAA, "partial allprocoff");
    CHK(lg4.has_t1sz_boot && lg4.t1sz_boot == 0xBBBB, "partial t1sz_boot");
    CHK(!lg4.has_kernprocoff && lg4.kernprocoff == 0, "partial kernprocoff should miss");
    CHK(!lg4.has_rootvnodeoff && lg4.rootvnodeoff == 0, "partial rootvnodeoff should miss");
    CHK(!lg4.has_kernproc_size && lg4.kernproc_size == 0, "partial kernproc_size should miss");
    CHK(!lg4.has_mac_proc_enforce_off && lg4.mac_proc_enforce_off == 0, "partial mac_proc_enforce_off should miss");

    // 4) ExtraGlobals 4 项全量
    std::remove(TMP);
    UserOffsetStore::ExtraGlobals eg;
    eg.t1sz_boot = 0x11; eg.has_t1sz_boot = true;
    eg.smr_base = 0x22; eg.has_smr_base = true;
    eg.sizeof_ipc_entry = 0x33; eg.has_sizeof_ipc_entry = true;
    eg.pac_mask = 0x44; eg.has_pac_mask = true;
    CHK(UserOffsetStore::SaveExtraGlobals(eg) == 4, "SaveExtraGlobals != 4");
    UserOffsetStore::ExtraGlobals eg2;
    CHK(UserOffsetStore::LoadExtraGlobals(&eg2) == 4, "LoadExtraGlobals != 4");
    CHK(eg2.t1sz_boot == 0x11 && eg2.has_t1sz_boot, "t1sz_boot extra roundtrip");
    CHK(eg2.smr_base == 0x22 && eg2.has_smr_base, "smr_base roundtrip");
    CHK(eg2.sizeof_ipc_entry == 0x33 && eg2.has_sizeof_ipc_entry, "sizeof_ipc_entry roundtrip");
    CHK(eg2.pac_mask == 0x44 && eg2.has_pac_mask, "pac_mask roundtrip");

    // 5) nullptr 守卫
    CHK(UserOffsetStore::LoadLaraGlobals(nullptr) == 0, "LoadLaraGlobals(null) != 0");
    CHK(UserOffsetStore::LoadExtraGlobals(nullptr) == 0, "LoadExtraGlobals(null) != 0");

    std::remove(TMP);
    UserOffsetStore::SetFilePathForTesting(nullptr);
    printf("user_offset_store_refactor_probe %s\n", fails ? "FAIL" : "OK");
    return fails ? 1 : 0;
}
''', encoding="utf-8")
    exe = SCRATCH / "user_offset_store_refactor_probe"
    cmd = ["g++", "-std=c++17", "-O0", "-Wall", "-Wextra", f"-I{ROOT / 'include'}",
           str(probe), str(CPP), "-o", str(exe)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    check(r.returncode == 0, f"探针编译失败: {r.stderr[:400]}")
    if r.returncode == 0:
        rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True)
        check(rr.returncode == 0, f"探针运行失败 rc={rr.returncode}: {rr.stdout}{rr.stderr}")
        check("user_offset_store_refactor_probe OK" in rr.stdout,
              f"探针未输出 OK: {rr.stdout[:300]}")

    print(f"\n[test_user_offset_store_refactor] checks={checks} fails={len(fails)}")
    if fails:
        for f in fails:
            print("  -", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
