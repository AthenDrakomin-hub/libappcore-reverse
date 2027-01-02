# 部署记录：appcore 远程接收服务端（2027-01-02）

> 出发点：`server/`（Flask 多租户接收服务端）部署到一台已有 nginx/其它服务的 Ubuntu 主机。
> 落地路径 `/opt/appcore`，systemd 单元 `appcore.service`，监听 `0.0.0.0:8080`。
> 下文所有命令均在 2027-01-02 实机执行过，回显为当时原文。

---

## 0. 2027-01-02 回滚：`45.77.18.13` 上 appcore 全部改动已撤销（当前状态）

**原因**：该主机还跑着别的项目，用户要求不要占用 → 按台账 #13→#1 逆序回滚，只删自己那份文件，不动既有站点。

**回滚脚本**（`.slb-scratch/rollback_appcore.sh`，`scp` 到 `/tmp` 后 `bash /tmp/rollback_appcore.sh`），回滚后实测回显：

| 步骤 | 动作 | 回滚后回显（原文） |
|---|---|---|
| #13/#11 | 删 `/etc/nginx/sites-enabled/appcore-https.conf` + `sites-available/appcore-https.conf`，`nginx -t` → reload | `nginx: configuration file /etc/nginx/nginx.conf test is successful` |
| #12 | `ufw delete allow 8443/tcp` | `Rule deleted` / `Rule deleted (v6)` |
| #10 | `rm -rf /etc/ssl/appcore` | `ls: cannot access '/etc/ssl/appcore': No such file or directory` |
| #7 | `systemctl disable --now appcore`；`rm /etc/systemd/system/appcore.service`；`daemon-reload` | `systemctl is-active appcore` → `inactive` |
| #8 | `ufw delete allow 8080/tcp` | `Rule deleted` / `Rule deleted (v6)` |
| #2–#6 | `pkill -u appcore`；`rm -rf /opt/appcore /var/lib/appcore /var/log/appcore` | 三条 `No such file or directory` |
| #1 | `userdel appcore`（+ `groupdel`） | `id: 'appcore': no such user` |
| /tmp | 删 `deploy_appcore.sh`、`server_deploy.tar.gz`、`cleanup_testdata.py`、`verify_*.py`、`setup_appcore_https*.sh`、`login_admin.json` | 已删（其它项目的 `/tmp/r46_verify_*.py` 未动） |
| 端口 | — | `8080/8443 freed` |
| 原站点 | 未触碰 | `nginx active`；`LISTEN 0.0.0.0:443`、`0.0.0.0:80`、`127.0.0.1:8900` 在听；`agg022.vip`（Host+SNI 打本机）`443` → **200**、`80` → **301**、`127.0.0.1:8900` → **200** |

**回滚后主机状态 = 部署前**：既有 nginx 站点（`agg022.vip.conf` / `agg022-ws-ssl.conf` / `conf.d/agg03-perf.conf`）、`/opt/agg03*`、`agg03*.service`、certbot 证书全部原样；`8080/8443` 与两条 ufw 放行规则不再存在。

