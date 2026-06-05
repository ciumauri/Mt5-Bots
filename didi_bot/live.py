"""Producao — Didi Agulhada v1.4 Strict H1 (par unico).

  ./run.sh didi_bot/live.py                              # EURUSD locked default
  ./run.sh didi_bot/live.py --symbol AUDUSD --magic 90003 --risk 1.0

Portfólio EURUSD+AUDUSD (recomendado):
  ./run.sh didi_bot/live_portfolio.py
"""

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from didi_bot import config
from didi_bot.engine import DidiBotEngine
from didi_bot.pair_config import PairConfig, from_profile
from didi_bot.profiles import apply, load
from mt5_connect import connect_mt5

_TRADE_MODE = {0: "Demo", 1: "Contest", 2: "Real"}
_LOCKED = {
    "EURUSD": "eurusd_v14_strict",
    "AUDUSD": "audusd_v14_strict",
}


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Didi Agulhada live (par unico)")
    parser.add_argument("--symbol", default="EURUSD", help="Par (EURUSD ou AUDUSD locked)")
    parser.add_argument("--magic", type=int, default=None, help="Magic number MT5")
    parser.add_argument("--risk", type=float, default=None, help="Risco %% do saldo por trade")
    return parser.parse_args()


def _resolve_pair(args: argparse.Namespace) -> PairConfig:
    symbol = args.symbol.upper()
    profile_name = _LOCKED.get(symbol)
    if profile_name is None:
        valid = ", ".join(_LOCKED)
        raise SystemExit(f"Par nao locked: {symbol}. Use: {valid}")

    apply(load(profile_name))
    pair = from_profile(load(profile_name), risk_percent=args.risk)
    if args.magic is not None:
        pair = PairConfig(
            symbol=pair.symbol,
            magic_number=args.magic,
            risk_percent=pair.risk_percent,
            slippage=pair.slippage,
            max_positions=pair.max_positions,
            label=pair.label,
        )
    return pair


def _preflight(pair: PairConfig) -> None:
    account = mt5.account_info()
    if account is None:
        raise RuntimeError(f"account_info() falhou: {mt5.last_error()}")

    terminal = mt5.terminal_info()
    if terminal is None:
        raise RuntimeError(f"terminal_info() falhou: {mt5.last_error()}")

    if not terminal.trade_allowed:
        raise RuntimeError(
            "AutoTrading desligado no MT5. Ative Algo Trading (botao verde na toolbar)."
        )

    mode = _TRADE_MODE.get(account.trade_mode, str(account.trade_mode))
    if account.trade_mode == 2:
        print("[AVISO] Conta REAL - forward test recomendado em DEMO primeiro.")

    info = mt5.symbol_info(pair.symbol)
    if info is None or not info.visible:
        if not mt5.symbol_select(pair.symbol, True):
            raise RuntimeError(f"Nao foi possivel selecionar {pair.symbol}: {mt5.last_error()}")

    print(f"Didi Agulhada LIVE | {pair.label} | magic={pair.magic_number}")
    print(f"Conta: {account.login} @ {account.server} [{mode}] | saldo={account.balance:.2f}")
    if config.USE_DYNAMIC_LOT and pair.risk_percent > 0:
        alvo = account.balance * (pair.risk_percent / 100)
        print(
            f"Risco: {pair.risk_percent}% do saldo (~${alvo:.2f}/trade) | "
            f"lote dinamico {config.MIN_LOT}-{config.MAX_LOT}"
        )
    print(f"Par: {pair.symbol} | TF=H1 | poll={config.POLL_SECONDS}s")
    print(
        f"Entrada: compress<={config.COMPRESSION_MAX_PIPS}pips, MAS no candle | "
        f"Saida: BE@{config.BE_RATIO}R + trailing ATR"
    )
    print("Frequencia esperada: ~1 trade/mes - sem sinal por semanas e normal.")
    print("Ctrl+C para parar.\n")


def main() -> None:
    args = _parse_args()
    pair = _resolve_pair(args)

    connect_mt5()
    _preflight(pair)
    engine = DidiBotEngine(mt5, pair=pair)

    try:
        while True:
            engine.tick()
            time.sleep(config.POLL_SECONDS)
    except KeyboardInterrupt:
        print(f"\n[{datetime.now(timezone.utc).strftime('%H:%M:%S')} UTC] Encerrando...")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
