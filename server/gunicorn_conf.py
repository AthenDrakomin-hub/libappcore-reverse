"""gunicorn 配置 —— 生产入口：gunicorn -c /opt/appcore/gunicorn_conf.py appcore_server:app

为什么是 1 worker + 8 线程（gthread）：
  - SQLite 单写者，多进程写锁冲突（database is locked）风险高；
  - 速率限制器 _rate_store 在进程内存里，多 worker 会各算一份；
  - gthread 线程模型下阻塞 IO（上传、下载）可并发，够用。
监听 127.0.0.1:8080：只给本机 nginx 反代用，公网不暴露 8080。
"""

import os

# 只绑回环：nginx（同机）反代 8443 → 127.0.0.1:8080
bind = os.environ.get("GUNICORN_BIND", "127.0.0.1:8080")

workers = int(os.environ.get("GUNICORN_WORKERS", "1"))
threads = int(os.environ.get("GUNICORN_THREADS", "8"))
worker_class = "gthread"

# 与 nginx proxy_read_timeout 300s 对齐（大文件上传/下载）
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "300"))
graceful_timeout = 30
keepalive = 5

# 每 worker 处理 2000±200 请求后重启，防内存缓慢泄漏
max_requests = 2000
max_requests_jitter = 200

accesslog = os.environ.get("GUNICORN_ACCESS_LOG", "/var/log/appcore/access.log")
errorlog = os.environ.get("GUNICORN_ERROR_LOG", "/var/log/appcore/gunicorn-error.log")
loglevel = os.environ.get("GUNICORN_LOGLEVEL", "info")
capture_output = True
proc_name = "appcore"