**下文 §1–§7 保留为 2027-01-02 首次部署的历史记录**（数字/回显均为当时原文）；
**新机部署一律走 §8 的 `server/deploy/install_appcore.sh`**（已修掉本轮暴露的问题，不重复踩坑）。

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
| 10 | 2027-01-02 ~08:14 UTC | 45.77.18.13 | 新建证书（自签） | `/etc/ssl/appcore/ip.{key,crt}` | `openssl req -x509 -newkey rsa:2048 -sha256 -days 825 -nodes -subj "/CN=45.77.18.13" -addext "subjectAltName=IP:45.77.18.13"` → `notBefore=Jan 2 08:14:20 2027 GMT / notAfter=Apr 6 08:14:20 2029 GMT`，SAN=IP Address:45.77.18.13，`ip.key` chmod 600；**自签，浏览器不认可**（需点继续/或用 `curl -k`） | `rm -rf /etc/ssl/appcore` |
| 11 | 同上 | 同上 | 改配置（nginx 新增站点） | `/etc/nginx/sites-available/appcore-https.conf` → symlink 到 `sites-enabled/` | 新增 2 个 server 块：① `listen 8443 ssl http2`（IPv4+IPv6），`server_name 45.77.18.13`，cert=/etc/ssl/appcore/ip.crt，`client_max_body_size 512m`，`proxy_pass http://127.0.0.1:8080`（带 Host/X-Real-IP/X-Forwarded-For/X-Forwarded-Proto，proxy_read/send_timeout 300s，proxy_buffering off）；② `listen 80` + `server_name 45.77.18.13` → `return 301 https://45.77.18.13:8443$request_uri`。`nginx -t` → syntax ok / test successful；`systemctl reload nginx` | `rm -f /etc/nginx/sites-enabled/appcore-https.conf /etc/nginx/sites-available/appcore-https.conf; nginx -t && systemctl reload nginx` |
| 12 | 同上 | 同上 | 网络改动（防火墙） | ufw | `ufw allow 8443/tcp` | `ufw delete allow 8443/tcp` |
| 13 | 2027-01-02 ~08:2x UTC | 45.77.18.13 | 改配置（nginx 8443 加域名 SNI 块） | `/etc/nginx/sites-available/appcore-https.conf`（重写，仍是同一个文件） | 8443 上 `45.77.18.13` 块加 `default_server`（自签 IP 证书）；新增 `server_name agg022.vip www.agg022.vip` 块，证书用现成的 `/etc/letsencrypt/live/agg022.vip/{fullchain,privkey}.pem` + `include /etc/letsencrypt/options-ssl-nginx.conf` + `ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem`，proxy 同上 → `https://agg022.vip:8443/` 走 Cloudflare 代理（CF 支持 8443 端口）到本机 8443。`nginx -t` OK → reload | 回滚到 #11 的版本（删掉 agg022.vip 的 server 块即可）；`nginx -t && systemctl reload nginx` |

**未改动的既有项**：`agg022.vip.conf` / `agg022-ws-ssl.conf` / `conf.d/agg03-perf.conf`（既有 nginx 站点与证书、443/80 的 agg022.vip 监听）、`/opt/agg03*`、`/opt/vultr`、ssh 配置、systemd 其它 unit 一律未动。新增的是独立 nginx 站点文件 + 8443 端口；443/80 上 agg022.vip 的 server 块未改动（`server_name 45.77.18.13` 的 80 块只按 Host 匹配，不影响 agg022.vip）。8080、8443 均为新增端口，不与既有服务冲突（已用 `ss -lntp` 核对）。

### 2.1 HTTPS 方案说明（为什么是自签 IP 证书）

- 该机 `certbot 2.9.0` 已装，`/etc/letsencrypt/live/agg022.vip/` 有一张 LE 证书（域名 `agg022.vip` / `www.agg022.vip`，走 Cloudflare 橙云 104.21.x / 172.67.x）——**该证书的 SAN 里没有 45.77.18.13，用 IP 访问 TLS 一定不匹配**。
- 授权清单里 22 个域名逐个 `Resolve-DnsName -Type A` 查过，**没有一个 A 记录指向 45.77.18.13**（全部 43.169.x/43.159.x/66.212.x/Cloudflare 等别处）→ 无法用 HTTP-01 给该 IP 签 Let's Encrypt 证书（certbot 2.9.0 也不支持 IP identifier）。
- → 采用 **自签 IP SAN 证书**（`subjectAltName=IP:45.77.18.13`）+ nginx 独立端口 **8443** 反代到 127.0.0.1:8080。
- 想免警告只有两条路：① 把一个域名 A 记录指到 45.77.18.13 后 `certbot --nginx -d <域名>`；② 用支持 IP 证书的 ACME 客户端（LE 的 short-lived IP cert，需 acme.sh/lego 新版本 + 80 端口 HTTP-01）。
- **2027-01-02 补充（域名入口，见台账 #13）**：主机上已有的 `agg022.vip`（授权清单内）在 Cloudflare 橙云后面（A=`104.21.82.150` / `172.67.203.12`），且已有 LE 证书。**Cloudflare 代理支持 8443 端口**，所以在 nginx 8443 上加了一块 `server_name agg022.vip www.agg022.vip`（证书 = `/etc/letsencrypt/live/agg022.vip/`，与 443 站点同一张）→ 得到 **`https://agg022.vip:8443/`**：客户端 TLS 由 Cloudflare 边缘证书终止（**有效，无警告**），CF 回源到 `45.77.18.13:8443` 时 SNI=agg022.vip 命中 LE 证书块 → 到 8080。**agg022.vip 的 443/80 站点（agg03，127.0.0.1:8900）完全未动。**
- Cloudflare 有一层会拦非浏览器指纹：`urllib` 默认 UA（`Python-urllib/3.11`）请求 `https://agg022.vip:8443/` 会被 CF 边缘返回 **403 `error code: 1010`**；带浏览器 UA（如 Chrome 131）则 200。这是 CF 侧行为，与应用无关。

