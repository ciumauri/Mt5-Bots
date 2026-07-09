"""Roda o Heiken Ashi Trend bot isolado (magic 90018).

  ./run.sh ha_trend_bot/live.py --check
  ./run.sh ha_trend_bot/live.py
  ./run.sh ha_trend_bot/live.py --profile gold_d1_exploratory
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from didi_bot.pair_config import from_profile
from ha_trend_bot.engine import HATrendEngine
from ha_trend_bot.profiles import apply as apply_profile
from ha_trend_bot.profiles import load as load_profile
from mt5_connect import connect_mt5, ensure_mt5_connected


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Heiken Ashi Trend bot isolado")
    p.add_argument(
        "--profile",
        default="us30_d1_exploratory",
        help="Perfil em ha_trend_bot/profiles/ (default: us30_d1_exploratory)",
    )
    p.add_argument(
        "--check",
        action="store_true",
        help="Só conecta e valida símbolo/perfil; não entra no loop",
    )
    return p.parse_args()


def main() -> None:
    args = _parse_args()
    profile = load_profile(args.profile)
    apply_profile(profile)
    pair = from_profile(profile, risk_percent=profile.RISK_PERCENT)
    engine = HATrendEngine(mt5, pair=pair, profile=profile)

    connect_mt5()
    account = mt5.account_info()
    if account is None:
        raise RuntimeError(f"account_info() falhou: {mt5.last_error()}")

    terminal = mt5.terminal_info()
    if terminal is None or not terminal.trade_allowed:
        raise RuntimeError("AutoTrading desligado no MT5.")

    if not mt5.symbol_select(pair.symbol, True):
        raise RuntimeError(f"Não foi possível selecionar {pair.symbol}: {mt5.last_error()}")

    print("=== HA TREND BOT (isolado) ===")
    print(
        f"Conta: {account.login} @ {account.server} | "
        f"{pair.symbol} magic={pair.magic_number} | {pair.label}"
    )
    print(f"Perfil: {args.profile} | poll={profile.POLL_SECONDS}s\n")

    if args.check:
        print("[CHECK] Bot validado. Nenhuma ordem enviada.")
        mt5.shutdown()
        return

    try:
        while True:
            if ensure_mt5_connected(quiet=True):
                engine.tick()
            time.sleep(profile.POLL_SECONDS)
    except KeyboardInterrupt:
        print(f"\n[{datetime.now(timezone.utc).strftime('%H:%M:%S')} UTC] Encerrando...")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
