# 项目开发进度（截至第 104 轮，2027-01-01）

> 数据来源：仓库实测（`git log`、`ls reports`、`ls tests`、逐脚本跑测试、`sim selftest`、`tools/xnu_layout_expand.py --check`）。
> 一句话：**逆向记录与 Linux 侧验证面已完整闭环（66 测试 6,033 checks / 0 fails），设备端复刻源码 18k 行但从未在 iOS 上编译运行，真机校验数为 0。**

## 1. 关键数字（本机实测）

| 项 | 实测值 | 备注 |
|---|---|---|
| HEAD | `b28a562`（2027-01-01 06:34） | round104 收尾提交 |
| 提交数 / 轮次 | 120 commits，第 104 轮 | 2026-10-11 起（10 月 14 条 / 12 月 98 条 / 1 月 8 条） |
| 测试 | 66 脚本，**6,033 checks / 0 fails**，约 37 秒 | 逐个 `python3 tests/test_*.py`（无 pytest 依赖） |
| 模拟器 | selftest **PASS (12/12)** | `python3 sim/linux_simulator.py selftest --root simdata/ios` |
| xnu 结构布局 | **resolved 10 / 10，unresolved 0** | `python3 tools/xnu_layout_expand.py --check` |
| 设备端源码 | `src/` 44 文件 18,271 行 + `include/` 46 头文件 3,803 行 | 未编译 |
| 轮次报告 | 101 份（`reports/`） | 最新 `round104_ipc_port_offsets.md` |
| 协议/逆向文档 | `PROTOCOL.md` 977 行、`REVERSE_ENGINEERING_REPORT.md` 621 行 | 另有 `BUILD.md`、`docs/ARCHITECTURE.md` |
| 服务端 | 146 端点（`spec.py` 实测 146 条）、8 张 SQLite 表、JWT | `tests/test_admin_api_parity.py` 对拍 146/146 |
| 已推送 GitHub | **是**，本地 == 远端 `origin/main` == `b28a562` | ahead 0 / behind 0 |

## 2. 已完成的模块与状态

| 模块 | 状态 | 证据 |
|---|---|---|
| 逆向文档（协议 / 报告 / 101 份轮次报告） | 完成 | `PROTOCOL.md`、`reports/` |
| 设备端复刻源码（C++17 / ObjC++，15 策略） | 代码完整，**未编译运行** | `src/` + `include/`、`CMakeLists.txt`（非 Apple 平台 FATAL_ERROR） |
| 内核版本矩阵与偏移 provider | iOS 12–16 硬编码表 + 17/18/26 运行时占位 | `VersionedOffsetProvider.cpp`、`VersionSupport.h`（15.0–26.0.99） |
| KernelStructLayout 19 项依据 | 10 config-dependent **全部展开**，5 candidate 待锚点 | `tools/xnu_layout_expand.py --check` → 10/10 |
| 真机锚点校验门禁 | 已实现，**VerifiedCount() == 0** | `VerifyState` 四态 + `AnchorCheck` |
| Linux 模拟器（1337 端口，12 命令） | 可运行，12/12 | `sim/linux_simulator.py` |
| Flask 服务端（多租户，146 端点） | 可运行，端点对拍 146/146 | `server/`、`server/mirage/` |
| 控制端 | 可用（单文件标准库） | `controller/appcore_controller.py` |
| 测试体系 | 66 脚本 6,033 checks / 0 fails | `tests/` |
| CI | `python-test` + `structure-check` 可用；`ios-build` 用 `if: false` 禁用 | `.github/workflows/build.yml` 104 行 |
| 样本模块复刻（gtgj 企业包 10 模块） | 已完成 | `src/sample/`、`src/lock/`、`src/telemetry/`、`src/common/` |
| 架构说明 | 已完成 | `docs/ARCHITECTURE.md` |

## 3. 轮次推进轨迹（采样）

- 第 1 轮：`Initial commit` 逆向骨架
- 第 12–13 轮：版本矩阵、`XpfPatchfinder`、`UserOffsetStore`
- 第 20 / 25 轮：`KernelStructAccessor`（19 字段 + 80 样本偏移）、`SampleStructGroups`（27 组）
- 第 28 轮：模拟器 `--profile` 按 iOS 主版本切换三段取值
- 第 53 轮：`OffsetProviderStatic` 收口（iOS 12–16 单一 provider）
- 第 98–99 轮：`ac_claim_once` / `IDataWriter` 收口
- 第 100 轮：iOS 26 偏移接入 libxpf 运行时解析链路
- 第 101 轮：`kOffsetItemNames[19]` 逐项核对 libxpf 符号依据 → **仅 1 / 19 有字典项**
- 第 102 轮：`ResolveGlobals` 14 项接入 + `KernelStructLayout`（19 项依据）
- 第 103 轮：`VerifyState` / `AnchorCheck` 门禁 + config-dependent 8 / 10
- 第 104 轮：补抓 xnu 头 → `ip_kobject` / `ip_nsrequest` = 0x58，**10 / 10 resolved**；README 重写为事实口径；新增 `docs/ARCHITECTURE.md`；CI 改逐脚本跑测试

## 4. 缺口 / 阻塞（必须先解决才能再推进）

| # | 缺口 | 需要什么 |
|---|---|---|
| 1 | 真机验证为 0（`VerifiedCount() == 0`） | iOS kernelcache 样本做 `AnchorCheck`；或真机内存对拍 |
| 2 | 设备端源码从未编译 | macOS + Xcode + ios.toolchain.cmake + codesign |
| 3 | iOS 17 / 18 / 26 偏移全 0，libxpf 字典只覆盖 1 / 19 | 补 18 项 finder / 字典依据（否则只能运行时解析） |
| 4 | 13 / 15 策略是「框架 + 集成点」 | 真机调试环境；`sock_port` / `time_waste` 也未上过真机 |
| 5 | 3 处头算 vs 硬编码表冲突未裁决（`proc.p_list_le_next` 0x00 vs 0x08、`proc.p_pid` 0x60 vs 0x68、`ucred.cr_gid` 0x28 vs 0x24） | kernelcache / 真机内存 |
| 6 | 无 iOS kernelcache 样本 | 需获取目标版本内核镜像 |
| 7 | `KernelTextBase()` / `KernelSlide()` 恒 0；`label.l_perpolicy` 下标无映射；`ipc_port.ip_rights` 字段不在 xnu 头 | 需内存读 / 更多依据，不猜 |
| 8 | CI `ios-build` job 禁用 | GitHub macOS runner + iOS toolchain |

## 5. 下一步建议（按当前环境可行性排序）

**现在就能做（纯 Linux）**
- 保持 66 脚本回归：`for f in tests/test_*.py; do python3 "$f"; done`（实测 6,033 checks / 0 fails）
- 继续补 libxpf 字典依据：`kOffsetItemNames` 其余 18 项的符号/finder 证据（第 101 轮做法）
- 继续「头文件 + gcc 探针」级别的布局证据，但**不得**把未锚定项计入 `VerifiedCount()`

**需要 macOS / Xcode**
- `cmake -G Xcode -DCMAKE_TOOLCHAIN_FILE=ios.toolchain.cmake` 构建 `libappcore.dylib` → codesign → `scripts/inject_dylib.py` 注入 IPA → 真机/模拟器运行

**需要真机 / kernelcache（决定项目能否从「静态复刻」转「可验证」）**
- 拿目标 iOS 版本 kernelcache 跑 `AnchorCheck`，把 `VerifiedCount()` 从 0 变成非 0
- 用真机内存对拍裁决 3 处头算冲突，补齐 17/18/26 偏移