---

## 3. 一键回滚脚本（逆序，可直接粘贴执行）

```bash
#!/bin/bash
# appcore 部署回滚（逆序：HTTPS 前置 → 服务 → 数据/日志 → 代码 → 账户）
set -x
# HTTPS 前置（nginx 8443 + 自签证书）
rm -f /etc/nginx/sites-enabled/appcore-https.conf /etc/nginx/sites-available/appcore-https.conf
nginx -t && systemctl reload nginx
ufw delete allow 8443/tcp 2>/dev/null || true
rm -rf /etc/ssl/appcore
# 服务本体
systemctl disable --now appcore 2>/dev/null || true
rm -f /etc/systemd/system/appcore.service
systemctl daemon-reload
ufw delete allow 8080/tcp 2>/dev/null || true
rm -rf /var/lib/appcore /var/log/appcore /opt/appcore
id appcore >/dev/null 2>&1 && userdel appcore 2>/dev/null || true
ss -lntp | grep -E ':(8080|8443)\b' || echo "8080/8443 freed"
```

**只撤 HTTPS**（保留 8080 HTTP 服务）：删 `sites-enabled/appcore-https.conf` + `ufw delete allow 8443/tcp` + `rm -rf /etc/ssl/appcore` + reload nginx。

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

### 4.5 HTTPS 前置（`setup_appcore_https.sh`，scp 到 /tmp 后 `bash /tmp/setup_appcore_https.sh`）

```bash
#!/bin/bash
# appcore HTTPS 前置（45.77.18.13）：自签 IP SAN 证书 + nginx 8443 反代 -> 127.0.0.1:8080
set -e
mkdir -p /etc/ssl/appcore
if [ ! -f /etc/ssl/appcore/ip.key ]; then
  openssl req -x509 -newkey rsa:2048 -sha256 -days 825 -nodes \
    -keyout /etc/ssl/appcore/ip.key -out /etc/ssl/appcore/ip.crt \
    -subj "/CN=45.77.18.13" \
    -addext "subjectAltName=IP:45.77.18.13" \
    -addext "basicConstraints=critical,CA:FALSE" \
    -addext "keyUsage=critical,digitalSignature,keyEncipherment" \
    -addext "extendedKeyUsage=serverAuth"
  chmod 600 /etc/ssl/appcore/ip.key
fi
chmod 644 /etc/ssl/appcore/ip.crt

cat > /etc/nginx/sites-available/appcore-https.conf <<'EOF'
server {
    listen 8443 ssl http2;
    listen [::]:8443 ssl http2;
    server_name 45.77.18.13;

    ssl_certificate     /etc/ssl/appcore/ip.crt;
    ssl_certificate_key /etc/ssl/appcore/ip.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:appcore_ssl:10m;
    ssl_session_timeout 10m;

    client_max_body_size 512m;
    access_log /var/log/nginx/appcore-https.access.log;
    error_log  /var/log/nginx/appcore-https.error.log;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        proxy_buffering off;
    }
}

server {
    listen 80;
    listen [::]:80;
    server_name 45.77.18.13;
    return 301 https://45.77.18.13:8443$request_uri;
}
EOF

ln -sf /etc/nginx/sites-available/appcore-https.conf /etc/nginx/sites-enabled/appcore-https.conf
nginx -t
systemctl reload nginx
ufw allow 8443/tcp >/dev/null 2>&1 || true
```

