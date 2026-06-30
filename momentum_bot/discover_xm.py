"""Descobre universo liquido XM via MT5 — cache em data/xm/universe_scan.json.

  ./run.sh momentum_bot/discover_xm.py
  ./run.sh momentum_bot/discover_xm.py --refresh
  ./run.sh momentum_bot/discover_xm.py --refresh --max-total 120
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
import pandas as pd

from mt5_connect import connect_mt5
ROOT = Path(__file__).resolve().parent
DEFAULT_CACHE = ROOT / "data" / "xm" / "universe_scan.json"

# Cotas por sub-path — soma alvo ~120 ativos diversificados
DEFAULT_QUOTAS: dict[str, int] = {
    "Forex\\Standard": 20,
    "Derivatives\\Cash": 12,
    "Derivatives\\Spot Metals": 5,
    "Cryptocurrencies\\Standard": 15,
    "Stocks\\US": 35,
    "Stocks\\EU": 18,
    "Stocks\\Brazil": 8,
    "Stocks\\Canada": 7,
    "Thematic Indices\\Standard": 0,
    "Turbo Stocks\\US": 0,
    "Turbo Stocks\\EU": 0,
    "Derivatives\\Futures": 0,
}

FUTURES_MONTH = re.compile(r"-[A-Z]{3}\d{2}$", re.I)
PROBE_BARS = 60
MIN_BARS = 45
CANDIDATE_MULT = 2
# Categorias pequenas: rankeia por spread (sem probe D1)
SPREAD_ONLY_CATS = frozenset({"Forex\\Standard", "Derivatives\\Cash", "Derivatives\\Spot Metals"})


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Scan universo liquido XM")
    p.add_argument("--refresh", action="store_true", help="Re-escaneia MT5")
    p.add_argument("--max-total", type=int, default=120, help="Teto total de simbolos")
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--probe-bars", type=int, default=PROBE_BARS)
    return p.parse_args()


def _path_key(path: str) -> str:
    parts = (path or "").split("\\")
    if len(parts) >= 2:
        return f"{parts[0]}\\{parts[1]}"
    return parts[0] if parts else ""


def _is_excluded(name: str, path: str) -> bool:
    if FUTURES_MONTH.search(name):
        return True
    if "_turbo" in name.lower():
        return True
    return False


def _probe_symbol(name: str, probe_bars: int) -> dict | None:
    if not mt5.symbol_select(name, True):
        return None
    info = mt5.symbol_info(name)
    if info is None:
        return None
    rates = mt5.copy_rates_from_pos(name, mt5.TIMEFRAME_D1, 0, probe_bars)
    if rates is None or len(rates) < MIN_BARS:
        return None
    tick_vol = int(rates["tick_volume"].sum())
    return {
        "name": name,
        "path": info.path or "",
        "category": _path_key(info.path or ""),
        "spread": int(info.spread),
        "bars": len(rates),
        "tick_vol": tick_vol,
        "digits": int(info.digits),
    }


def scan_universe(
    *,
    quotas: dict[str, int] | None = None,
    max_total: int = 120,
    probe_bars: int = PROBE_BARS,
) -> dict:
    quotas = quotas or DEFAULT_QUOTAS
    connect_mt5()

    by_cat: dict[str, list] = {}
    for s in mt5.symbols_get() or []:
        if s.trade_mode != 4:
            continue
        if _is_excluded(s.name, s.path or ""):
            continue
        cat = _path_key(s.path or "")
        if quotas.get(cat, 0) <= 0:
            continue
        by_cat.setdefault(cat, []).append(s)

    selected: list[dict] = []
    cat_stats: dict[str, dict] = {}

    for cat, quota in sorted(quotas.items(), key=lambda x: -x[1]):
        if quota <= 0:
            continue
        pool = by_cat.get(cat, [])
        if not pool:
            cat_stats[cat] = {"pool": 0, "picked": 0}
            continue

        pool_sorted = sorted(pool, key=lambda s: (s.spread, s.name))
        n_cand = min(len(pool_sorted), max(quota * CANDIDATE_MULT, quota))
        candidates = pool_sorted[:n_cand]

        if cat in SPREAD_ONLY_CATS:
            picked_rows = []
            for s in candidates[:quota]:
                picked_rows.append(
                    {
                        "name": s.name,
                        "path": s.path or "",
                        "category": cat,
                        "spread": int(s.spread),
                        "bars": 0,
                        "tick_vol": 0,
                        "digits": int(s.digits),
                    }
                )
            selected.extend(picked_rows)
            cat_stats[cat] = {"pool": len(pool), "candidates": len(candidates), "picked": len(picked_rows), "mode": "spread"}
            print(f"[discover] {cat}: {len(picked_rows)}/{quota} (spread-only)", flush=True)
            continue

        probed: list[dict] = []
        for i, s in enumerate(candidates):
            row = _probe_symbol(s.name, probe_bars)
            if row:
                probed.append(row)
            if (i + 1) % 25 == 0:
                print(f"  [{cat}] {i + 1}/{len(candidates)}...", flush=True)

        probed.sort(key=lambda r: -r["tick_vol"])
        picked = probed[:quota]
        selected.extend(picked)
        cat_stats[cat] = {"pool": len(pool), "candidates": len(candidates), "picked": len(picked)}
        print(f"[discover] {cat}: {len(picked)}/{quota} de {len(pool)} (pool)", flush=True)

    mt5.shutdown()

    # Mantem diversificacao por categoria (sem corte global por volume)
    seen: set[str] = set()
    merged: list[dict] = []
    for row in selected:
        if row["name"] not in seen:
            seen.add(row["name"])
            merged.append(row)

    symbols = [r["name"] for r in merged]
    if len(symbols) > max_total:
        # Prioriza manter forex/derivativos; reduz stocks US
        priority = {"Forex\\Standard": 0, "Derivatives\\Cash": 1, "Derivatives\\Spot Metals": 2}
        merged.sort(key=lambda r: (priority.get(r["category"], 10), -r.get("tick_vol", 0)))
        symbols = [r["name"] for r in merged[:max_total]]

    details = [r for r in merged if r["name"] in set(symbols)]
    return {
        "schema": "xm_universe_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "symbol_count": len(symbols),
        "symbols": symbols,
        "details": details,
        "category_stats": cat_stats,
        "quotas": quotas,
        "max_total": max_total,
    }


def load_cache(path: Path) -> dict | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_cache(payload: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def get_universe_symbols(*, refresh: bool = False, cache_path: Path = DEFAULT_CACHE, max_total: int = 120) -> list[str]:
    if not refresh:
        cached = load_cache(cache_path)
        if cached and cached.get("symbols"):
            return list(cached["symbols"])

    payload = scan_universe(max_total=max_total)
    save_cache(payload, cache_path)
    return payload["symbols"]


def main() -> None:
    args = _parse_args()
    if not args.refresh:
        cached = load_cache(args.cache)
        if cached:
            print(json.dumps({k: cached[k] for k in ("schema", "generated_at", "symbol_count")}, indent=2))
            print(f"Cache: {args.cache} ({cached['symbol_count']} simbolos)")
            print("Use --refresh para re-escanear.")
            return

    print(f"[discover_xm] escaneando XM (max_total={args.max_total})...")
    payload = scan_universe(max_total=args.max_total, probe_bars=args.probe_bars)
    path = save_cache(payload, args.cache)
    df = pd.DataFrame(payload["details"])
    if not df.empty:
        print("\n--- Top 20 liquidez ---")
        print(df.head(20)[["name", "category", "tick_vol", "spread"]].to_string(index=False))
        print("\n--- Por categoria ---")
        print(df.groupby("category").size().to_string())
    print(f"\n[discover_xm] {payload['symbol_count']} simbolos -> {path}")


if __name__ == "__main__":
    main()
