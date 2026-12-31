# 第 9 轮：管理后台 → 上级服务端结构还原

日期：2026-12-31
工作目录：`/home/slb/Desktop/libappcore-reverse`
数据来源：`recon/admin_console/`（61 个 Next.js 页面 chunk + 12 个共享 chunk）、`recon/api/`（端点表与探测记录）、`recon/api/public_surface_probes.md`

---

## 0. 一图看懂（分层拓扑）

```
                    ┌──────────────────────────────────────────────┐
  用户/设备 ──────▶ │ 入口域：tycapp.im / gtgj.my（Cloudflare）      │
                    │    └─ 302 → 落地页（读取 download-config.js）  │
                    │        ├─ rainboww.vip/i/gtgj                 │
                    │        ├─ yinchicheng.com/i/gtgj              │
                    │        └─ d12a0dy6gwx1lg.cloudfront.net/gtgj  │
                    └──────────────────────────────────────────────┘
                                     │ 分发域轮换（10+ 个，见 §5）
                                     ▼
        ┌────────────────────────────────────────────────────────────────────┐
        │  nginx（443）  ← Tencent EdgeOne（eo-log-uuid / eo-cache-status）  │
        │                                                                     │
        │   /  /v3/:slug/:nonce   /i/:slug   /_probe   /login   /admin …      │
        │        └─▶ Next.js 16+（pages router，SSR，buildId TsR43LYs…）       │
        │            61 条页面路由：public 16 / admin 23 / agent 7 / customer 11│
        │                                                                     │
        │   /api/distribution/*   ─▶ NestJS（公开分发 API，无鉴权，CORS *）     │
        │   /api/media/*          ─▶ NestJS（图标 / ios-generated 签名 plist）  │
        │                                                                     │
        │   管理面 /api/auth/* /api/admin-* /api/apps /api/customers …         │
        │        └─ 此 vhost 不反代 → nginx 404（146 B）                       │
        └────────────────────────────────────────────────────────────────────┘
                                     │
       ┌─────────────────────────────┴─────────────────────────────────┐
       ▼                                                               ▼
  ┌──────────────────────────┐                        ┌────────────────────────────┐
  │ NestJS API（无 Swagger）  │                        │ 存储与副作用               │
  │ 25 个业务模块 / 146 端点  │                        │ /home/wwwroot/dihao_pwa/   │
  │ 错误体 {message,error,   │                        │   uploads/icons/…          │
  │   statusCode,errorCode}  │                        │ 上传的 IPA（signed-ipa-    │
  │ x-request-id / etag      │                        │   offload-v1 / ipa-cache）  │
  └───────────┬──────────────┘                        └────────────────────────────┘
              │
   ┌──────────┴───────────────────────────────────────────────────────┐
   │ 第三方集成                                                       │
   │  · 腾讯云 EdgeOne（eo-jobs / tencent-management / eo-cache /      │
   │    onboarding 申购域名 / 站点接入）                                │
   │  · AWS CloudFront（/aws-cloudfront 模块）                         │
   │  · 阿里 OSS / 对象存储（platform-settings.runtime: ossEnabled /   │
   │    ossDownloadEnabled / ossDownloadAccelerated）                  │
   │  · Telegram Bot（telegram-broadcasts + certificate-check bot）    │
   │  · 请求人机验证：Cloudflare Turnstile + 腾讯防水墙（turing）       │
   │  · Apple 生态：zsign 签名、ios-signing/managed-certificates、      │
   │    ios-enterprise-certificates、mdm/push-certificate、            │
   │    TestFlight（accounts/apps/builds/invitations/jobs）            │
   └──────────────────────────────────────────────────────────────────┘
```

**角色与身份**（本地存储 key 揭示双品牌并存）：

| 角色 | 页面数 | token 存储键 |
|---|---|---|
| 管理员 admin | 23 | `quanneng_access_token` / `dihao_access_token` |
| 代理 agent | 7 | 同上 + `/agents/me/*` 接口族 |
| 客户 customer | 11 | 同上 |
| 冒充（impersonation） | 1 | `quanneng_impersonation_token` / `_user`，`/auth/impersonation/exchange` |

`apiFetch` 逻辑（chunk 5457 / login chunk，可直接复用）：