### 4.6 域名 HTTPS（`setup_appcore_https_domain.sh`，scp 到 /tmp 后 `bash /tmp/setup_appcore_https_domain.sh`）

在 §4.5 的基础上把 `appcore-https.conf` 重写为两块 8443：`45.77.18.13` 加 `default_server`（自签 IP 证书），新增 `agg022.vip www.agg022.vip` 用现成 LE 证书。

```bash
#!/bin/bash
set -e
cat > /etc/nginx/sites-available/appcore-https.conf <<'EOF'
server {
    listen 8443 ssl http2 default_server;
    listen [::]:8443 ssl http2 default_server;
    server_name 45.77.18.13;
    ssl_certificate     /etc/ssl/appcore/ip.crt;
    ssl_certificate_key /etc/ssl/appcore/ip.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:appcore_ssl:10m;
    ssl_session_timeout 10m;
    client_max_body_size 512m;
    access_log /var/log/nginx/appcore-https.access.log;
    error_log  /var/log/nginx/appcore-https.error.log;
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        proxy_buffering off;
    }
}
server {
    listen 8443 ssl http2;
    listen [::]:8443 ssl http2;
    server_name agg022.vip www.agg022.vip;
    ssl_certificate     /etc/letsencrypt/live/agg022.vip/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/agg022.vip/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;
    client_max_body_size 512m;
    access_log /var/log/nginx/appcore-https.access.log;
    error_log  /var/log/nginx/appcore-https.error.log;
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        proxy_buffering off;
    }
}
server {
    listen 80;
    listen [::]:80;
    server_name 45.77.18.13;
    return 301 https://45.77.18.13:8443$request_uri;
}
EOF
nginx -t
systemctl reload nginx
# 源站 SNI 自检
curl -sk --resolve agg022.vip:8443:127.0.0.1 -o /dev/null -w "SNI agg022.vip via 8443 -> %{http_code}\n" https://agg022.vip:8443/
curl -sk -o /dev/null -w "https://127.0.0.1:8443/ -> %{http_code}\n" https://127.0.0.1:8443/
echo | openssl s_client -connect 127.0.0.1:8443 -servername agg022.vip 2>/dev/null | openssl x509 -noout -subject -issuer -dates
```

**客户端侧验证（带浏览器 UA，否则 CF 返回 403 1010）**：

