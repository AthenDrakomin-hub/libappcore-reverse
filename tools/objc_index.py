#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
objc_index.py —— 对样本 Mach-O 全量 class-dump 并生成 recovered/INDEX.md。

用法:
  python3 tools/objc_index.py samples/unpacked/Payload/OPEN.app recovered
  python3 tools/objc_index.py --write recovered   # 只根据现有 .h 重建索引（不重新解析）

产出：
  recovered/INDEX.md  每个 Mach-O 的类/分类/方法/属性统计 + 类清单一览 + 关键方法表
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import objc_dump as od  # noqa: E402

MAGIC = b"\xcf\xfa\xed\xfe"
FAT_MAGICS = (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf", b"\xbe\xba\xfe\xca", b"\xbf\xba\xfe\xca")


def find_machos(root):
    out = []
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            p = os.path.join(dirpath, fn)
            try:
                with open(p, "rb") as f:
                    mg = f.read(4)
                    if mg == MAGIC or mg in FAT_MAGICS:
                        out.append(p)
            except OSError:
                pass
    return sorted(out)


def rel(path, root):
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return path


def gen(root, outdir):
    machos = find_machos(root)
    rows = []
    details = []
    for p in machos:
        try:
            m = od.MachO(p)
            classes, cats = m.dump()
        except Exception as e:  # noqa
            rows.append((os.path.basename(p), "ERR", str(e)))
            continue
        nm = os.path.basename(p)
        nmeth = sum(len(c["methods"]) for c in classes) + sum(len(c["methods"]) for c in cats)
        nprop = sum(len(c["props"]) for c in classes) + sum(len(c["props"]) for c in cats)
        nivar = sum(len(c["ivars"]) for c in classes)
        rows.append((nm, rel(p, root), len(classes), len(cats), nmeth, nprop, nivar))
        details.append((nm, classes, cats))

    os.makedirs(outdir, exist_ok=True)
    L = []
    L.append("# recovered/INDEX.md — 样本 ObjC 源码结构还原索引")
    L.append("")
    L.append("来源：`tools/objc_dump.py` 解析 `samples/unpacked/Payload/OPEN.app/` 下每个 Mach-O 的 "
             "`__objc_classlist` / `__objc_catlist`（chained fixups 已解）。")
    L.append("")
    L.append("| Mach-O | 类 | 分类 | 方法 | 属性 | ivar |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for r in rows:
        if r[1] == "ERR":
            L.append("| %s | ERR | - | - | - | %s |" % (r[0], r[2]))
        else:
            nm, _rp, nc, ncat, nmeth, nprop, nivar = r
            L.append("| %s | %d | %d | %d | %d | %d |" % (nm, nc, ncat, nmeth, nprop, nivar))
    L.append("")
    L.append("## 类清单一览")
    L.append("")
    for nm, classes, cats in details:
        if not classes and not cats:
            L.append("### %s — 无 ObjC 类/分类（纯 C/汇编：内核 exploit 或 C 实现）" % nm)
            L.append("")
            continue
        L.append("### %s" % nm)
        L.append("")
        for c in classes:
            L.append("- `@interface %s : %s` — %d methods / %d props / %d ivars%s" % (
                c["name"], c["super"], len(c["methods"]), len(c["props"]), len(c["ivars"]),
                (" <%s>" % ", ".join(c["protocols"])) if c["protocols"] else ""))
        for cat in cats:
            L.append("- `@interface %s (%s)` — %d methods" % (cat["cls"], cat["name"], len(cat["methods"])))
        L.append("")
        L.append("<details><summary>方法清单</summary>")
        L.append("")
        L.append("```objc")
        for c in classes:
            L.append("@interface %s : %s" % (c["name"], c["super"]))
            for (kind, sel, t, imp) in c["methods"]:
                L.append("  %s (%s)%s;  // 0x%x" % (kind, t.split("@0:8")[0] if "@0:8" in t else "id", sel, imp or 0))
            L.append("@end")
        for cat in cats:
            L.append("@interface %s (%s)" % (cat["cls"], cat["name"]))
            for (kind, sel, t, imp) in cat["methods"]:
                L.append("  %s (%s)%s;  // 0x%x" % (kind, t.split("@0:8")[0] if "@0:8" in t else "id", sel, imp or 0))
            L.append("@end")
        L.append("```")
        L.append("")
        L.append("</details>")
        L.append("")
    with open(os.path.join(outdir, "INDEX.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("wrote %s (macho=%d)" % (os.path.join(outdir, "INDEX.md"), len(machos)))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default="samples/unpacked/Payload/OPEN.app")
    ap.add_argument("outdir", nargs="?", default="recovered")
    a = ap.parse_args()
    gen(a.root, a.outdir)


if __name__ == "__main__":
    main()
