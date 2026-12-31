#!/usr/bin/env python3
"""test_docs_consistency.py — 第 18 轮：README / REVERSE_ENGINEERING_REPORT 版本与策略口径一致性

对拍内容：
  1. README 的漏洞利用覆盖表 == 代码里实际注册的策略（AcqViewCntrlr.mm 的 push_back 个数
     与各策略 Name() 字符串），且 15 个策略名一个不少
  2. README 不再出现第 12 轮之前的旧口径（9种策略 / iOS 12-16 五个大版本）
  3. 版本区间 15.0 – 26.0.99 与 VersionSupport.h 的 kMinSupportedVersion / kMaxSupportedVersion 一致
  4. README 的「头文件 (N个)」== include/ 下 .h 文件实际个数
  5. REVERSE_ENGINEERING_REPORT.md 不再出现旧口径（8 种内核漏洞覆盖 iOS 12-16 / 9 种策略 /
     暂未并入 exploit 策略表 / 目标平台 iOS 12 - iOS 16）

运行: python3 tests/test_docs_consistency.py
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


def read(p):
    return (ROOT / p).read_text(encoding="utf-8", errors="replace")


def main():
    readme = read("README.md")
    report = read("REVERSE_ENGINEERING_REPORT.md")
    acq = read("src/server/AcqViewCntrlr.mm")
    vsh = read("include/kernel/VersionSupport.h")

    # ---- 1. 代码里的策略：注册个数 + Name() 字符串 ----
    pushes = re.findall(r"strategies\.push_back\(std::make_unique<(\w+)>\(\)\)", acq)
    check(len(pushes) == 15, f"AcqViewCntrlr.mm 注册策略应 15 个，实际 {len(pushes)}")
    check(len(set(pushes)) == 15, "注册策略有重复类名")

    # 从 include/exploit/*.h 抽「class X ... Name() { return "..." }」
    name_pairs = {}
    for f in sorted((ROOT / "include/exploit").glob("*.h")):
        txt = f.read_text(encoding="utf-8", errors="replace")
        # 按 class 块切分
        for m in re.finditer(r"class\s+(\w+)\s*:\s*public\s+\w+\s*\{(.*?)\n\};", txt, re.S):
            cls, body = m.group(1), m.group(2)
            nm = re.search(r'Name\(\)\s*const\s*override\s*\{\s*return\s*"([^"]+)"', body)
            if nm:
                name_pairs[cls] = nm.group(1)
    check(len(name_pairs) == 15, f"include/exploit 里 Name() 策略应 15 个，实际 {len(name_pairs)}")
    for cls in pushes:
        check(cls in name_pairs, f"注册的 {cls} 未找到 Name()")

    # README 覆盖表每一行：| <name> | `<Class>` |
    rows = re.findall(r"^\|\s*([A-Za-z0-9_]+)\s*\|\s*`(\w+)`\s*\|", readme, re.M)
    check(len(rows) == 15, f"README 漏洞利用覆盖表应 15 行，实际 {len(rows)}")
    row_map = {name: cls for name, cls in rows}
    for cls in pushes:
        nm = name_pairs.get(cls)
        check(nm is not None and nm in row_map,
              f"README 表缺策略 {nm}({cls})")
        if nm in row_map:
            check(row_map[nm] == cls, f"README 表 {nm} 类名应为 {cls}，实际 {row_map[nm]}")
    check(set(row_map.keys()) == set(name_pairs.values()),
          f"README 表策略名集合与代码不一致: {set(row_map) ^ set(name_pairs.values())}")

    # 2. README 旧口径清除
    for bad in ("9种策略", "9 种策略", "iOS 12-16 五个大版本", "9种内核漏洞"):
        check(bad not in readme, f"README 仍含旧口径: {bad}")
    check("15 种" in readme or "15种" in readme, "README 未写 15 种策略")
    check("15.0" in readme and "26.0.99" in readme,
          "README 缺运行时偏移解析区间 15.0 – 26.0.99")

    # 3. 版本区间 与 VersionSupport.h 对拍
    mmin = re.search(r'kMinSupportedVersion\s*=\s*"([^"]+)"', vsh)
    mmax = re.search(r'kMaxSupportedVersion\s*=\s*"([^"]+)"', vsh)
    check(mmin is not None and mmin.group(1) == "15.0", "VersionSupport.h kMinSupportedVersion 异常")
    check(mmax is not None and mmax.group(1) == "26.0.99", "VersionSupport.h kMaxSupportedVersion 异常")
    if mmin and mmax:
        check(mmin.group(1) in readme, f"README 未含 kMinSupportedVersion={mmin.group(1)}")
        check(mmax.group(1) in readme, f"README 未含 kMaxSupportedVersion={mmax.group(1)}")

    # 4. README 头文件计数 == include/ 下 .h 实际个数
    mh = re.search(r"头文件\s*\((\d+)个\)", readme)
    check(mh is not None, "README 缺「头文件 (N个)」")
    actual_h = len(list((ROOT / "include").rglob("*.h")))
    if mh:
        check(int(mh.group(1)) == actual_h,
              f"README 头文件数 {mh.group(1)} != 实际 {actual_h}")

    # 5. REVERSE_ENGINEERING_REPORT.md 旧口径清除
    for bad in ("8 种内核漏洞，覆盖 iOS 12-16", "9 种策略",
                "暂未并入 exploit 策略表", "目标平台**: iOS 12 - iOS 16",
                "支持 iOS 12-16 五个大版本"):
        check(bad not in report, f"REVERSE_ENGINEERING_REPORT 仍含旧口径: {bad}")
    check("15 种" in report, "REVERSE_ENGINEERING_REPORT 未写 15 种策略")
    check("15.0" in report and "26.0.99" in report,
          "REVERSE_ENGINEERING_REPORT 缺 15.0–26.0.99 区间")

    # README 口径里提到的「旧版 README 写的 9 种策略」说明行不算旧口径（仅出现一次，属注释）
    print(f"[test_docs_consistency] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