```python
import json, urllib.request
BASE = "https://agg022.vip:8443"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
def req(method, path, data=None, token=None):
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(BASE + path, data=body, method=method)
    r.add_header("User-Agent", UA)
    r.add_header("Accept", "text/html,application/json;q=0.9,*/*;q=0.8")
    if body is not None: r.add_header("Content-Type", "application/json")
    if token: r.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(r, timeout=25) as resp:
        return resp.status, resp.read().decode("utf-8", "replace")
print(req("GET", "/"))
print(req("POST", "/api/auth/login", {"username": "admin", "password": "admin123"}))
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

### 5.1 HTTPS 验证（自签 IP 证书，2027-01-02）

| # | 检查 | 结果 |
|---|---|---|
| H1 | `ss -lntp \| grep 8443` | `LISTEN 0.0.0.0:8443` + `[::]:8443`（nginx） |
| H2 | `openssl x509 -in /etc/ssl/appcore/ip.crt -noout -subject -dates -ext subjectAltName` | `subject=CN = 45.77.18.13`；`notBefore=Jan  2 08:14:20 2027 GMT`；`notAfter=Apr  6 08:14:20 2029 GMT`；`X509v3 Subject Alternative Name: IP Address:45.77.18.13` |
| H3 | `curl -sk https://127.0.0.1:8443/`（本机） | **200** |
| H4 | `curl -s -o /dev/null -H "Host: 45.77.18.13" http://127.0.0.1/` | **301** → `https://45.77.18.13:8443/` |
| H5 | 公网 `https://45.77.18.13:8443/`（`ssl._create_unverified_context`） | **200**，len 42983，`Server: nginx` |
| H6 | 公网 `POST https://45.77.18.13:8443/api/auth/login` admin/admin123 | **200**，token 213 字符 |
| H7 | 公网 `GET /api/auth/me`（Bearer） | **200** `{"channel":null,"display_name":"超级管理员","id":1,"role":"admin","username":"admin"}` |
| H8 | 公网 `GET /api/stats`（Bearer） | **200** 全 0 |
| H9 | 公网 `GET /api/devices`（Bearer） | **200** `{"count":0,"devices":[]}` |
| H10 | 不忽略证书校验直接访问 | `SSLError CERTIFICATE_VERIFY_FAILED: self-signed certificate` → 证明自签生效（浏览器需手动信任/点继续） |

**HTTPS 入口**：`https://45.77.18.13:8443/`（自签 → 首次打开浏览器会警告，选"继续访问/高级→继续"）；`http://45.77.18.13:8080/` 原样保留；`http://45.77.18.13/` 会 301 到 8443。

### 5.2 域名 HTTPS 验证（`https://agg022.vip:8443/`，走 Cloudflare，2027-01-02）

| # | 检查 | 结果 |
|---|---|---|
| D1 | 源站 SNI 测试 `curl -sk --resolve agg022.vip:8443:127.0.0.1 https://agg022.vip:8443/` | **200** |
| D2 | `openssl s_client -connect 127.0.0.1:8443 -servername agg022.vip` 的证书 | `subject=CN = agg022.vip`；`issuer=C = US, O = Let's Encrypt, CN = YE2`；`notBefore=Dec 27 11:22:03 2026 GMT`；`notAfter=Mar 27 11:22:02 2027 GMT` |
| D3 | 不带 SNI（IP 访问）的证书 | `subject=CN = 45.77.18.13`；`issuer=CN = 45.77.18.13`（自签，default_server） |
| D4 | 公网 `curl -sI https://agg022.vip:8443/` | **200**，`Server: cloudflare`，`cf-cache-status: DYNAMIC`，`alt-svc: h3=":8443"` |
| D5 | 公网 Python（默认校验证书）`GET https://agg022.vip:8443/`（**无浏览器 UA**） | **403 `error code: 1010`**（Cloudflare 浏览器指纹拦截，非应用行为） |
| D6 | 同请求带 Chrome UA | **200**，43350 B，`<title>營運管理後台</title>` |
| D7 | 带 UA `POST /api/auth/login` admin/admin123 | **200**，token 213 字符（JWT `{"user_id":1,"username":"admin","role":"admin","channel_id":null,"iat":1798877842,"exp":1798964242}`） |
| D8 | `GET /api/auth/me`（Bearer） | **200** `{"channel":null,"display_name":"超级管理员","id":1,"role":"admin","username":"admin"}` |
| D9 | `GET /api/stats` | **200** 全 0 |
| D10 | `GET /api/devices` | **200** `{"count":0,"devices":[]}` |
| D11 | TLS 证书链（Python `ssl.create_default_context()` 直连 agg022.vip:8443） | `subject CN=agg022.vip`，`issuer Let's Encrypt YE1`，`SAN DNS:*.agg022.vip, agg022.vip`，`notAfter Mar 28 05:23:03 2027 GMT` → **有效，浏览器不告警** |

**域名入口**：**`https://agg022.vip:8443/`**（Cloudflare 代理 → 本机 8443 → 127.0.0.1:8080；边缘证书有效，浏览器无警告）。注意 CF 会拦截非浏览器 UA（见 D5）；浏览器正常使用、或脚本带浏览器 UA 即可。`https://agg022.vip/`（443）仍是原 agg03 站点，未改。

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
ss -lntp | grep -E ':(8080|8443)\b'

