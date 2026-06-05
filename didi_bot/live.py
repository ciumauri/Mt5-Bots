"""Produção — Didi Agulhada v1.4 Strict H1 (EURUSD demo)."""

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
from mt5_connect import connect_mt5

_TRADE_MODE = {0: "Demo", 1: "Contest", 2: "Real"}


def _preflight() -> None:
    account = mt5.account_info()
    if account is None:
        raise RuntimeError(f"account_info() falhou: {mt5.last_error()}")

    terminal = mt5.terminal_info()
    if terminal is None:
        raise RuntimeError(f"terminal_info() falhou: {mt5.last_error()}")

    if not terminal.trade_allowed:
        raise RuntimeError(
            "AutoTrading desligado no MT5. Ative 'Algo Trading' / botão verde na toolbar."
        )

    mode = _TRADE_MODE.get(account.trade_mode, str(account.trade_mode))
    if account.trade_mode == 2:
        print("[AVISO] Conta REAL — forward test recomendado em DEMO primeiro.")

    for symbol in config.SYMBOLS:
        info = mt5.symbol_info(symbol)
        if info is None or not info.visible:
            if not mt5.symbol_select(symbol, True):
                raise RuntimeError(f"Não foi possível selecionar {symbol}: {mt5.last_error()}")

    print(f"Didi Agulhada LIVE | {config.BOT_VERSION} | magic={config.MAGIC_NUMBER}")
    print(f"Conta: {account.login} @ {account.server} [{mode}] | saldo={account.balance:.2f}")
    if config.USE_DYNAMIC_LOT and config.RISK_PERCENT > 0:
        alvo = account.balance * (config.RISK_PERCENT / 100)
        print(
            f"Risco: {config.RISK_PERCENT}% do saldo (~${alvo:.2f}/trade) | "
            f"lote dinâmico {config.MIN_LOT}–{config.MAX_LOT}"
        )
    else:
        print(f"Lote fixo: {config.MIN_LOT}")
    print(f"Par: {', '.join(config.SYMBOLS)} | TF=H1 | poll={config.POLL_SECONDS}s")
    print(
        f"Entrada: compress≤{config.COMPRESSION_MAX_PIPS}pips, MAS no candle | "
        f"Saída: BE@{config.BE_RATIO}R + trailing ATR"
    )
    print("Frequência esperada: ~1 trade/mês — sem sinal por semanas é normal.")
    print("Ctrl+C para parar.\n")


def main() -> None:
    connect_mt5()
    _preflight()
    engine = DidiBotEngine(mt5)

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
