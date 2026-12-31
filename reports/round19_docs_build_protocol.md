# 第 19 轮：BUILD.md / PROTOCOL.md 口径对拍同步（+ 一致性测试 78）

> 承接：第 18 轮报告 `reports/round18_docs_version_sync.md` §六「本轮没做的」第 4 项
> （`BUILD.md` / `PROTOCOL.md` 未逐条核对旧口径）。本轮把这两份部署/协议文档里
> 与代码已经对不上的说法逐条改成真值，并新增 `tests/test_docs_build_protocol.py`
> （78 断言）把文档与代码钉死。

---

## 一、结论先行

| 文档位置 | 旧口径 | 代码真值 | 本轮改成 |
|---|---|---|---|
| BUILD §1.4 注入工具 | `vpoker-inject-pack/scripts/inject.py --ipa X --dylib Y --output Z` + `--verify` | 仓库只有 `scripts/inject_dylib.py`，位置参数 `input output` + `--dylib`；无 `--verify` | `scripts/inject_dylib.py original.ipa repacked.ipa --dylib build/libappcore.dylib` + `unzip -l` 验证 |
| BUILD §1.3 otool 期望 | 只有 Foundation/UIKit/IOKit/libarchive/libsqlite3 5 项 | `CMakeLists.txt` `target_link_libraries(appcore ...)` 10 项 | 列全 10 项（+ Security/SystemConfiguration/MobileCoreServices/CoreFoundation/CommonCrypto） |
| BUILD §1.5 entitlements 表 | 7 行（把 network.client 与 server 合写成一行） | `entitlements.plist` 有 13 个 `<key>` | 13 行逐项对应 |
| BUILD §2.4 API 表 | 10 行；`/api/stats/overview`、`/api/channels`、`/api/users`、`/api/audit-logs`、`/api/files` 等路径代码里没有 | `appcore_server.py` `@app.route` 19 条（18 个 /api + 1 个 /upload） | 19 行：method + path 与代码逐条一致，认证列按 `login_required` / `admin_required` 标注 |
| BUILD §3.2/3.3 controller | `--ip`、交互 REPL、`--cmd`/`--out` | argparse `-H/--host`（必填）、`-p`、`-o`、`-t`；子命令 7 个：version/status/metadata/keychain/filesystem/full/upload | 全部改成真实参数 + 子命令 |
| BUILD Q2 | `sock_port: 12-13, time_waste: 14-15.1`、`6种框架级策略…` | `SockPortStrategy` 12–14、`TimeWasteStrategy` 12–15；注册 15 条 `strategies.push_back` | 引用 README 15 策略表；写 15 种策略全部注册在 `Sploit()` |
| BUILD Q7 许可证 | `sock_port / MacDirtyCow / Fugu15 / Dopamine: MIT` | `exploit/` 下无 MacDirtyCow / Fugu15 类；Dopamine 系列有 7 个类（DopamineStrategies.h） | `SockPortStrategy` + Dopamine 系列（kfd/weightBufs/badRecovery/multicast_bytecopy/dmaFail/xpf/momentarius） |
| BUILD 速查段 | 同上的 `vpoker-inject-pack` 与 `--ip` | — | 与正文同步 |
| PROTOCOL §1.3 命令表 | 11 个（缺 walletkc） | `ServerIsCmdSupported` NSSet 12 个（含 `walletkc`） | 补 `walletkc` 行；`status` 返回改「纯文本 explored/not_exploited」；`version` 写 `2.6.1` |
| PROTOCOL §1.7 upload 类型 | 9 项（含 thumbnail） | `UploadServerOnNewSession:type:` = kCollectors 5（memo/sms/contacts/location/wallet）+ metadata/keychain/filesystem = 8 项；thumbnail 只在 HTTP 上传白名单 | 8 项，注明 thumbnail 见 §2.7 |
| PROTOCOL §2.7 上传类型 | 17 项 | `ALLOWED_UPLOAD_TYPES` 17 项（实测集合相等，无需改） | 加测试对拍 |

新增测试：`tests/test_docs_build_protocol.py` —— **78 断言**。

---

## 二、证据（代码真值出处）

### 2.1 路由（`server/appcore_server.py`，19 条）

