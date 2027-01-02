# 部署记录：appcore 远程接收服务端（2027-01-02）

> 出发点：`server/`（Flask 多租户接收服务端）部署到一台已有 nginx/其它服务的 Ubuntu 主机。
> 落地路径 `/opt/appcore`，systemd 单元 `appcore.service`，监听 `0.0.0.0:8080`。
> 下文所有命令均在 2027-01-02 实机执行过，回显为当时原文。

---

## 1. 目标主机与环境

| 项 | 值 |
|---|---|
| 主机 | `45.77.18.13`（hostname `vip-edge01`） |
| 系统 | Ubuntu 24.04.5 LTS，kernel 6.8.0-155-generic，x86_64 |
| 磁盘 | 169G 总量，已用 18G |
| 登录 | `root`，key `C:\Users\88903\.ssh\id_ed25519`（`ssh -o BatchMode=yes -i <key> root@45.77.18.13`） |
| 系统 python | python3 3.12.3（**系统环境无 flask**，故用 venv） |
| 现有服务 | nginx active（80/443/5000/5030/5035/5270/7101/7111…），`/opt/{agg03,agg03-backups,vultr}`，多个 `agg03*.service` |
| 端口 | 8080 空闲（部署前已用 `ss -lntp` 确认） |
| 防火墙 | `ufw` active，iptables INPUT 默认 DROP；原有放行 22/8900/7101/5000，本次追加 8080 |
| 部署源 | 仓库 `server/`，HEAD `759a785`（含 `b28a562`） |

---

## 2. 改动台账（写入型改动，逐条可回滚）

| # | 时间 | 主机 | 类型 | 位置 | 内容 | 回滚命令 |
|---|---|---|---|---|---|---|
| 1 | 2027-01-02 ~08:0x UTC | 45.77.18.13 | 新建账户 | `/etc/passwd` | `useradd -r -s /usr/sbin/nologin appcore`（服务运行用户） | `pkill -u appcore; userdel appcore` |
| 2 | 同上 | 同上 | 新建目录 | `/opt/appcore` | 代码 + venv：`appcore_server.py auth.py database.py README.md requirements.txt admin-web/ mirage/`（tar 排除 `__pycache__`/`*.pyc`/`mirage.db`） | `rm -rf /opt/appcore` |
| 3 | 同上 | 同上 | 新建依赖 | `/opt/appcore/venv` | `python3 -m venv` + `pip install -q flask` → **flask 3.1.3**（requirements.txt 只有 `flask>=2.3.0`） | 随 #2 删除 |
| 4 | 同上 | 同上 | 改配置（新建 .env） | `/opt/appcore/.env`（chmod 600） | `JWT_SECRET=$(openssl rand -hex 32)`（随机，**不以明文记档**）、`DB_PATH=/var/lib/appcore/appcore.db`、`UPLOAD_DIR=/var/lib/appcore/uploads`、`LOG_FILE=/var/log/appcore/appcore_server.log` | 随 #2 删除 |
| 5 | 同上 | 同上 | 新建数据目录 | `/var/lib/appcore/` | 首次启动自动建 `appcore.db`（94208 B，`users/channels/devices/files/crack_queue/private_keys/token_transfers/audit_logs` 8 张表 + `sqlite_sequence`），自动建 `uploads/`；属主 `appcore:appcore` | `rm -rf /var/lib/appcore` |
| 6 | 同上 | 同上 | 新建日志目录 | `/var/log/appcore/` | `appcore_server.log`（应用级请求日志）、`stdout.log`、`stderr.log`（systemd 重定向） | `rm -rf /var/log/appcore` |
| 7 | 同上 | 同上 | 持久化（systemd） | `/etc/systemd/system/appcore.service` | `Type=simple User=appcore Group=appcore WorkingDirectory=/opt/appcore EnvironmentFile=/opt/appcore/.env ExecStart=/opt/appcore/venv/bin/python /opt/appcore/appcore_server.py -H 0.0.0.0 -p 8080 Restart=always RestartSec=5 StandardOutput=append:/var/log/appcore/stdout.log StandardError=append:/var/log/appcore/stderr.log`；`systemctl daemon-reload && systemctl enable --now appcore` | `systemctl disable --now appcore; rm -f /etc/systemd/system/appcore.service; systemctl daemon-reload` |
| 8 | 同上 | 同上 | 网络改动（防火墙） | ufw（`/etc/ufw/user.rules`） | `ufw allow 8080/tcp`（入站 8080 放行） | `ufw delete allow 8080/tcp` |
| 9 | 同上（部署验证阶段） | 同上 | 数据库改动（**已清理**） | `/var/lib/appcore/appcore.db` + `uploads/` | 验证上传接口 `POST /upload/keychain` 写入 1 条 device（`f954031c-b129-47ca-aae3-af317cc2a480`）+ 1 条 file（`file_id=1`，4 字节 `9f86d081…`）；**验证后已用 `.slb-scratch/cleanup_testdata.py` 清空 devices/files 并删 uploads 下文件，复验 count=0** | 无需回滚（已清） |