```js
let o = "/api";
async function apiFetch(r, i) {
  const h = new Headers(i?.headers || {});
  if (!(typeof FormData !== "undefined" && i?.body instanceof FormData))
    h.has("Content-Type") || h.set("Content-Type", "application/json");
  if (i?.token) h.set("Authorization", "Bearer " + i.token);
  const d = await fetch(o + r, { ...i, headers: h });
  if (!d.ok) { /* 401 → 清会话，有 impersonation → /customer/impersonate?ended=1；否则 /login?next=... */ }
  return d.json();
}
```

---

## 1. 管理后台页面路由（61 条，从 buildManifest.js 解析）

### admin（23）
```
/admin                      /admin/admins               /admin/agents
/admin/apps                 /admin/apps/[id]            /admin/audit-logs
/admin/billing              /admin/certificate-check-logs
/admin/customers            /admin/distribution-diagnostics
/admin/domains              /admin/ios-batch-resign     /admin/ios-enterprise
/admin/ios-resign           /admin/ios-scheduled-resign /admin/ios-signing
/admin/login-security       /admin/mdm-push-certificate /admin/reviews
/admin/settings             /admin/signing-lock-control
/admin/telegram-broadcast   /admin/testflight           /admin/trash
/admin/zsign-logs
```

### agent（7）
```
/agent  /agent/apps  /agent/apps/[id]  /agent/billing  /agent/customers
/agent/point-ledger  /agent/settings  /agent/trash
```

### customer（11）
```
/customer  /customer/apps  /customer/apps/new  /customer/apps/new-pwa
/customer/apps/[id]  /customer/balance-alert  /customer/billing
/customer/domains  /customer/impersonate  /customer/settings
/customer/testflight  /customer/trash
```

### 公开（17）
```
/  /login  /[slug]  /v3/[slug]/[[...nonce]]  /w/[slug]/[[...nonce]]
/p/[slug]/[[...nonce]]  /mdm/[slug]/[[...nonce]]  /direct/[slug]/[[...nonce]]
/apk/[slug]/[[...nonce]]  /app/[slug]  /app/speedtest/[slug]
/enterprise-share/[token]
/_qr/[slug]/[locale]/[channel]  /_dihao-qr/...  /_dihao-ipad/...
/_error
```
（Next `__rewrites.afterFiles`：`/api/:path*`、`/i/:slug`、`/_probe`；构建产物里 destination 被替换为 `void 0`，说明 rewrites 在构建期由环境变量注入。）

---

## 2. 管理面 API 模块表（从 61 个 chunk 抽出的 146 个唯一端点，25 个模块）

> 全文可读：`recon/api/endpoints.json`（含 method / path / query / body 字段 / 出处文件）

