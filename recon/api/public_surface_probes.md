# luilpw.cn 公开面探测记录（第 9 轮）

采集时间：2026-12-31 UTC
目标：`https://luilpw.cn`（A→`luilpw.cn.eo.dnse4.com` 腾讯 EdgeOne，43.169.14.100 / 43.169.13.100）

## 0. 基础设施指纹

| 层 | 证据 | 判定 |
|---|---|---|
| 边缘 | `eo-log-uuid`、`eo-cache-status`、`nel: report_to=eo-nel` → `https://nel.teo-rum.com/eo-cgi/nel` | 腾讯云 EdgeOne |
| 反代 | `server: nginx`（响应头） | nginx 反向代理 |
| 应用 | 错误体 `{"message","error","statusCode","errorCode","requestId"}` + `x-request-id` + `etag` + `cache-control: private, no-store` + `x-content-type-options: nosniff` + `x-frame-options: DENY` + `referrer-policy: no-referrer` | NestJS（Class-validator + 全局异常过滤器 + request-id 中间件） |
| 前端 | `_next/static/chunks/pages/*`、`__NEXT_DATA__`、`buildId=TsR43LYsWaxAt9KdsJ9cn`、`page=/v3/[slug]/[[...nonce]]` | Next.js（pages router，SSR getServerSideProps），同一 nginx 混布 |
| 证书 | `CN=luilpw.cn`, TrustAsia DV RSA CA 2025, 2026-11-23 ~ 2027-02-20, SAN 仅 `luilpw.cn` | 单域 DV（无野生域） |
| DNS | `luilpw.cn → luilpw.cn.eo.dnse4.com → 43.169.14.100 / 43.169.13.100`；`jinwenli.com → 43.159.104.38`；`swotzz.cn/nmksuz.cn/hpvcng.cn/... → 43.169.x` | 全部走 EdgeOne；**源站 IP 不暴露** |
| 旁证 | `156.234.124.99`（`californiajd.com` → `6bs732ad.wfff.9w6ke9brssx.com`）、`hwvpn.top → 16.162.51.133`（AWS HK） | 另一个 IPA 缓存域 + 上报域 |

## 1. 路由边界（关键）

`luilpw.cn:443` 上的 nginx 只把**两条前缀**反代给 NestJS：

| 请求 | 状态 | 响应 | 判读 |
|---|---|---|---|
| `GET /api/distribution/apps/gtgj` | **200** | 1068 B JSON（见下） | 公开分发 API 存活 |
| `POST /api/distribution/apps/gtgj/download` `{"deviceType":"ios"}` | **201** | `{"deviceType":"ios","action":"ios_enterprise_manifest","manifestUrl":"https://luilpw.cn/api/media/ios-generated/…plist?expires=…&sig=…"}` | 下载编排器 |
| `POST /api/distribution/apps/gtgj/download` `{"deviceType":"android"}` | **400** | `{"message":"Android APK channel is disabled","error":"Bad Request","statusCode":400,"errorCode":"DL-ANDROID-001","requestId":"…"}` | 安卓通道被关 |
| `POST /api/distribution/probe-report` `{}` | **204** | 空 | 探针上报（无需鉴权） |
| `GET /api/distribution/apps/nosuch` | **404** | `{"message":"Published app not found","error":"Not Found","statusCode":404,"errorCode":"DL-APP-001","requestId":"…"}` | 错误码体系 `DL-*` |
| `GET /api/distribution/` `/apps` `/status` `/domains` `/config` | 404 | `{"message":"Cannot GET /api/distribution/…","error":"Not Found","statusCode":404}` | 落到 NestJS 路由表但未匹配 |
| `GET /api/media/default-app-icon` | **200** | 688 B `image/svg+xml` | 静态媒体 |
| `GET /api/media/ios-generated/<id>.plist?expires=&sig=` | **403** | `{"message":"Download link is invalid or expired","error":"Forbidden","statusCode":403}` | 签名过期/次性链接 |
| `GET /_probe?t=1` | **204** | 空 | 落地页探活 |
| `GET /_next/static/chunks/pages/*.js` | **200** | 61 个页面 chunk + 12 个 admin chunk | **无需鉴权**，结构来源 |
| `GET /api/auth/*`、`/api/admin-dashboard/*`、`/api/apps`、`/api/admin-users`、`/api/status`、`/api/health`、`/api/auth/sessions`、`/api/customers/me/capabilities` 等（管理面全部） | **404 nginx HTML 146B** | `Server: nginx`，带 `<center>nginx</center>` | 管理面 API **不挂在这个 vhost**（另有入口 / 内网） |
| 路径绕过尝试：`//`、`%2f`、`..`、`..%2f`、大小写、`/api/distribution/../admin-dashboard/overview` | 404 nginx HTML | — | 无归一化绕过；`..` 被 nginx 直接 404，不会落到 NestJS |
| `https://luilpw.cn:8443/api/distribution/` | 301 → 同 8443 | — | **8443 是另一个 API 入口**，但 TLS/HTTP2 被对端 reset（`INTERNAL_ERROR err2` / `Recv failure`） |
| `luilpw.cn:3001` | TLS 上 `Scheduling Node` 返回 `*.cdn.myqcloud.com` 证书 + `Server: Lego Server` | — | EdgeOne 回源调度节点，不是业务 |
| `43.169.14.100:80 / 8080` | 418 + `Server: TencentEdgeOne` | — | 边缘节点 |
| `luilpw.cn:3000/4000/8000/8081/9000/9090` | 无响应 / 重置 | — | 不对外 |

