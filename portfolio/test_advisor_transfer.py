"""Contrato do advisor transferido: perfil, um veto por barra, fill vs sinal."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from portfolio.advisor import accept_entry, journal_veto_once, profile_for, review
from portfolio.fill_audit import audit_fill, rebase_targets


class ProfileTests(unittest.TestCase):
    def test_frota_live_e_direcional(self) -> None:
        for magic in (90002, 90003, 90004, 90016, 90005, 90019, 90011, 90012, 90015, 90017):
            self.assertEqual(profile_for(magic), "directional")

    def test_direcional_nao_veta_rr_curto_nem_lateral(self) -> None:
        decision = review(magic=90004, rr=0.24, lateral=True, strong_down=False)
        self.assertTrue(decision.allow)
        self.assertEqual(decision.profile, "directional")

    def test_range_so_veta_queda_forte(self) -> None:
        from portfolio import advisor

        original = advisor.RANGE_MAGICS
        advisor.RANGE_MAGICS = frozenset({90100})
        try:
            quiet = review(magic=90100, rr=0.24, lateral=True, strong_down=False)
            crash = review(magic=90100, rr=0.24, lateral=True, strong_down=True)
        finally:
            advisor.RANGE_MAGICS = original
        self.assertTrue(quiet.allow)
        self.assertFalse(crash.allow)
        self.assertIn("queda forte", crash.reason)

    def test_veto_grava_uma_linha_por_barra(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "decisions.csv"
            first = journal_veto_once(90100, "GOLD", 42, "range", "queda forte", path=path)
            second = journal_veto_once(90100, "GOLD", 42, "range", "queda forte", path=path)
            other = journal_veto_once(90100, "GOLD", 43, "range", "queda forte", path=path)
            self.assertTrue(first)
            self.assertFalse(second)
            self.assertTrue(other)
            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 2)

    def test_accept_entry_direcional_nao_cria_journal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "decisions.csv"
            decision = accept_entry(
                90004,
                symbol="GOLD",
                bar_ts=42,
                rr=0.2,
                lateral=True,
                log_path=path,
            )
            self.assertTrue(decision.allow)
            self.assertFalse(path.exists())


class FillAuditTests(unittest.TestCase):
    def test_alvo_do_fill_nao_e_o_tp_do_sinal(self) -> None:
        # Compra pedida em 100, SL 97, TP 106. Fill 100.20.
        # Alvo economico = 106.20. Saida no TP da ordem (106) nao conta como alvo do fill.
        fill_sl, fill_tp = rebase_targets("BUY", 100.0, 97.0, 106.0, 100.20)
        self.assertAlmostEqual(fill_sl, 97.20)
        self.assertAlmostEqual(fill_tp, 106.20)

        row = audit_fill(
            direction="BUY",
            fill_entry=100.20,
            exit_price=106.0,
            signal_entry=100.0,
            signal_sl=97.0,
            signal_tp=106.0,
        )
        self.assertEqual(row["hit_signal_tp"], "sim")
        self.assertEqual(row["hit_fill_tp"], "nao")
        self.assertAlmostEqual(float(row["slippage"]), 0.20)
        self.assertAlmostEqual(float(row["r_fill"]), 1.9333, places=3)

    def test_venda_reancora_stop_e_alvo(self) -> None:
        fill_sl, fill_tp = rebase_targets("SELL", 100.0, 103.0, 94.0, 99.8)
        self.assertAlmostEqual(fill_sl, 102.8)
        self.assertAlmostEqual(fill_tp, 93.8)

    def test_sem_tp_nao_inventa_acerto(self) -> None:
        row = audit_fill(
            direction="BUY",
            fill_entry=50.0,
            exit_price=55.0,
            signal_entry=50.0,
            signal_sl=47.0,
            signal_tp=None,
        )
        self.assertEqual(row["signal_tp"], "")
        self.assertEqual(row["fill_tp"], "")
        self.assertEqual(row["hit_fill_tp"], "")
        self.assertEqual(row["hit_signal_tp"], "")
        self.assertAlmostEqual(float(row["fill_sl"]), 47.0)


if __name__ == "__main__":
    unittest.main()