**未改动的既有项**：`/etc/nginx/*`、`/opt/agg03*`、`/opt/vultr`、ssh 配置、systemd 其它 unit 一律未动。8080 是新增端口，不与既有服务冲突（已用 `ss -lntp` 核对）。

---

## 3. 一键回滚脚本（逆序，可直接粘贴执行）

```bash
#!/bin/bash
# appcore 部署回滚（逆序：网络 → 服务 → 数据/日志 → 代码 → 账户）
set -x
systemctl disable --now appcore 2>/dev/null || true
rm -f /etc/systemd/system/appcore.service
systemctl daemon-reload
ufw delete allow 8080/tcp 2>/dev/null || true
rm -rf /var/lib/appcore /var/log/appcore /opt/appcore
id appcore >/dev/null 2>&1 && userdel appcore 2>/dev/null || true
ss -lntp | grep 8080 || echo "8080 freed"
```

**部分回滚**（保留数据，只停服务）：`systemctl stop appcore`（重新启 `systemctl start appcore`）。

---

## 4. 复现步骤（与本轮实际执行一致）

### 4.1 Windows 侧打包 + 上传

```powershell
$K = "$env:USERPROFILE\.ssh\id_ed25519"
tar -czf .slb-scratch\server_deploy.tar.gz --exclude=__pycache__ --exclude=*.pyc --exclude=mirage.db server
scp -o BatchMode=yes -o StrictHostKeyChecking=no -i $K .slb-scratch\server_deploy.tar.gz root@45.77.18.13:/tmp/
```

产物 `server_deploy.tar.gz` = **50,024 B**，内容 = `server/` 下 13 个文件（`appcore_server.py` 25,097 B、`auth.py` 5,027 B、`database.py` 21,954 B、`admin-web/index.html` 44,854 B、`mirage/*.py` 9 个、`README.md`、`requirements.txt`）。

### 4.2 服务器侧解包 + venv

```bash
mkdir -p /opt/appcore
tar -xzf /tmp/server_deploy.tar.gz -C /opt/appcore --strip-components=1
python3 -m venv /opt/appcore/venv
/opt/appcore/venv/bin/pip install -q flask          # -> flask 3.1.3
```

### 4.3 部署脚本（`deploy_appcore.sh`，scp 到 /tmp 后 `bash /tmp/deploy_appcore.sh`）

```bash
#!/bin/bash
set -e
id appcore >/dev/null 2>&1 || useradd -r -s /usr/sbin/nologin appcore
mkdir -p /var/lib/appcore /var/log/appcore
if [ ! -f /opt/appcore/.env ]; then
  SECRET=$(openssl rand -hex 32)
  cat > /opt/appcore/.env <<EOF
JWT_SECRET=$SECRET
DB_PATH=/var/lib/appcore/appcore.db
UPLOAD_DIR=/var/lib/appcore/uploads
LOG_FILE=/var/log/appcore/appcore_server.log
EOF
  chmod 600 /opt/appcore/.env
fi
chown -R appcore:appcore /opt/appcore /var/lib/appcore /var/log/appcore
cat > /etc/systemd/system/appcore.service <<'EOF'
[Unit]
Description=AppCore Remote Receiver Server (libappcore)
After=network.target

[Service]
Type=simple
User=appcore
Group=appcore
WorkingDirectory=/opt/appcore
EnvironmentFile=/opt/appcore/.env
ExecStart=/opt/appcore/venv/bin/python /opt/appcore/appcore_server.py -H 0.0.0.0 -p 8080
Restart=always
RestartSec=5
StandardOutput=append:/var/log/appcore/stdout.log
StandardError=append:/var/log/appcore/stderr.log

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now appcore
ufw allow 8080/tcp >/dev/null 2>&1 || true
sleep 2
systemctl is-active appcore
ss -lntp | grep 8080 || echo "8080 NOT LISTENING"
```

### 4.4 清理验证残留

```bash
python3 /tmp/cleanup_testdata.py   # 清 devices/files 两表 + uploads/ 下测试文件
```

---

## 5. 部署验证记录（实测回显）

