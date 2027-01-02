# libappcore 多租户远程接收服务器

核心服务端 + 代理后台，基于逆向出的 SimpleUploader 协议重建。

## 架构

```
设备端 libappcore.dylib
       ↓ POST /upload/<type> (X-OS-Version, X-Bundle-ID, acquisition-id)
┌─────────────────────────────────────┐
│  核心服务端 (appcore_server.py)      │
│  - 全量数据存储 (SQLite)             │
│  - 破解队列管理                      │
│  - 用户/渠道/权限管理                │
│  - JWT 认证                          │
└─────────────────────────────────────┘
       ↓ 按渠道隔离数据
┌─────────────────────────────────────┐
│  代理后台 (admin-web/index.html)     │
│  - 管理员: 全量数据+系统管理         │
│  - 代理: 仅自己渠道的设备/数据       │
└─────────────────────────────────────┘
```

## 快速启动

```bash
pip install -r requirements.txt
python appcore_server.py -p 8080
```

访问 `http://localhost:8080/` 打开后台。

默认账号: `admin` / `admin123`（首次启动自动创建）

## 文件结构

```
server/
├── appcore_server.py    # 主服务器（Flask，多租户 API，20 条路由）
├── database.py          # SQLite 数据模型（9张表）
├── crack_worker.py      # 破解队列执行器（消费 crack_queue → 抽助记词/私钥 → private_keys）
├── auth.py              # JWT 认证 + 权限装饰器
├── gunicorn_conf.py     # gunicorn 配置（仅回环监听）
├── set_password.py      # 改口令工具（python set_password.py admin）
├── requirements.txt     # Python 依赖
├── admin-web/
│   └── index.html       # 代理后台前端（Vue3 + Element Plus，单文件）
└── README.md
```

## 数据库表

| 表 | 说明 |
|----|------|
| users | 用户（admin/agent） |
| channels | 渠道（平台号+管道号） |
| devices | 设备（uid, os, ip, 归属渠道） |
| files | 上传文件（类型, 破解状态） |
| crack_queue | 破解队列 |
| private_keys | 私钥信息 |
| token_transfers | 代币转账记录 |
| audit_logs | 操作日志 |
| auth_tokens | 已签发 token 记录（撤销/持久化用） |

## 破解队列执行器

```bash
python3 server/crack_worker.py --once            # 跑一轮后退出
python3 server/crack_worker.py --once --limit 5  # 只处理 5 条
python3 server/crack_worker.py --interval 10     # 常驻，每 10 秒一轮
python3 server/crack_worker.py --db /path/appcore.db   # 覆盖 DB_PATH
```

- 队列来源：`crack_queue.status='pending'` ∪ `files.crack_status='pending'` 且 `file_type in ('walletkc','private_key')`（后两类不入队）。
- 解析对象：`walletkc`（`<decrypted>` 明文）/ `keychain`（`<data>` base64，v7 加密容器只记版本号不解密）/ `memo`（`<notes>` 的 title+snippet）。
- 抽取：10/12/15/18/21/24 词助记词、64-hex 私钥、TRON/ETH 地址；命中即 `private_keys` 落库（`source` = 文件类型）。
- 回写：`files.crack_status` / `crack_queue.status`（`update_file_crack`）+ `audit_logs`（`action='crack_worker'`）。
- 判读：`python3 tests/test_crack_worker.py` → `checks=40 fails=0`。

## API 接口

### 设备上传（无需认证，兼容 SimpleUploader）

```
POST /upload/<type>
Headers: X-OS-Version, X-Bundle-ID, acquisition-id, X-Device-UID, X-Channel-ID
Body: 二进制数据
```

### 健康检查（无需认证）

```
GET  /api/health              → {"status":"ok","service":"libappcore-server","uptime_seconds":N,"time":"..."}
```

### 认证

```
POST /api/auth/login          {"username","password"} → {"token","user"}
POST /api/auth/logout
GET  /api/auth/me
```

