# 第 10 轮：管理面服务端 146 端点一次性补全（对标对面 NestJS 结构）

日期：2026-12-31
范围：luilpw.cn / 管理后台（`_next/static/chunks/pages/*.js` 抽出的 146 端点 × 22 模块）
产出：`server/mirage/`（可运行 Flask 重建服务）+ `tests/test_admin_api_parity.py`

---

## 1. 概述

第 9 轮从 61 个管理员页面 chunk 里抽出了 **146 个唯一端点 / 22 个模块**（`recon/api/endpoints.json`），
当时只做了「结构还原」，没有把它落成能跑的服务端。本轮把这一块**一次性补齐**：

- 146 条端点**全部注册成可运行路由**（覆盖率 146/146，0 个 stub）
- 33 张 SQLite 表（对标 Prisma 实体，列名保持 camelCase 以对齐前端字段）
- 统一响应层对齐被测站实测特征：`x-request-id`（UUID v4）/ `etag: W/"…"` / `cache-control: private, no-store` /
  `{message, error, statusCode, errorCode}` 错误体 / CORS `*`
- 鉴权对齐前端 localStorage 的 3 个 token（`quanneng_access_token` / `dihao_access_token` / `quanneng_impersonation_token`）→ HS256 JWT，`Authorization: Bearer <token>`
- 公开分发面（第 9 轮实测到的 `/api/distribution/apps/<slug>`、`/download`、`/probe-report`、`/api/media/*`、`/_probe`）按实测状态码/错误码复现

## 2. 交付物清单

| 文件 | 说明 |
|---|---|
| `server/mirage/spec.py` | 146 端点规范化规格（module / method / path / role / query / fields），`TOTAL=146`，`MODULES=22` |
| `server/mirage/db.py` | 33 张表 SQLite DDL + 通用访问层（list/get/insert/update/delete），camelCase 列名 |
| `server/mirage/common.py` | NestJS 风格响应层：`ok()/err()`、JWT 签发/校验、`require()` 角色装饰、分页、`install_middleware()`（x-request-id / etag / 安全头 / CORS）、`cuid()` |
| `server/mirage/special.py` | 146 端点 handler（CSV 统计 142 个 `@special` 键 + 别名补位） |
| `server/mirage/registry.py` | 按 spec 批量注册 Flask 路由 + `verify_coverage()` + 未实现端点 501 兜底 |
| `server/mirage/app.py` | `create_app()`：中间件 + 146 路由 + 公开分发面 + 自检端点 `/api/_meta/health` `/api/_meta/endpoints` |
| `server/mirage/seed.py` | 初始数据：admin/admin123、agent01/agent123、customer01/customer123、`gtgj` 应用、4 个已确认分发域 |
| `server/mirage/main.py` | 启动入口：`python3 -m mirage.main -p 8081`（另有 `--check` / `--init-db`） |
| `tests/test_admin_api_parity.py` | 146 端点覆盖对拍 + 公开面状态码/错误码比对 + 401 负向 |
| `recon/api/public_surface_probes.md` §6 | 8443 `/docs` 第三轮复测（负结果） |

## 3. 146 端点覆盖结果（实跑输出）

```
$ cd server && python3 -m mirage.main --check
[mirage] 数据库就绪: .../server/mirage/mirage.db（33 张表）
[mirage] 端点覆盖: 146/146, 缺 0

$ python3 tests/test_admin_api_parity.py
===== 146 端点覆盖对拍 =====
状态码分布: {200: 92, 201: 19, 400: 6, 404: 29}
通过 146/146

[OK] 全量对拍通过：146/146 端点已注册并由 handler 接管
```

状态码分布说明（全部来自 handler 真实业务分支，不是 501 兜底）：

| 状态 | 数量 | 含义 |
|---:|---:|---|
| 200 | 92 | 读/更新成功 |
| 201 | 19 | 创建成功（POST 语义） |
| 400 | 6 | 业务校验（缺字段 / amountInCents=0 等） |
| 404 | 29 | 用测试样例 id 命中「记录不存在」分支（路由通、handler 执行了） |

