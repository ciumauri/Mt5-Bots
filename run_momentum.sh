#!/usr/bin/env bash
# Momentum ETF — pipeline completo (Python nativo, fora do MT5/Wine).
#
#   ./run_momentum.sh              # NB1 + NB2 + NB3 + sinal atual
#   ./run_momentum.sh research     # só NB1 deciles
#   ./run_momentum.sh signals      # NB2 + cache
#   ./run_momentum.sh backtest     # NB3 (requer cache NB2)
#   ./run_momentum.sh signal       # export JSON top-10
#   ./run_momentum.sh setup        # só venv + deps

set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
VENV="$ROOT/momentum_bot/.venv"
PY="$VENV/bin/python"
STEP="${1:-all}"

cd "$ROOT"

_setup() {
  if [[ ! -x "$PY" ]]; then
    echo "[momentum] criando venv em momentum_bot/.venv ..."
    python3 -m venv "$VENV"
  fi
  "$PY" -m pip install -q -U pip
  "$PY" -m pip install -q -r momentum_bot/requirements.txt
}

case "$STEP" in
  setup)
    _setup
    echo "[momentum] setup OK"
    ;;
  research)
    _setup
    "$PY" -m momentum_bot.research --refresh --source yf
    ;;
  signals)
    _setup
    "$PY" -m momentum_bot.build_signals --source yf
    ;;
  backtest)
    _setup
    "$PY" -m momentum_bot.backtest_pro
    ;;
  signal)
    _setup
    "$PY" -m momentum_bot.current_signal
    ;;
  all)
    _setup
    echo "=== NB1 research ==="
    "$PY" -m momentum_bot.research --refresh --source yf
    echo ""
    echo "=== NB2 signals ==="
    "$PY" -m momentum_bot.build_signals --source yf
    echo ""
    echo "=== NB3 backtest pro ==="
    "$PY" -m momentum_bot.backtest_pro
    echo ""
    echo "=== Sinal atual ==="
    "$PY" -m momentum_bot.current_signal
    echo ""
    echo "[momentum] artefatos: Reports/momentum_* e momentum_bot/data/"
    ;;
  *)
    echo "Uso: $0 [setup|research|signals|backtest|signal|all]"
    exit 1
    ;;
esac