| 模块 | 端点数 | 主要动作 |
|---|---:|---|
| `distribution-domains` | 25 | 分发域名池：CRUD、`admin-directory`、`bulk-update`、`eo-jobs`（EdgeOne 接入任务：confirm/retry）、`onboarding/apply|detect|confirm-purchase|tasks|status`、`ipa-download-domain`（独立 IPA 直链域，含 delete/note/status/to-distribution）、`probe-alerts?minRate=0.3&minSamples=20`、`tencent-management`（check）、`probe-report` |
| `testflight` | 16 | `accounts` `apps` `builds` `invitations` `jobs` `my` `platform-apps?q=` |
| `auth` | 14 | `login` / `login-challenge` / `login-host-status` / `change-password` / `logout-others` / `sessions` / `sessions/revoke-user/:id` / `admin-sessions` / `disabled-accounts` / `login-locks` / `impersonation/customers` + `impersonation/exchange`（`{code}` → 换令牌） |
| `platform-settings` | 13 | `runtime`（`ossEnabled/ossDownloadEnabled/ossDownloadAccelerated/eoUploadAccelerationEnabled`）、`distribution-cache`(+clear)、`eo-cache`、`portal-content`、`customer-maintenance`、`special-lock-frameworks`、`telegram-test` |
| `agents` | 12 | `GET /agents`、`/agents/me/overview` `/agents/me/usage` `/agents/me/customers` `/agents/me/app-minimum-permission` `/agents/me/customer-list-context`；`PATCH /agents/:id`（`enabled`）、`POST /agents/:id`（`amountInCents` 充值） |
| `customers` | 10 | CRUD；`/customers/me/capabilities`、`/customers/me/ios-signing-compression`；`PATCH` 字段 `isActive/loginId/note/userName` |
| `admin-dashboard` | 6 | `overview` `download-rankings` `login-hosts/:id` `cleanup/:id` `inactive-apps?days=` `distribution-diagnostics` |
| `ios-enterprise-certificates` | 6 | 企业签证书池 CRUD |
| `ios-signing` | 6 | `managed-certificates`（含 `/overview`）、`udid-provider`、重签名任务（`ios-resign` / `ios-batch-resign` / `ios-scheduled-resign` / `enterprise-scheduled-resign/progress`） |
| `telegram-broadcasts` | 6 | 广播 CRUD、`recipients`、`test`、`test-chat`（`PUT {code}` 绑定测试群） |
| `apps` | 5 | CRUD；`trash`；`POST {domainId,expectedExpiresAt,iosPwaUrl}`；`PATCH {isActive}` |
| `billing` | 5 | `usage`、`admin/overview`、`admin/customers/:id`（PATCH/POST）、`billing-switch-impact` |
| `certificate-check-logs` | 4 | `run {kind}`、`telegram-bot`（GET/PATCH `enabled`） |
| `app-reviews` | 3 | `GET /app-reviews`、`POST /app-reviews/apps/:id {decision, reason}`、`PATCH {requiredOverride}` |
| `admin-users` | 2 | 建/删管理员 |
| `ios-lock` | 2 | `admin/activations`、`admin/heartbeat-issues`、`admin/lock-domains` |
| `mdm` | 2 | `mdm/push-certificate`（GET/POST） |
| `security` | 2 | `credential-permissions`（`{...}`、`/repair`） |
| `admin-only` | 12 | `/admin-note` `/admin-summary` `/app-groups` `/apple-certificates` `/aws-cloudfront` `/backup` `/provision-batches` `/recharge` `/reset-password` `/status` `/sync` `/targets` `/android-limit` `/admin/enterprise-scheduled-resign/progress` |
| `zsign-logs` | 1 | `GET /zsign-logs?limit=100` |
| `audit-logs` | 1 | `GET /audit-logs?...` |

**命名与错误码体系**：`DL-*`（分发域，如 `DL-APP-001 Published app not found`、`DL-ANDROID-001 Android APK channel is disabled`）、`x-request-id`（32 hex 或 UUID v4 两种格式）、`etag` 弱验证。**是 NestJS（Controller + DTO + class-validator + 全局异常过滤器）。**

### 登录流（从前端 chunk 逆推）
```
GET  /api/auth/login-host-status   → 该 Host 是否允许登录（返回 {status}）
GET  /api/auth/login-challenge     → {enabled, siteKey}（Cloudflare Turnstile）
POST /api/auth/login {username,password,turnstileToken,captchaRandstr}
     → 201 {accessToken, user}；失败计入 login-locks；401 时前端跳 /login?next=
```
- 验证码双栈：**Cloudflare Turnstile**（`challenges.cloudflare.com`）+ **腾讯防水墙**（`ca.turing.captcha.qcloud.com/TJNCaptcha-global.js`）；字段 `turnstileToken` / `captchaRandstr`
- 登录失败会有 `login-locks` 与会话 `sessions`；管理员有 `impersonation`（伪装成客户：`/auth/impersonation/customers/:id` → 拿到 `{code}` → `/auth/impersonation/exchange {code}` 换客户 token）

---

## 3. 服务端数据模型（从响应字段+表单字段反推，Prisma 风格）

