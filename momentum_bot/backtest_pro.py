"""NB3 — backtest profissional event-driven.

  python -m momentum_bot.backtest_pro
  python -m momentum_bot.backtest_pro --commission 1.0
"""

from __future__ import annotations

import argparse

import pandas as pd

from momentum_bot import config
from momentum_bot.data import daily_close_panel, ensure_data_dir, load_daily, load_top_etfs
from momentum_bot.backtest_engine import run_custom_backtest
from momentum_bot.reports import build_tear_sheet, plot_equity_curve


def run(
    *,
    commission: float = config.COMMISSION_PER_TRADE,
    capital: float = config.INITIAL_CAPITAL,
    holding_months: int = config.HOLDING_MONTHS,
    slippage_mode: str = "fixed",
) -> None:
    ensure_data_dir()
    if not config.PKL_TOP_ETFS.exists() or not config.PKL_DAILY.exists():
        raise SystemExit(
            "Artefatos ausentes. Rode primeiro:\n"
            "  python -m momentum_bot.build_signals"
        )

    top_etfs = load_top_etfs()
    daily = load_daily()
    close = daily_close_panel(daily)

    print(
        f"[backtest_pro] {len(top_etfs)} sinais | {close.shape[1]} tickers | "
        f"holding={holding_months}m comm=${commission:.2f}/trade"
    )
    report = run_custom_backtest(
        top_etfs,
        close,
        holding_period=holding_months,
        initial_capital=capital,
        commission=commission,
        slippage_mode=slippage_mode,
    )

    if report.empty:
        print("Backtest pro sem resultados.")
        return

    csv_path = config.REPORTS_DIR / "momentum_pro_report.csv"
    report.to_csv(csv_path)
    print(f"[backtest_pro] relatório mensal → {csv_path}")
    print(report.tail(3))

    curve = plot_equity_curve(report)
    print(f"[backtest_pro] equity curve → {curve}")
    print(f"[backtest_pro] trades log → {config.TRADES_LOG}")

    start = report.index[0].strftime("%Y-%m-%d")
    end = report.index[-1].strftime("%Y-%m-%d")
    try:
        ts = build_tear_sheet(report, start_date=start, end_date=end)
        ts_path = config.REPORTS_DIR / "momentum_tear_sheet.csv"
        ts.to_csv(ts_path)
        print(f"[backtest_pro] tear sheet → {ts_path}")
    except Exception as exc:
        print(f"[backtest_pro] tear sheet ignorado: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="NB3 — backtest profissional")
    parser.add_argument("--commission", type=float, default=config.COMMISSION_PER_TRADE)
    parser.add_argument("--capital", type=float, default=config.INITIAL_CAPITAL)
    parser.add_argument(
        "--holding-months",
        type=int,
        default=config.HOLDING_MONTHS,
        help=f"meses entre rebalances (default {config.HOLDING_MONTHS}; lab mensal={config.HOLDING_MONTHS_LAB})",
    )
    parser.add_argument(
        "--slippage-mode",
        choices=("fixed", "random"),
        default="fixed",
    )
    args = parser.parse_args()
    run(
        commission=args.commission,
        capital=args.capital,
        holding_months=args.holding_months,
        slippage_mode=args.slippage_mode,
    )


if __name__ == "__main__":
    main()
