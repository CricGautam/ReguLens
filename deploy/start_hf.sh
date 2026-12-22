#!/usr/bin/env bash
set -e

export REGULENS_API_URL="http://127.0.0.1:8000"
export REGULENS_CHAT_API_URL="/api"

uvicorn app.main:app --host 127.0.0.1 --port 8000 &

for i in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8000/health >/dev/null; then
    break
  fi
  sleep 1
done

streamlit run frontend/Home.py \
  --server.port 8501 \
  --server.address 127.0.0.1 \
  --server.headless true \
  --server.enableCORS false \
  --server.enableXsrfProtection false &

exec nginx -g "daemon off;"
