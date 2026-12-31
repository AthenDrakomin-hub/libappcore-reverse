#!/usr/bin/env python3
"""test_grantalert_show_styled.py — 第 83 轮：GrantAlert.m 两处 showInViewController 调起块收口对拍

第 83 轮把 src/alert/GrantAlert.m 里
+ (instancetype)showAlertInViewController:...（原行 130-138）
与
+ (instancetype)showActionSheetInViewController:...（原行 148-156）
两处逐字同形的 9 行 `return [self showInViewController:vc ...]` 调起块
（唯一差异是 preferredStyle 常量：UIAlertControllerStyleAlert / ActionSheet）

     return [self showInViewController:vc
                             withTitle:title
                               message:message
                        preferredStyle:UIAlertControllerStyleAlert
                     cancelButtonTitle:cancelButtonTitle
                destructiveButtonTitle:destructiveButtonTitle
                     otherButtonTitles:otherButtonTitles
     popoverPresentationControllerBlock:nil
                              tapBlock:tapBlock];

收口为文件内 static 函数（置于 @interface GrantViewController () 的 @end 之后、
@implementation GrantViewController 之前）：

    static GrantViewController* GrantShowStyled(Class cls, UIViewController* vc, NSString* title,
                                                NSString* message, UIAlertControllerStyle style,
                                                NSString* cancelButtonTitle, NSString* destructiveButtonTitle,
                                                NSArray* otherButtonTitles,
                                                void (^tapBlock)(UIAlertAction*, NSInteger)) {
        return [cls showInViewController:vc
                               withTitle:title
                                 message:message
                          preferredStyle:style
                       cancelButtonTitle:cancelButtonTitle
                  destructiveButtonTitle:destructiveButtonTitle
                       otherButtonTitles:otherButtonTitles
       popoverPresentationControllerBlock:nil
                                tapBlock:tapBlock];
    }

cls 传 self：在类方法里 self 就是类对象，`[cls showInViewController:...]` 与
`[self showInViewController:...]` 语义等价（含子类多态）。

两处调用点改为：
    return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleAlert,
                           cancelButtonTitle, destructiveButtonTitle, otherButtonTitles, tapBlock);
（另一处 ActionSheet 同理）

做七件事：
  1. helper 形态断言（签名 9 参 / 体内 9 行逐行一致 / 恰 1 个 return / 无 if）
  2. 位置序：@interface GrantViewController () < helper < @implementation GrantViewController
     < +showInViewController: < +showAlertInViewController: < +showActionSheetInViewController:
  3. 两处调用点：行级锚定（缩进 4 + 续行 27）、旧 9 行清零、两处 style 常量保留、
     方法体只剩 3 行
  4. 计数对拍（剥注释，基线与当前双对拍）
  5. 文本重建等价（删 helper 段 + 两处调用换回原 9 行后 == 基线全文）
  6. git 基线 4b63e0c（第 82 轮）对拍 + 行数 222 → 227
  7. Linux g++ 探针：抽 helper 原文做 ObjC→C++ 机械映射，真编译真跑，覆盖
     alert / actionSheet 两种 style、参数逐项透传、返回值 == cls、popover 恒为 nullptr、
     tapBlock 透传后可调用、两次调用互不干扰

该文件依赖 UIKit / Objective-C 运行时，Linux 无 ObjC 前端（cc1obj 缺失），
故主体走源码静态对拍 + 文本重建等价 + 片段探针模式。

运行: python3 tests/test_grantalert_show_styled.py
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src/alert/GrantAlert.m"
SCRATCH = ROOT / ".slb-scratch"
BASE_COMMIT = "4b63e0c"  # 第 82 轮 commit（固定 hash，避免本轮提交后 HEAD 漂移）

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


SIG_HELPER = "static GrantViewController* GrantShowStyled("
SIG_ALERT = "+ (instancetype)showAlertInViewController:"
SIG_SHEET = "+ (instancetype)showActionSheetInViewController:"
SIG_SHOW = "+ (instancetype)showInViewController:"

HELPER_SIG_TAIL = ("static GrantViewController* GrantShowStyled(Class cls, UIViewController* vc, NSString* title,")

HELPER_LINES = [
    "return [cls showInViewController:vc",
    "withTitle:title",
    "message:message",
    "preferredStyle:style",
    "cancelButtonTitle:cancelButtonTitle",
    "destructiveButtonTitle:destructiveButtonTitle",
    "otherButtonTitles:otherButtonTitles",
    "popoverPresentationControllerBlock:nil",
    "tapBlock:tapBlock];",
]

CALL_L1_ALERT = "    return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleAlert,"
CALL_L1_SHEET = "    return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleActionSheet,"
CALL_L2 = "                           cancelButtonTitle, destructiveButtonTitle, otherButtonTitles, tapBlock);"

# (计数键, 基线期望, 当前期望) —— 剥注释后
COUNTS = [
    ("return [self showInViewController:vc", 2, 0),
    ("withTitle:title", 2, 1),
    ("message:message", 3, 2),
    ("preferredStyle:UIAlertControllerStyleAlert", 1, 0),
    ("preferredStyle:UIAlertControllerStyleActionSheet", 1, 0),
    ("popoverPresentationControllerBlock:nil", 2, 1),
    ("tapBlock:tapBlock];", 3, 2),
    ("GrantShowStyled(", 0, 3),
    ("[cls showInViewController:vc", 0, 1),
    ("withTitle:(NSString*)title", 3, 3),
    ("UIAlertControllerStyleAlert", 2, 2),
    ("UIAlertControllerStyleActionSheet", 2, 2),
    ("return GrantShowStyled(self", 0, 2),
    ("+ (instancetype)showAlertInViewController:", 1, 1),
    ("+ (instancetype)showActionSheetInViewController:", 1, 1),
    ("+ (instancetype)showInViewController:", 1, 1),
]


def old_block_of(base, style_const):
    """从基线文件抓 9 行旧块（含尾换行），按 preferredStyle 常量唯一定位。"""
    lines = base.splitlines(keepends=True)
    for i, l in enumerate(lines):
        if "return [self showInViewController:vc" in l and style_const in lines[i + 3]:
            return "".join(lines[i:i + 9])
    return None


def build_probe(helper_src):
    """把 helper 原文机械映射成 C++：
       Class cls -> C* cls；UIViewController* -> VC*；
       NSString* -> const char*；UIAlertControllerStyle -> int；NSArray* -> int；
       block 类型 -> 函数指针；ObjC 消息发送 -> 方法调用（参数顺序不变）。"""
    out = []
    for raw in helper_src.splitlines():
        s = raw.strip()
        if s.startswith("static GrantViewController* GrantShowStyled("):
            out.append("static C* GrantShowStyled(C* cls, VC* vc, const char* title,")
        elif s.startswith("NSString* message, UIAlertControllerStyle style,"):
            out.append("                                            const char* message, int style,")
        elif s.startswith("NSString* cancelButtonTitle, NSString* destructiveButtonTitle,"):
            out.append("                                            const char* cancelButtonTitle, const char* destructiveButtonTitle,")
        elif s.startswith("NSArray* otherButtonTitles,"):
            out.append("                                            int otherButtonTitles,")
        elif s.startswith("void (^tapBlock)(UIAlertAction*, NSInteger)) {"):
            out.append("                                            void (*tapBlock)(int, int)) {")
        elif s.startswith("return [cls showInViewController:vc"):
            out.append("    return cls->showInViewController(vc,")
        elif s == "withTitle:title":
            out.append("        title,")
        elif s == "message:message":
            out.append("        message,")
        elif s == "preferredStyle:style":
            out.append("        style,")
        elif s == "cancelButtonTitle:cancelButtonTitle":
            out.append("        cancelButtonTitle,")
        elif s == "destructiveButtonTitle:destructiveButtonTitle":
            out.append("        destructiveButtonTitle,")
        elif s == "otherButtonTitles:otherButtonTitles":
            out.append("        otherButtonTitles,")
        elif s == "popoverPresentationControllerBlock:nil":
            out.append("        nullptr,")
        elif s == "tapBlock:tapBlock];":
            out.append("        tapBlock);")
        elif s == "}":
            out.append("}")
        else:
            out.append("/* UNMAPPED: " + s + " */")
    body = "\n".join(out)
    return r'''#include <cstdio>
#include <cstring>

struct VC { int id; };

struct C {
    const char* title;
    const char* message;
    int style;
    const char* cancel;
    const char* destr;
    int others;
    void (*tap)(int, int);
    int calls;
    C() : title(0), message(0), style(-1), cancel(0), destr(0), others(-1), tap(0), calls(0) {}
    C* showInViewController(VC* vc, const char* t, const char* m, int st,
                            const char* c, const char* d, int o, void* popover, void (*tb)(int, int)) {
        calls++;
        title = t; message = m; style = st; cancel = c; destr = d; others = o; tap = tb;
        return this;
    }
};

''' + body + r'''

static int tapHits = 0;
static void tapCB(int a, int b) { tapHits = a * 100 + b; }

int main() {
    int ok = 1;
    C* cls = new C();
    VC* vc = new VC();
    void (*tb)(int, int) = tapCB;

    C* r1 = GrantShowStyled(cls, vc, "T1", "M1", 0, "C1", "D1", 7, tb);
    if (r1 != cls) { ok = 0; printf("FAIL alert return != cls\n"); }
    if (cls->calls != 1) { ok = 0; printf("FAIL alert calls=%d\n", cls->calls); }
    if (cls->style != 0) { ok = 0; printf("FAIL alert style=%d\n", cls->style); }
    if (std::strcmp(cls->title, "T1") || std::strcmp(cls->message, "M1")) { ok = 0; printf("FAIL alert title/message\n"); }
    if (std::strcmp(cls->cancel, "C1") || std::strcmp(cls->destr, "D1")) { ok = 0; printf("FAIL alert cancel/destr\n"); }
    if (cls->others != 7) { ok = 0; printf("FAIL alert others=%d\n", cls->others); }
    if (cls->tap != tb) { ok = 0; printf("FAIL alert tapBlock not passed through\n"); }

    C* r2 = GrantShowStyled(cls, vc, "T2", "M2", 1, "C2", "D2", 3, nullptr);
    if (r2 != cls) { ok = 0; printf("FAIL sheet return != cls\n"); }
    if (cls->calls != 2) { ok = 0; printf("FAIL sheet calls=%d\n", cls->calls); }
    if (cls->style != 1) { ok = 0; printf("FAIL sheet style=%d\n", cls->style); }
    if (std::strcmp(cls->title, "T2") || cls->others != 3) { ok = 0; printf("FAIL sheet params overwritten\n"); }
    if (cls->tap != nullptr) { ok = 0; printf("FAIL sheet tapBlock != nullptr\n"); }

    r1 = GrantShowStyled(cls, vc, "T3", "M3", 0, "C3", "D3", 1, tb);
    if (r1 != cls || cls->calls != 3 || cls->style != 0) { ok = 0; printf("FAIL third call\n"); }
    if (cls->tap == nullptr) { ok = 0; printf("FAIL third call tapBlock lost\n"); }
    cls->tap(4, 2);
    if (tapHits != 402) { ok = 0; printf("FAIL tapBlock call hits=%d\n", tapHits); }

    if (ok) printf("grantalert_show_styled_probe OK\n");
    return ok ? 0 : 1;
}
'''


def main():
    src = SRC.read_text(encoding="utf-8", errors="replace")
    base = git_file("src/alert/GrantAlert.m")
    ssrc = strip_comments(src)
    sbase = strip_comments(base) if base else ""

    # ---- 1. helper 形态 ----
    h = func_full(src, SIG_HELPER)
    check(h is not None, "找不到 GrantShowStyled 定义")
    check(ssrc.count(SIG_HELPER) == 1,
          f"GrantShowStyled 定义应恰 1 处，实际 {ssrc.count(SIG_HELPER)}")
    if h:
        hb = body_of(src, SIG_HELPER)
        check(norm_lines(hb) == HELPER_LINES,
              f"helper 体内行不符:\n  {norm_lines(hb)}\n  {HELPER_LINES}")
        check(h.split("{", 1)[0].strip().endswith("void (^tapBlock)(UIAlertAction*, NSInteger))"),
              "helper 签名应以 tapBlock 块参数收尾")
        check(HELPER_SIG_TAIL in h, "helper 签名首行应为 static GrantViewController* GrantShowStyled(Class cls, ...")
        sig = h.split("{", 1)[0]
        for p in ("Class cls", "UIViewController* vc", "NSString* title", "NSString* message",
                  "UIAlertControllerStyle style", "NSString* cancelButtonTitle",
                  "NSString* destructiveButtonTitle", "NSArray* otherButtonTitles",
                  "void (^tapBlock)(UIAlertAction*, NSInteger)"):
            check(p in sig, f"helper 签名缺参数: {p}")
        # 顶层逗号 8 个（第 9 个在 tapBlock 的类型参数表里）
        check(sig.count(",") == 9,
              f"helper 签名逗号数应 9（8 个参数分隔 + 1 个 void (^)(UIAlertAction*, NSInteger) 内），实际 {sig.count(',')}")
        check(hb.count("return ") == 1, f"helper 体内应恰 1 个 return，实际 {hb.count('return ')}")
        check("if (" not in hb and "for (" not in hb, "helper 体内不应有 if / for")
        check("[cls showInViewController:vc" in hb, "helper 应调用 [cls showInViewController:vc ...]（cls 而非 self）")
        check("popoverPresentationControllerBlock:nil" in hb, "helper 应保留 popoverPresentationControllerBlock:nil")
        check("preferredStyle:style" in hb, "helper 应以变量 style 作 preferredStyle（不硬编码常量）")
        check("UIAlertControllerStyleAlert" not in hb and "UIAlertControllerStyleActionSheet" not in hb,
              "helper 体内不应出现任何 style 常量")
        check("self" not in hb, "helper 体内不应出现 self（改由 cls 参数承载）")

    # ---- 2. 位置序 ----
    i_ext = src.find("@interface GrantViewController ()")
    i_helper = src.find(SIG_HELPER)
    i_impl = src.find("@implementation GrantViewController")
    i_alert = src.find(SIG_ALERT)
    i_sheet = src.find(SIG_SHEET)
    i_show = src.find(SIG_SHOW)
    check(0 <= i_ext < i_helper < i_impl < i_show < i_alert < i_sheet,
          "位置序应为 @interface GrantViewController () < helper < @implementation "
          f"< +showInViewController: < +showAlertInViewController: < +showActionSheetInViewController: "
          f"({i_ext}/{i_helper}/{i_impl}/{i_show}/{i_alert}/{i_sheet})")
    # helper 紧贴在类扩展 @end 之后（中间只有空行与注释）
    ext_end = src.find("@end", i_ext)
    check(0 <= ext_end < i_helper, "类扩展 @end 应在 helper 之前")

    # ---- 3. 两处调用点 ----
    for sig, style_const, call_l1 in (
            (SIG_ALERT, "UIAlertControllerStyleAlert", CALL_L1_ALERT),
            (SIG_SHEET, "UIAlertControllerStyleActionSheet", CALL_L1_SHEET)):
        mb = body_of(src, sig)
        check(mb is not None, f"找不到方法 {sig}")
        if mb is None:
            continue
        ml = norm_lines(mb)
        check(len(ml) == 2, f"{sig} 方法体应只剩 2 行（return 首行 + 续行），实际 {len(ml)}: {ml}")
        check(ml[0] == call_l1.strip(), f"{sig} 首行调用不符: {ml[0]!r}")
        check(ml[1] == CALL_L2.strip(), f"{sig} 续行不符: {ml[1]!r}")
        check(style_const in mb, f"{sig} 应传 {style_const}")
        check(("    " + call_l1.strip() + "\n" + CALL_L2 + "\n") in src,
              f"{sig} 调用点为行级锚定（首行缩进 4 / 续行缩进 27）不符")
        # 旧 9 行清零
        for old in HELPER_LINES:
            check(old not in mb, f"{sig} 旧块残留: {old}")
        check("showInViewController:vc" not in mb, f"{sig} 仍含 showInViewController:vc 消息发送")

    # ---- 4. 计数对拍 ----
    for key, b_exp, c_exp in COUNTS:
        if base is not None:
            check(sbase.count(key) == b_exp,
                  f"基线计数不符 {key!r}: 期望 {b_exp}，实际 {sbase.count(key)}")
        check(ssrc.count(key) == c_exp,
              f"当前计数不符 {key!r}: 期望 {c_exp}，实际 {ssrc.count(key)}")

    # ---- 5. 文本重建等价 ----
    if base is not None and h is not None:
        hdr_start = src.find("// 第 83 轮：showAlertInViewController:")
        hdr_end = src.find("\n\n", i_helper)
        check(hdr_start >= 0, "找不到 helper 头部注释块")
        if hdr_start >= 0 and hdr_end > 0:
            rebuilt = src[:hdr_start] + src[hdr_end + 2:]
            check(rebuilt.count(SIG_HELPER) == 0, "重建后仍含 helper 定义")
            old_alert = old_block_of(base, "UIAlertControllerStyleAlert")
            old_sheet = old_block_of(base, "UIAlertControllerStyleActionSheet")
            check(old_alert is not None and old_sheet is not None, "基线里找不到两处旧 9 行块")
            if old_alert and old_sheet:
                call_alert = "    " + CALL_L1_ALERT.strip() + "\n" + CALL_L2 + "\n"
                call_sheet = "    " + CALL_L1_SHEET.strip() + "\n" + CALL_L2 + "\n"
                check(rebuilt.count(call_alert) == 1, "重建时未找到 alert 调用点")
                check(rebuilt.count(call_sheet) == 1, "重建时未找到 actionSheet 调用点")
                rebuilt = rebuilt.replace(call_alert, old_alert, 1)
                rebuilt = rebuilt.replace(call_sheet, old_sheet, 1)
                check(rebuilt == base, "文本重建后与基线全文不相等（除 helper 与两处调用点外有改动）")

    # ---- 6. git 基线 / 行数 ----
    if base is not None:
        check(base.count(SIG_HELPER) == 0, "基线不应已有 GrantShowStyled")
        check(len(base.splitlines()) == 222, f"基线行数应 222，实际 {len(base.splitlines())}")
    check(len(src.splitlines()) == 227, f"当前行数应 227，实际 {len(src.splitlines())}")

    # ---- 7. g++ 探针 ----
    if h:
        SCRATCH.mkdir(exist_ok=True)
        probe_cpp = SCRATCH / "grantalert_show_styled_probe.cpp"
        probe_bin = SCRATCH / "grantalert_show_styled_probe"
        probe_src = build_probe(h)
        check("UNMAPPED" not in probe_src, "探针映射存在未覆盖行（UNMAPPED）")
        probe_cpp.write_text(probe_src, encoding="utf-8")
        r = subprocess.run(["g++", "-std=c++11", "-O0", "-o", str(probe_bin), str(probe_cpp)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"g++ 探针编译失败: {r.stderr[:400]}")
        if r.returncode == 0:
            rr = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            check(rr.returncode == 0 and "grantalert_show_styled_probe OK" in rr.stdout,
                  f"探针运行失败: rc={rr.returncode} out={rr.stdout[:200]} err={rr.stderr[:200]}")

    print(f"[test_grantalert_show_styled] checks={checks} fails={len(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
