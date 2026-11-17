"""Portão de entrada — o mesmo fluxo do worker cripto.

Estratégia gera o sinal. `ai.advisor` opina. Com AI_ENTRY_FILTER,
allow=false não manda a ordem. Erro de API é fail-open, como lá.
Veto de um candle não chama o modelo de novo. Saída e stop não passam aqui.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from ai.advisor import Advice, build_advisor, market_snapshot, strategy_allowed
from portfolio.advisor import journal_veto_once, profile_for

ROOT = Path(__file__).resolve().parent.parent

_veto_cache: dict[tuple, Advice] = {}
_veto_logged: set[tuple] = set()


@dataclass(frozen=True)
class AiSettings:
    ai_enabled: bool = False
    ai_entry_filter: bool = False
    ai_api_key: str = ""
    ai_api_base: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-6-luna"
    ai_min_score: float = 0.45
    ai_strategies: str = ""


def reset_gate() -> None:
    _veto_cache.clear()
    _veto_logged.clear()


def _parse_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def load_settings() -> AiSettings:
    _parse_env_file(ROOT / ".env")
    try:
        score = float(os.environ.get("AI_MIN_SCORE", "0.45"))
    except ValueError:
        score = 0.45
    return AiSettings(
        ai_enabled=_flag("AI_ENABLED"),
        ai_entry_filter=_flag("AI_ENTRY_FILTER"),
        ai_api_key=os.environ.get("AI_API_KEY", ""),
        ai_api_base=os.environ.get("AI_API_BASE", "https://api.openai.com/v1"),
        ai_model=os.environ.get("AI_MODEL", "gpt-6-luna"),
        ai_min_score=score,
        ai_strategies=os.environ.get("AI_STRATEGIES", ""),
    )


def describe(settings: AiSettings | None = None) -> str:
    cfg = settings or load_settings()
    if not cfg.ai_enabled:
        return "[IA] desligada — entrada segue só a estratégia"
    modo = "bloqueia veto" if cfg.ai_entry_filter else "opina e não bloqueia"
    origem = "LLM" if cfg.ai_api_key.strip() else "regras"
    return f"[IA] ligada ({origem}, {modo}) model={cfg.ai_model} min={cfg.ai_min_score}"


class _Bar:
    def __init__(self, ts: int, open_: float, high: float, low: float, close: float, volume: float) -> None:
        self.ts = ts
        self.open = open_
        self.high = high
        self.low = low
        self.close = close
        self.volume = volume


def _bars_from_rates(rates) -> list[_Bar]:
    if rates is None:
        return []
    out: list[_Bar] = []
    for rate in rates:
        names = getattr(getattr(rate, "dtype", None), "names", None) or ()
        volume = rate["tick_volume"] if "tick_volume" in names else rate["volume"] if "volume" in names else 0
        out.append(
            _Bar(
                int(rate["time"]),
                float(rate["open"]),
                float(rate["high"]),
                float(rate["low"]),
                float(rate["close"]),
                float(volume or 0),
            )
        )
    return out


def _fetch_bars(terminal, symbol: str, timeframe, count: int = 60) -> list[_Bar]:
    if terminal is None or not hasattr(terminal, "copy_rates_from_pos"):
        return []
    try:
        rates = terminal.copy_rates_from_pos(symbol, timeframe, 0, count)
    except Exception:
        return []
    return _bars_from_rates(rates)


def _side(side: str) -> str:
    text = (side or "").lower()
    if "sell" in text:
        return "sell"
    if "buy" in text:
        return "buy"
    return text


def authorize_entry(
    terminal,
    *,
    kind: str,
    magic: int,
    symbol: str,
    side: str,
    entry: float,
    sl: float,
    tp: float,
    timeframe,
    timeframe_label: str = "",
    exit_plan: str = "",
    profile: str | None = None,
    settings: AiSettings | None = None,
    advisor=None,
    candles=None,
    journal_path: Path | None = None,
) -> bool:
    """True só deixa a ordem seguir. Igual ao runner: filtro off não bloqueia."""
    cfg = settings or load_settings()
    if not cfg.ai_enabled:
        return True
    if not strategy_allowed(cfg, kind):
        return True

    bars = list(candles) if candles is not None else _fetch_bars(terminal, symbol, timeframe)
    bar_ts = int(bars[-2].ts) if len(bars) >= 2 else 0
    key = (kind, symbol, _side(side), bar_ts)
    if bar_ts and key in _veto_logged:
        print(f"[IA] veto {kind} {symbol} neste candle — espera o próximo")
        return False

    if bar_ts and key in _veto_cache:
        advice = _veto_cache[key]
    else:
        ctx = {
            "strategy_id": kind,
            "symbol": symbol,
            "timeframe": timeframe_label or str(timeframe),
            "side": _side(side),
            "entry": float(entry),
            "sl": float(sl or 0),
            "tp": float(tp or 0),
            "exit_plan": exit_plan,
            "profile": profile or profile_for(magic),
            "grid": None,
            "market": market_snapshot(bars, lookback=48),
            "metrics": {"net_pnl": 0.0, "closed_trades": 0, "go_no_go": ""},
            "min_score": cfg.ai_min_score,
        }
        try:
            advice = (advisor or build_advisor(cfg)).review(ctx)
        except Exception as exc:
            advice = Advice(True, 0.5, f"advisor erro (fail-open): {exc}", "fail_open")
        if bar_ts and advice is not None and not advice.allow:
            _veto_cache[key] = advice

    if cfg.ai_entry_filter and advice is not None and not advice.allow:
        if not bar_ts or key not in _veto_logged:
            journal_veto_once(
                magic,
                f"{symbol}|{_side(side)}",
                bar_ts,
                advice_profile(advice, profile or profile_for(magic)),
                advice.reason,
                path=journal_path,
            )
        if bar_ts:
            _veto_logged.add(key)
        print(
            f"[IA] veto magic={magic} {kind} {symbol} {_side(side)} "
            f"score={advice.score:.2f} — {advice.reason}"
        )
        return False

    if advice is not None:
        print(
            f"[IA] ok magic={magic} {kind} {symbol} {_side(side)} "
            f"score={advice.score:.2f} — {advice.reason}"
        )
    return True


def advice_profile(advice: Advice, fallback: str) -> str:
    _ = advice
    return fallback
