"""Provider yfinance — fallback quando examples/7. functions.py não está no repo."""

from __future__ import annotations

import numpy as np
import pandas as pd
import yfinance as yf


def get_bulk_prices(
    symbols: list[str],
    start: str,
    end: str,
    frequency: str = "D",
    source: str | None = None,
    **_,
) -> pd.DataFrame:
    if source and source.lower() not in ("yf", "yfinance", "yahoo"):
        raise ValueError(f"Provider nativo só suporta source=yf (recebido: {source})")

    raw = yf.download(
        symbols,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
        threads=True,
        group_by="column",
    )
    if raw.empty:
        raise ValueError("yfinance não retornou preços")

    if len(symbols) == 1:
        sym = symbols[0]
        close = raw["Close"].to_frame(sym) if "Close" in raw.columns else raw.iloc[:, 0].to_frame(sym)
    else:
        close = raw["Close"].copy()
        close.columns.name = None

    close.index = pd.to_datetime(close.index)
    return close.sort_index().ffill()


def get_stock_prices(
    ticker: str,
    start: str,
    end: str,
    source: str | None = None,
    **_,
) -> pd.DataFrame:
    if source and source.lower() not in ("yf", "yfinance", "yahoo", None):
        raise ValueError(f"Provider nativo só suporta source=yf (recebido: {source})")

    raw = yf.download(
        ticker,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
    )
    if raw.empty:
        raise ValueError(f"Sem dados para {ticker}")

    out = raw.rename(
        columns={
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    out.index = pd.to_datetime(out.index)
    return out


def get_bulk_ohlc(
    symbols: list[str],
    start: str,
    end: str,
    source: str | None = None,
) -> pd.DataFrame:
    """OHLC diário multi-index (ticker, field) — download em lote."""
    if source and source.lower() not in ("yf", "yfinance", "yahoo", None):
        raise ValueError(f"Provider nativo só suporta source=yf (recebido: {source})")

    raw = yf.download(
        symbols,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
        threads=True,
        group_by="ticker",
    )
    if raw.empty:
        raise ValueError("yfinance não retornou OHLC")

    frames: list[pd.DataFrame] = []
    tickers = list(raw.columns.get_level_values(0).unique()) if isinstance(raw.columns, pd.MultiIndex) else [symbols[0]]

    for ticker in tickers:
        if isinstance(raw.columns, pd.MultiIndex):
            if ticker not in raw.columns.get_level_values(0):
                continue
            sub = raw[ticker].copy()
        else:
            sub = raw.copy()
            ticker = symbols[0]

        sub = sub.rename(
            columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            }
        )
        keep = [c for c in ("open", "high", "low", "close") if c in sub.columns]
        if not keep:
            continue
        sub = sub[keep]
        sub.columns = pd.MultiIndex.from_product([[ticker], sub.columns])
        frames.append(sub)

    if not frames:
        raise ValueError("Nenhum OHLC válido após parse")

    combined = pd.concat(frames, axis=1).sort_index()
    return combined


def tear_sheet(
    rets: pd.DataFrame,
    start_date: str,
    end_date: str,
    exchange: str = "NYSE",
    frequency: str = "M",
    benchmark_col: str = "SPY_Return",
) -> pd.DataFrame:
    """Métricas resumidas (fallback sem notebook DHI)."""
    strat = rets["Strategy_Return"].dropna()
    bench = rets[benchmark_col].dropna() if benchmark_col in rets.columns else None

    def _cagr(series: pd.Series) -> float:
        if series.empty:
            return 0.0
        total = (1 + series).prod()
        years = len(series) / 12 if frequency == "M" else len(series) / 252
        if years <= 0 or total <= 0:
            return 0.0
        return float(total ** (1 / years) - 1)

    def _max_dd(series: pd.Series) -> float:
        curve = (1 + series).cumprod()
        peak = curve.cummax()
        dd = (curve - peak) / peak
        return float(dd.min()) if not dd.empty else 0.0

    def _sharpe(series: pd.Series) -> float:
        if series.std() == 0 or series.empty:
            return 0.0
        ann = np.sqrt(12) if frequency == "M" else np.sqrt(252)
        return float(series.mean() / series.std() * ann)

    rows = {
        "CAGR": _cagr(strat),
        "Volatility": float(strat.std() * np.sqrt(12)),
        "Sharpe": _sharpe(strat),
        "Max_Drawdown": _max_dd(strat),
        "Total_Return": float((1 + strat).prod() - 1),
        "Months": len(strat),
        "Start": start_date,
        "End": end_date,
    }
    if bench is not None and not bench.empty:
        rows["Benchmark_CAGR"] = _cagr(bench)
        rows["Benchmark_Total_Return"] = float((1 + bench).prod() - 1)
        rows["Alpha_CAGR"] = rows["CAGR"] - rows["Benchmark_CAGR"]

    return pd.DataFrame([rows])