### App / Version / ReviewState / IpaRace
```ts
model App {
  id                          String  @id  // cuid2 24 位: cmy8p7pbq9vz3hue15vfv1fno
  name                        String  // "冠天国际"
  slug                        String  @unique // "gtgj"
  description                 String?
  descriptionTranslations     Json
  distributionLocale          String?
  distributionFallbackLocale  String   // "en"
  distributionReview          String?
  distributionReviewBody      String?
  reviewTranslations          Json
  reviewBodyTranslations      Json
  billingModel                String   // DOWNLOAD
  iconPath                    String   // /home/wwwroot/dihao_pwa/uploads/icons/<ts>-<rand>.png
  ownerAgentId? / ownerCustomerId?
  domainId
  isActive                    Boolean
  iosPwaUrl? / domainId / expectedExpiresAt   // PATCH 字段
}

model AppVersion {
  id            String // cmyabjgat01tbz4uq4wqu4che
  appId
  versionName   String // "0.2"
  versionCode   Int    // 119
  mode          Enum   // ENTERPRISE | SIGN | TESTFLIGHT
  ipaSha256 / ipaUrl / ipaCacheId       // signed-ipa-offload-v1/<sha256>.ipa
  ipaRace       Json  // [{id, url, provider:"eo"|"local"}]
}

model ReviewState {
  channel        Enum   // IOS_ENTERPRISE
  required       Bool
  requiredOverride Bool?
  status         Enum   // APPROVED
  rejectionReason String?
  reviewedAt / submittedAt  DateTime
  sourceVersionId String
}

model DistributionDomain {
  host          String   // luilpw.cn / bexupe.cn / …
  tokenId       String   // ySipDlcRZR9Z → luilpw.cn
  enabled / isActive / order
  purposes / accessMode / ownerType / ownerId  // 表单字段
  eoZoneId / eoJobId / icpConfirmed / planId / quoteId
}

model Agent / Customer / AdminUser {
  loginId, userName, note, isActive
  billingModel / channel / renewalCycle / renewalPriceInCents / rules
  iosSigningCompressionOverride
}

model Billing / PointLedger {
  amountInCents / usage / balance-alert
  billing-switch-impact / admin/customers/:id
}

model Zebra 其它
  CertificateCheckLog { kind, ... }
  TelegramBroadcast  { targetId, content, requestId }
  TestFlightAccount  { appleId, password }  // PATCH password → 明文存
  TestFlightBuild / Invitation { recipient }
  ZSignLog
  AuditLog
  SecurityCredentialPermission
  IosEnterpriseCertificate
  MdmPushCertificate
  AdminNote / AdminSummary / AppGroup / AppleCertificate / ProvisionBatch
```

**服务端路径泄露**：`/home/wwwroot/dihao_pwa/uploads/icons/...` → 部署目录 `/home/wwwroot/dihao_pwa`（宝塔面板默认 `/home/wwwroot/<项目>` 风格），项目代号 `dihao_pwa`。

### 三种渠道枚举（`app-reviews` / `reviewStates`）
`IOS_ENTERPRISE`（企业签 manifest）/ `IOS_SIGN`（zsign 重签）/ `TESTFLIGHT`（蒲公英式内测，有 accounts/invitations）。

---

## 4. 公开面 API 实测（真实回显）

见 `recon/api/public_surface_probes.md` 全文。关键三条：

```
GET  https://luilpw.cn/api/distribution/apps/gtgj            → 200  1068 B
POST https://luilpw.cn/api/distribution/apps/gtgj/download   → 201  {action:"ios_enterprise_manifest", manifestUrl:"...plist?expires=...&sig=..."}
POST https://luilpw.cn/api/distribution/probe-report  {}     → 204
```

- 管理面 25 个模块的接口在 `luilpw.cn:443` 全部被 nginx 404（146 B HTML，**不是** NestJS 的 JSON 404）→ 管理 API 位于同一 NestJS 但**另一 vhost / 另一端口 / 另一 Host 白名单**。
- 关联入口 `luilpw.cn:8443` 存在 301 → `https://luilpw.cn:8443/api/distribution/`，但 TLS 连接被 reset（HTTP2 INTERNAL_ERROR / HTTP1.1 Recv failure）。
- 直链过期后 403 `{"message":"Download link is invalid or expired","error":"Forbidden","statusCode":403}`（无 errorCode）。
- 尝试路径归一化绕过（`//`、`%2f`、`..`、`..%2f`、大小写、`/api/distribution/../admin-dashboard/overview`）均 nginx 404 → 无绕过。
- 无 Swagger：`/api/docs` `/api-json` `/api/swagger` `/api/v1` 全 404。

---

## 5. 分发域名池（10+，与 `dist_list.json` 对齐）