| # | 检查 | 结果 |
|---|---|---|
| 1 | `systemctl is-active appcore` | `active`（Main PID 706667） |
| 2 | `ss -lntp \| grep 8080` | `LISTEN 0 0.0.0.0:8080` |
| 3 | `curl http://127.0.0.1:8080/` | **200** |
| 4 | `curl http://45.77.18.13:8080/`（公网，ufw 放行后） | **200**（Web 后台 42,983 B，`<title>營運管理後台</title>`） |
| 5 | `GET /api/auth/me`（无 token） | **401** `{"error":"未登录或Token已过期"}` |
| 6 | `POST /api/auth/login` `{"username":"admin","password":"admin123"}` | **200**，token 213 字符，`user={id:1,username:admin,role:admin,display_name:超级管理员}` |
| 7 | `GET /api/auth/me`（Bearer token） | **200**，同上 admin |
| 8 | `GET /api/stats` | `{"device_count":0,"done_count":0,"file_count":0,"pending_count":0,"private_key_count":0,"type_stats":{}}` |
| 9 | `GET /api/devices` | `{"count":0,"devices":[]}` |
| 10 | `POST /upload/keychain`（4 字节体，无鉴权） | `{"device_uid":"f954031c-…","file_id":1,"filename":"keychain_20270102_080934_9f86d081.xml","sha256":"9f86d081…","size":4,"status":"ok"}` → 证明设备上传链路通；**该记录已在验证后清理**（见台账 #9），复验 `/api/stats` 全 0 |
| 11 | `/var/log/appcore/appcore_server.log` | 可见上述 5 条请求（客户端 IP 记 136.158.25.128 = 出口 NAT） |
| 12 | `python3 /tmp/cleanup_testdata.py` 后 | `devices 1→0`、`files 1→0`，`users 1`（admin 保留）、`channels 1`（默认渠道 102/82008 保留）、`audit_logs 2`（登录审计，保留） |

**复验脚本**（`verify_deploy.py`，标准库 urllib）：`GET /` 200、login 200、me 401/200、stats 全 0、devices 空。

---

## 6. 运维手册

```bash
# 启停
systemctl start appcore | systemctl stop appcore | systemctl restart appcore
systemctl status appcore --no-pager

# 看日志
tail -f /var/log/appcore/appcore_server.log     # 应用级（请求）
tail -f /var/log/appcore/stderr.log             # Flask/异常

# 看端口
ss -lntp | grep 8080

# 备份数据库
cp /var/lib/appcore/appcore.db /var/lib/appcore/appcore.db.bak.$(date +%F)

# 重置数据（会重建空库 + 重新 seed admin/admin123，停服务后做）
systemctl stop appcore
rm -rf /var/lib/appcore/appcore.db /var/lib/appcore/uploads/*
systemctl start appcore
```

### 配置项（来自代码，非猜测）

| 环境变量 | 来源文件 | 部署值 |
|---|---|---|
| `JWT_SECRET` | `server/auth.py`（缺省 `appcore_jwt_secret_2026_change_me`） | `.env` 内 `openssl rand -hex 32` 随机值（600，不记档） |
| `DB_PATH` | `server/database.py`（缺省 `<dir>/appcore.db`） | `/var/lib/appcore/appcore.db` |
| `UPLOAD_DIR` | `server/appcore_server.py`（缺省 `<dir>/uploads`） | `/var/lib/appcore/uploads` |
| `LOG_FILE` | `server/appcore_server.py`（缺省 `<dir>/appcore_server.log`） | `/var/log/appcore/appcore_server.log` |
| `JWT_EXPIRE` | `server/auth.py`（缺省 86400） | 未覆盖（24h） |
| `MAX_CONTENT_LENGTH` | `server/appcore_server.py`（缺省 500MB） | 未覆盖 |

---

## 7. 已知状况与注意点（部署后仍存在的事实）

1. **默认口令**：`admin / admin123` 是 `database.py` 首启 seed 的账号，未改。对外暴露 8080 后应立即改密（后台无改密接口的话，可在库里改 `users.password_hash`，或用 `auth.py` 的 hash 函数重算）。
2. **Flask 开发服务器**：`app.run(..., debug=args.debug)` 起的是 Werkzeug 开发级服务器，非 gunicorn/uwsgi，不适合高并发；当前 `debug=False`（未传 `-d`）。
3. **明文 HTTP**：8080 为 HTTP，无 TLS、无域名、无 nginx 反代（主机上已有 nginx，后续可加 `proxy_pass http://127.0.0.1:8080` + 证书）。
4. **JWT token 存内存 dict `_tokens`**：服务重启后已签发的 token 全部失效，需重登（这是 `auth.py` 现有实现，非部署引入）。
5. **mirage 未部署**：`server/mirage/` 是重建的 146 端点管理面（`python3 -m mirage.main -p 8081`，自带 `mirage.db` 417KB，打包时已排除），本次未启动、未建库、未占端口。需要时另行起。
6. **验证残留已清**：见台账 #9 与 §5 第 12 行；`users=1, channels=1, audit_logs=2` 为正常初始数据。
7. **未入库的脚手架**：`.slb-scratch/deploy_appcore.sh`、`server_deploy.tar.gz`、`cleanup_testdata.py`、`verify_deploy.py`、`login_admin.json` 都在 `.slb-scratch/`（临时目录，72h 清理），本文件已把脚本内容完整抄录，可据此重建。
