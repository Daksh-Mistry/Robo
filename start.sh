#!/usr/bin/env bash
cd "$(dirname "$0")"
source .venv/bin/activate
export PYTHONPATH="$PWD"
exec python app.py >> app.log 2>&1
