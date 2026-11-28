#!/usr/bin/env bash
set -e

if command -v python3.15 >/dev/null 2>&1 && python3.15 -c 'import struct; raise SystemExit(struct.calcsize("P") < 8)'; then
  PYTHON=python3.15
  PYVER=315
elif command -v python3.14 >/dev/null 2>&1 && python3.14 -c 'import struct; raise SystemExit(struct.calcsize("P") < 8)'; then
  PYTHON=python3.14
  PYVER=314
else
  echo "ERRO: OuveTag requer Python 3.14 ou 3.15 de 64 bits." >&2
  exit 1
fi

VENV=".venv-py${PYVER}"
[ -x "$VENV/bin/python" ] || "$PYTHON" -m venv "$VENV"
source "$VENV/bin/activate"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
command -v ffmpeg >/dev/null || echo "AVISO: instale ffmpeg"
exec python -m uvicorn app.main:app --host 127.0.0.1 --port 8770