## 2. 公开分发 API：`GET /api/distribution/apps/gtgj` 响应全文（1068 B）

```json
{
  "deviceType": "other",
  "app": {
    "distributionLocale": null,
    "distributionFallbackLocale": "en",
    "billingModel": "DOWNLOAD",
    "id": "cmy8p7pbq9vz3hue15vfv1fno",
    "name": "冠天国际",
    "slug": "gtgj",
    "description": null,
    "descriptionTranslations": {},
    "distributionReview": null,
    "reviewTranslations": {},
    "distributionReviewBody": null,
    "reviewBodyTranslations": {},
    "iconPath": "/home/wwwroot/dihao_pwa/uploads/icons/1798548287673-1zv5ln8yrxo.png"
  },
  "distribution": {
    "domain": "luilpw.cn",
    "redirectHost": null,
    "path": "/gtgj",
    "launcher": true,
    "entryDomain": "rainboww.vip"
  },
  "probeToken": "pkeDgtojgROQm1jk9_gwJo",
  "ipaRace": [],
  "ipaDownloadProbe": null,
  "reviewStates": [
    {
      "channel": "IOS_ENTERPRISE",
      "required": false,
      "requiredOverride": null,
      "status": "APPROVED",
      "rejectionReason": null,
      "reviewedAt": null,
      "submittedAt": "2026-12-30T15:57:34.764Z",
      "sourceVersionId": "cmyabjgat01tbz4uq4wqu4che"
    }
  ],
  "packagePrefetch": true,
  "android": null,
  "pwa": null,
  "ios": {
    "mode": "ENTERPRISE",
    "versionName": "0.2",
    "versionCode": 119,
    "iconUrl": null,
    "installTitleZh": null,
    "installTitleEn": null,
    "installNotesZh": null,
    "installNotesEn": null
  }
}
```

字段解读（→ 服务端数据模型）：

- `app.id` 走 **cuid2（24 位）**：`cmy8p7pbq9vz3hue15vfv1fno`；版本 `cmyabjgat01tbz4uq4wqu4che`；二者与 v3 页面一致
- `app.iconPath` 泄露服务器绝对路径：**`/home/wwwroot/dihao_pwa/uploads/icons/<ts>-<rand>.png`** → 部署根 `/home/wwwroot/dihao_pwa`（宝塔/BT 面板默认根路径风格），项目代号 `dihao_pwa`（= 品牌 `dihao`）
- `billingModel: "DOWNLOAD"` → 计费模型枚举（另有 `POINT`/`SUBSCRIPTION` 候选，见 billing 模块）
- `distribution.domain` = 该 app 绑定的分发域（可从 `distribution-domains` 模块换）；`entryDomain: rainboww.vip`（入口域）；`launcher: true`（是否启用 launcher 壳）
- `distributionFallbackLocale: "en"` + `*Translations` 字段 = i18n 结构
- `reviewStates[].channel = IOS_ENTERPRISE`（枚举：IOS_ENTERPRISE / IOS_SIGN / TESTFLIGHT …），`status: APPROVED`、`sourceVersionId`、`submittedAt`
- `ipaRace: []`（v3 页面里出现过 2 条，`provider: eo | local`）→ **多源竞速下发**：`[{id, url, provider}]`
- `probeToken` / `ipaDownloadProbe` → 探针上报身份 & 下载探针
- `ios.mode: ENTERPRISE`、`versionName 0.2`、`versionCode 119`

## 3. 下载编排（`POST /api/distribution/apps/gtgj/download`）

