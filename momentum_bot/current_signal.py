"""Exporta sinal mensal atual (top-10) para rebalance manual.

  python -m momentum_bot.current_signal
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import pandas as pd

from momentum_bot import config
from momentum_bot.data import ensure_data_dir, load_top_etfs
from momentum_bot.rebalance import suggested_rebalance as _suggested_rebalance


def next_rebalance_date(signal_date: pd.Timestamp, exchange: str = config.EXCHANGE) -> str:
    """1º dia útil NYSE após sinal (preciso se pandas_market_calendars instalado)."""
    try:
        import pandas_market_calendars as mcal

        nyse = mcal.get_calendar(exchange)
        days = nyse.schedule(start_date=signal_date, end_date=signal_date + pd.Timedelta(days=10))
        if days.empty:
            return _suggested_rebalance(signal_date, 1)[0]
        idx = days.index.searchsorted(signal_date, side="right")
        if idx < len(days.index):
            return days.index[idx].strftime("%Y-%m-%d")
        return days.index[-1].strftime("%Y-%m-%d")
    except ImportError:
        return _suggested_rebalance(signal_date, 1)[0]


def suggested_rebalance(signal_date: pd.Timestamp) -> tuple[str, str]:
    return _suggested_rebalance(signal_date, config.HOLDING_MONTHS)


def run() -> dict:
    ensure_data_dir()
    if not config.PKL_TOP_ETFS.exists():
        raise SystemExit("Rode primeiro: python -m momentum_bot.build_signals")

    top_etfs = load_top_etfs()
    signal_date = top_etfs.index[-1]
    picks = list(top_etfs.iloc[-1])
    weight = round(1.0 / config.TOP_N, 4)
    rebalance_date, rebalance_note = suggested_rebalance(signal_date)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "signal_month_end": signal_date.strftime("%Y-%m-%d"),
        "suggested_rebalance": rebalance_date,
        "rebalance_note": rebalance_note,
        "holding_months": config.HOLDING_MONTHS,
        "lookback_months": config.LOOKBACK_MONTHS,
        "top_n": config.TOP_N,
        "weight_each": weight,
        "commission_assumed_usd": config.COMMISSION_PER_TRADE,
        "holdings": [{"ticker": t, "weight": weight} for t in picks],
    }

    out = config.REPORTS_DIR / f"momentum_signal_{signal_date.strftime('%Y-%m')}.json"
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    print(f"\n[current_signal] salvo {out}")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Export top-10 momentum atual")
    parser.parse_args()
    run()


if __name__ == "__main__":
    main()
