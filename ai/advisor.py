"""Advisor de entrada: mercado (OHLCV) + métricas + LLM opcional.

Fluxo: Strategy.evaluate → Advice → (se AI_ENTRY_FILTER e allow=false) bloqueia.
A estratégia gera o sinal; o advisor valida alinhamento com preço recente.
Fail-open: erro de rede/API → allow=True com motivo explícito.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from typing import Any, Protocol, Sequence

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Advice:
    allow: bool
    score: float
    reason: str
    source: str  # rule | llm | fail_open | off

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class Advisor(Protocol):
    def review(self, ctx: dict[str, Any]) -> Advice: ...


def market_snapshot(candles: Sequence[Any] | None, *, lookback: int = 48) -> dict[str, Any]:
    """Resumo determinístico das últimas barras — o que a IA/regras veem do preço."""
    if not candles:
        return {"ok": False, "bars": 0}
    window = list(candles)[-max(8, lookback) :]
    closes = [float(c.close) for c in window]
    highs = [float(c.high) for c in window]
    lows = [float(c.low) for c in window]
    vols = [float(getattr(c, "volume", 0) or 0) for c in window]
    n = len(closes)
    last = closes[-1]
    if last <= 0 or n < 5:
        return {"ok": False, "bars": n, "last": last}

    def ret_pct(bars: int) -> float | None:
        if n <= bars or closes[-(bars + 1)] <= 0:
            return None
        return round((last / closes[-(bars + 1)] - 1.0) * 100.0, 3)

    # ATR simples (média true range) — últimas 14 ou o que houver
    trs: list[float] = []
    for i in range(1, n):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    atr_n = min(14, len(trs))
    atr = sum(trs[-atr_n:]) / atr_n if atr_n else 0.0
    atr_pct = round(atr / last * 100.0, 3) if last else 0.0

    # tendência: close vs SMA curta/longa
    sma_fast_n = min(8, n)
    sma_slow_n = min(24, n)
    sma_fast = sum(closes[-sma_fast_n:]) / sma_fast_n
    sma_slow = sum(closes[-sma_slow_n:]) / sma_slow_n
    if last > sma_fast > sma_slow:
        trend = "alta"
    elif last < sma_fast < sma_slow:
        trend = "baixa"
    else:
        trend = "lateral"

    rng = max(highs) - min(lows)
    range_pct = round(rng / last * 100.0, 3) if last else 0.0
    vol_avg = sum(vols[:-1]) / max(1, n - 1)
    vol_last = vols[-1]
    vol_ratio = round(vol_last / vol_avg, 3) if vol_avg > 0 else None

    # últimos closes (compacto) — LLM não inventa preço
    tail = [round(c, 6) for c in closes[-12:]]

    return {
        "ok": True,
        "bars": n,
        "last": round(last, 6),
        "ret_1": ret_pct(1),
        "ret_4": ret_pct(4),
        "ret_12": ret_pct(12),
        "ret_24": ret_pct(24),
        "atr_pct": atr_pct,
        "range_pct": range_pct,
        "trend": trend,
        "sma_fast": round(sma_fast, 6),
        "sma_slow": round(sma_slow, 6),
        "vol_ratio": vol_ratio,
        "closes_tail": tail,
    }


class OffAdvisor:
    def review(self, ctx: dict[str, Any]) -> Advice:
        return Advice(True, 1.0, "IA desligada", "off")


class RuleAdvisor:
    """Heurística: mercado primeiro; métricas de slot só como contexto (não matam amostra)."""

    def review(self, ctx: dict[str, Any]) -> Advice:
        score = 0.55
        reasons: list[str] = []
        side = str(ctx.get("side") or "")
        entry = float(ctx.get("entry") or 0)
        sl = float(ctx.get("sl") or 0)
        tp = float(ctx.get("tp") or 0)
        market = ctx.get("market") or {}
        metrics = ctx.get("metrics") or {}
        net = float(metrics.get("net_pnl") or 0)
        closed = int(metrics.get("closed_trades") or 0)
        go = str(metrics.get("go_no_go") or "")

        if side != "buy":
            score -= 0.2
            reasons.append("lado não-compra")

        sid = str(ctx.get("strategy_id") or "")
        profile = str(ctx.get("profile") or ("range" if sid == "grid" else "directional"))
        grid = ctx.get("grid") if isinstance(ctx.get("grid"), dict) else {}

        # — mercado —
        if market.get("ok"):
            trend = str(market.get("trend") or "")
            ret_4 = market.get("ret_4")
            ret_12 = market.get("ret_12")
            atr_pct = float(market.get("atr_pct") or 0)
            last = float(market.get("last") or 0)

            if profile == "range":
                if trend == "lateral":
                    score += 0.08
                    reasons.append("mercado lateral favorece o grid")
                elif side == "buy" and trend == "alta":
                    score += 0.04
                    reasons.append("alta leve ainda cabe no grid")
                elif side == "buy" and trend == "baixa":
                    queda_forte = isinstance(ret_12, (int, float)) and ret_12 <= -3.0
                    if queda_forte:
                        score -= 0.22
                        reasons.append(f"queda forte ({ret_12:+.1f}% em 12b) — malha pode ir ao stop")
                    else:
                        score -= 0.08
                        reasons.append("viés de baixa")
                if (
                    isinstance(ret_4, (int, float))
                    and side == "buy"
                    and trend != "baixa"
                    and ret_4 <= -1.5
                ):
                    score += 0.04
                    reasons.append(f"recuo dentro do range ({ret_4:+.2f}%)")
            else:
                if side == "buy" and trend == "alta":
                    score += 0.12
                    reasons.append("tendência de alta")
                elif side == "buy" and trend == "baixa":
                    score -= 0.18
                    reasons.append("compra contra tendência de baixa")
                elif trend == "lateral":
                    score -= 0.04
                    reasons.append("mercado lateral")

                if isinstance(ret_4, (int, float)):
                    if side == "buy" and ret_4 <= -1.5:
                        score += 0.06
                        reasons.append(f"pullback 4b ({ret_4:+.2f}%)")
                    if side == "buy" and ret_4 >= 3.0:
                        score -= 0.12
                        reasons.append(f"extensão alta 4b ({ret_4:+.2f}%)")

            if atr_pct > 6:
                score -= 0.08
                reasons.append(f"ATR alto ({atr_pct:.1f}%)")
            elif 0 < atr_pct < 0.15:
                score -= 0.06
                reasons.append("volatilidade muito baixa")

            if entry > 0 and last > 0:
                drift = abs(entry - last) / last * 100.0
                if drift > 1.5:
                    score -= 0.1
                    reasons.append(f"entry longe do last ({drift:.1f}%)")
        else:
            score -= 0.05
            reasons.append("sem snapshot de mercado")

        # risco do setup
        if entry > 0 and sl > 0:
            risk_pct = abs(entry - sl) / entry * 100.0
            if risk_pct > 8:
                score -= 0.12
                reasons.append(f"SL largo ({risk_pct:.1f}%)")
            elif risk_pct < 0.15:
                score -= 0.08
                reasons.append("SL muito apertado")
            exit_plan = str(ctx.get("exit_plan") or "")
            if tp <= 0 or exit_plan == "rebalance":
                reasons.append("saída no rebalance (TP zero é intencional)")
            elif tp > 0:
                reward = abs(tp - entry)
                risk = abs(entry - sl)
                rr = reward / risk if risk > 0 else 0.0
                if profile == "range":
                    if rr < 0.20:
                        score -= 0.12
                        reasons.append(f"RR de grid {rr:.2f} < 0.20")
                    else:
                        reasons.append(
                            f"RR de grid {rr:.2f} (alvo curto, stop de catástrofe)"
                        )
                    level = grid.get("level")
                    max_levels = grid.get("max_levels")
                    below = grid.get("levels_below")
                    dd = grid.get("max_drawdown_grid_pct")
                    if level and max_levels:
                        reasons.append(
                            f"perna {level}/{max_levels}"
                            + (f" · mais {below} abaixo" if below else "")
                            + (f" · stop da malha ~{dd}% da máxima" if dd else "")
                        )
                    pavg = grid.get("projected_avg")
                    psl = grid.get("projected_sl")
                    ptp = grid.get("projected_tp")
                    if pavg and psl and ptp:
                        reasons.append(
                            f"cesta projetada avg {pavg} sl {psl} tp {ptp}"
                        )
                else:
                    if risk > 0 and rr < 1.0:
                        score -= 0.12
                        reasons.append("RR < 1")
                    if entry > 0 and reward / entry > 0.5:
                        score -= 0.2
                        reasons.append("TP desproporcional")

        # métricas: penalizam forte só com veredito ruim; amostra baixa NÃO veta sozinha
        if go == "cortar_ou_revisar":
            score -= 0.25
            reasons.append("veredito cortar/revisar")
        elif closed >= 15 and net < 0:
            score -= 0.1
            reasons.append(f"slot negativo após {closed} trades ({net:.1f})")
        elif closed < 5:
            reasons.append(f"amostra baixa ({closed}) — não veta sozinha")

        score = max(0.0, min(1.0, score))
        min_score = float(ctx.get("min_score") or 0.45)
        allow = score >= min_score
        if not reasons:
            reasons.append("setup alinhado ao mercado")
        reason = ("aprova" if allow else "veto") + ": " + "; ".join(reasons)
        return Advice(allow, round(score, 3), reason, "rule")


class LlmAdvisor:
    """Chat completions OpenAI-compatible (urllib — sem SDK extra)."""

    def __init__(
        self,
        *,
        api_key: str,
        api_base: str,
        model: str,
        fallback: Advisor | None = None,
    ) -> None:
        self.api_key = api_key
        self.api_base = api_base.rstrip("/")
        self.model = model
        self.fallback = fallback or RuleAdvisor()

    def review(self, ctx: dict[str, Any]) -> Advice:
        base = self.fallback.review(ctx)
        prompt = {
            "role": "system",
            "content": (
                "Você é um filtro de risco para trading spot cripto. "
                "Prioridade: 1) alinhar o sinal ao mercado (trend, retornos, ATR, closes_tail); "
                "2) qualidade do setup (entry/sl/tp); "
                "3) métricas do slot só como contexto — NÃO vete só por amostra insuficiente. "
                "Pode vetar se tendência contrária forte, extensão exagerada, ou veredito cortar_ou_revisar. "
                "tp=0 ou exit_plan=rebalance significa que NÃO há alvo fixo: a saída é no próximo rebalance. "
                "Não trate isso como TP de 10× e não vete só porque o TP está ausente ou é zero. "
                "profile=directional (breakout, momentum, orb, mean_reversion): exija RR >= 1 e fluxo a favor; mercado lateral pesa contra. "
                "profile=range (grid): mercado lateral é favorável. Alvo curto e stop largo são o desenho — não exija RR >= 1; RR >= 0.20 basta. "
                "A perna não é um trade isolado: leia grid.level, grid.max_levels, grid.levels_below e grid.max_drawdown_grid_pct. "
                "No grid, julgue o risco acumulado em grid.projected_avg, grid.projected_sl e grid.projected_tp, não o SL/TP isolado da perna nova. "
                "Vete o grid só se a queda for forte o bastante para atropelar as pernas até o stop (ret_12 ≤ -3%). "
                "Responda APENAS JSON: "
                '{"allow":bool,"score":0..1,"reason":"frase curta em pt-BR"}. '
                "Não invente preços — use só o JSON do usuário. "
                "Score < 0.45 implica allow=false."
            ),
        }
        user = {
            "role": "user",
            "content": json.dumps(
                {
                    "strategy_id": ctx.get("strategy_id"),
                    "symbol": ctx.get("symbol"),
                    "timeframe": ctx.get("timeframe"),
                    "side": ctx.get("side"),
                    "entry": ctx.get("entry"),
                    "sl": ctx.get("sl"),
                    "tp": ctx.get("tp"),
                    "exit_plan": ctx.get("exit_plan"),
                    "profile": ctx.get("profile"),
                    "grid": ctx.get("grid"),
                    "market": ctx.get("market"),
                    "metrics": ctx.get("metrics"),
                    "rule_baseline": base.as_dict(),
                },
                ensure_ascii=False,
            ),
        }
        # gpt-6-luna / nano não aceitam temperature custom — omitir.
        body = {
            "model": self.model,
            "messages": [prompt, user],
            "response_format": {"type": "json_object"},
        }
        try:
            raw = self._post_chat(body)
            content = raw["choices"][0]["message"]["content"]
            data = json.loads(content)
            score = float(data.get("score", base.score))
            score = max(0.0, min(1.0, score))
            allow = bool(data.get("allow", score >= float(ctx.get("min_score") or 0.45)))
            reason = str(data.get("reason") or "sem motivo").strip()[:180]
            return Advice(allow, round(score, 3), reason, "llm")
        except (
            urllib.error.URLError,
            TimeoutError,
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            json.JSONDecodeError,
        ) as exc:
            detail = str(exc)
            if isinstance(exc, urllib.error.HTTPError):
                try:
                    detail = f"{exc.code} {exc.read().decode('utf-8', errors='replace')[:240]}"
                except Exception:  # noqa: BLE001
                    detail = str(exc)
            log.warning("LLM advisor fail-open: %s", detail)
            return Advice(
                True,
                base.score,
                f"ia indisponível (fail-open) — {base.reason}",
                "fail_open",
            )

    def _post_chat(self, body: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            f"{self.api_base}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))


def build_advisor(settings: Any) -> Advisor:
    if not bool(getattr(settings, "ai_enabled", False)):
        return OffAdvisor()
    key = (getattr(settings, "ai_api_key", "") or "").strip()
    if key:
        return LlmAdvisor(
            api_key=key,
            api_base=str(getattr(settings, "ai_api_base", "") or "https://api.openai.com/v1"),
            model=str(getattr(settings, "ai_model", "") or "gpt-6-luna"),
            fallback=RuleAdvisor(),
        )
    return RuleAdvisor()


def guard_journal_tag(settings: Any, advice: Advice | None) -> str:
    """Tag no journal — 3 modos claros, sem misturar Advisor com IA.

    - Só estratégia: sem Advisor e sem ChatGPT (era o padrão antes da IA)
    - Advisor (regras): regras locais, sem chamar OpenAI
    - Advisor + IA: passou pelo ChatGPT (ou IA falhou / fail-open)
    """
    enabled = bool(getattr(settings, "ai_enabled", False))
    if not enabled or advice is None or advice.source == "off":
        return "Só estratégia"
    src = (advice.source or "").lower()
    parecer = "OK" if advice.allow else "cuidado"
    score = f"{float(advice.score):.2f}"
    reason = (advice.reason or "").replace("|", "/").strip()
    if src == "llm":
        mode = "Advisor + IA"
    elif src == "fail_open":
        return f"Advisor + IA falhou · passou {score} · {reason}"[:160] if reason else (
            f"Advisor + IA falhou · passou {score}"
        )
    else:
        mode = "Advisor (regras)"
    base = f"{mode} · {parecer} {score}"
    if reason:
        return f"{base} · {reason}"[:160]
    return base[:160]


def merge_entry_note(base: str, settings: Any, advice: Advice | None) -> str:
    base = (base or "").strip() or "ok"
    # Slot `ai` já carrega a origem na note — não rotular como "Só estratégia".
    if base.startswith("ai_gen_llm"):
        tag = "IA gerou"
    elif base.startswith("ai_gen_"):
        tag = "IA gerou (regras)"
    else:
        tag = guard_journal_tag(settings, advice)
    if tag in base:
        return base[:180]
    return f"{base} · {tag}"[:180]


def strategy_allowed(settings: Any, strategy_id: str) -> bool:
    raw = (getattr(settings, "ai_strategies", "") or "").strip()
    if not raw:
        return True
    allowed = {x.strip().lower() for x in raw.split(",") if x.strip()}
    return strategy_id.lower() in allowed