```
POST   /upload/<upload_type>                        （无装饰器）
POST   /api/auth/login                              （无装饰器）
POST   /api/auth/logout                             @auth_module.login_required
GET    /api/auth/me                                 @auth_module.login_required
GET    /api/devices                                 @auth_module.login_required
GET    /api/devices/<int:device_id>                  @auth_module.login_required
GET    /api/devices/<int:device_id>/files            @auth_module.login_required
GET    /api/stats                                    @auth_module.login_required
GET    /api/stats/ios-files                          @auth_module.login_required
GET    /api/crack-queue                              @auth_module.login_required
POST   /api/crack-queue/<int:file_id>/process        @auth_module.admin_required
GET    /api/private-keys                             @auth_module.login_required
GET    /api/token-transfers                          @auth_module.login_required
GET    /api/admin/users                              @auth_module.admin_required
POST   /api/admin/users                              @auth_module.admin_required
GET    /api/admin/channels                           @auth_module.admin_required
POST   /api/admin/channels                           @auth_module.admin_required
GET    /api/admin/audit-logs                         @auth_module.admin_required
GET    /api/files/<int:file_id>/download             @auth_module.login_required
```

### 2.2 命令集（`src/server/AcqViewCntrlr.mm:346`）

```objc
- (BOOL)ServerIsCmdSupported:(NSString*)cmd {
    NSSet* supported = [NSSet setWithArray:@[@"filesystem", @"keychain", @"metadata",
                                               @"status", @"version", @"upload",
                                               @"memo", @"sms", @"contacts", @"location",
                                               @"wallet", @"walletkc"]];
    return [supported containsObject:cmd];
}
```

`walletkc` 分发在 :313 → `WalletKeychainServerOnNewSession:`（:396），返回
`WalletKeychainExtractor::Extract(nullptr).xml`，失败时回 `{"status":"error","error":"..."}`。

### 2.3 upload 采集器（`AcqViewCntrlr.mm:423` 的 `kCollectors`）

```cpp
static const NamedCollector kCollectors[] = {
    {"memo",     "memo.xml",     &acquisition::DataCollector::CollectMemo},
    {"sms",      "sms.xml",      &acquisition::DataCollector::CollectSMS},
    {"contacts", "contacts.vcf", &acquisition::DataCollector::CollectContacts},
    {"location", "location.json",&acquisition::DataCollector::CollectLocation},
    {"wallet",   "wallet.json",  &acquisition::DataCollector::CollectWallet},
};
```

加上内联的 `metadata`（:445）、`keychain`（:457）、`filesystem`（:464）共 8 个类型。

### 2.4 controller 参数（`controller/appcore_controller.py:279-300`）

```
-H/--host（required） -p/--port（默认 1337） -o/--output（默认 acquisition_output） -t/--timeout（默认 60）
子命令：version / status / metadata / keychain / filesystem(-path) / full / upload
```

### 2.5 数据库表（`server/database.py`）

`channels` / `users` / `devices` / `files` / `crack_queue` / `token_transfers` / `private_keys` / `audit_logs` —— **8 张**，BUILD.md「SQLite: appcore.db (8张表)」正确（测试对拍）。

### 2.6 注入脚本（`scripts/inject_dylib.py:189`）

```python
parser.add_argument('input', help='输入 IPA 文件')
parser.add_argument('output', help='输出 IPA 文件')
parser.add_argument('--dylib', default='build/libappcore.dylib', ...)
```

无 `--verify`；仓库内无 `vpoker-inject-pack/` 目录。

### 2.7 entitlements（`entitlements.plist`，13 key）

`get-task-allow` / `task_for_pid-allow` / `com.apple.private.security.no-sandbox` /
`com.apple.private.security.container-manager` / `keychain-access-groups` /
`com.apple.private.AppleKeyStore.access` / `com.apple.private.iokit.user-client-access` /
`com.apple.security.network.client` / `com.apple.security.network.server` /
`com.apple.security.files.user-selected.read-write` / `com.apple.security.files.all-read-write` /
`com.apple.private.background-task` / `com.apple.systemconfiguration.access`

---

## 三、测试（`tests/test_docs_build_protocol.py`，78 断言）

