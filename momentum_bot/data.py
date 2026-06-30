"""Download, cache e resample de preços (NB1/NB2)."""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from momentum_bot import config
from momentum_bot.dhi import load_course_functions
from momentum_bot.universe import all_tickers


def _api_keys() -> tuple[str | None, str | None]:
    return os.environ.get("FMP_API_KEY"), os.environ.get("EODHD_API_KEY")


def ensure_data_dir() -> Path:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    return config.DATA_DIR


def fetch_monthly_prices(
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    tickers: list[str] | None = None,
    source: str | None = None,
) -> pd.DataFrame:
    """Preços diários agregados ao fechamento mensal (ME)."""
    fn = load_course_functions()
    start = start_date or config.START_DATE
    end = end_date or config.END_DATE
    symbols = tickers or all_tickers()
    fmp, eod = _api_keys()

    daily = fn.get_bulk_prices(
        symbols,
        start,
        end,
        frequency="D",
        source=source or "yf",
        fmp_api_key=fmp,
        eodhd_api_key=eod,
    )
    monthly = daily.resample("ME").last()
    monthly.index = pd.to_datetime(monthly.index)
    return monthly.sort_index()


def fetch_daily_ohlc(
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    tickers: list[str] | None = None,
    source: str | None = None,
) -> pd.DataFrame:
    """OHLC diário multi-index (ticker, field) para backtest NB3."""
    fn = load_course_functions()
    start = start_date or config.START_DATE
    end = end_date or config.END_DATE
    symbols = tickers or all_tickers()

    if hasattr(fn, "get_bulk_ohlc"):
        try:
            return fn.get_bulk_ohlc(symbols, start, end, source=source or "yf")
        except Exception as exc:
            print(f"[data] bulk OHLC falhou ({exc}); fallback ticker-a-ticker")

    fmp, eod = _api_keys()

    frames: list[pd.DataFrame] = []
    for ticker in symbols:
        try:
            df = fn.get_stock_prices(
                ticker,
                start,
                end,
                fmp_api_key=fmp,
                eodhd_api_key=eod,
                source=source,
            )
        except Exception as exc:
            print(f"[data] skip {ticker}: {exc}")
            continue

        col_map = {
            "adjClose": "close",
            "adjusted_close": "close",
            "Adj Close": "close",
            "close": "close",
            "Close": "close",
            "open": "open",
            "Open": "open",
            "high": "high",
            "High": "high",
            "low": "low",
            "Low": "low",
        }
        out = pd.DataFrame(index=pd.to_datetime(df.index))
        for src, dst in col_map.items():
            if src in df.columns and dst not in out.columns:
                out[dst] = df[src]
        if "close" not in out.columns:
            continue
        out.columns = pd.MultiIndex.from_product([[ticker], out.columns])
        frames.append(out)

    if not frames:
        raise ValueError("Nenhum OHLC diário obtido")

    combined = pd.concat(frames, axis=1).sort_index()
    return combined


def filter_universe_by_coverage(
    df_monthly: pd.DataFrame,
    *,
    min_coverage: float = 1.0,
) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Corte quando cobertura minima e atingida (1.0 = todos os simbolos)."""
    coverage = df_monthly.notna().mean(axis=1)
    eligible = coverage[coverage >= min_coverage]
    if eligible.empty:
        full_rows = df_monthly.index[df_monthly.notna().all(axis=1)]
        if len(full_rows) == 0:
            cutoff = df_monthly.index[0]
            cols = df_monthly.columns.tolist()
        else:
            cutoff = full_rows[0]
            cols = df_monthly.loc[cutoff].dropna().index.tolist()
    else:
        cutoff = eligible.index[0]
        cols = df_monthly.loc[cutoff].dropna().index.tolist()

    filtered = df_monthly[cols].loc[cutoff:].copy()
    return filtered, pd.Timestamp(cutoff)


def filter_symbols_min_history(
    df_monthly: pd.DataFrame,
    *,
    min_months: int = 24,
) -> pd.DataFrame:
    """Mantem colunas com pelo menos min_months de fechamentos validos."""
    counts = df_monthly.notna().sum()
    keep = counts[counts >= min_months].index.tolist()
    return df_monthly[keep].copy()


def monthly_returns(df_monthly: pd.DataFrame) -> pd.DataFrame:
    return df_monthly.pct_change(fill_method="ffill").dropna(how="all")


def save_cache(
    df_monthly: pd.DataFrame,
    df_daily: pd.DataFrame | None = None,
    top_etfs: pd.Series | None = None,
) -> None:
    ensure_data_dir()
    df_monthly.to_pickle(config.PKL_MONTHLY)
    if df_daily is not None:
        df_daily.to_pickle(config.PKL_DAILY)
    if top_etfs is not None:
        top_etfs.to_pickle(config.PKL_TOP_ETFS)


def load_monthly() -> pd.DataFrame:
    return pd.read_pickle(config.PKL_MONTHLY)


def load_daily() -> pd.DataFrame:
    return pd.read_pickle(config.PKL_DAILY)


def load_top_etfs() -> pd.Series:
    return pd.read_pickle(config.PKL_TOP_ETFS)


def daily_close_panel(df_daily: pd.DataFrame) -> pd.DataFrame:
    """Extrai painel de fechamentos a partir do multi-index OHLC."""
    if isinstance(df_daily.columns, pd.MultiIndex):
        if "close" in df_daily.columns.get_level_values(1):
            return df_daily.xs("close", level=1, axis=1)
        if "open" in df_daily.columns.get_level_values(1):
            return df_daily.xs("open", level=1, axis=1)
    return df_daily.copy()
