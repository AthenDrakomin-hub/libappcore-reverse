# 第 79 轮：NetGuard.m hook 工具收口（NGReplaceMethod）

- 日期：2026-12-31
- 目标文件：`src/sample/NetGuard.m`（589 → 589 行；`git diff --stat`：9 insertions / 9 deletions）
- 新增测试：`tests/test_netguard_replace_method.py`（68 断言，全绿，含 g++ 片段探针真编译真跑）
- 基线 commit：`597a927`（第 78 轮）
- 依赖：无新增（Objective-C / objc runtime；Linux 无 ObjC 前端 → 源码静态对拍 + 文本重建等价 + git 基线对拍 + 片段探针）

---

## 一、结论先行

| 位置 | 收口前 | 收口后 |
|---|---|---|
| 新增 helper | — | `static IMP NGReplaceMethod(Class cls, SEL orig, SEL ng)`（`// ---- hook 工具` 段首，两个 wrapper 之前；体内 7 行） |
| `NGReplaceInstance` | 体内 6 行（`class_getInstanceMethod(cls, …)` ×2 / `if (!mOrig \|\| !mNg) return NULL;` / `IMP origImp = …` / `const char* types = …` / `class_replaceMethod(cls, …)` / `return origImp;`） | 体内 1 行：`return NGReplaceMethod(cls, orig, ng);` |
| `NGReplaceClass` | 体内 `Class meta = object_getClass(cls);` + 同样的 6 行（面向 `meta`） | 体内 2 行：`Class meta = object_getClass(cls);` + `return NGReplaceMethod(meta, orig, ng);` |

收口后剥注释全文件 `class_getInstanceMethod(` **4 → 2**、`method_getImplementation(` **4 → 2**、`method_getTypeEncoding(` **2 → 1**、`if (!mOrig || !mNg) return NULL;` **2 → 1**、`IMP origImp` **2 → 1**、`return origImp;` **2 → 1**、`class_replaceMethod(` **5 → 4**；新增 `NGReplaceMethod(` **3**（1 定义 + 2 调用）。

---

## 二、改动明细

### 2.1 新增 helper（行 48-59，`// ---- hook 工具` 段首）

```objc
// ---- hook 工具 -------------------------------------------------------------
// 第 79 轮：NGReplaceInstance / NGReplaceClass 两处逐字同形的 6 行（仅 cls / meta 实参不同）
// → NGReplaceMethod(cls, orig, ng)；实例方法与类方法各自先定 cls / meta 再转调
static IMP NGReplaceMethod(Class cls, SEL orig, SEL ng) {
    Method mOrig = class_getInstanceMethod(cls, orig);
    Method mNg   = class_getInstanceMethod(cls, ng);
    if (!mOrig || !mNg) return NULL;
    IMP origImp = method_getImplementation(mOrig);
    const char* types = method_getTypeEncoding(mOrig);
    class_replaceMethod(cls, orig, method_getImplementation(mNg), types);
    return origImp;
}
```

- 语义逐项不变：两次 `class_getInstanceMethod` 查找（orig / ng）、任一缺失即 `return NULL`、取 orig 原 IMP 与 typeEncoding、以 ng 的 IMP 替换 orig SEL 且沿用 orig 的 typeEncoding、返回 orig 原 IMP。

### 2.2 两个 wrapper（行 61-69）

```objc
// 把 cls 的 orig 方法替换成 ng 的 IMP，返回 orig 原 IMP（失败返回 NULL）
static IMP NGReplaceInstance(Class cls, SEL orig, SEL ng) {
    return NGReplaceMethod(cls, orig, ng);
}

static IMP NGReplaceClass(Class cls, SEL orig, SEL ng) {
    Class meta = object_getClass(cls);
    return NGReplaceMethod(meta, orig, ng);
}
```

- 实例路径：`cls` 原样传入；类方法路径：先 `object_getClass(cls)` 取 meta，再面向 `meta` 转调（`object_getClass(` 计数 3 不变）。

### 2.3 计数对照（剥注释后）

| 计数键 | 基线 `597a927` | 当前 |
|---|---|---|
| `NGReplaceInstance(` | 21 | 21（20 调用 + 1 定义） |
| `NGReplaceClass(` | 7 | 7（6 调用 + 1 定义） |
| `NGReplaceMethod(` | 0 | 3（1 定义 + 2 调用） |
| `class_replaceMethod(` | 5 | 4（helper 内 1 + 卸载宏 2 + 后台会话还原 1） |
| `method_getImplementation(` | 4 | 2 |
| `method_getTypeEncoding(` | 2 | 1 |
| `object_getClass(` | 3 | 3 |
| `if (!mOrig \|\| !mNg) return NULL;` | 2 | 1 |
| `class_getInstanceMethod(` | 4 | 2 |
| `IMP origImp` | 2 | 1 |
| `return origImp;` | 2 | 1 |
| `return NGReplaceMethod(` | 0 | 2 |
| `Class meta = object_getClass(cls);` | 2 | 2（helper 组 1 + `install` 内 1） |
| 文件行数 | 589 | 589 |

---

## 三、行为等价性

