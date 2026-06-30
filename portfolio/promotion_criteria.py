"""Cap. 10 DQ — tiers de promocao demo -> monitor -> full capital.

Regras derivadas do veredito institucional + forward journal.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from portfolio.validation_engine import PortfolioValidationEngine, ValidationCriteria

# slug -> (kind, symbol, risk_pct default locked)
FLEET: dict[str, tuple[str, str, float]] = {
    "breakout_gold": ("breakout", "GOLD", 1.0),
    "didi_eurusd": ("didi", "EURUSD", 1.0),
    "didi_audusd": ("didi", "AUDUSD", 1.0),
    "orb_us30": ("orb", "US30Cash", 1.0),
    "smc_usdjpy": ("smc", "USDJPY", 0.5),
    "momentum_xm": ("momentum", "ROTATION", 1.0),
}

TIER_FULL = "FULL"
TIER_MONITOR = "MONITOR"
TIER_LAB = "LAB"


@dataclass
class BotPromotion:
    slug: str
    kind: str
    symbol: str
    tier: str
    risk_pct: float
    is_verdict: str = "—"
    oos_verdict: str = "—"
    forward_trades: int = 0
    forward_net: float = 0.0
    reasons: list[str] = field(default_factory=list)


def _verdict_label(veredict: dict) -> str:
    if veredict.get("motivo") == "amostra_insuficiente":
        return "AMOSTRA_INSUF"
    if veredict.get("aprovada") is True:
        return "APROVADA"
    if veredict.get("aprovada") is False:
        return "REJEITADA"
    return "—"


def _validate_csv(path: Path, criteria: ValidationCriteria | None = None) -> dict:
    df = pd.read_csv(path, parse_dates=["date"])
    return PortfolioValidationEngine(df).veredito(criteria)


def _tier_logic(
    slug: str,
    is_v: dict,
    oos_v: dict | None,
    forward_trades: int,
    forward_net: float,
) -> BotPromotion:
    kind, symbol, risk = FLEET[slug]
    p = BotPromotion(slug=slug, kind=kind, symbol=symbol, tier=TIER_LAB, risk_pct=risk)
    p.forward_trades = forward_trades
    p.forward_net = forward_net
    p.is_verdict = _verdict_label(is_v)
    p.oos_verdict = _verdict_label(oos_v) if oos_v else "—"

    is_ok = is_v.get("aprovada") is True
    oos_ok = oos_v.get("aprovada") is True if oos_v else None
    is_insuf = is_v.get("motivo") == "amostra_insuficiente"
    oos_insuf = oos_v.get("motivo") == "amostra_insuficiente" if oos_v else True

    if is_ok and oos_ok:
        p.tier = TIER_FULL
        p.reasons.append("IS+OOS aprovados no lab")
        if forward_trades >= 3 and forward_net > 0:
            p.reasons.append(f"forward {forward_trades} trades net={forward_net:+.2f}")
        elif forward_trades > 0:
            p.reasons.append(f"forward positivo pendente ({forward_trades} trades net={forward_net:+.2f})")
    elif is_ok and (oos_insuf or oos_v is None):
        if slug == "breakout_gold":
            p.tier = TIER_FULL
            p.reasons.append("Breakout: IS robusto; OOS inconclusivo aceito (lider lab)")
        else:
            p.tier = TIER_MONITOR
            p.reasons.append("IS aprovado; OOS inconclusivo ou ausente")
        if slug == "smc_usdjpy":
            p.tier = TIER_MONITOR
            p.risk_pct = 0.5
            p.reasons.append("SMC: risco 0.5% ate massa OOS")
    elif is_ok and oos_v and oos_v.get("aprovada") is False:
        p.tier = TIER_MONITOR
        p.reasons.append("IS ok mas OOS reprovado — so demo/monitor")
    elif is_insuf:
        p.tier = TIER_MONITOR
        p.reasons.append("IS amostra insuficiente — forward acumula track record")
    else:
        p.tier = TIER_LAB
        p.reasons.append("Reprovado ou sem validacao IS")

    # ORB: governanca extra — MC fragil no lab
    if slug == "orb_us30" and p.tier == TIER_FULL:
        p.tier = TIER_MONITOR
        p.reasons.append("ORB: MC/FR fracos no lab — max MONITOR (microestrutura)")

    if slug == "orb_us30" and p.tier != TIER_LAB:
        p.reasons.append("ORB: monitorar slippage/EOD vs backtest")

    if slug == "orb_us30" and forward_trades >= 1:
        p.tier = TIER_MONITOR
        p.reasons.insert(
            0,
            f"forward demo ativo ({forward_trades} trades net={forward_net:+.2f})",
        )

    if slug == "momentum_xm" and forward_trades >= 1:
        p.tier = TIER_MONITOR
        p.risk_pct = 1.0
        p.reasons.insert(0, f"forward momentum {forward_trades} trades net={forward_net:+.2f}")
        if forward_trades >= 3 and forward_net > 0:
            p.reasons.append("momentum: amostra forward positiva — acumular trimestres")

    return p


def evaluate_fleet(
    validation_dir: Path = Path("ValidationExports"),
    journal_path: Path = Path("Reports/forward_journal.csv"),
    criteria: ValidationCriteria | None = None,
) -> list[BotPromotion]:
    forward = pd.DataFrame()
    if journal_path.exists():
        forward = pd.read_csv(journal_path)
        forward = forward[forward["bot"] != "probe"]

    slug_forward: dict[str, tuple[int, float]] = {}
    symbol_to_slug = {v[1]: k for k, v in FLEET.items()}
    if not forward.empty:
        for _, row in forward.iterrows():
            bot = str(row.get("bot", ""))
            if bot == "momentum":
                slug = "momentum_xm"
            else:
                slug = symbol_to_slug.get(row["symbol"])
            if not slug:
                continue
            n, net = slug_forward.get(slug, (0, 0.0))
            slug_forward[slug] = (n + 1, net + float(row["profit"]))

    results: list[BotPromotion] = []
    for slug in FLEET:
        is_path = validation_dir / f"{slug}_is2025.csv"
        oos_path = validation_dir / f"{slug}_oos2026.csv"
        is_v = _validate_csv(is_path, criteria) if is_path.exists() else {"aprovada": None, "motivo": "sem_csv"}
        oos_v = _validate_csv(oos_path, criteria) if oos_path.exists() else None

        ft, fn = slug_forward.get(slug, (0, 0.0))
        results.append(_tier_logic(slug, is_v, oos_v, ft, fn))

    return results
