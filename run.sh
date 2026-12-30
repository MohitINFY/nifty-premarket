#!/bin/sh
cd "$(dirname "$0")" || exit 1
python3 -m pip install -r requirements.txt || exit 1
echo "Open http://127.0.0.1:8000"
exec python3 app.py
