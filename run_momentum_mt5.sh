#!/usr/bin/env bash
# Momentum XM — scan, export, fadiga, forward demo.
#
#   ./run_momentum_mt5.sh                      # cache MT5 + sinal
#   ./run_momentum_mt5.sh --backtest             # + NB2
#   ./run_momentum_mt5.sh --fatigue            # scan + OOS + stress
#   ./run_momentum_mt5.sh --forward            # cache + validation DQ + monitor
#   ./run_momentum_mt5.sh --cache-only
#   ./run_momentum_mt5.sh --refresh-universe

set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

PROFILE="${MOMENTUM_PROFILE:-xm_broad}"
FATIGUE=0
FORWARD=0
REFRESH=0
EXTRA=()

for a in "$@"; do
  case "$a" in
    --fatigue) FATIGUE=1 ;;
    --forward) FORWARD=1 ;;
    --refresh-universe) REFRESH=1; EXTRA+=("$a") ;;
    *) EXTRA+=("$a") ;;
  esac
done

if [[ "$FATIGUE" -eq 1 ]]; then
  echo "=== [1/5] Scan universo XM ==="
  ./run.sh momentum_bot/discover_xm.py --refresh --max-total 120
  echo "=== [2/5] Export + backtest NB2 ==="
  ./run.sh momentum_bot/build_cache_mt5.py --profile "$PROFILE" --backtest --refresh-universe "${EXTRA[@]}"
  echo "=== [3/5] ValidationExports DQ ==="
  ./run.sh momentum_bot/export_validation.py --profile "$PROFILE"
  echo "=== [4/5] Walk-forward ==="
  ./run.sh momentum_bot/backtest_oos.py is2018_2024 --profile "$PROFILE" --use-cache
  ./run.sh momentum_bot/backtest_oos.py is2025 --profile "$PROFILE" --use-cache
  ./run.sh momentum_bot/backtest_oos.py oos2026 --profile "$PROFILE" --use-cache
  echo "=== [5/5] Stress anual ==="
  ./run.sh momentum_bot/backtest_stress.py --yearly --profile "$PROFILE" --use-cache
elif [[ "$FORWARD" -eq 1 ]]; then
  echo "=== [1/4] Cache MT5 + sinal ==="
  ./run.sh momentum_bot/build_cache_mt5.py --profile "$PROFILE" --cache-only "${EXTRA[@]}"
  echo "=== [2/4] ValidationExports ==="
  ./run.sh momentum_bot/export_validation.py --profile "$PROFILE"
  echo "=== [3/4] Monitor forward ==="
  ./run.sh momentum_bot/monitor_momentum.py --profile "$PROFILE" --days 30 --sync-journal
  echo "=== [4/4] Governanca DQ ==="
  ./run.sh portfolio/dq_governance.py --sync-journal
else
  ./run.sh momentum_bot/build_cache_mt5.py --profile "$PROFILE" "${EXTRA[@]}"
fi
