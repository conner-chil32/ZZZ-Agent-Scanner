#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .build-env
.build-env/bin/python -m pip install -r requirements-build.txt
if [[ ${1:-} == --install-browser-deps ]]; then
  .build-env/bin/python -m playwright install-deps chromium
fi
.build-env/bin/python build.py