1. **文本重建等价（最强证据）**：取当前文件 `// ---- hook 工具` 到 `// ---- 改写 / 记录 的统一入口` 一段，整段换回基线同名段后，**全文件与基线 `597a927` 逐字相等**（`rebuilt == base`）。说明除该 helper 与两个 wrapper 外零改动。
2. **函数体参数化等价**：基线 `NGReplaceInstance` 体把 `cls,` → `{T},`、基线 `NGReplaceClass` 体去掉 `Class meta = object_getClass(cls);` 首行后把 `meta,` → `{T},`，两者逐行相等；当前 helper 体按 `cls,` → `{T},` 参数化后与二者逐行一致。证明六行逻辑逐字搬运、仅实参归一。
3. **调用点未动**：`NGReplaceInstance` 20 处、`NGReplaceClass` 6 处调用全部保留；卸载宏两式（`class_replaceMethod(cls_, …)` 与 `class_replaceMethod(object_getClass(cls_), …)`）与 `install` 内 `bgCls` 还原点原样。
4. **g++ 探针**（`.slb-scratch/netguard_replace_method_probe.cpp`）：抽三函数原文 + 最小 objc runtime stub（`Class` / `SEL` / `IMP` / `Method` / `class_getInstanceMethod` / `method_getImplementation` / `method_getTypeEncoding` / `class_replaceMethod` / `object_getClass`，记录实参）真编译真跑，验证：
   - 实例路径：`class_getInstanceMethod` 收到 `cls`（2 次）、`class_replaceMethod` 收到 `cls` + 原 SEL + ng IMP + orig typeEncoding、返回 orig IMP、不调 `object_getClass`；
   - 类方法路径：`object_getClass` 收到 `cls` 返回 meta、两次查找与替换都用 `meta`；
   - `mOrig` 缺失 → 返回 `NULL` 且不调 `class_replaceMethod`；
   - `mNg` 缺失 → 返回 `NULL` 且不调 `class_replaceMethod`；
   - 探针以 `netguard_replace_method_probe OK` 收尾。

---

## 四、测试覆盖（`tests/test_netguard_replace_method.py`，68 断言）

1. helper 形态：签名唯一、体内 7 行逐行 == 期望、无 `meta`、不引用两 wrapper、`class_replaceMethod(` 恰 1、`class_getInstanceMethod(` 恰 2、`return ` 恰 2。
2. `NGReplaceInstance` / `NGReplaceClass` 形态：定义各 1 处；体分别为 1 行转调与 2 行（meta 计算 + 面向 meta 转调）；旧 6 行关键字（`class_getInstanceMethod` / `method_getImplementation(` / `method_getTypeEncoding(` / `class_replaceMethod`）在体内清零。
3. 13 项计数：基线与当前双对拍（见 2.3 表）+ 定义唯一 + 卸载宏两式 / `bgCls` 还原点 / 21 与 7 调用点保留。
4. 位置序：`// ---- hook 工具` < `NGReplaceMethod` < `NGReplaceInstance` < `NGReplaceClass` < `// ---- 改写 / 记录 的统一入口` < `NGRewrite`。
5. 文本重建等价：hook 工具段还原后 == 基线全文；两 wrapper 体参数化后 == helper 体；基线 / 当前行数均 589。
6. git 基线对拍：固定 `BASE_COMMIT = "597a927"`（不用 HEAD，避免提交本轮后断言漂移）。
7. g++ 探针真编译真跑（`g++ -std=c++11 -O0`），四个分支全过。

---

## 五、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_netguard_replace_method.py
# → [test_netguard_replace_method] checks=68 fails=0

git diff 597a927 -- src/sample/NetGuard.m
# → 9 insertions(+), 9 deletions(-)

for f in tests/test_*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
# → 无输出（41 个测试全绿）
```

回滚：

```bash
cd /home/slb/Desktop/libappcore-reverse
git checkout 597a927 -- src/sample/NetGuard.m PROTOCOL.md
rm -f tests/test_netguard_replace_method.py reports/round79_netguard_replace_method.md
```

---

## 六、未动面 / 回滚

**未动面**：

- `NRNetGuard` 类（单例 `shared` / `init` / 配置 / 过滤 `rewriteRequest:` / 记录 `recordInterceptedRequest:` / `install` / `uninstall` / 日志）。
- `NSURLSession (NRNetGuard)` 18 个 `ng_` 方法、`NSURLConnection (NRNetGuard)` 4 个 `ng_` 方法。
- `NGApplyProxyDictionary`（第 74 轮收口）、`NGRewrite` / `NGRewriteURL`。
- 卸载宏两式与 `install` 内 `bgCls` 还原点（`class_replaceMethod(bgCls, @selector(dataTaskWithRequest:), (IMP)ng_orig_dataTaskWithRequest, NULL);`）。
- 20 处 `NGReplaceInstance` 调用点、6 处 `NGReplaceClass` 调用点及其保存的 22 个 `ng_orig_*` 原 IMP 静态函数指针表。

**风险**：无协议层改动；方法查找 / NULL 短路 / 返回原 IMP / 替换 IMP 与 typeEncoding 实参逐项不变，对外行为（请求拦截与改写）不变。
