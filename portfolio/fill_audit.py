"""Auditoria no preco executado, nao no TP estatico do sinal.

O SL/TP enviado na ordem e o do candle. O fill escorrega. O alvo e o
stop economicos sao a mesma distancia, reancorada no preco medio
executado. Bater o TP da ordem nao e o mesmo que bater o alvo do fill.
"""

from __future__ import annotations


def _positive(value: float | None) -> float | None:
    if value is None:
        return None
    number = float(value)
    if number <= 0:
        return None
    return number


def rebase_targets(
    direction: str,
    signal_entry: float | None,
    signal_sl: float | None,
    signal_tp: float | None,
    fill_entry: float | None,
) -> tuple[float | None, float | None]:
    """Devolve (fill_sl, fill_tp). TP ausente nao inventa alvo."""
    entry = _positive(signal_entry)
    fill = _positive(fill_entry)
    sl = _positive(signal_sl)
    tp = _positive(signal_tp)
    if entry is None or fill is None or sl is None:
        return None, None

    side = direction.upper()
    if side == "BUY":
        risk = entry - sl
        reward = (tp - entry) if tp is not None and tp > entry else None
        if risk <= 0:
            return None, None
        fill_sl = fill - risk
        fill_tp = (fill + reward) if reward is not None and reward > 0 else None
        return fill_sl, fill_tp

    if side == "SELL":
        risk = sl - entry
        reward = (entry - tp) if tp is not None and tp < entry else None
        if risk <= 0:
            return None, None
        fill_sl = fill + risk
        fill_tp = (fill - reward) if reward is not None and reward > 0 else None
        return fill_sl, fill_tp

    return None, None


def _near(price: float | None, target: float | None, risk: float | None) -> str:
    if price is None or target is None or risk is None or risk <= 0:
        return ""
    tol = max(abs(risk) * 0.02, abs(target) * 1e-5)
    return "sim" if abs(price - target) <= tol else "nao"


def audit_fill(
    *,
    direction: str,
    fill_entry: float,
    exit_price: float,
    signal_entry: float | None,
    signal_sl: float | None,
    signal_tp: float | None,
) -> dict[str, str | float]:
    """Colunas novas do forward journal. Strings vazias quando nao da para medir."""
    fill_sl, fill_tp = rebase_targets(
        direction, signal_entry, signal_sl, signal_tp, fill_entry
    )
    entry = _positive(signal_entry)
    sl = _positive(signal_sl)
    tp = _positive(signal_tp)
    fill = _positive(fill_entry)
    exit_px = _positive(exit_price)

    slippage = ""
    signal_risk = ""
    if entry is not None and fill is not None:
        raw = (fill - entry) if direction.upper() == "BUY" else (entry - fill)
        slippage = round(raw, 8)

    if entry is not None and sl is not None:
        risk = (entry - sl) if direction.upper() == "BUY" else (sl - entry)
        if risk > 0:
            signal_risk = risk

    fill_risk = ""
    r_fill = ""
    if fill is not None and fill_sl is not None and exit_px is not None:
        if direction.upper() == "BUY" and fill > fill_sl:
            fill_risk = fill - fill_sl
            r_fill = round((exit_px - fill) / fill_risk, 4)
        elif direction.upper() == "SELL" and fill_sl > fill:
            fill_risk = fill_sl - fill
            r_fill = round((fill - exit_px) / fill_risk, 4)

    def _num(value: float | None) -> str | float:
        if value is None:
            return ""
        return round(float(value), 8)

    return {
        "signal_entry": _num(entry),
        "signal_sl": _num(sl),
        "signal_tp": _num(tp),
        "fill_sl": _num(fill_sl),
        "fill_tp": _num(fill_tp),
        "slippage": slippage,
        "hit_signal_tp": _near(exit_px, tp, signal_risk if signal_risk != "" else None),
        "hit_fill_tp": _near(exit_px, fill_tp, fill_risk if fill_risk != "" else None),
        "r_fill": r_fill,
    }
