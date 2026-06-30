"""Download de preços via MetaTrader5 (XM Global)."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import MetaTrader5 as mt5
import pandas as pd

from momentum_bot import config
from momentum_bot.data import filter_universe_by_coverage, monthly_returns, save_cache
from momentum_bot.resample_freq import month_end_freq
from momentum_bot.universe_xm import all_symbols

_D1_BARS_FALLBACK = 120_000
MIN_D1_BARS = 60


def mt5_files_dir() -> Path:
    """Pasta MQL5/Files do terminal conectado (onde o EA lê JSON)."""
    override = os.getenv("MT5_FILES_DIR", "").strip()
    if override:
        return Path(override)

    info = mt5.terminal_info()
    if info is None or not getattr(info, "data_path", None):
        raise RuntimeError(
            "MT5_FILES_DIR não definido e terminal_info().data_path indisponível. "
            "Conecte o MT5 ou defina MT5_FILES_DIR no .env"
        )
    return Path(info.data_path) / "MQL5" / "Files"


def _ensure_symbols(symbols: list[str]) -> list[str]:
    ok: list[str] = []
    for sym in symbols:
        if not mt5.symbol_select(sym, True):
            print(f"[data_mt5] skip {sym}: symbol_select falhou ({mt5.last_error()})")
            continue
        info = mt5.symbol_info(sym)
        if info is None:
            print(f"[data_mt5] skip {sym}: sem symbol_info")
            continue
        ok.append(sym)
    return ok


def _copy_d1_rates(sym: str, start: datetime, end: datetime):
    """D1: copy_rates_from_pos primeiro (mais estavel na XM), depois range."""
    raw = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_D1, 0, _D1_BARS_FALLBACK)
    if raw is not None and len(raw) > 0:
        df = pd.DataFrame(raw)
        df["_dt"] = pd.to_datetime(df["time"], unit="s")
        mask = (df["_dt"] >= pd.Timestamp(start)) & (df["_dt"] <= pd.Timestamp(end))
        filtered = df.loc[mask]
        if len(filtered) >= MIN_D1_BARS:
            return filtered.drop(columns="_dt").to_records(index=False)

    rates = mt5.copy_rates_range(sym, mt5.TIMEFRAME_D1, start, end)
    if rates is not None and len(rates) > 0:
        return rates
    return None


def fetch_daily_mt5(
    symbols: list[str] | None = None,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """OHLC diário multi-index (symbol, field) a partir do MT5."""
    syms = symbols or all_symbols()
    syms = _ensure_symbols(syms)
    if not syms:
        raise ValueError("Nenhum símbolo XM disponível no terminal")

    start = datetime.strptime(start_date or config.START_DATE, "%Y-%m-%d")
    end = datetime.strptime(end_date or config.END_DATE, "%Y-%m-%d")
    end_buf = end.replace(hour=23, minute=59, second=59)

    frames: list[pd.DataFrame] = []
    for sym in syms:
        rates = _copy_d1_rates(sym, start, end_buf)
        if rates is None or len(rates) == 0:
            print(f"[data_mt5] skip {sym}: sem barras D1 ({mt5.last_error()})")
            continue
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        df = df.set_index("time")
        out = df.rename(
            columns={
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "tick_volume": "volume",
            }
        )[["open", "high", "low", "close"]]
        out.columns = pd.MultiIndex.from_product([[sym], out.columns])
        frames.append(out)

    if not frames:
        raise ValueError("Nenhum OHLC obtido do MT5")

    combined = pd.concat(frames, axis=1).sort_index()
    return combined


def fetch_monthly_mt5(
    symbols: list[str] | None = None,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Fechamento mensal (ME) a partir de D1 MT5."""
    daily = fetch_daily_mt5(symbols, start_date=start_date, end_date=end_date)
    if isinstance(daily.columns, pd.MultiIndex):
        close = daily.xs("close", level=1, axis=1)
    else:
        close = daily
    monthly = close.resample(month_end_freq()).last()
    monthly.index = pd.to_datetime(monthly.index)
    return monthly.sort_index()


def daily_close_panel(df_daily: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df_daily.columns, pd.MultiIndex):
        if "close" in df_daily.columns.get_level_values(1):
            return df_daily.xs("close", level=1, axis=1)
    return df_daily.copy()


def save_cache_mt5(
    df_monthly: pd.DataFrame,
    df_daily: pd.DataFrame | None = None,
    top_symbols: pd.Series | None = None,
) -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    df_monthly.to_pickle(config.PKL_MONTHLY)
    if df_daily is not None:
        df_daily.to_pickle(config.PKL_DAILY)
    if top_symbols is not None:
        top_symbols.to_pickle(config.PKL_TOP_ETFS)


def load_monthly_mt5() -> pd.DataFrame:
    return pd.read_pickle(config.PKL_MONTHLY)


def load_daily_mt5() -> pd.DataFrame:
    return pd.read_pickle(config.PKL_DAILY)


def load_top_symbols() -> pd.Series:
    return pd.read_pickle(config.PKL_TOP_ETFS)
