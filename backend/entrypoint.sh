#!/bin/sh
set -eu

METRICS_DIR="${PROMETHEUS_MULTIPROC_DIR:-/tmp/prometheus}"

case "$METRICS_DIR" in
  /tmp/prometheus) ;;
  *)
    echo "Invalid metrics directory" >&2
    exit 1
    ;;
esac

mkdir -p "$METRICS_DIR"
chmod 700 "$METRICS_DIR"

# Arquivos antigos não podem ser reutilizados após
# uma nova inicialização do Gunicorn.
rm -f "$METRICS_DIR"/*.db

exec gunicorn \
  --no-control-socket \
  --bind 0.0.0.0:5000 \
  --workers 2 \
  --config /app/gunicorn.conf.py \
  app:app
