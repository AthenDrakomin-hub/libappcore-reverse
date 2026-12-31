#!/usr/bin/env python3
"""test_dopamine_strategies.py — 第 54 轮：DopamineStrategies 的 IsViable 公共骨架收口对拍

做四件事：
  1. 断言匿名命名空间里 FlavorViable / RangeViable 两个 helper 的形态与语义
  2. 断言 7 个策略子类的 IsViable 都改走 helper，判定参数（flavor 名 / 版本区间）逐项照原
  3. 反向断言：子类 IsViable 体内不再直调 file_exists / VersionInRange，也不再硬编码
     `@executable_path/...` 字面量
  4. 断言各 FrameworkPath() 的路径字面量仍完整（与改前一致），且 flavor 名与
     VersionSupport.cpp 的 kFlavorRanges 表对得上（Kfd / BadRecovery 走 range，不在 flavor 表）

该文件依赖 <mach/mach.h>，Linux 上无法编译，故本测试为源码级静态对拍。

运行: python3 tests/test_dopamine_strategies.py
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CPP = ROOT / "src/exploit/DopamineStrategies.cpp"
HEADER = ROOT / "include/exploit/DopamineStrategies.h"
VS = ROOT / "src/kernel/VersionSupport.cpp"

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")
    else:
        print(f"OK    {msg}")


def method_body(src, sig):
    """截取 `... sig { ... }` 的花括号体（按嵌套深度配对）。"""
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


def main():
    src = CPP.read_text(encoding="utf-8")
    hdr = HEADER.read_text(encoding="utf-8")
    vs = VS.read_text(encoding="utf-8")

    # ---- 1. helper 定义 ----
    fv = method_body(src, "static bool FlavorViable(const char* flavor, const char* path)")
    rv = method_body(src, "static bool RangeViable(const char* start, const char* end, const char* path)")
    check(fv is not None, "缺 FlavorViable(flavor, path) helper")
    check(rv is not None, "缺 RangeViable(start, end, path) helper")
    if fv:
        check("if (!flavor_supported_now(flavor)) return false;" in fv,
              "FlavorViable 未先做 flavor_supported_now 判定")
        check("return file_exists(path);" in fv, "FlavorViable 未以 file_exists(path) 收尾")
    if rv:
        check("if (!kernel::versionsupport::VersionInRange(ios_version_string(), start, end)) return false;"
              in rv, "RangeViable 未先做 VersionInRange(start, end) 判定")
        check("return file_exists(path);" in rv, "RangeViable 未以 file_exists(path) 收尾")

    # ---- 2. 7 个子类 IsViable 走 helper（判定参数逐项照原） ----
    expect = [
        ("KfdStrategy",       'return RangeViable("15.0", "16.6.1", FrameworkPath());'),
        ("BadRecoveryStrategy", 'return RangeViable("15.0", "15.8.6", FrameworkPath());'),
        ("WeightBufsStrategy", 'return FlavorViable("weightBufs", FrameworkPath());'),
        ("MulticastBytecopyStrategy", 'return FlavorViable("multicast_bytecopy", FrameworkPath());'),
        ("DmaFailStrategy",   'return FlavorViable("dmaFail", FrameworkPath());'),
        ("XpfStrategy",       'return FlavorViable("xpf", FrameworkPath());'),
        ("MomentariusStrategy", 'return FlavorViable("momentarius", FrameworkPath());'),
    ]
    bodies = {}
    for cls, expr in expect:
        sig = f"bool {cls}::IsViable() const"
        b = method_body(src, sig)
        check(b is not None, f"取不到 {cls}::IsViable 函数体")
        bodies[cls] = b or ""
        check(expr in (b or ""), f"{cls}::IsViable 未走 {expr}")

    # ---- 3. 反向断言：子类 IsViable 体内无直调 / 无硬编码路径 ----
    #   （先剥掉 // 行注释：Kfd 的注释里写了历史写法作对照，不参与判定）
    strip_cmt = lambda t: re.sub(r"//[^\n]*", "", t)
    for cls, b in bodies.items():
        code = strip_cmt(b)
        check("file_exists(" not in code, f"{cls}::IsViable 仍直调 file_exists")
        check("VersionInRange(" not in code, f"{cls}::IsViable 仍直调 VersionInRange")
        check('"@executable_path/' not in code, f"{cls}::IsViable 仍硬编码 framework 路径")
        check("DynLibStrategy::IsViable()" not in code,
              f"{cls}::IsViable 仍混用 DynLibStrategy::IsViable()")

    # 基类 DynLibStrategy::IsViable 保持原样（未在本轮收口范围内）
    base = method_body(src, "bool DynLibStrategy::IsViable() const")
    check(base is not None and "file_exists(path)" in (base or ""),
          "DynLibStrategy::IsViable 基类实现被改坏（应保留 file_exists(path) + dladdr 兜底）")

    # ---- 4. FrameworkPath 字面量完整（7 个，与原值一致） ----
    for path in (
        "@executable_path/Frameworks/kfd.framework/kfd",
        "@executable_path/Frameworks/weightBufs.framework/weightBufs",
        "@executable_path/Frameworks/badRecovery.framework/badRecovery",
        "@executable_path/Frameworks/multicast_bytecopy.framework/multicast_bytecopy",
        "@executable_path/Frameworks/dmaFail.framework/dmaFail",
    ):
        check(path in src, f"FrameworkPath 字面量丢失: {path}")
    check(src.count('"@executable_path/Frameworks/libxpf.dylib"') >= 2,
          "libxpf.dylib 路径字面量应保留 2 处（Xpf / Momentarius）")
    # 每个路径在 IsViable 里出现 0 次（都在 FrameworkPath 中）→ 全文恰 1 次（libxpf 为 2 次）
    for path in (
        "@executable_path/Frameworks/kfd.framework/kfd",
        "@executable_path/Frameworks/weightBufs.framework/weightBufs",
        "@executable_path/Frameworks/badRecovery.framework/badRecovery",
        "@executable_path/Frameworks/multicast_bytecopy.framework/multicast_bytecopy",
        "@executable_path/Frameworks/dmaFail.framework/dmaFail",
    ):
        check(src.count(f'"{path}"') == 1, f"{path} 应只在 FrameworkPath 出现 1 次")

    # ---- 5. flavor 名与 VersionSupport 的 kFlavorRanges 表对拍 ----
    m = re.search(r"kFlavorRanges\[\]\s*=\s*\{(.*?)\n\};", vs, re.S)
    check(m is not None, "VersionSupport.cpp 缺 kFlavorRanges 表")
    if m:
        flavors = dict(re.findall(r'\{"([^"]+)",\s*"([^"]+)"\}', m.group(1)))
        for f in ("weightBufs", "multicast_bytecopy", "dmaFail", "xpf", "momentarius"):
            check(f in flavors, f"kFlavorRanges 缺 {f}")
        check(flavors.get("weightBufs") == "15.0-16.6.1", "weightBufs 区间表项不是 15.0-16.6.1")
        check(flavors.get("multicast_bytecopy") == "15.0-16.6.1",
              "multicast_bytecopy 区间表项不是 15.0-16.6.1")
        check(flavors.get("dmaFail") == "15.0-16.5.1", "dmaFail 区间表项不是 15.0-16.5.1")
        check(flavors.get("xpf") == "15.0-26.0.x", "xpf 区间表项不是 15.0-26.0.x")
        check(flavors.get("momentarius") == "15.0-26.0.x", "momentarius 区间表项不是 15.0-26.0.x")
        # Kfd / BadRecovery 走 RangeViable，样本 flavor 表无对应项
        check("kfd" not in flavors, "kfd 不应出现在 kFlavorRanges（应走版本区间）")
        check("badRecovery" not in flavors, "badRecovery 不应出现在 kFlavorRanges（应走版本区间）")

    # ---- 6. 头文件仍是 7 个子类 + 基类（结构未动） ----
    for cls in ("KfdStrategy", "WeightBufsStrategy", "BadRecoveryStrategy",
                "MulticastBytecopyStrategy", "DmaFailStrategy", "XpfStrategy",
                "MomentariusStrategy"):
        check(f"class {cls} : public DynLibStrategy" in hdr, f"头文件缺 {cls} 声明")

    print(f"\n[test_dopamine_strategies] checks={checks} fails={len(fails)}")
    if fails:
        for f in fails:
            print("  -", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
