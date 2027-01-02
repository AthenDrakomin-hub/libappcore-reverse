#!/bin/bash
# install_appcore.sh —— appcore 服务端一键部署（干净主机用；只写自己那份文件，不动既有站点）
#
# 用法：
#   bash install_appcore.sh [HTTPS_PORT] [PUBLIC_HOST] [DOMAIN]
#
#   HTTPS_PORT   默认 8443
#   PUBLIC_HOST  默认取本机公网 IP（自签 IP 证书的 CN/SAN）
#   DOMAIN       可选：域名（如 app.example.com）。若 /etc/letsencrypt/live/<DOMAIN>/ 已存在
#                → 用该 LE 证书开 SNI 块；否则忽略并只用自签 IP 证书
#
# 设计红线（针对"主机上还有别的项目"的场景）：
#   1. 8080 只绑 127.0.0.1（gunicorn），公网 8080 不开放、ufw 不放行 8080
#   2. nginx 只新建 /etc/nginx/sites-available/appcore-https.conf 一个文件；
#      nginx -t 失败立即删文件退出（不 reload），绝不动别的站点文件
#   3. 不改全局 nginx 配置，不改既有 systemd unit、不碰 certbot 既有证书
#   4. HTTPS 端口被占用则直接退出（不抢端口）
#
# 依赖：nginx（或跳过 nginx 只跑 127.0.0.1:8080）、ufw（可选）、openssl、python3-venv
set -euo pipefail

HTTPS_PORT="${1:-8443}"
PUBLIC_HOST="${2:-}"
DOMAIN="${3:-}"

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # .../server
APP_DIR=/opt/appcore
DATA_DIR=/var/lib/appcore
LOG_DIR=/var/log/appcore
CERT_DIR=/etc/ssl/appcore
SVC=appcore
NGX_AV=/etc/nginx/sites-available/appcore-https.conf
NGX_EN=/etc/nginx/sites-enabled/appcore-https.conf

[ "$(id -u)" -eq 0 ] || { echo "[!] 需要 root"; exit 1; }
[ -f "$SRC_DIR/appcore_server.py" ] || { echo "[!] 找不到 $SRC_DIR/appcore_server.py"; exit 1; }
command -v openssl >/dev/null || { echo "[!] 缺 openssl"; exit 1; }
command -v python3 >/dev/null || { echo "[!] 缺 python3"; exit 1; }

if [ -z "$PUBLIC_HOST" ]; then
  PUBLIC_HOST="$(curl -fsS --max-time 5 https://ifconfig.me 2>/dev/null || true)"
fi
if [ -z "$PUBLIC_HOST" ]; then
  PUBLIC_HOST="$(hostname -I 2>/dev/null | awk '{print $1}')"
fi
echo "[*] SRC_DIR=$SRC_DIR  HTTPS_PORT=$HTTPS_PORT  PUBLIC_HOST=$PUBLIC_HOST  DOMAIN=${DOMAIN:-<none>}"

# 端口占用检查（已有进程在听 HTTPS_PORT 就直接退出，避免顶掉别人的服务）
if ss -lnt "sport = :$HTTPS_PORT" 2>/dev/null | grep -q LISTEN; then
  echo "[!] 端口 $HTTPS_PORT 已被占用："; ss -lntp "sport = :$HTTPS_PORT" || true
  echo "[!] 换一个 HTTPS_PORT 重跑本脚本"
  exit 1
fi

# ---- 1. 账户 ----
id "$SVC" >/dev/null 2>&1 || useradd -r -s /usr/sbin/nologin "$SVC"

# ---- 2. 代码 ----
install -d -m 755 "$APP_DIR"
cp -a "$SRC_DIR"/. "$APP_DIR"/
rm -rf "$APP_DIR/venv" "$APP_DIR/__pycache__" "$APP_DIR"/mirage/__pycache__
find "$APP_DIR" -name '*.pyc' -delete 2>/dev/null || true

# ---- 3. venv + 依赖（flask + gunicorn） ----
if [ ! -x "$APP_DIR/venv/bin/python" ]; then
  python3 -m venv "$APP_DIR/venv"
fi
"$APP_DIR/venv/bin/pip" install -q --upgrade pip >/dev/null
"$APP_DIR/venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"
echo "[*] 依赖: $("$APP_DIR/venv/bin/pip" list 2>/dev/null | grep -Ei '^(flask|gunicorn) ' | tr '\n' ' ')"

# ---- 4. 数据/日志目录 ----
install -d -m 750 -o "$SVC" -g "$SVC" "$DATA_DIR" "$DATA_DIR/uploads" "$LOG_DIR"

# ---- 5. .env（不存在才生成） ----
if [ ! -f "$APP_DIR/.env" ]; then
  SECRET="$(openssl rand -hex 32)"
  cat > "$APP_DIR/.env" <<EOF
JWT_SECRET=$SECRET
JWT_EXPIRE=86400
DB_PATH=$DATA_DIR/appcore.db
UPLOAD_DIR=$DATA_DIR/uploads
LOG_FILE=$LOG_DIR/appcore_server.log
GUNICORN_BIND=127.0.0.1:8080
GUNICORN_ACCESS_LOG=$LOG_DIR/access.log
GUNICORN_ERROR_LOG=$LOG_DIR/gunicorn-error.log
TRUST_PROXY=1
EOF
  chmod 600 "$APP_DIR/.env"
  echo "[*] 已生成 $APP_DIR/.env（JWT_SECRET 随机 32 字节 hex）"
fi

# ---- 6. systemd ----
install -m 644 "$SRC_DIR/deploy/appcore.service" /etc/systemd/system/appcore.service
systemctl daemon-reload
systemctl enable --now "$SVC"
sleep 1
systemctl is-active --quiet "$SVC" || { echo "[!] $SVC 启动失败"; journalctl -u "$SVC" -n 30 --no-pager; exit 1; }