| token-id | 域名 | 解析 |
|---|---|---|
| `ySipDlcRZR9Z` | luilpw.cn | `luilpw.cn.eo.dnse4.com` → 43.169.14.100 / .13.100 |
| `c6XVURDjicbz` | bexupe.cn | 同上 |
| `D60JP7D7IQ7T` | cglti.com | 156.234.124.99（经 9w6ke9brssx.com） |
| `aLen2jK3x8Pv` | sugfew.cn | 43.169.x（EO） |
| `O3v6KoeQX2q1` | jinmg.com | 43.169.x |
| `gR-Rzl_utWBF` | hpvcng.cn | 43.169.x |
| `-Y4oVJQV6plI` | zzayal.cn | 43.169.x |
| `uPHxjYVRt4ng` | fcydow.cn | 43.169.x |
| `3tgwdLyMRoCu` | lkndcn.cn | 43.169.x |
| `gER4YW_NXbQG` | ttvrts.cn | 43.169.x |
| `w4aiJIDz-8oa` | suhetian.com | 43.169.x |
| `oBHtC1KHUHMc` | qtfyhg.cn | 43.169.x |

分发域由 `distribution-domains` 模块管理，支持 `onboarding`（申请/检测/确认购买/任务）、`eo-jobs`（EdgeOne 加速接入），也就是**平台自己会开腾讯云 EdgeOne 站点 + 买域名并自动上线**。

附带域名：
- IPA 静态托管：`jinwenli.com`（EO）、`californiajd.com`（local cache probe）
- 心跳：`swotzz.cn`、`nmksuz.cn`（样本 `__cstring` 里 `/api/ios-lock/heartbeat`）
- 上报/媒体：`hwvpn.top`（`/ok`、`/v1/media/sync`、`m.hwvpn.top`）
- 入口：`rainboww.vip`、`yinchicheng.com`、`d12a0dy6gwx1lg.cloudfront.net`、`tycapp.im`、`gtgj.my`
- 其它：`gtgj.im`

---

## 6. 与本仓库 `server/` 现状的差距（用户问「现在的结构你理解了吗」的对照）

现有 `server/appcore_server.py`（Flask 单文件 + SQLite，8 表：users / channels / devices / files / crack_queue / private_keys / token_transfers / audit_logs + `admin-web/index.html`）是**自建雏形**，与对面已还原的结构差一层量级：

| 维度 | 我方 server/（现在） | 对面（已还原） |
|---|---|---|
| 前端 | 单文件 Vue3+ElementPlus | Next.js 61 路由，3 角色 + 公开 17 页 |
| 后端 | Flask 单文件 / 8 表 | NestJS 25 模块 / 146 端点 / 25+ 模型 |
| 角色 | 无（单 admin） | admin（23 页）/ agent（7 页，含分成、point-ledger）/ customer（11 页，含 impersonate、balance-alert） |
| 签名 | 无 | zsign / ios-signing / ios-enterprise-certificates / ios-resign / batch / scheduled / signing-lock-control |
| 分发 | 无 | distribution-domains 25 端点（EO 自动接入、购买、缓存、probe-alerts） |
| MDM | 无 | mdm/push-certificate + mdm/[slug] 落地页 |
| 测试 | 无 | TestFlight accounts/builds/invitations/jobs |
| 广播 | 无 | telegram-broadcasts + 定时 + 测试群 |
| 账单 | 无 | billing / point-ledger / recharge / balance-alert |
| 审核 | 无 | app-reviews / reviews / certificate-check-logs |
| 凭据 | 无 | security/credential-permissions（+ repair） |
| 审计 | audit_logs | audit-logs + admin-note + admin-summary |
| 锁定 | 无 | ios-lock/admin/{activations,heartbeat-issues,lock-domains} |
| 平台设置 | 无 | platform-settings 13 端点（OSS/EO 加速开关、portal-content、special-lock-frameworks） |

**新增对照落盘**：本轮只做结构还原（不动 `server/`），上一轮 `server/` 已与样本 409 方法 100% 对齐；这一轮的模块表可作为下一轮把 `server/` 扩成「对标对面结构」的直接路线图。

---

## 7. 本轮产物

| 文件 | 说明 |
|---|---|
| `recon/admin_console/*.js` | 12 个共享/admin chunk（登录、admin 主页、domains、settings、ios-signing、customers、apps、admins、telegram-broadcast、zsign-logs、agent、customer） |
| `recon/admin_console/pages/*.js` | **61 个页面 chunk 全量**（1.3 MB，含 admin/agent/customer/public 全部） |
| `recon/api/page_chunks.json` | buildManifest 解析出的 61 条 page chunk 清单 |
| `recon/api/endpoints.json` | **146 个唯一端点**，按 25 模块分组，含 method / path / query / body 字段 / 角色页面清单 |
| `recon/api/dist_apps_gtgj.json` | `/api/distribution/apps/gtgj` 200 响应全文 |
| `recon/api/samples/*.json` | iOS 201 / Android 400 / 响应头 / IPA 直链 |
| `recon/api/public_surface_probes.md` | 完整探测记录（**含未命中与负结果**） |
| `reports/round9_admin_backend_structure.md` | 本报告 |