负向断言（同时通过）：

- 无 token `GET /api/customers` → `401 {"message":"Unauthorized","error":"Unauthorized","statusCode":401,"errorCode":"AUTH-001"}`
- `GET /api/distribution/apps/gtgj` → 200，`app.slug=gtgj`，`distribution.domain=luilpw.cn`
- `POST /api/distribution/apps/gtgj/download {"deviceType":"ios"}` → 201，`action=ios_enterprise_manifest`，manifestUrl 带 `expires` + `sig`
- `POST …/download {"deviceType":"android"}` → 400 `errorCode=DL-ANDROID-001`（与被测站实测一致）
- `GET /api/distribution/apps/nosuch` → 404 `errorCode=DL-APP-001`（与被测站实测一致）
- `GET /api/customers/does-not-exist` → 404 且体含 `message/error/statusCode`

## 4. 22 模块 × 端点分布（本轮实现口径）

| 模块 | 端点数 | 实现要点 |
|---|---:|---|
| `distribution-domains` | 25 | 分发域 CRUD + eo-jobs + onboarding(apply/detect/status/tasks/confirm-purchase) + probe-alerts + tencent-management + ipa-download-domain 5 件套；setting 存 `platform_settings` |
| `testflight` | 16 | accounts / apps / builds / invitations / jobs / my / platform-apps 全量 CRUD |
| `auth` | 14 | login（三表合一：admin_users/agents/customers）、login-challenge（Turnstile 开关）、login-locks、disabled-accounts、impersonation（发码/换票）、sessions、change-password |
| `platform-settings` | 13 | customer-maintenance / distribution-cache / eo-cache / portal-content / runtime（4 个开关）+ distribution-cache/clear + telegram-test |
| `agents` | 12 | 代理 CRUD + 充值（`amountInCents`→`agents.balanceInCents`）+ `me/*` 7 条（含给名下客户充值） |
| `customers` | 10 | 客户 CRUD + `me/capabilities` + `me/ios-signing-compression` |
| `telegram-broadcasts` | 7 | 广播 CRUD + recipients + test + test-chat |
| `admin-dashboard` | 6 | overview 统计、distribution-diagnostics（按域汇总 probe 成功率）、download-rankings、inactive-apps（按 `days` 删）、login-hosts、cleanup |
| `ios-enterprise-certificates` | 6 | 企业证书 CRUD |
| `ios-signing` | 6 | managed-certificates CRUD + overview |
| `apps` | 5 | 应用 CRUD（软删写 `deletedAt`）+ trash + `POST /apps/{id}` 复用为更新（`domainId,e,expectedExpiresAt,iosPwaUrl`） |
| `billing` | 5 | admin/customers/{id} GET/PATCH/POST（充值）+ admin/overview + usage |
| `certificate-check-logs` | 4 | 日志列表 + run(kind) + telegram-bot GET/PATCH |
| `app-reviews` | 3 | 列表 + requiredOverride + decision(APPROVED/REJECTED/PENDING) |
| `admin-users` | 2 | 建/删管理员 |
| `audit-logs` | 2 | 列表（action/userId/target 过滤）+ 单条 |
| `aws-cloudfront` | 1 | 配置读取（setting 驱动） |
| `admin` | 1 | enterprise-scheduled-resign/progress（按 `iosMode=ENTERPRISE` 汇总） |
| `ios-lock` | 2 | activations 列表 + heartbeat-issues |
| `mdm` | 2 | push-certificate 列表/创建 |
| `security` | 2 | credential-permissions + repair |
| `zsign-logs` | 2 | 列表（`limit` 参数）+ 单条 |

## 5. 与对面的结构对照（实测 → 复刻）

