# 第 83 轮：GrantAlert.m showAlert / showActionSheet 调起块收口（GrantShowStyled）

- 日期：2026-12-31
- 目标文件：`src/alert/GrantAlert.m`（222 → 227 行；`git diff --stat`：23 insertions / 18 deletions）
- 新增测试：`tests/test_grantalert_show_styled.py`（100 断言，全绿）
- 基线 commit：`4b63e0c`（第 82 轮）
- 依赖：无新增（Objective-C / UIKit；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + g++ 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static GrantViewController* GrantShowStyled(Class cls, UIViewController* vc, NSString* title, NSString* message, UIAlertControllerStyle style, NSString* cancelButtonTitle, NSString* destructiveButtonTitle, NSArray* otherButtonTitles, void (^tapBlock)(UIAlertAction*, NSInteger))`（置于 `@interface GrantViewController ()` 的 `@end` 之后、`@implementation GrantViewController` 之前） |
| `+showAlertInViewController:...`（原行 130-138） | 9 行 `return [self showInViewController:vc ...]`（preferredStyle: Alert） | 2 行 `return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleAlert,` + 续行 |
| `+showActionSheetInViewController:...`（原行 148-156） | 同形 9 行（preferredStyle: ActionSheet） | 2 行 `return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleActionSheet,` + 续行 |

收口后剥注释全文件 `return [self showInViewController:vc` **2 → 0**、`preferredStyle:UIAlertControllerStyleAlert` **1 → 0**、`preferredStyle:UIAlertControllerStyleActionSheet` **1 → 0**、`popoverPresentationControllerBlock:nil` **2 → 1**；新增 `GrantShowStyled(` **3**（1 定义 + 2 调用）。

---

## 二、改动明细

### 2.1 新增 helper（行 29-48，类扩展 `@end` 之后、`@implementation GrantViewController` 之前）

```objc
// 第 83 轮：showAlertInViewController: / showActionSheetInViewController: 两处逐字同形的
// 9 行 [self showInViewController:...] 调起块（仅 preferredStyle 常量不同）
// → 收口为文件内 static 函数 GrantShowStyled（cls 传 self，保持类方法多态语义）。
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
```

> 签名返回类型用 `GrantViewController*` 而非 `instancetype`：`instancetype` 只能作 ObjC 方法返回类型，不能用于 C 函数。
> 第一参 `Class cls` 承接调用点的 `self`（类方法里 `self` 即类对象），`[cls showInViewController:...]` 与 `[self showInViewController:...]` 语义等价（含子类多态）；helper 体内不出现 `self`、不出现任何 style 常量。

### 2.2 调用点 1（`+showAlertInViewController:...`，行 149-150）

```objc
    return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleAlert,
                           cancelButtonTitle, destructiveButtonTitle, otherButtonTitles, tapBlock);
}
```

### 2.3 调用点 2（`+showActionSheetInViewController:...`，行 160-161）

```objc
    return GrantShowStyled(self, vc, title, message, UIAlertControllerStyleActionSheet,
                           cancelButtonTitle, destructiveButtonTitle, otherButtonTitles, tapBlock);
}
```

### 2.4 计数对照（剥注释后）

| 计数键 | 基线 `4b63e0c` | 当前 |
|---|---|---|
| `return [self showInViewController:vc` | 2 | 0 |
| `withTitle:title` | 2 | 1 |
| `message:message` | 3 | 2 |
| `preferredStyle:UIAlertControllerStyleAlert` | 1 | 0 |
| `preferredStyle:UIAlertControllerStyleActionSheet` | 1 | 0 |
| `popoverPresentationControllerBlock:nil` | 2 | 1 |
| `tapBlock:tapBlock];` | 3 | 2 |
| `GrantShowStyled(` | 0 | 3（1 定义 + 2 调用） |
| `[cls showInViewController:vc` | 0 | 1 |
| `return GrantShowStyled(self` | 0 | 2 |
| `withTitle:(NSString*)title` | 3 | 3 |
| `UIAlertControllerStyleAlert` | 2 | 2 |
| `UIAlertControllerStyleActionSheet` | 2 | 2 |
| `+ (instancetype)showAlertInViewController:` | 1 | 1 |
| `+ (instancetype)showActionSheetInViewController:` | 1 | 1 |
| `+ (instancetype)showInViewController:` | 1 | 1 |
| 文件行数 | 222 | 227 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：当前文件删掉 helper 段（3 行注释 + 函数 + 尾空行），再把两处 2 行调用（首行缩进 4 / 续行缩进 27）换回基线旧 9 行块后，**与基线 `4b63e0c` 全文逐字相等**（`rebuilt == base`）。说明除该 helper 与两处调用点外零改动。
2. **参数透传一致**：旧块 9 个实参（`vc` / `title` / `message` / style 常量 / `cancelButtonTitle` / `destructiveButtonTitle` / `otherButtonTitles` / `nil` / `tapBlock`）与 helper 签名 9 参一一对应、顺序不变；`popoverPresentationControllerBlock` 仍恒为 `nil`。
3. **类方法多态一致**：`self` → `cls` 传参后在 helper 内发 `[cls showInViewController:...]`，接收者与原 `[self showInViewController:...]` 完全相同。
4. **调用时机一致**：两处都在 `showAlertInViewController:` / `showActionSheetInViewController:` 方法体的唯一一条 `return` 语句位置，无分支。

---

## 四、测试覆盖（`tests/test_grantalert_show_styled.py`，100 断言）

1. helper 形态：定义唯一；签名 9 参逐项（`Class cls` / `UIViewController* vc` / `NSString* title` / `NSString* message` / `UIAlertControllerStyle style` / `NSString* cancelButtonTitle` / `NSString* destructiveButtonTitle` / `NSArray* otherButtonTitles` / `void (^tapBlock)(UIAlertAction*, NSInteger)`）；签名逗号数 9（8 个参数分隔 + block 类型内 1 个）；体内 9 行逐行 == 期望；恰 1 个 `return `；无 `if (` / `for (`；含 `[cls showInViewController:vc` 与 `popoverPresentationControllerBlock:nil`；以 `style` 变量作 preferredStyle；体内无 style 常量、无 `self`。
2. 位置序：`@interface GrantViewController ()` < helper < `@implementation GrantViewController` < `+showInViewController:` < `+showAlertInViewController:` < `+showActionSheetInViewController:`；类扩展 `@end` 在 helper 之前。
3. 两调用点：方法体各剩 2 行（首行 + 续行）且内容 == 期望；行级锚定（首行缩进 4、续行缩进 27）；旧 9 行关键字清零；无 `showInViewController:vc` 消息发送残留；两处各带自己的 style 常量。
4. 16 项计数：基线与当前双对拍（见 2.4 表）。
5. 文本重建等价：删 helper 段 + 两处调用换回基线旧 9 行 → `rebuilt == base`。
6. git 基线对拍 + 行数：固定 `BASE_COMMIT = "4b63e0c"`（不用 HEAD）；基线无 `GrantShowStyled`、行数 222 / 当前 227。
7. Linux g++ 探针：抽 helper 原文做 ObjC→C++ 机械映射（`Class`→`C*` / `UIViewController*`→`VC*` / `NSString*`→`const char*` / `UIAlertControllerStyle`→`int` / `NSArray*`→`int` / block 类型→`void (*)(int, int)` / 消息发送→方法调用 `cls->showInViewController(...)`），`g++ -std=c++11 -O0` 真编译真跑，覆盖：alert style=0 与 actionSheet style=1 的透传、返回值 == `cls`、`calls` 计数、title/message/cancel/destr/others 五项实参、`tapBlock` 指针透传后调用（`4*100+2=402`）、`nullptr` tapBlock 传 `nullptr`、第三次调用后字段被覆盖且 `calls==3`；探针以 `grantalert_show_styled_probe OK` 收尾。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_grantalert_show_styled.py
# → [test_grantalert_show_styled] checks=100 fails=0

git diff 4b63e0c -- src/alert/GrantAlert.m
# → 23 insertions(+), 18 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（45 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout 4b63e0c -- src/alert/GrantAlert.m PROTOCOL.md
rm -f tests/test_grantalert_show_styled.py reports/round83_grantalert_show_styled.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `+controllerWithTitle:message:preferredStyle:cancelButtonTitle:destructiveButtonTitle:otherButtonTitles:popoverPresentationControllerBlock:tapBlock:`（GrantConfig 填装 8 字段 + 转调 `controllerWithConfig:`）。
- `+controllerWithConfig:`（`UIAlertControllerStyle st = config.preferredStyle == 0 ? ...` 映射、cancel / destructive 两个 `UIAlertAction` 构造、`otherButtonTitles` 遍历 + `myIdx` 绑定）。
- `+showInViewController:...`（`alertRootVC` 初始化 / `orientations` 赋值 / `UIWindow` 建窗 + `windowLevel = UIWindowLevelAlert + 1` + `makeKeyAndVisible` + `presentViewController:animated:completion:`）。
- `present:` / `viewDidLoad` / `viewWillAppear:` / `viewWillDisappear:` / `viewDidDisappear:` / `dismissViewControllerAnimated:completion:` / `visible` / `cancelButtonIndex` / `firstOtherButtonIndex` / `destructiveButtonIndex` / `alertConfig` getter + setter。
- `GrantConfig -init`、`GrantRootViewController -supportedInterfaceOrientations`、`-dealloc`。
- 头文件 `include/alert/GrantAlert.h` 未改（两个公开类方法签名不变）。

**风险**：无协议层改动；两个公开类方法的实参透传与 `nil` popover 逐项不变，对外 UI 呈现行为不变。