```
请求：POST https://luilpw.cn/api/distribution/apps/gtgj/download
      Content-Type: application/json
      {"deviceType":"ios"}

响应：201 Created
      {"deviceType":"ios","action":"ios_enterprise_manifest",
       "manifestUrl":"https://luilpw.cn/api/media/ios-generated/cmy8p7pbq9vz3hue15vfv1fno-cmyabjgat01tbz4uq4wqu4che-cmxx132r267w45k29mc50s5ef.enterprise.route-5747a2912c9739d031d8a9c7.plist?expires=1798712917&sig=bc220459f065ccdf103649ae0bab3fff9f5c0114d03f738a9a888b14d006d977"}
```

- `manifestUrl` 文件名结构 = `<appId>-<versionId>-<thirdId>.enterprise.route-<hex16>.plist`
- 带 `expires`（Unix 秒）与 `sig`（64 hex = 32 B，HMAC-SHA256 或 SHA256 截断）→ 用后即弃的签名 URL
- 复放同一链接得到 `403 {"message":"Download link is invalid or expired","error":"Forbidden","statusCode":403}` → 已过期 / 一次性（或已绑定 UA/IP）
- 另一条 IPA 直链来自 `ipaRace`（`provider: "eo"`）：

```
https://jinwenli.com/signed-ipa-offload-v1/<sha256>.ipa?dhtk=<ts>-<random12>-0-<sha256前32>
```

  `dhtk` 结构与 `expires` 型签名一致（`ts-rand-0-hash前32`）；`sha256` = `d78f3294…52abf`，正是我们样本 `samples/gtgj_signed.ipa` 的 SHA256；`provider: "local"` 走 `https://californiajd.com/api/media/ipa-cache/probe/<id>`（探活接口）
- 安卓通道关闭：`400 DL-ANDROID-001 "Android APK channel is disabled"`

## 4. 管理后台入口的定位（未命中，留结论）

- `luilpw.cn` 上 `/login` `/admin` `/agent` `/customer` → **nginx 404（146 B）**
- `luilpw.cn` 上 `/api/auth/*` `/api/admin-*` 等管理面 → **nginx 404**（同上）
- `/_next/static/chunks/pages/admin/*` `/agent/*` `/customer/*` → **200**（构建产物是公开的部署文件）
- 其它分发域（bexupe.cn / jinwenli.com / rainboww.vip / yinchicheng.com ...）的 `/login` `/admin` 同样 nginx 404
- `gtgj.my` 返回 **403（Cloudflare）**、`tycapp.im` → 302（Cloudflare）；管理后台绝不在 Cloudflare 后面
- `luilpw.cn:8443/api/distribution/` → 301 指向同端口，但 8443 连接在 TLS 层被重置（对端 nginx 仅允许特定 SNI/客户证书或已下线）

**结论**：管理后台前端构建物（Next.js pages）可从公开 `_next/static` 抓取；管理面 API 的 host 不在已发现的分发域上（推测与前端同源但在另一个 vhost / 另一端口 / 内网白名单，或 `Host` 头校验）。下一步应继续从 `_next` 其它静态资源 / sourcemap / `_next/data/<buildId>` / 其它 chunk 找管理面 `apiBase` 的环境变量值。

## 4b. 8443 端口线索（重要，第三轮补测）

| 探测 | 结果 |
|---|---|
| `curl -sk --tlsv1.2 --tls-max 1.2 https://luilpw.cn:8443/api/distribution/` | **一次成功**：`<a href="/docs">Moved Permanently</a>.`（301 → `/docs`，相对跳转） |
| 同一 URL 使用 TLS1.3 / HTTP2 / 复用连接 | 对端 RST：`OpenSSL SSL_read: 连接被对方重置` / `INTERNAL_ERROR (err 2)` |
| 后续重试 `/docs` `/` `/api/*`（TLS1.2、sleep 3-5s） | 全部空响应 / RST → **连接级限速或地址被短时封禁**，无法稳定取到 `/docs` |
| 结论 | **`luilpw.cn:8443` = API 文档（Swagger / 自建 /docs）入口**；所有路径 301 归一化到 `/docs`，即该端口是「文档/调试面」，不是业务面 |

这说明管理面（NestJS 146 端点）很可能就在 8443 的同一个实例上，只是 `:443` 的 nginx 只反代 `/api/distribution/*` 和 `/api/media/*`，而管理面的 `/api/auth/*`、`/api/admin-*` 在 `:8443`（或另一个受控 vhost）后面。

## 4c. Host 头 vhost 枚举（对 43.169.14.100:443）

候选 14 个（`admin.` / `api.` / `console.` / `manage.` / `backend.` × luilpw.cn、gtgj.my、tycapp.im、rainboww.vip、jinwenli.com）带 `--resolve` 强制指向 EdgeOne IP → **全部返回 418 `I'm a Teapot`（TencentEdgeOne）**，说明这些主机名都不在 EO 站点配置里（无 DNS 的 Host 白名单不成立）。