# HTTPS（nginx 8443 前置）
nginx -t && systemctl reload nginx
tail -f /var/log/nginx/appcore-https.access.log
tail -f /var/log/nginx/appcore-https.error.log
openssl x509 -in /etc/ssl/appcore/ip.crt -noout -subject -dates -ext subjectAltName
# 自签证书到期：2029-04-06；续签（重生成）：
openssl req -x509 -newkey rsa:2048 -sha256 -days 825 -nodes \
  -keyout /etc/ssl/appcore/ip.key -out /etc/ssl/appcore/ip.crt \
  -subj "/CN=45.77.18.13" -addext "subjectAltName=IP:45.77.18.13" \
  -addext "basicConstraints=critical,CA:FALSE" \
  -addext "keyUsage=critical,digitalSignature,keyEncipherment" \
  -addext "extendedKeyUsage=serverAuth"
chmod 600 /etc/ssl/appcore/ip.key; systemctl reload nginx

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
3. **HTTPS 现状（两个入口）**：
   - **域名入口（推荐）**：`https://agg022.vip:8443/` —— Cloudflare 代理（橙云）→ 本机 nginx 8443（SNI=agg022.vip 命中 LE 证书块）→ 127.0.0.1:8080。**边缘证书有效（Let's Encrypt，无浏览器警告）**。CF 会拦非浏览器 UA（`Python-urllib` → 403 error code 1010），浏览器正常；脚本请带浏览器 UA。`agg022.vip` 的 443/80 站点（agg03，127.0.0.1:8900）未动。
   - **IP 入口**：`https://45.77.18.13:8443/` —— 自签 IP SAN 证书（至 2029-04-06），浏览器会警告（点"高级→继续"）。
   - `http://45.77.18.13:8080/` 明文直连仍保留（未关）；`http://45.77.18.13/` 已 301 → `https://45.77.18.13:8443/`。
4. **JWT token 存内存 dict `_tokens`**：服务重启后已签发的 token 全部失效，需重登（这是 `auth.py` 现有实现，非部署引入）。
5. **mirage 未部署**：`server/mirage/` 是重建的 146 端点管理面（`python3 -m mirage.main -p 8081`，自带 `mirage.db` 417KB，打包时已排除），本次未启动、未建库、未占端口。需要时另行起。
6. **验证残留已清**：见台账 #9 与 §5 第 12 行；`users=1, channels=1, audit_logs=2` 为正常初始数据。
7. **未入库的脚手架**：`.slb-scratch/deploy_appcore.sh`、`server_deploy.tar.gz`、`cleanup_testdata.py`、`verify_deploy.py`、`login_admin.json` 都在 `.slb-scratch/`（临时目录，72h 清理），本文件已把脚本内容完整抄录，可据此重建。

> 以上 1–7 是**首次部署时**的事实记录。1/2/3(8080 部分)/4 已在 §8 的新方案里修掉（代码已提交，等新机部署）。

---

## 8. 新机部署方案（2027-01-02 修订）

**一条命令**（新主机，源码解包到 `/root/server` 后）：

```bash
bash /root/server/deploy/install_appcore.sh 8443 <PUBLIC_HOST> [DOMAIN]
#   HTTPS_PORT 默认 8443；PUBLIC_HOST 缺省自动取公网 IP；DOMAIN 可选（/etc/letsencrypt/live/<DOMAIN>/ 存在才用）
```

脚本红线（专为「主机上还有别的项目」）：8080 只绑 `127.0.0.1`、ufw 不放 8080；nginx 只新建
`/etc/nginx/sites-available/appcore-https.conf` 一个文件，`nginx -t` 失败立即删文件退出（不 reload）；
HTTPS 端口被占用直接退出；不动既有 nginx 站点 / systemd unit / certbot 证书。

