#!/bin/sh
# Creates .env with random local secrets, downloads the voice model and starts the services. Safe to run again.
set -eu
cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  umask 077
  printf 'RENDERMIND_DB_PASSWORD=%s\nRENDERMIND_API_TOKEN=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 24)" > .env
  echo "created .env"
fi
MODELS=data/models/kokoro
URL=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1
mkdir -p "$MODELS"
[ -f "$MODELS/kokoro-v1.0.onnx" ] || curl -fL -o "$MODELS/kokoro-v1.0.onnx" "$URL/kokoro-v1.0.onnx"
[ -f "$MODELS/voices-v1.0.bin" ] || curl -fL -o "$MODELS/voices-v1.0.bin" "$URL/voices-v1.0.bin"
shasum -a 256 -c scripts/models.sha256
docker compose up -d --wait
cd backend
uv sync --all-extras
uv run alembic upgrade head