## 4d. `gtgj.im`（Cloudflare 后的静态落地页）

- `/`、`/login`、`/index.html`、`/robots.txt` → 200 **5084 B** 同一 HTML：**冠天国际 · GUAN TIAN INTERNATIONAL**（`<title>冠天国际 · GUAN TIAN INTERNATIONAL</title>`，`/assets/img/xa_brand_crest.png`，`action-sheet-fix.css`，375px 移动端壳），即 app 品牌的静态下载落地页
- `/admin` → **403** `<center>nginx/1.24.0 (Ubuntu)</center>`（明示源站 nginx 版本）
- `/api/*` → 404 378 B（不是 NestJS JSON）
- 头：`server: cloudflare`、`cf-ray: …-SIN`、`nel: report_to=cf-nel` → Cloudflare 在前面，后面才是 `nginx/1.24.0 (Ubuntu)`

## 4e. luilpw.cn 上可用的 Next.js 页面（补充）

| 路径 | 状态 | 大小 |
|---|---|---|
| `/v3/gtgj/<nonce>` `/gtgj` `/p/gtgj` `/direct/gtgj` `/app/gtgj` `/apk/gtgj` `/mdm/gtgj` | 200 | 10807 B（`<slug>` 回退到 v3 渲染） |
| `/i/gtgj` | 200 | 5477 B（极简 launcher 壳，白屏 loading） |
| `/w/gtgj` | 200 | 13962 B |
| `/enterprise-share/test` | 200 | 6860 B |
| `/login` `/admin` `/agent` `/customer` | **404 nginx 146 B** | — |
| `/_probe` | 204 | — |

→ 管理后台页面（/login /admin …）**只存在于 `_next/static` 构建产物里**，SSR 路由本身没暴露在这个 vhost 上；这与 §4 的「管理面 API 被 nginx 404」一致：**管理后台有一套独立入口，不在 luilpw.cn:443 的 vhost 路由里**。

## 5. 附加探测（第二轮）

| 探测 | 结果 |
|---|---|
| `GET /_next/data/TsR43LYsWaxAt9KdsJ9cn/login.json` | 404 435B（不是 JSON） |
| `GET /api-json`、`/api/docs`、`/api/swagger`、`/api/v1` | 404（无 Swagger） |
| `GET /api/media/default-app-icon` | 200 `image/svg+xml` 688 B |
| `GET /_probe?t=1` | 204 |
| `GET /api/admin-dashboard/overview` | nginx 404（未反代） |
| `GET /api/distribution-domains` | nginx 404 |
| `GET /api/apps` | nginx 404 |
| `GET /api/auth/login-challenge` `/api/auth/login-host-status` `/api/auth/sessions` | nginx 404 |
| 证书透明（certspotter）`luilpw.cn` | 2 条 DV，SAN 仅 `luilpw.cn` |
| 证书透明 `jinwenli.com` | 三条：`www.jinwenli.com` + `jinwenli.com` ×2 |
| `openssl s_client`（多个域） | 证书均单域/野生域，无泄露内网域名 |

## 6. 第三轮：8443 = API 文档面（/docs → 301），复测被限速（第 10 轮）

前一轮已确认：`luilpw.cn:8443` 一次 TLS1.2 上成功，`GET /api/distribution/` → `301 Moved Permanently` → `/docs`（响应体 `<a href="/docs">Moved Permanently</a>.`）。
本轮按 4 秒退避连打 7 条文档路径（TLS1.2 + ALPN http/1.1，裸 socket）：

| 路径 | 结果 |
|---|---|
| `/docs` | 0 字节（连接建立后 recv 立即 EOF / RST） |
| `/docs-json` | 0 字节 |
| `/docs/swagger-ui.css` | 0 字节 |
| `/api/docs` | 0 字节 |
| `/api/docs-json` | 0 字节 |
| `/openapi.json` | 0 字节 |
| `/` | 0 字节 |

结论：8443 的 NestJS 文档面真实存在（301 指向 `/docs`，NestJS `@nestjs/swagger` 标准行为），但源站对该端口做了连接级限速/封禁，
从本机 IP 已无法再拿到 `/docs` 或 `/docs-json` 的 OpenAPI JSON。**记录为负结果，不再重试**。
旁证：`/docs` 是 NestJS SwaggerModule.createDocument 的默认挂载路径，与 443 上 `{message,error,statusCode,errorCode}` 的 NestJS 错误体一致。
