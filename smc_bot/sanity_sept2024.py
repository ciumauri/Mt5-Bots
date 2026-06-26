"""Autópsia dos trades catastróficos de set/2024 — lote inflado por SL cirúrgico."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from smc_bot import config
from smc_bot.helpers import calc_volume, get_rates
from smc_bot.profiles import apply, load
from smc_bot.volatility import atr_regime_from_d1

TARGET_DATES = (date(2024, 9, 6), date(2024, 9, 11))


def _inspect_day(session_date: date) -> None:
    df_d1 = get_rates(mt5, config.SYMBOL, config.TIMEFRAME_CTX, 60)
    snap = atr_regime_from_d1(
        df_d1,
        session_date,
        period=config.ATR_PERIOD,
        median_lookback=config.ATR_MEDIAN_LOOKBACK,
    )
    print(f"\n=== {session_date} ===")
    if snap:
        print(
            f"ATR D1: {snap.atr_atual:.5f} | mediana: {snap.atr_mediano:.5f} | "
            f"ratio: {snap.atr_ratio:.2f}"
        )
    else:
        print("ATR D1: indisponível")

    df_m15 = get_rates(mt5, config.SYMBOL, config.TIMEFRAME, 500)
    if df_m15 is None:
        return
    day_bars = df_m15[
        df_m15["time"].map(lambda t: date.fromtimestamp(int(t))) == session_date
    ]
    if day_bars.empty:
        print("Sem barras M15 no dia")
        return

    hi = float(day_bars["high"].max())
    lo = float(day_bars["low"].min())
    print(f"Range M15 do dia: {lo:.3f} – {hi:.3f} ({(hi - lo) / config.POINT:.0f} pts)")

    # SL típico SMC: sweep wick + padding (exemplo com range do dia)
    pad = config.POINT * config.SPREAD_PADDING
    sl_dist_tight = max(hi - lo, pad) * 0.05  # proxy mínimo ~5% do range
    sl_dist_surgical = pad * 10  # ~20 pts — ordem de grandeza de stop cirúrgico

    for label, sl_dist in [("SL_cirurgico_20pts", sl_dist_surgical), ("SL_5pct_range", sl_dist_tight)]:
        vol = calc_volume(mt5, config.SYMBOL, sl_dist, config.RISK_PERCENT)
        info = mt5.symbol_info(config.SYMBOL)
        tick_val = info.trade_tick_value if info else 0
        tick_sz = info.trade_tick_size if info else config.POINT
        loss_est = (sl_dist / tick_sz) * tick_val * vol if tick_sz else 0
        bal = config.RISK_BASE_BALANCE
        print(
            f"  {label}: sl_dist={sl_dist:.5f} ({sl_dist/config.POINT:.0f}pts) "
            f"vol={vol:.2f} perda_nominal_SL={loss_est:.2f} ({100*loss_est/bal:.2f}% @ {bal:.0f})"
        )


def main() -> None:
    apply(load("usdjpy_locked"))
    connect_mt5()
    print(f"Perfil: usdjpy_locked | risco={config.RISK_PERCENT}% | {config.SYMBOL}")
    for d in TARGET_DATES:
        _inspect_day(d)
    mt5.shutdown()


if __name__ == "__main__":
    main()
