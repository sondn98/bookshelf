"""Gunicorn settings (LLD §10, FA-H6). Requests are logged by the app, not here."""

import os

bind = "0.0.0.0:8000"  # inside the container; only Caddy can reach it
workers = max(1, min(16, int(os.environ.get("GUNICORN_WORKERS", "3"))))
worker_class = "sync"
timeout = 30
graceful_timeout = 20
max_requests = 1000
max_requests_jitter = 100
accesslog = None
errorlog = "-"
control_socket_disable = True  # gunicornc control server unused; $HOME (/app) is read-only for the app user
