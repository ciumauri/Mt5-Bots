"""Probe de execucao MT5 — valida que o broker aceita ordens reais (demo).

Nao e estrategia. Use antes/durante forward test para confirmar o pipeline.

  ./run.sh portfolio/execution_probe.py ping
  ./run.sh portfolio/execution_probe.py market --symbol EURUSD
  ./run.sh portfolio/execution_probe.py limit --symbol USDJPY
  ./run.sh portfolio/execution_probe.py all
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
from strategytester5.trade_classes.Trade import CTrade

from mt5_connect import connect_mt5, server_now

PROBE_MAGIC = 90999
SLIPPAGE = 20


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Probe de execucao MT5 (demo)")
    p.add_argument(
        "mode",
        choices=("ping", "market", "limit", "all"),
        nargs="?",
        default="all",
        help="ping=conectividade | market=roundtrip | limit=pending+cancel | all",
    )
    p.add_argument("--symbol", default=None, help="Simbolo (default: EURUSD market, USDJPY limit)")
    p.add_argument("--force", action="store_true", help="Permite conta REAL (nao recomendado)")
    return p.parse_args()


def _require_demo(force: bool) -> None:
    account = mt5.account_info()
    if account is None:
        raise RuntimeError(f"account_info falhou: {mt5.last_error()}")
    if account.trade_mode == 2 and not force:
        raise RuntimeError(
            "Conta REAL detectada. Probe bloqueado. Use conta demo ou --force (nao recomendado)."
        )
    terminal = mt5.terminal_info()
    if terminal is None or not terminal.trade_allowed:
        raise RuntimeError("AutoTrading desligado no MT5.")


def _ensure_symbol(symbol: str) -> None:
    if not mt5.symbol_select(symbol, True):
        raise RuntimeError(f"symbol_select({symbol}) falhou: {mt5.last_error()}")


def _trade(symbol: str) -> CTrade:
    return CTrade(
        magic_number=PROBE_MAGIC,
        deviation_points=SLIPPAGE,
        filling_type_symbol=symbol,
        terminal=mt5,
    )


def _place_buy_limit(
    trade: CTrade,
    volume: float,
    entry: float,
    symbol: str,
    sl: float,
    tp: float,
    comment: str,
) -> bool:
    if hasattr(trade, "buy_limit"):
        return trade.buy_limit(volume, entry, symbol, sl=sl, tp=tp, comment=comment)

    request = {
        "action": mt5.TRADE_ACTION_PENDING,
        "symbol": symbol,
        "volume": float(volume),
        "type": mt5.ORDER_TYPE_BUY_LIMIT,
        "price": float(entry),
        "sl": float(sl),
        "tp": float(tp),
        "deviation": SLIPPAGE,
        "magic": PROBE_MAGIC,
        "comment": comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_RETURN,
    }
    result = mt5.order_send(request)
    if result is None:
        return False
    if result.retcode != mt5.TRADE_RETCODE_DONE:
        print(f"[PROBE] order_send retcode={result.retcode} {result.comment}")
        return False
    return True


def _cleanup_probe(symbol: str) -> None:
    trade = _trade(symbol)
    for pos in mt5.positions_get(symbol=symbol) or []:
        if pos.magic == PROBE_MAGIC:
            trade.position_close(pos.ticket)
            print(f"[PROBE] Posicao {pos.ticket} fechada")
    for order in mt5.orders_get(symbol=symbol) or []:
        if order.magic == PROBE_MAGIC:
            trade.order_delete(order.ticket)
            print(f"[PROBE] Ordem {order.ticket} cancelada")


def cmd_ping() -> None:
    account = mt5.account_info()
    terminal = mt5.terminal_info()
    now = server_now(mt5)
    print(f"[PROBE:ping] OK conta={account.login} saldo={account.balance:.2f}")
    print(f"[PROBE:ping] trade_allowed={terminal.trade_allowed} server_now={now}")
    for sym in ("EURUSD", "USDJPY", "GOLD", "US30Cash"):
        tick = mt5.symbol_info_tick(sym)
        if tick:
            print(f"[PROBE:ping] {sym} bid={tick.bid} ask={tick.ask}")


def cmd_market(symbol: str) -> None:
    _ensure_symbol(symbol)
    _cleanup_probe(symbol)

    info = mt5.symbol_info(symbol)
    tick = mt5.symbol_info_tick(symbol)
    if info is None or tick is None:
        raise RuntimeError(f"Sem quote para {symbol}")

    volume = max(info.volume_min, 0.01)
    point = info.point
    ask = float(tick.ask)
    sl = ask - 200 * point
    tp = ask + 200 * point

    trade = _trade(symbol)
    print(f"[PROBE:market] BUY {symbol} vol={volume} @ {ask:.5f} magic={PROBE_MAGIC}")
    ok = trade.buy(volume, symbol, price=ask, sl=sl, tp=tp, comment="PROBE_MARKET")
    if not ok:
        raise RuntimeError(f"buy falhou: {mt5.last_error()}")

    time.sleep(1)
    positions = [p for p in (mt5.positions_get(symbol=symbol) or []) if p.magic == PROBE_MAGIC]
    if not positions:
        raise RuntimeError("Posicao nao apareceu no book apos buy")

    ticket = positions[0].ticket
    print(f"[PROBE:market] Posicao aberta ticket={ticket} — fechando...")
    if not trade.position_close(ticket):
        raise RuntimeError(f"position_close falhou: {mt5.last_error()}")

    print("[PROBE:market] ROUNDTRIP OK — market buy + close confirmados")


def cmd_limit(symbol: str) -> None:
    _ensure_symbol(symbol)
    _cleanup_probe(symbol)

    info = mt5.symbol_info(symbol)
    tick = mt5.symbol_info_tick(symbol)
    if info is None or tick is None:
        raise RuntimeError(f"Sem quote para {symbol}")

    point = info.point
    digits = info.digits
    bid = float(tick.bid)
    # Limit longe do mercado — nao deve executar
    entry = round(bid - 500 * point, digits)
    sl = round(entry - 100 * point, digits)
    tp = round(entry + 100 * point, digits)
    volume = max(info.volume_min, 0.01)

    trade = _trade(symbol)
    print(f"[PROBE:limit] BUY_LIMIT {symbol} vol={volume} @ {entry:.5f} magic={PROBE_MAGIC}")

    ok = _place_buy_limit(trade, volume, entry, symbol, sl, tp, "PROBE_LIMIT")
    if not ok:
        raise RuntimeError(f"buy_limit falhou: {mt5.last_error()}")

    time.sleep(1)
    orders = [o for o in (mt5.orders_get(symbol=symbol) or []) if o.magic == PROBE_MAGIC]
    if not orders:
        raise RuntimeError("Ordem pendente nao apareceu no book apos buy_limit")

    ticket = orders[0].ticket
    print(f"[PROBE:limit] Pendente no book ticket={ticket} — cancelando...")
    if not trade.order_delete(ticket):
        raise RuntimeError(f"order_delete falhou: {mt5.last_error()}")

    print("[PROBE:limit] LIMIT CYCLE OK — pending colocada e cancelada")


def run_startup_probe(force: bool = False) -> None:
    """Probe leve no arranque do live: ping + limit cycle (sem market roundtrip)."""
    _require_demo(force)
    print("\n=== EXECUTION PROBE (startup) ===")
    cmd_ping()
    cmd_limit("USDJPY")
    print("=== PROBE startup OK ===\n")


def main() -> None:
    args = _parse_args()
    connect_mt5()
    _require_demo(args.force)

    try:
        if args.mode in ("ping", "all"):
            cmd_ping()
        if args.mode in ("market", "all"):
            sym = args.symbol or "EURUSD"
            cmd_market(sym)
        if args.mode in ("limit", "all"):
            sym = args.symbol or "USDJPY"
            cmd_limit(sym)
        print("\n[PROBE] Todos os testes solicitados passaram.")
    finally:
        for sym in {args.symbol or "EURUSD", args.symbol or "USDJPY", "EURUSD", "USDJPY"}:
            _cleanup_probe(sym)
        mt5.shutdown()


if __name__ == "__main__":
    main()