### 8.1 §7 遗留项 → 修法对照

| §7 项 | 修法 | 文件 |
|---|---|---|
| 1 默认口令 `admin/admin123` | `init_db` 支持 `ADMIN_INIT_PASSWORD`；上线首件事 `set_password.py admin --revoke-tokens`（生成 24 位随机强口令，PBKDF2 入库） | `server/database.py`、`server/set_password.py` |
| 2 Flask 开发服务器 | gunicorn（`gthread`，1 worker × 8 线程，`timeout 300`，`max_requests 2000±200`），**只绑 `127.0.0.1:8080`** | `server/gunicorn_conf.py`、`server/deploy/appcore.service` |
| 4 token 存内存 `_tokens` | 撤销表 `auth_tokens(token_sha, user_id, username, role, exp, revoked, created_at)` 落 sqlite；`logout`/`revoke_user_tokens` 写 revoked=1，**进程重启后仍失效**；校验仍是 HMAC 签名 + exp | `server/auth.py`、`server/database.py` |
| 3 8080 明文公网暴露 / 无 HSTS | 8080 不再 `ufw allow`、只绑回环；唯一入口 nginx 8443；nginx server 块加 `Strict-Transport-Security`；`ProxyFix(x_for=1,x_proto=1)` → `request.is_secure` 正确（应用层也能加 HSTS） | `server/deploy/install_appcore.sh`、`server/appcore_server.py` |
| 口令哈希 `sha256(pw+固定盐)` | PBKDF2-HMAC-SHA256（200,000 迭代 + 16 字节随机盐，`pbkdf2_sha256$iter$salt$hex`）；旧格式 `verify_password` 仍可验证，登录成功后 `needs_rehash→upgrade_password_hash` 自动升级 | `server/database.py`、`server/auth.py` |
| `audit_logs.ip` 全是 127.0.0.1 | `ProxyFix(x_for=1, x_proto=1)`（`TRUST_PROXY=1` 默认开，`0` 关闭）；nginx 侧 `X-Forwarded-For $proxy_add_x_forwarded_for` + `X-Forwarded-Proto $scheme` | `server/appcore_server.py` |
| 证书续签 | 自签证书 825 天；certbot 存在时写 `/etc/letsencrypt/renewal-hooks/deploy/99-appcore-nginx-reload.sh`（`systemctl reload nginx`） | `server/deploy/install_appcore.sh` |
| 新表导致文档断言 | BUILD.md「8张表」→「9张表」，`tests/test_docs_build_protocol.py` 同步 `n_tables == 9` | `BUILD.md`、`tests/test_docs_build_protocol.py` |

### 8.2 回归测试（本机 Windows，miniconda Python 3.13 + flask 3.1.3）

```
tests/test_server_auth_hardening.py   checks=30 fails=0
  - PBKDF2 哈希 / 旧格式兼容 / needs_rehash
  - create_token → verify → logout → verify None；子进程（模拟重启）仍 None
  - Flask test_client：无 token 401、admin/admin123 登录 200、me 200、logout 200、登出后 401
  - X-Forwarded-For 203.0.113.9 → audit_logs.ip 记录为该值；X-Forwarded-Proto=https → 带 HSTS，明文不带
  - 旧格式 hash 登录后自动升级 PBKDF2
  - set_password / revoke_user_tokens 生效
  - ADMIN_INIT_PASSWORD 子进程新库生效；set_password.py CLI 输出 NEW_PASSWORD=
tests/test_docs_build_protocol.py    checks=78 fails=0
```

> 全量 67 个 `tests/test_*.py` 在本机 Windows 跑有 59 个环境性失败（`WinError 193` 尝试执行 ELF、clang 缺 `mode_t`、`dlfcn.h` 不存在 —— 全是 Windows 跑不了 Linux/macOS 目标测试的老问题，与本次改动无关；`test_docs_build_protocol.py` 的 2 条 FAIL 是本轮新增 `auth_tokens` 表引起，已修成 9 张表并复跑通过）。

