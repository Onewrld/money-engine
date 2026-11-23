#!/usr/bin/env bash
# Runs every test: unit tests for both projects, the full pipelines, and browser checks.
set -euo pipefail
cd "$(dirname "$0")"
echo "== Trading engine unit tests";   (cd propfirm-system && python3 -m unittest discover -s tests)
echo "== Trading research pipeline";   (cd propfirm-system && mkdir -p output && python3 run.py --sims 300 > /dev/null && echo ok)
echo "== Agency unit tests";           (cd site-agency && python3 -m unittest discover -s tests)
echo "== Agency pipeline + browser";   (cd site-agency && python3 -m agency.pipeline leads/sample_leads.csv --min-tier C > /dev/null && node tests/browser_check.js output/site)
echo "All checks passed"
