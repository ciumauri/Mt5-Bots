"""Cap. 09 DQ — aderencia estatistica: forward demo vs baseline IS do laboratorio.

Compara win rate, retorno medio e mix de saidas do journal live com o CSV IS
exportado por validate_portfolio.py.

  ./run.sh portfolio/forward_adherence.py
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from portfolio.promotion_criteria import FLEET
from portfolio.validation_engine import PortfolioValidationEngine

DEPOSIT = 10_000.0
MIN_TRADES_ALERT = 3

STATUS_OK = "OK"
STATUS_WATCH = "WATCH"
STATUS_ALERT = "ALERT"
STATUS_INSUFF = "INSUFFICIENT"

SYMBOL_TO_SLUG = {v[1]: k for k, v in FLEET.items()}


@dataclass
class AdherenceReport:
    slug: str
    forward_trades: int = 0
    forward_win_rate: float = 0.0
    is_win_rate: float = 0.0
    forward_net_usd: float = 0.0
    is_return_pct: float = 0.0
    status: str = STATUS_INSUFF
    notes: list[str] = field(default_factory=list)


def _journal_slug(row: pd.Series) -> str | None:
    if str(row.get("bot", "")) == "momentum":
        return "momentum_xm"
    slug = SYMBOL_TO_SLUG.get(row.get("symbol"))
    if slug:
        return slug
    bot = str(row.get("bot", ""))
    for s, (_, sym, _) in FLEET.items():
        if s.startswith(bot):
            return s
    return None


def _forward_by_slug(journal: pd.DataFrame) -> dict[str, pd.DataFrame]:
    journal = journal[journal["bot"] != "probe"].copy()
    if journal.empty:
        return {}

    journal["slug"] = journal.apply(_journal_slug, axis=1)
    journal = journal[journal["slug"].notna()]
    return {slug: g for slug, g in journal.groupby("slug")}


def _is_baseline(validation_dir: Path, slug: str) -> dict | None:
    path = validation_dir / f"{slug}_is2025.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path, parse_dates=["date"])
    curve = PortfolioValidationEngine(df, deposit=DEPOSIT).analisar_estagnacao_e_metricas()
    return curve or None


def _classify(
    *,
    forward_trades: int,
    forward_win_rate: float,
    is_win_rate: float,
    forward_net_usd: float,
    exit_types: dict[str, int],
) -> tuple[str, list[str]]:
    if forward_trades < MIN_TRADES_ALERT:
        return STATUS_INSUFF, [f"amostra forward < {MIN_TRADES_ALERT} trades"]

    notes: list[str] = []
    status = STATUS_OK
    wr_delta = forward_win_rate - is_win_rate

    if abs(wr_delta) >= 0.25:
        status = STATUS_WATCH
        notes.append(f"win rate {forward_win_rate:.0%} vs IS {is_win_rate:.0%} ({wr_delta:+.0%})")

    if forward_net_usd < 0 and forward_trades >= MIN_TRADES_ALERT:
        status = STATUS_ALERT
        notes.append(f"net forward negativo ({forward_net_usd:+.2f})")

    eod = exit_types.get("EOD", 0)
    if eod and forward_trades >= MIN_TRADES_ALERT and eod / forward_trades >= 0.5:
        if status == STATUS_OK:
            status = STATUS_WATCH
        notes.append(f"muitas saidas EOD ({eod}/{forward_trades}) — conferir slippage/horario")

    if not notes:
        notes.append("dentro do esperado para amostra atual")

    return status, notes


def evaluate_adherence(
    validation_dir: Path = Path("ValidationExports"),
    journal_path: Path = Path("Reports/forward_journal.csv"),
    *,
    deposit: float = DEPOSIT,
) -> list[AdherenceReport]:
    reports: list[AdherenceReport] = []

    forward_groups: dict[str, pd.DataFrame] = {}
    if journal_path.exists():
        forward_groups = _forward_by_slug(pd.read_csv(journal_path))

    for slug in FLEET:
        is_curve = _is_baseline(validation_dir, slug)
        is_wr = float(is_curve["win_rate"]) if is_curve else 0.0
        is_ret = float(is_curve["total_return_percent"]) if is_curve else 0.0

        fwd = forward_groups.get(slug)
        if fwd is None or fwd.empty:
            reports.append(
                AdherenceReport(
                    slug=slug,
                    is_win_rate=is_wr,
                    is_return_pct=is_ret,
                    status=STATUS_INSUFF,
                    notes=["sem trades forward"],
                )
            )
            continue

        profits = fwd["profit"].astype(float)
        forward_trades = len(fwd)
        forward_wr = float((profits > 0).mean())
        forward_net = float(profits.sum())
        exits = fwd["exit_type"].value_counts().to_dict() if "exit_type" in fwd.columns else {}

        status, notes = _classify(
            forward_trades=forward_trades,
            forward_win_rate=forward_wr,
            is_win_rate=is_wr,
            forward_net_usd=forward_net,
            exit_types=exits,
        )
        if is_curve is None:
            notes.insert(0, "sem CSV IS — baseline indisponivel")

        reports.append(
            AdherenceReport(
                slug=slug,
                forward_trades=forward_trades,
                forward_win_rate=forward_wr,
                is_win_rate=is_wr,
                forward_net_usd=forward_net,
                is_return_pct=is_ret,
                status=status,
                notes=notes,
            )
        )

    return reports


def print_adherence(reports: list[AdherenceReport]) -> None:
    print("\n" + "=" * 72)
    print("ADERENCIA FORWARD vs LAB IS (Cap.09)")
    print("=" * 72)
    print(f"{'Bot':<18} {'Status':<12} {'Fwd':<6} {'WR fwd':<8} {'WR IS':<8} {'Net fwd':<10} Nota")
    print("-" * 72)

    for r in reports:
        fwd = f"{r.forward_trades}t" if r.forward_trades else "—"
        wr_fwd = f"{r.forward_win_rate:.0%}" if r.forward_trades else "—"
        wr_is = f"{r.is_win_rate:.0%}" if r.is_win_rate else "—"
        net = f"{r.forward_net_usd:+.0f}" if r.forward_trades else "—"
        note = r.notes[0] if r.notes else ""
        print(
            f"{r.slug:<18} {r.status:<12} {fwd:<6} {wr_fwd:<8} {wr_is:<8} {net:<10} {note}"
        )

    alerts = [r for r in reports if r.status == STATUS_ALERT]
    watches = [r for r in reports if r.status == STATUS_WATCH]
    if alerts:
        print(f"\n[ALERTA] {', '.join(r.slug for r in alerts)} — revisar antes de aumentar risco.")
    elif watches:
        print(f"\n[ATENCAO] {', '.join(r.slug for r in watches)} — monitorar proximos trades.")
    else:
        print("\n[NORMAL] Nenhum desvio critico na amostra forward atual.")


def main() -> None:
    p = argparse.ArgumentParser(description="Aderencia forward vs IS (Cap.09)")
    p.add_argument("--validation-dir", default="ValidationExports")
    p.add_argument("--journal", default="Reports/forward_journal.csv")
    args = p.parse_args()

    reports = evaluate_adherence(
        validation_dir=ROOT / args.validation_dir,
        journal_path=ROOT / args.journal,
    )
    print_adherence(reports)


if __name__ == "__main__":
    main()
