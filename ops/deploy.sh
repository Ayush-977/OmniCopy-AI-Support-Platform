#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
test -s .env.production && test -s ops/metrics.key || { echo 'Initialize with python3 ops/setup.py <hostname>'; exit 1; }
mkdir -p backups
compose_prod() { docker compose --env-file .env.production -f compose.production.yml "$@"; }
compose_prod config --quiet
if compose_prod ps --status running --services | grep -qx backup; then
  compose_prod exec -T backup sh /backup.sh
fi
compose_prod up --build -d --wait --wait-timeout 300
compose_prod exec -T api python -c "import urllib.request;print(urllib.request.urlopen('http://localhost:8000/health/ready',timeout=10).read().decode())"