# ---- 7. 自签证书 ----
if [ ! -f "$CERT_DIR/ip.crt" ]; then
  install -d -m 755 "$CERT_DIR"
  if echo "$PUBLIC_HOST" | grep -Eq '^[0-9.]+$'; then
    SAN="subjectAltName=IP:$PUBLIC_HOST"
  else
    SAN="subjectAltName=DNS:$PUBLIC_HOST"
  fi
  openssl req -x509 -newkey rsa:2048 -sha256 -days 825 -nodes \
    -subj "/CN=$PUBLIC_HOST" -addext "$SAN" \
    -keyout "$CERT_DIR/ip.key" -out "$CERT_DIR/ip.crt" 2>/dev/null
  chmod 600 "$CERT_DIR/ip.key"
  echo "[*] 自签证书: $CERT_DIR/ip.crt ($SAN, 825 天)"
fi

# ---- 8. nginx 反代（只新建自己那份配置） ----
if command -v nginx >/dev/null; then
  # 域名证书（可选）
  DOMAIN_CERT=""; DOMAIN_KEY=""
  if [ -n "$DOMAIN" ] && [ -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]; then
    DOMAIN_CERT="/etc/letsencrypt/live/$DOMAIN/fullchain.pem"
    DOMAIN_KEY="/etc/letsencrypt/live/$DOMAIN/privkey.pem"
  fi

  {
    cat <<EOF
# appcore HTTPS 反代（由 server/deploy/install_appcore.sh 生成）
# 只做 8443 → 127.0.0.1:8080 一件事；别的站点与本文件无关
server {
    listen $HTTPS_PORT ssl http2;
    listen [::]:$HTTPS_PORT ssl http2 default_server;
    server_name $PUBLIC_HOST;

    ssl_certificate     $CERT_DIR/ip.crt;
    ssl_certificate_key $CERT_DIR/ip.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    client_max_body_size 512m;
    add_header Strict-Transport-Security "max-age=31536000" always;

    access_log /var/log/nginx/appcore-https.access.log;
    error_log  /var/log/nginx/appcore-https.error.log;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        proxy_buffering off;
    }
}
EOF
    if [ -n "$DOMAIN_CERT" ]; then
      cat <<EOF

server {
    listen $HTTPS_PORT ssl http2;
    listen [::]:$HTTPS_PORT ssl http2;
    server_name $DOMAIN;

    ssl_certificate     $DOMAIN_CERT;
    ssl_certificate_key $DOMAIN_KEY;
    ssl_protocols TLSv1.2 TLSv1.3;

    client_max_body_size 512m;
    add_header Strict-Transport-Security "max-age=31536000" always;

    access_log /var/log/nginx/appcore-https.access.log;
    error_log  /var/log/nginx/appcore-https.error.log;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        proxy_buffering off;
    }
}
EOF
    fi
  } > "$NGX_AV"

  ln -sf "$NGX_AV" "$NGX_EN"
  if ! nginx -t 2>&1; then
    echo "[!] nginx -t 失败 → 撤销本次 nginx 改动，不 reload"
    rm -f "$NGX_EN" "$NGX_AV"
    exit 1
  fi
  systemctl reload nginx
  echo "[*] nginx 已 reload（$NGX_AV）"
else
  echo "[!] 未装 nginx → 只跑 127.0.0.1:8080（外部不可达；请装 nginx 或改用其它反代）"
fi

# ---- 9. ufw（只放 HTTPS_PORT，不放 8080） ----
if command -v ufw >/dev/null; then
  ufw allow "$HTTPS_PORT/tcp" >/dev/null 2>&1 || true
  echo "[*] ufw: allow $HTTPS_PORT/tcp（8080 不放行）"
fi

# ---- 10. certbot 续签后自动 reload nginx（LE 证书场景） ----
if [ -d /etc/letsencrypt/renewal-hooks/deploy ]; then
  cat > /etc/letsencrypt/renewal-hooks/deploy/99-appcore-nginx-reload.sh <<'EOF'
#!/bin/sh
systemctl reload nginx || true
EOF
  chmod +x /etc/letsencrypt/renewal-hooks/deploy/99-appcore-nginx-reload.sh
  echo "[*] certbot deploy hook: $RENEWAL_HOOK"
fi

# ---- 11. 自检 ----
echo "----- 自检 -----"
systemctl is-active "$SVC"
ss -lntp | grep -E ':(8080|'"$HTTPS_PORT"')\b' || true
curl -s -o /dev/null -w "local 127.0.0.1:8080 -> %{http_code}\n" http://127.0.0.1:8080/
curl -sk -o /dev/null -w "https 127.0.0.1:$HTTPS_PORT -> %{http_code}\n" https://127.0.0.1:$HTTPS_PORT/
echo "----- 下一步 -----"
echo "1) 改管理员口令（必做）:"
echo "   set -a; . $APP_DIR/.env; set +a"
echo "   $APP_DIR/venv/bin/python $APP_DIR/set_password.py admin --revoke-tokens"
echo "2) 入口: https://$PUBLIC_HOST:$HTTPS_PORT/ （自签→浏览器警告；有域名+LE 则用 https://$DOMAIN:$HTTPS_PORT/）"
echo "3) 回滚: rm -f $NGX_EN $NGX_AV; nginx -t && systemctl reload nginx;"
echo "   systemctl disable --now $SVC; rm -f /etc/systemd/system/appcore.service; systemctl daemon-reload;"
echo "   rm -rf $APP_DIR $DATA_DIR $LOG_DIR $CERT_DIR; userdel $SVC"
