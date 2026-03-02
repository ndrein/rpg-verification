#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

./tests/run_regression.py --suite extended
