#!/usr/bin/env bash
set -eu
repo=${TOKEN_MARKET_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
py=${PYTHON:-python3}
out=${OUTPUT_DIR:?set OUTPUT_DIR to a fresh output directory}
mkdir -p "$(dirname "$out")"
mkdir "$out"
out=$(cd "$out" && pwd)
cd "$repo"
inputs=()
if [[ -n ${CACHE_FILE:-} ]]; then inputs+=(--cache-file "$CACHE_FILE"); fi
if [[ -n ${CONFIG_FILE:-} ]]; then inputs+=(--config "$CONFIG_FILE"); fi
export OPENBLAS_NUM_THREADS=${OPENBLAS_NUM_THREADS:-1}
for rule in uniform wrong_priority correct_priority; do
  "$py" scripts/run_v1.py "${inputs[@]}" --methods pilot --pi-grid 0.2 --seeds "${SEEDS:-200-219}" --feedback-rule "$rule" --feedback-delay 1 --resample-roster --jobs "${JOBS:-1}" --out "$out/$rule" --log-dir "$out/$rule/logs"
done
"$py" scripts/run_v1.py "${inputs[@]}" --methods pilot --pi-grid 1 --seeds 20 --single-step-trace --resample-roster --out "$out/anchor" --log-dir "$out/anchor/logs"
