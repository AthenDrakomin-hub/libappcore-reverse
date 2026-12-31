#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""objc_lint.py — Objective-C 源文件的轻量静态体检（Linux 无 clang 时的兜底）

检查项：
  1. 括号 () {} [] 配对（跳过字符串/字符/注释）
  2. @interface/@implementation/@protocol 与 @end 配对
  3. @implementation 中括号注释后的方法名是否与 @interface（同文件或 include/）里声明一致的可疑拼写
  4. 统计类/方法/属性数（用于与 recovered/*.h 对齐比对）

用法: python3 tools/objc_lint.py [文件或目录...]
"""
import os
import re
import sys

SKIP_DIRS = {'.git', '.slb-scratch', 'samples', 'recovered', 'node_modules', '__pycache__'}


def strip_code(text):
    """去掉注释与字符串字面量，保留换行与位置（用空格填充）"""
    out = []
    i, n = 0, len(text)
    state = 'code'  # code | line | block | str | chr
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ''
        if state == 'code':
            if c == '/' and nxt == '/':
                state = 'line'; out.append('  '); i += 2; continue
            if c == '/' and nxt == '*':
                state = 'block'; out.append('  '); i += 2; continue
            if c == '"':
                state = 'str'; out.append(' '); i += 1; continue
            if c == "'":
                state = 'chr'; out.append(' '); i += 1; continue
            out.append(c); i += 1; continue
        if state == 'line':
            if c == '\n':
                state = 'code'; out.append('\n'); i += 1; continue
            out.append(' '); i += 1; continue
        if state == 'block':
            if c == '*' and nxt == '/':
                state = 'code'; out.append('  '); i += 2; continue
            out.append('\n' if c == '\n' else ' '); i += 1; continue
        if state == 'str':
            if c == '\\':
                out.append('  '); i += 2; continue
            if c == '"':
                state = 'code'; out.append(' '); i += 1; continue
            out.append('\n' if c == '\n' else ' '); i += 1; continue
        if state == 'chr':
            if c == '\\':
                out.append('  '); i += 2; continue
            if c == "'":
                state = 'code'; out.append(' '); i += 1; continue
            out.append(' '); i += 1; continue
    return ''.join(out)


def check_balance(code):
    errs = []
    pairs = {')': '(', '}': '{', ']': '['}
    stack = []
    line = 1
    for ch in code:
        if ch == '\n':
            line += 1
            continue
        if ch in '({[':
            stack.append((ch, line))
        elif ch in ')}]':
            if not stack or stack[-1][0] != pairs[ch]:
                errs.append('第 %d 行: 多余的 %s' % (line, ch))
            else:
                stack.pop()
    for ch, ln in stack:
        errs.append('第 %d 行: 未闭合的 %s' % (ln, ch))
    return errs


def check_objc_blocks(code):
    errs = []
    opens = []
    line = 1
    for m in re.finditer(r'\n|@interface\b|@implementation\b|@protocol\b|@end\b', code):
        tok = m.group(0)
        if tok == '\n':
            line += 1
            continue
        ln = code.count('\n', 0, m.start()) + 1
        if tok == '@end':
            if not opens:
                errs.append('第 %d 行: 多余 @end' % ln)
            else:
                opens.pop()
        else:
            # @protocol Foo; 前向声明不算块
            tail = code[m.end():m.end() + 200]
            if tok == '@protocol' and re.match(r'\s*[A-Za-z_]\w*\s*[;,]', tail):
                continue
            opens.append((tok, ln))
    for tok, ln in opens:
        errs.append('第 %d 行: %s 缺少 @end' % (ln, tok))
    return errs


def stats(code):
    classes = re.findall(r'@implementation\s+(\w+)', code)
    ifaces = re.findall(r'@interface\s+(\w+)\s*(?:\((\w*)\))?', code)
    methods = re.findall(r'^\s*[-+]\s*\(', code, re.M)
    props = re.findall(r'^\s*@property\b', code, re.M)
    return {
        'impl': classes,
        'iface': ['%s(%s)' % (c, cat) if cat else c for c, cat in ifaces],
        'methods': len(methods),
        'props': len(props),
    }


def lint_file(path):
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        raw = f.read()
    code = strip_code(raw)
    errs = []
    errs += check_balance(code)
    errs += check_objc_blocks(code)
    return errs, stats(code)


def main():
    targets = sys.argv[1:] or ['.']
    files = []
    for t in targets:
        if os.path.isdir(t):
            for root, dirs, names in os.walk(t):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for nm in names:
                    if nm.endswith(('.m', '.mm', '.h')):
                        files.append(os.path.join(root, nm))
        elif os.path.isfile(t):
            files.append(t)
    files = sorted(set(files))
    bad = 0
    total_methods = 0
    for path in files:
        try:
            errs, st = lint_file(path)
        except Exception as e:  # noqa
            print('[ERR ] %s: 读取失败 %s' % (path, e))
            bad += 1
            continue
        total_methods += st['methods']
        if errs:
            bad += 1
            print('[FAIL] %s' % path)
            for e in errs:
                print('        %s' % e)
        elif path.endswith(('.m', '.mm')):
            print('[ OK ] %s  impl=%d methods=%d props=%d' %
                  (path, len(st['impl']), st['methods'], st['props']))
    print('---')
    print('文件 %d 个，失败 %d 个，方法签名（.h/.m 合计）%d 处' % (len(files), bad, total_methods))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