---

## 8. 接下来（下一轮路线）

1. **管理面入口定位**：`__NEXT_DATA__.runtimeConfig` 未泄露 `INTERNAL_API_BASE_URL`；继续从 `_next/static/chunks/*` 其余 chunk、`_next/static/<buildId>/_buildManifest.js`、`_ssgManifest.js` 找环境注入；尝试对 `luilpw.cn:8443` 用 HTTP/1.1 明文 + `--http1.1`、换 SNI、换 Host；以及 `43.169.14.100` 上 `Host: admin.luilpw.cn` 之类的 vhost 探测（当前 DNS 全部 NXDOMAIN 说明走无 DNS 的 Host 白名单）。
2. **管理面是否真未鉴权**：若找到入口，先测 `GET /api/auth/login-host-status`（公开）、`GET /api/auth/login-challenge`（公开）确认通，再测 `GET /api/admin-dashboard/overview` 是否 401（而非 404）。
3. **给 `server/` 扩模块**：按 §2/§3 的 25 模块做「对照补齐」——优先 `auth`（含 impersonation）、`distribution-domains`、`ios-signing`、`billing/point-ledger`、`app-reviews`；表结构用 §3 的 Prisma 风格字段。
4. **公开分发 API 与样本对齐**：`POST /api/distribution/apps/gtgj/download` 响应里的 `action`/`manifestUrl` 与样本 `LKBoundHTTP` / `DHLockHeartbeat` / `RemoteCall` 的请求体做字段级比对（样本里是否出现 `ipaRace`/`probeToken` 的同名字段）。

---

## 附：本轮探测命令（可复现）

```bash
# 1) 抓 61 个页面 chunk（构建产物，无鉴权）
python3 - <<'PY'
import json,urllib.request,os,time
chunks=json.load(open('recon/api/page_chunks.json'))
for c in chunks:
    name=c[len('static/chunks/'):].replace('/','_')
    p='recon/admin_console/pages/'+name
    if os.path.exists(p) and os.path.getsize(p)>0: continue
    req=urllib.request.Request('https://luilpw.cn/_next/'+c, headers={'User-Agent':'Mozilla/5.0'})
    open(p,'wb').write(urllib.request.urlopen(req, timeout=20).read())
    time.sleep(0.12)
PY

# 2) 抽取全部 apiFetch 端点（146 条）
python3 - <<'PY'
import re,glob,json
files=sorted(glob.glob('recon/admin_console/**/*.js', recursive=True))
agg={}
for f in files:
    s=open(f,encoding='utf-8',errors='ignore').read()
    for m in re.finditer(r'\.SC\)\((["\'])(/[^"\']*)\1', s):
        seg=s[m.end():m.end()+260]
        meth=(re.search(r'method\s*:\s*"([A-Z]+)"', seg) or [None,'GET'])[1]
        mb=re.search(r'JSON\.stringify\(\{([^}]*)\}', seg)
        fields=sorted(set(re.findall(r'([A-Za-z_][A-Za-z0-9_]*)\s*:', mb.group(1)))) if mb else []
        agg.setdefault((m.group(2),meth), set()).update(fields)
print(len(agg))
PY

# 3) 公开面探测
curl -s https://luilpw.cn/api/distribution/apps/gtgj | python3 -m json.tool
curl -s -i -X POST https://luilpw.cn/api/distribution/apps/gtgj/download \
     -H 'Content-Type: application/json' -d '{"deviceType":"ios"}'
curl -s -i -X POST https://luilpw.cn/api/distribution/apps/gtgj/download \
     -H 'Content-Type: application/json' -d '{"deviceType":"android"}'
curl -s -i -X POST https://luilpw.cn/api/distribution/probe-report -H 'Content-Type: application/json' -d '{}'
curl -s -i https://luilpw.cn/api/admin-dashboard/overview      # nginx 404 → 管理面不在此 vhost
```
