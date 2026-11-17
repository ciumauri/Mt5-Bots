"""O filtro de entrada é o mesmo advisor do crypto-saas e o veto bloqueia."""

from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

from ai.advisor import Advice, RuleAdvisor
from portfolio.ai_gate import AiSettings, authorize_entry, reset_gate


class _Bar:
    def __init__(self, ts: int, close: float) -> None:
        self.ts = ts
        self.open = close
        self.high = close
        self.low = close
        self.close = close
        self.volume = 1.0


def _candles() -> list[_Bar]:
    return [_Bar(1, 100.0), _Bar(2, 101.0), _Bar(3, 102.0)]


class _Scripted:
    def __init__(self, advice: Advice) -> None:
        self.advice = advice
        self.calls = 0

    def review(self, ctx: dict) -> Advice:
        self.calls += 1
        return self.advice


class SameAdvisorTests(unittest.TestCase):
    def test_arquivo_identico_ao_crypto_saas(self) -> None:
        here = Path("/home/ciumauri/Repositories/Mt5 - Bots/ai/advisor.py").read_bytes()
        there = Path("/home/ciumauri/Repositories/crypto-saas/ai/advisor.py").read_bytes()
        self.assertEqual(hashlib.sha256(here).hexdigest(), hashlib.sha256(there).hexdigest())

    def test_regra_direcional_de_rr_curto_nao_passa(self) -> None:
        advice = RuleAdvisor().review(
            {
                "strategy_id": "breakout",
                "profile": "directional",
                "side": "buy",
                "entry": 100.0,
                "sl": 97.5,
                "tp": 100.6,
                "min_score": 0.45,
                "market": {
                    "ok": True,
                    "trend": "lateral",
                    "ret_4": -0.4,
                    "ret_12": -0.8,
                    "atr_pct": 0.8,
                    "last": 100.0,
                },
                "metrics": {"net_pnl": 0.0, "closed_trades": 2, "go_no_go": "amostra_insuficiente"},
            }
        )
        self.assertFalse(advice.allow)
        self.assertIn("RR < 1", advice.reason)


class GateTests(unittest.TestCase):
    def setUp(self) -> None:
        reset_gate()

    def test_veto_bloqueia_e_nao_repete_a_chamada(self) -> None:
        advisor = _Scripted(Advice(False, 0.2, "contra a tendência", "llm"))
        cfg = AiSettings(ai_enabled=True, ai_entry_filter=True, ai_min_score=0.45)
        kwargs = dict(
            terminal=None,
            kind="breakout",
            magic=90004,
            symbol="GOLD",
            side="buy",
            entry=100.0,
            sl=97.0,
            tp=109.0,
            timeframe=16385,
            settings=cfg,
            advisor=advisor,
            candles=_candles(),
            journal_path=Path("/tmp/mt5-ai-veto-test.csv"),
        )
        self.assertFalse(authorize_entry(**kwargs))
        self.assertFalse(authorize_entry(**kwargs))
        self.assertEqual(advisor.calls, 1)

    def test_erro_de_api_e_fail_open(self) -> None:
        class Boom:
            def review(self, ctx):
                raise TimeoutError("api fora")

        cfg = AiSettings(ai_enabled=True, ai_entry_filter=True)
        allowed = authorize_entry(
            None,
            kind="didi",
            magic=90002,
            symbol="EURUSD",
            side="buy",
            entry=1.1,
            sl=1.09,
            tp=1.12,
            timeframe=16385,
            settings=cfg,
            advisor=Boom(),
            candles=_candles(),
        )
        self.assertTrue(allowed)

    def test_ia_desligada_nao_bloqueia(self) -> None:
        advisor = _Scripted(Advice(False, 0.1, "nao", "llm"))
        cfg = AiSettings(ai_enabled=False, ai_entry_filter=True)
        allowed = authorize_entry(
            None,
            kind="didi",
            magic=90002,
            symbol="EURUSD",
            side="sell",
            entry=1.1,
            sl=1.11,
            tp=1.08,
            timeframe=16385,
            settings=cfg,
            advisor=advisor,
            candles=_candles(),
        )
        self.assertTrue(allowed)
        self.assertEqual(advisor.calls, 0)


if __name__ == "__main__":
    unittest.main()