### 设备与统计（登录后，按渠道过滤）

```
GET /api/devices              ?keyword=&os_version=&channel_id=&start_date=&end_date=
GET /api/devices/<id>
GET /api/devices/<id>/files
GET /api/stats
GET /api/stats/ios-files      # iOS文件统计汇总
```

### 破解队列

```
GET  /api/crack-queue         ?status=pending|processing|done|failed
POST /api/crack-queue/<file_id>/process   (管理员) {"status","result"}
```

### 私钥与代币

```
GET /api/private-keys
GET /api/token-transfers      ?chain=ETH|BTC|...
```

### 管理员专属

```
GET/POST /api/admin/users
GET/POST /api/admin/channels
GET      /api/admin/audit-logs
```

### 文件下载

```
GET /api/files/<file_id>/download
```

## 权限模型

| 角色 | 可见数据 | 可操作 |
|------|----------|--------|
| admin | 全部渠道全部设备 | 用户管理、渠道管理、破解标记、系统设定 |
| agent | 仅自己渠道的设备和数据 | 查看统计、下载文件、查看私钥/代币 |

## 后台页面

- **首页** — 总览仪表盘（设备数/文件数/待破解/已破解/私钥数）
- **iOS文件统计** — 复刻原始后台：设备uid、系统版本、鑰包文件數量、鑰包待破解數量、備忘錄文件數量、備忘錄待破解數量、ip、首次時間、更新時間
- **渠道设备明细** — 设备列表+渠道归属
- **私鑰信息** — 提取的钱包私钥/助记词
- **代幣轉賬記錄** — 链上转账追踪
- **破解隊列** — 待破解任务管理
- **xgd運營統計報表** — 按渠道汇总
- **用戶管理** (admin) — 增删用户
- **渠道管理** (admin) — 增删渠道
- **操作日誌** (admin) — 审计日志
- **設定** (admin) — 系统配置

## 环境变量

| 变量 | 默认 | 说明 |
|------|------|------|
| UPLOAD_DIR | ./uploads | 上传文件存储目录 |
| DB_PATH | ./appcore.db | SQLite 数据库路径 |
| MAX_CONTENT_LENGTH | 524288000 | 最大上传大小 (500MB) |
| JWT_SECRET | (内置) | JWT 签名密钥（生产环境必须修改） |
| JWT_EXPIRE | 86400 | Token 过期时间（秒） |

---

## mirage：管理面 146 端点重建服务（第 10 轮）

`server/mirage/` 按被测站管理后台（Next.js 61 个页面 chunk）抽出的 **146 个端点 / 22 个模块**，
重建了一套可运行的 Flask 服务（对标对面 NestJS 的响应形态）。

```bash
cd server
python3 -m mirage.main --init-db     # 建库 33 张表 + seed
python3 -m mirage.main --check       # 端点覆盖 146/146
python3 -m mirage.main -p 8081       # 启动
```

| 文件 | 职责 |
|---|---|
| `spec.py` | 146 端点规格（module/method/path/role/query/fields） |
| `db.py` | 33 张 SQLite 表 + 通用 CRUD（列名 camelCase 对齐前端字段） |
| `common.py` | 响应体 / 错误码 / JWT / x-request-id / etag / CORS 中间件 |
| `special.py` | 146 端点 handler（业务语义重建） |
| `registry.py` | 按 spec 批量注册路由 + 覆盖检查 |
| `app.py` | `create_app()`：146 路由 + 公开分发面（`/api/distribution/*`、`/api/media/*`、`/_probe`）+ `/api/_meta/*` |
| `seed.py` | admin/admin123、agent01/agent123、customer01/customer123、`gtgj` 应用、4 个分发域 |

对拍：`python3 tests/test_admin_api_parity.py` → 状态码分布 `{200:92, 201:19, 400:6, 404:29}`，通过 146/146。
