#!/usr/bin/env bash
# Demo mode: mock provider, no API key, no network.
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHONPATH=src python -m multi_agent demo \
  "Write a launch plan for a security awareness program" \
  --trace trace.jsonl
