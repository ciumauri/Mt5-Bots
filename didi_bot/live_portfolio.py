"""Producao — portfólio v1.4 Strict H1 (EURUSD + AUDUSD).

Um processo, dois engines isolados (magic + risco por par).
  ./run.sh didi_bot/live_portfolio.py

Par unico (processo separado):
  ./run.sh didi_bot/live.py --symbol EURUSD --magic 90002 --risk 1.0
  ./run.sh didi_bot/live.py --symbol AUDUSD --magic 90003 --risk 1.0
"""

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
from didi_bot.profiles import portfolio_v14_locked as portfolio
from mt5_connect import connect_mt5

_TRADE_MODE = {0: "Demo", 1: "Contest", 2: "Real"}
_PROFILE_MAP = {
    "EURUSD": "eurusd_v14_strict",
    "AUDUSD": "audusd_v14_strict",
}


def _load_pairs() -> list[PairConfig]:
    pairs: list[PairConfig] = []
    apply(load("v14_strict_core"))
    for profile_name, risk in portfolio.PAIRS:
        profile = load(profile_name)
        pairs.append(from_profile(profile, risk_percent=risk))
    return pairs


def _preflight(pairs: list[PairConfig]) -> None:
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

    symbols = {p.symbol for p in pairs}
    for symbol in sorted(symbols):
        info = mt5.symbol_info(symbol)
        if info is None or not info.visible:
            if not mt5.symbol_select(symbol, True):
                raise RuntimeError(f"Nao foi possivel selecionar {symbol}: {mt5.last_error()}")

    print("Didi Agulhada LIVE | Portfolio v1.4 Strict H1 [LOCKED]")
    print(f"Conta: {account.login} @ {account.server} [{mode}] | saldo={account.balance:.2f}")
    print(f"TF=H1 | poll={portfolio.POLL_SECONDS}s")
    print(
        f"Entrada: compress<={config.COMPRESSION_MAX_PIPS}pips, MAS no candle | "
        f"Saida: BE@{config.BE_RATIO}R + trailing ATR"
    )
    print("Pares ativos:")
    for p in pairs:
        alvo = account.balance * (p.risk_percent / 100)
        print(
            f"  - {p.symbol} | magic={p.magic_number} | risco={p.risk_percent}% "
            f"(~${alvo:.2f}/trade) | {p.label}"
        )
    total_risk = sum(p.risk_percent for p in pairs)
    print(f"Risco agregado (stops simultaneos): ~{total_risk:.1f}% do saldo")
    print("Frequencia esperada: ~2 trades/mes no portfólio - silencio e normal.")
    print("Ctrl+C para parar.\n")


def main() -> None:
    pairs = _load_pairs()
    engines = [DidiBotEngine(mt5, pair=p) for p in pairs]

    connect_mt5()
    _preflight(pairs)

    try:
        while True:
            for engine in engines:
                engine.tick()
            time.sleep(portfolio.POLL_SECONDS)
    except KeyboardInterrupt:
        print(f"\n[{datetime.now(timezone.utc).strftime('%H:%M:%S')} UTC] Encerrando...")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