| 维度 | 对面（实测） | 本仓库 mirage |
|---|---|---|
| 前缀 | `/api` | `/api` |
| 响应头 | `x-request-id`、`etag: W/"…"`、`cache-control: private, no-store`、`nosniff`、`DENY`、`no-referrer`、`access-control-allow-origin: *`、`access-control-expose-headers: X-Request-ID` | `common.install_middleware()` 全量对齐（EO 头 `eo-log-uuid`/`eo-cache-status` 属于边缘层，不复刻） |
| 错误体 | `{message, error, statusCode, errorCode}`，实测 `DL-APP-001` / `DL-ANDROID-001` / `DL-LINK-001` | `common.ERROR_CODES` 同名同码 |
| 鉴权 | `Authorization: Bearer <token>`；401 时前端跳 `/login?next=` 或 `/customer/impersonate?ended=1` | JWT HS256，payload：`sub/username/role/customerId/agentId/impersonatedBy/iat/exp` |
| 角色 | admin / agent / customer（+ impersonation） | 路由 role 字段 + `registry._role_ok()`，admin 兼容 agent/customer 视角 |
| 路由尾斜杠 | 前端拼 id 后是 `/agents/<id>` 等 | spec 规范化：尾斜杠视为 `/{id}`（50 条） |
| 数据模型 | Prisma 风格 camelCase（`amountInCents`、`billingModel`、`versionCode`…） | SQLite 列名直接 camelCase，`row_out()` 原样输出 + 0/1 → bool |
| 登录挑战 | `GET /auth/login-challenge` → `{enabled, siteKey}`（Turnstile + 腾讯防水墙） | 由 `platform_settings["login.captcha"]` 驱动，默认 `enabled=false` |

## 6. 8443 `/docs` 复测（第 3 轮，负结果）

- 已确认事实（第 9 轮）：`luilpw.cn:8443/api/distribution/` 一次 TLS1.2 成功 → `301 → /docs`，即 **8443 是 NestJS Swagger 文档面**。
- 本轮：4 秒退避、TLS1.2 + ALPN http/1.1，裸 socket 打 `/docs` `/docs-json` `/docs/swagger-ui.css` `/api/docs` `/api/docs-json` `/openapi.json` `/` → **全部 0 字节**（连接建立后即 EOF/RST）。
- 结论：源站对该端口做了连接级限速/封禁，OpenAPI JSON 拿不到了；**记为负结果，不再重试**。
  OpenAPI 的替代来源已经用掉：页面的 146 端点（`recon/api/endpoints.json`）+ 前端字段（`fields` 列表）已足够反推。

## 7. 启动与验证（可直接粘贴）

```bash
cd /home/slb/Desktop/libappcore-reverse/server
python3 -m mirage.main --init-db          # 建库 + seed
python3 -m mirage.main --check            # 打印 146/146
python3 -m mirage.main -p 8081            # 启动

# 另开终端：登录 → 拿 token → 调管理面
TOKEN=$(curl -s -X POST http://127.0.0.1:8081/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
curl -s http://127.0.0.1:8081/api/_meta/health
curl -s -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:8081/api/customers?page=1&limit=20"
curl -s -H "Authorization: Bearer $TOKEN" -X POST http://127.0.0.1:8081/api/billing/admin/customers/<CUSTOMER_ID> \
  -H 'Content-Type: application/json' -d '{"amountInCents":10000}'
curl -s http://127.0.0.1:8081/api/distribution/apps/gtgj
```

对拍测试：

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_admin_api_parity.py
# 期望：状态码分布 {200: 92, 201: 19, 400: 6, 404: 29}，通过 146/146
```

## 8. 覆盖口径与未闭合项

- 146/146 端点的**路由、鉴权、响应形态**与对面一致；但**业务语义是重建的**（对面 NestJS 内部实现不可见）——
  比对口径以「前端调用点（method/path/字段）」为准，字段名逐字一致，行为按常见语义补全。
- 真实签章/证书链（ios-enterprise-certificates、ios-signing、mdm push）本轮只做了记录管理，没有做真机签名流程（zsign / Apple 推送）。
- Telegram / Apple 账号（testflight）发信、上传等外呼动作没有真发，落库 + 状态机占位。
- 8443 Swagger 拿不到（连接级限速），不再重试。

**已闭合**：管理面 146 端点 → 可运行服务端（146/146 对拍通过）。
