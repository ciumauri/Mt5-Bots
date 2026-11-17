"""Perfil da frota antes de qualquer nota.

Espelha o checklist de docs/ADVISOR_TRANSFER.md. Nao chama LLM e nao
aplica uma regua unica de RR >= 1. Estrategia de range, se um dia
existir, so e vetada em queda forte. O stop continua na ordem da XM.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECISION_CSV = ROOT / "Reports" / "advisor_decisions.csv"

# Nenhum magic live e range. Registrar aqui so uma malha de alvo curto,
# nunca Didi, Breakout, ORB, SMC, Cycles, Momentum ou HA.
RANGE_MAGICS: frozenset[int] = frozenset()

DECISION_FIELDS = (
    "logged_at",
    "magic",
    "symbol",
    "bar_ts",
    "profile",
    "allow",
    "reason",
)


@dataclass(frozen=True)
class Review:
    allow: bool
    profile: str
    reason: str


def profile_for(magic: int) -> str:
    """Direcional por padrao. Range so se o magic estiver em RANGE_MAGICS."""
    if int(magic) in RANGE_MAGICS:
        return "range"
    return "directional"


def review(
    *,
    magic: int,
    rr: float | None = None,
    lateral: bool = False,
    strong_down: bool = False,
) -> Review:
    """Opina depois que a estrategia ja decidiu.

    Direcional: nao reprova por RR curto nem por mercado lateral.
    O RR nativo do perfil (Breakout 3,0, Didi 2,0, etc.) fica na estrategia.
    Range: lateral e alvo curto passam; queda forte nao.
    """
    profile = profile_for(magic)
    _ = rr
    if profile == "range":
        if strong_down:
            return Review(False, profile, "queda forte; range nao entra")
        return Review(
            True,
            profile,
            "range: lateral favorece; alvo curto nao veta",
        )
    _ = lateral
    return Review(
        True,
        profile,
        "direcional: sem regua extra de RR ou de mercado lateral",
    )


def journal_veto_once(
    magic: int,
    symbol: str,
    bar_ts: int,
    profile: str,
    reason: str,
    *,
    path: Path | None = None,
) -> bool:
    """Grava um veto por (magic, simbolo, barra). Devolve False se ja existia."""
    dest = path or DECISION_CSV
    key = (str(int(magic)), str(symbol), str(int(bar_ts)))
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file():
        with dest.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if (row.get("magic"), row.get("symbol"), row.get("bar_ts")) == key:
                    return False

    new_file = not dest.is_file()
    with dest.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=DECISION_FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow(
            {
                "logged_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "magic": key[0],
                "symbol": key[1],
                "bar_ts": key[2],
                "profile": profile,
                "allow": "nao",
                "reason": reason,
            }
        )
    return True


def accept_entry(
    magic: int,
    *,
    symbol: str,
    bar_ts: int,
    rr: float | None = None,
    lateral: bool = False,
    strong_down: bool = False,
    log_path: Path | None = None,
) -> Review:
    """Filtro da entrada. Veto vira uma linha; allow nao grava journal."""
    decision = review(magic=magic, rr=rr, lateral=lateral, strong_down=strong_down)
    if not decision.allow:
        journal_veto_once(
            magic,
            symbol,
            bar_ts,
            decision.profile,
            decision.reason,
            path=log_path,
        )
    return decision
