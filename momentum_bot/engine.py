"""Motor event-driven NB3 — comissões, slippage, floor shares, log auditável."""

from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import pandas as pd
import pandas_market_calendars as mcal

from momentum_bot import config


def _slippage_factor(rng: random.Random, *, mode: str, bps: float) -> float:
    if mode == "random":
        return 1.0 + rng.uniform(-bps / 10_000, bps / 10_000)
    return 1.0 + bps / 10_000


def run_custom_backtest(
    monthly_picks: pd.Series,
    daily_prices: pd.DataFrame,
    *,
    holding_period: int = config.HOLDING_MONTHS,
    initial_capital: float = config.INITIAL_CAPITAL,
    commission: float = config.COMMISSION_PER_TRADE,
    exchange: str = config.EXCHANGE,
    log_path: Path | None = None,
    slippage_mode: str = "fixed",
    slippage_bps: float = config.SLIPPAGE_BPS,
    random_seed: int = config.RANDOM_SEED,
) -> pd.DataFrame:
    if monthly_picks.empty or daily_prices.empty:
        print("Picks ou preços diários vazios.")
        return pd.DataFrame()

    rng = random.Random(random_seed)
    log_file_path = log_path or config.TRADES_LOG
    log_file_path.parent.mkdir(parents=True, exist_ok=True)

    first_signal = monthly_picks.index[0]
    start_trade_month = (first_signal + pd.DateOffset(months=1)).to_period("M").start_time
    prices = daily_prices[daily_prices.index >= start_trade_month].copy()
    if prices.empty:
        return pd.DataFrame()

    nyse = mcal.get_calendar(exchange)
    all_trading_days = nyse.schedule(
        start_date=prices.index.min(),
        end_date=prices.index.max(),
    ).index

    rebalance_dates: set[pd.Timestamp] = set()
    for signal_date in monthly_picks.index:
        idx = all_trading_days.searchsorted(signal_date, side="right")
        if idx < len(all_trading_days):
            rebalance_dates.add(all_trading_days[idx])

    cash = float(initial_capital)
    holdings: dict[str, float] = {}
    history: list[tuple[pd.Timestamp, float]] = [(prices.index[0], initial_capital)]
    months_held = 0

    with open(log_file_path, "w", encoding="utf-8") as log:
        log.write(
            f"Backtest Start: {prices.index[0].strftime('%Y-%m-%d')}, "
            f"Capital: ${initial_capital:,.2f}\n\n"
        )

        for today in prices.index[1:]:
            if today in rebalance_dates and (months_held >= holding_period or months_held == 0):
                months_held = 1
                log.write(f"--- Rebalance: {today.strftime('%Y-%m-%d')} ---\n")

                market_value = sum(
                    shares * prices.loc[today, ticker]
                    for ticker, shares in holdings.items()
                    if ticker in prices.columns and pd.notna(prices.loc[today, ticker])
                )
                total_value = cash + market_value

                lookup = today - pd.Timedelta(days=1)
                valid_signals = monthly_picks.index[monthly_picks.index <= lookup]
                if len(valid_signals) == 0:
                    target_tickers: list[str] = []
                else:
                    latest = valid_signals[-1]
                    raw = monthly_picks.get(latest, [])
                    target_tickers = [
                        t
                        for t in raw
                        if t in prices.columns and pd.notna(prices.loc[today, t])
                    ]

                if target_tickers:
                    target_per = total_value / len(target_tickers)
                    log.write(f"Portfolio ${total_value:,.2f} | {len(target_tickers)} ETFs @ ${target_per:,.2f}\n")

                    current_val = {
                        t: holdings.get(t, 0) * prices.loc[today, t]
                        for t in holdings
                        if t in prices.columns and pd.notna(prices.loc[today, t])
                    }
                    universe = set(holdings) | set(target_tickers)
                    trades = {
                        t: (target_per if t in target_tickers else 0.0) - current_val.get(t, 0.0)
                        for t in universe
                    }

                    for ticker, trade_value in trades.items():
                        if trade_value >= 0:
                            continue
                        price = prices.loc[today, ticker]
                        if pd.isna(price) or price <= 0:
                            continue
                        slip = _slippage_factor(rng, mode=slippage_mode, bps=slippage_bps)
                        exec_price = price * slip
                        shares_to_sell = np.floor(abs(trade_value) / exec_price)
                        shares_to_sell = min(shares_to_sell, holdings.get(ticker, 0))
                        if shares_to_sell > 0:
                            holdings[ticker] -= shares_to_sell
                            if holdings[ticker] < 1e-6:
                                del holdings[ticker]
                            cash += shares_to_sell * exec_price - commission
                            log.write(
                                f"SELL {int(shares_to_sell)} {ticker} @ ${exec_price:,.2f} "
                                f"comm ${commission:.2f} cash ${cash:,.2f}\n"
                            )

                    for ticker, trade_value in sorted(trades.items()):
                        if trade_value <= 0:
                            continue
                        price = prices.loc[today, ticker]
                        if pd.isna(price) or price <= 0:
                            continue
                        slip = _slippage_factor(rng, mode=slippage_mode, bps=slippage_bps)
                        exec_price = price * slip
                        affordable = (
                            np.floor((cash - commission) / exec_price) if cash > commission else 0
                        )
                        target_shares = np.floor(trade_value / exec_price)
                        shares_to_buy = min(target_shares, affordable)
                        if shares_to_buy > 0:
                            holdings[ticker] = holdings.get(ticker, 0) + shares_to_buy
                            cash -= shares_to_buy * exec_price + commission
                            log.write(
                                f"BUY  {int(shares_to_buy)} {ticker} @ ${exec_price:,.2f} "
                                f"comm ${commission:.2f} cash ${cash:,.2f}\n"
                            )
                    log.write("\n")
            elif today in rebalance_dates:
                months_held += 1

            mkt = sum(
                shares * prices.loc[today, ticker]
                for ticker, shares in holdings.items()
                if ticker in prices.columns and pd.notna(prices.loc[today, ticker])
            )
            history.append((today, cash + mkt))

    daily_df = pd.DataFrame(history, columns=["Date", "Portfolio_Value"]).set_index("Date")
    monthly_val = daily_df.resample("ME").last()

    report = pd.DataFrame(index=monthly_val.index)
    report["Month End Portfolio Value"] = monthly_val["Portfolio_Value"]
    report["Month Beginning Portfolio Value"] = (
        report["Month End Portfolio Value"].shift(1).fillna(initial_capital)
    )
    report["Portfolio Monthly Return"] = report["Month End Portfolio Value"].pct_change()

    if config.BENCHMARK in daily_prices.columns:
        spy_m = daily_prices[config.BENCHMARK].resample("ME").last()
        report["SPY Monthly Return"] = spy_m.pct_change()

    report["Portfolio Cumulative Return"] = (1 + report["Portfolio Monthly Return"]).cumprod()
    if "SPY Monthly Return" in report.columns:
        report["SPY Cumulative Return"] = (1 + report["SPY Monthly Return"]).cumprod()

    return report.dropna()