| 段 | 断言内容 |
|---|---|
| 1 | 路由数 19；BUILD.md 表行 19；`(method, path)` 集合相等；每条按 `admin_required`/`login_required`/无装饰器判认证列与说明（admin 行注明 admin） |
| 2 | BUILD.md 不含 `vpoker-inject-pack` / `--ip ` / `--cmd ` / `--verify` / `6种框架级策略` / `sock_port: 12-13` / `time_waste: 14-15.1` / `MacDirtyCow` / `Fugu15`；含 `15 种`、`15.0`、`26.0.99`、`scripts/inject_dylib.py`、`-H`、`--host` |
| 3 | `CREATE TABLE IF NOT EXISTS` 数 8 == BUILD.md `(8张表)` |
| 4 | entitlements 表键集合 == `entitlements.plist` `<key>` 集合（13，双向无差） |
| 5 | controller 子命令 7 个，每个在 BUILD.md 有 `-p 1337 <sub>` 示例 |
| 6 | `ServerIsCmdSupported` NSSet 12 == PROTOCOL §1.3 表 12（集合相等 + 含 `walletkc`） |
| 7 | `kCollectors` 5 项 == 代码；PROTOCOL §1.7 集合 == 5 + metadata/keychain/filesystem；不含 thumbnail |
| 8 | `ALLOWED_UPLOAD_TYPES` 17 == PROTOCOL §2.7 表 17（集合相等） |
| 9 | `kKeychainV3/V9/V11` 枚举存在且值为 3/9/11；PROTOCOL 写 `V3/V9/V11` |
| 10 | `ServerGetDeviceStatus` 返回 `exploited` / `not_exploited` 与 PROTOCOL 一致；`ServerGetAgentVersion` 的 `2.6.1` 在 PROTOCOL 出现 |

---

## 四、验证（2026-12-31 实测）

```
python3 tests/test_docs_build_protocol.py
# → [test_docs_build_protocol] checks=78 fails=0

# 全量回归（第 12–19 轮）
python3 tests/test_docs_consistency.py      # 69/0
python3 tests/test_sample_wiring.py         # 120/0 + 57/0
python3 tests/test_sample_offsets.py        # 293/0 + 118/0
python3 tests/test_securityd_path.py        # 135/0 + 80/0
python3 tests/test_globals_behavior.py      # 251/0 + 98/0
python3 tests/test_xpf_useroffset.py        # 151/0 + 68/0
python3 tests/test_version_coverage.py      # 72/0 + 20/0
python3 tests/test_admin_api_parity.py      # 146/146
python3 tests/test_1337_simulator.py        # RESULT: PASS
python3 tests/test_keychain_parser.py       # Ran 11 tests OK
```

---

## 五、本轮踩的坑（已修）

1. 首版测试把 BUILD.md 的旧口径检查写成「不含 `--ip`」，但架构图里 `vpn` 词与正文的 `--ip` 无歧义；
   实际残留的是行内 `` `--ip <设备IP> --port 1337` ``，修文档时一并改成了 `-H <设备IP> -p 1337 <子命令>` 才过。
2. BUILD.md 原来 Q2 的区间 `sock_port: 12-13` 与代码 `MinIOSVersion()=12 / MaxIOSVersion()=14` 不符；
   直接删掉具体区间改引用 README 表，避免文档里再写一份「会漂移的区间」。
3. PROTOCOL §1.7 的 `thumbnail` 既不是 kCollectors 项、也不在 UploadServerOnNewSession 的内联分支里
   （它只是 HTTP 上传白名单的一项）→ 从 §1.7 移出，只在 §2.7 保留。
4. BUILD §3.2 旧文把 controller 写成「交互模式 + status/exit 命令」，实为 argparse 子命令（无 REPL）→ 全段重写。

---

## 六、本轮没做的 / 后续

1. **80 项 `off_*` 里 68 项仍无消费方**（第 17 轮遗留）。
2. **`off_*` 数值仍是 0**（需真机 / `lara.offset.*` 覆盖 / libxpf 解析）。
3. `lara.log` / `com.lara.keychain` / `lara.keychainaks` 只有常量表，无消费方。
4. `tools/` 下的三个脚本（`objc_dump.py` / `objc_index.py` / `objc_lint.py`）与 `recon/` 文档未做同样的口径对拍。
5. `tests/test_docs_consistency.py`（69）与本轮 `test_docs_build_protocol.py`（78）分属两个文件；
   后续若文档再改，两处都要跑（回归脚本里已有）。

---

## 附：本轮改动文件

| 文件 | 变更 |
|---|---|
| `BUILD.md` | +82 / −55（API 表 19 行、entitlements 13 行、controller 用法、注入脚本、otool、Q2/Q7、速查段） |
| `PROTOCOL.md` | +17 / −6（§1.3 补 walletkc 与 status/version 返回、§1.7 upload 8 类型） |
| `tests/test_docs_build_protocol.py` | 新（78 断言） |
| `reports/round19_docs_build_protocol.md` | 新（本文件） |
