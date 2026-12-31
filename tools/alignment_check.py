#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""alignment_check.py — 对比 recovered/*.h（样本 class-dump）与 src/+include/ 的方法覆盖

第 6 轮修订（2026-12-31）:
  1. extract_selector() 改为「括号平衡剥离」+ label 抽取，修掉对含结构体 `{?=[29Q]QQQQII}`、
     block `@?`、`^{...}`、`r*` 等复杂类型编码的解析失败。
  2. 只统计 method list 里的方法（- / + 行）；@property 派生 getter/setter 另计，不进缺口
     （类 dump 会把 NSObject 协议的 description/hash/superclass 也列成属性，那不是对面自有方法）。
  3. parse_src() 按 `@implementation ... @end` 块切分，块内多行签名也能正确抽 selector；
     严格口径 = 同名类 `@implementation` 块内出现；宽松口径 = src/include 任意处出现。

用法:
  python3 tools/alignment_check.py            # 打印完整报告
  python3 tools/alignment_check.py --md       # 写 reports/src_alignment_round6.md
"""
import os
import re
import sys
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 第三方库前缀（样本内嵌的 AFNetworking / SwiftyJSON 等），统计时单列，不算「对面自有代码」缺口
THIRD_PARTY_PREFIX = ('AF', '_AF', 'PodsDummy', 'UIImage', 'UIButton', 'UIActivityIndicatorView',
                      'UIDevice', 'UIImageView', 'UIProgressView', 'UIRefreshControl', 'WKWebView',
                      'NSData(Encryption)')


def is_third_party(cls):
    if cls.startswith(THIRD_PARTY_PREFIX):
        return True
    if 'AFNetworking' in cls or '_AFNetworking' in cls:
        return True
    return False


def is_swift(cls):
    return cls.startswith('_TtC') or cls.startswith('_TtV') or cls.startswith('_TtCV')


def is_system_cat(cls):
    """样本把系统类的分类挂在 NSURLSession / NSURLConnection / UIDocumentPickerVC 上，
    这些是自家代码（ng_/nr_ 前缀），不算第三方。"""
    return False


# ---------------- 通用：括号平衡剥离 ----------------

def _strip_paren_groups(s):
    out = []
    depth = 0
    for ch in s:
        if ch == '(':
            depth += 1
            out.append(' ')
            continue
        if ch == ')':
            if depth > 0:
                depth -= 1
            out.append(' ')
            continue
        if depth == 0:
            out.append(ch)
    return ''.join(out)


def _skip_leading_return_type(sig):
    s = sig.lstrip()
    if not s.startswith('('):
        return s
    depth = 0
    i = 0
    while i < len(s):
        if s[i] == '(':
            depth += 1
        elif s[i] == ')':
            depth -= 1
            if depth == 0:
                return s[i + 1:]
        i += 1
    return ''


def extract_selector(sig):
    """从方法声明文本抽 selector（宽松、抗复杂类型）。"""
    if not sig:
        return None
    sig = sig.strip().rstrip('{;').strip()
    rest = _skip_leading_return_type(sig)
    flat = _strip_paren_groups(rest)
    labels = re.findall(r'([A-Za-z_]\w*)\s*:', flat)
    if labels:
        return ''.join(l + ':' for l in labels)
    m = re.match(r'^\s*([A-Za-z_]\w*)', rest)
    if m:
        return m.group(1)
    return None


# ---------------- recovered/*.h（class-dump 输出） ----------------

def parse_recovered(path):
    """解析 recovered/*.h → ({key: [selector...]}, {key: [property...]})"""
    out = {}
    props = {}
    cur = None
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        text = f.read()
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith('//'):
            continue
        m = re.match(r'@interface\s+(\w+)\s*(?:\((\w*)\))?', s)
        if m:
            cls, cat = m.group(1), m.group(2)
            if cat is not None:
                key = '%s(%s)' % (cls, cat)
            else:
                key = cls
            cur = key
            out.setdefault(cur, [])
            props.setdefault(cur, [])
            continue
        if s.startswith('@end'):
            cur = None
            continue
        if cur is None:
            continue
        if s.startswith('@property'):
            pm = re.search(r'([A-Za-z_]\w*)\s*;\s*$', s)
            if pm:
                props[cur].append(pm.group(1))
            continue
        if s.startswith(('-', '+')):
            sel = extract_selector(s[1:].strip())
            if sel:
                out[cur].append(sel)
    return out, props


# ---------------- src/ include/（我们的复刻实现） ----------------

def parse_src():
    """返回 (per_class_sels: {key: set}, all_sels: set, impls: set)"""
    per_class = {}
    all_sels = set()
    impls = set()
    files = []
    for base in ('src', 'include'):
        for root, _dirs, names in os.walk(os.path.join(ROOT, base)):
            for nm in names:
                if nm.endswith(('.m', '.mm', '.h')):
                    files.append(os.path.join(root, nm))

    blk_re = re.compile(r'@(implementation|interface)\s+(\w+)\s*(?:\((\w*)\))?(.*?)@end', re.S)
    meth_start = re.compile(r'(?m)^[ \t]*[-+]\s*\(')

    for f in files:
        with open(f, 'r', encoding='utf-8', errors='replace') as fh:
            text = fh.read()
        text = re.sub(r'//[^\n]*', '', text)
        text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
        for bm in blk_re.finditer(text):
            kind, cls, cat, body = bm.group(1), bm.group(2), bm.group(3), bm.group(4)
            key = '%s(%s)' % (cls, cat) if cat is not None else cls
            if kind == 'implementation':
                impls.add(key)
                per_class.setdefault(key, set())
            # @property 会由编译器自动合成 getter/setter，等价于实现了这两个方法
            # 属性名抽取：block 属性写法 `void (^tapBlock)(...)` 名字在 (^name) 里；
            # 普通属性（含泛型 `NSArray<NSString*>* items`）以 `name;` 结尾。
            for pm in re.finditer(r'@property[^;]*;', body):
                decl = pm.group(0)
                nm = None
                bm2 = re.search(r'\^\s*([A-Za-z_]\w*)\s*\)', decl)
                if bm2:
                    nm = bm2.group(1)
                else:
                    em = re.search(r'([A-Za-z_]\w*)\s*;', decl)
                    if em:
                        nm = em.group(1)
                if not nm:
                    continue
                pair = {nm, 'set' + nm[0].upper() + nm[1:] + ':'}
                all_sels |= pair
                per_class.setdefault(key, set()).update(pair)
            # 抽块内全部方法签名（支持多行）
            for mm in meth_start.finditer(body):
                start = mm.start()
                seg = body[start:start + 3000]
                cut = len(seg)
                for i, ch in enumerate(seg):
                    if ch in '{;':
                        cut = i
                        break
                sig = seg[:cut].strip().lstrip('+-').strip()
                sel = extract_selector(sig)
                if not sel:
                    continue
                all_sels.add(sel)
                if kind == 'implementation':
                    per_class.setdefault(key, set()).add(sel)
    return per_class, all_sels, impls


# ---------------- main ----------------

def main():
    rec = {}
    rec_props = {}
    src_names = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'recovered', '*.h'))):
        for k, v in parse_recovered(p)[0].items():
            rec.setdefault(k, []).extend(v)
            src_names.setdefault(k, os.path.basename(p))
        for k, v in parse_recovered(p)[1].items():
            rec_props.setdefault(k, []).extend(v)
    per_class, all_sels, impls = parse_src()

    def bucket(cls):
        if is_third_party(cls):
            return 'third_party'
        if is_swift(cls):
            return 'swift'
        return 'own'

    stats = {'own': [0, 0, 0], 'third_party': [0, 0, 0], 'swift': [0, 0, 0]}
    missing = {}
    for cls, ms in rec.items():
        b = bucket(cls)
        miss = []
        sels_for_cls = per_class.get(cls, set())
        for s in ms:
            stats[b][0] += 1
            if s in sels_for_cls:
                stats[b][1] += 1
            elif s in all_sels:
                stats[b][2] += 1
            if s not in sels_for_cls:
                miss.append(s)
        if miss:
            missing[cls] = sorted(set(miss))

    total = sum(v[0] for v in stats.values())
    covered_strict = sum(v[1] for v in stats.values())
    covered_loose = sum(v[1] + v[2] for v in stats.values())

    L = []
    L.append('# src 与样本（recovered/*.h）方法对齐报告（第 6 轮）')
    L.append('')
    L.append('- 生成工具: `tools/alignment_check.py`（解析 `tools/objc_dump.py` / `objc_index.py` 的产物）')
    L.append('- 口径: 严格 = 同名字类/分类 `@implementation` 块内出现该方法；宽松 = `src/+include` 任意处出现')
    L.append('- 只统计 method list 方法（`-`/`+`）；`@property` 派生 getter/setter 不计入（另表统计）')
    L.append('')
    L.append('## 总览')
    L.append('')
    L.append('| 桶 | 类/分类数 | 方法数 | 严格覆盖 | 宽松覆盖 | 严格缺口 |')
    L.append('|---|---:|---:|---:|---:|---:|')
    names = {'own': '对面自有代码', 'third_party': '样本内嵌第三方(AFNetworking 等)', 'swift': 'Swift 类(_TtC*, ObjC 不可复刻)'}
    for b in ('own', 'third_party', 'swift'):
        ncls = sum(1 for c in rec if bucket(c) == b)
        t, s, l = stats[b]
        L.append('| %s | %d | %d | %d | %d | %d |' % (names[b], ncls, t, s, s + l, t - s))
    L.append('| **合计** | **%d** | **%d** | **%d (%.1f%%)** | **%d (%.1f%%)** | **%d** |' % (
        len(rec), total, covered_strict, covered_strict * 100.0 / total if total else 0,
        covered_loose, covered_loose * 100.0 / total if total else 0, total - covered_strict))
    L.append('')
    L.append('- src 已实现类/分类（@implementation）: %d' % len(impls))
    L.append('- recovered 属性数（@property）: %d' % sum(len(v) for v in rec_props.values()))
    L.append('')
    L.append('## 已实现类（@implementation）')
    L.append('')
    L.append('```')
    for c in sorted(impls):
        L.append(c)
    L.append('```')
    L.append('')
    L.append('## 逐类覆盖（recovered → src）')
    L.append('')
    L.append('| 类/分类 | 桶 | 来源 .h | 方法数 | 严格覆盖 | 严格缺口 |')
    L.append('|---|---|---|---:|---:|---:|')
    for cls in sorted(rec, key=lambda c: (bucket(c), -len(rec[c]), c)):
        ms = set(rec[cls])
        have = sum(1 for s in ms if s in per_class.get(cls, set()))
        L.append('| `%s` | %s | %s | %d | %d | %d |' % (
            cls, bucket(cls), src_names.get(cls, ''), len(ms), have, len(ms) - have))
    L.append('')
    L.append('## 缺口（recovered 有、同名字类 src 无）')
    L.append('')
    for b in ('own', 'swift', 'third_party'):
        sub = [c for c in missing if bucket(c) == b]
        if not sub:
            continue
        L.append('### 桶：%s' % names[b])
        L.append('')
        for cls in sorted(sub, key=lambda k: (-len(missing[k]), k)):
            L.append('#### %s  (%d)' % (cls, len(missing[cls])))
            L.append('')
            for s in missing[cls]:
                L.append('- `%s`' % s)
            L.append('')

    out = '\n'.join(L)
    if '--md' in sys.argv:
        dst = os.path.join(ROOT, 'reports', 'src_alignment_round6.md')
        with open(dst, 'w', encoding='utf-8') as f:
            f.write(out + '\n')
        print('written', dst)
    print('total=%d strict=%d loose=%d missing=%d' % (total, covered_strict, covered_loose, total - covered_strict))
    print('own: total=%d strict=%d loose=%d missing=%d' % (
        stats['own'][0], stats['own'][1], stats['own'][1] + stats['own'][2],
        stats['own'][0] - stats['own'][1]))


if __name__ == '__main__':
    main()
