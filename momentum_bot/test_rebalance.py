"""Rebalance aceita data com fuso (pd.Timestamp.utcnow) e sem fuso."""

from __future__ import annotations

import unittest

import pandas as pd

from momentum_bot.rebalance import suggested_rebalance


class RebalanceTzTests(unittest.TestCase):
    def test_utcnow_casa_com_data_sem_fuso(self) -> None:
        naive = pd.Timestamp("2026-11-17 14:07")
        aware = pd.Timestamp("2026-11-17 14:07", tz="UTC")
        self.assertEqual(suggested_rebalance(aware, 3), suggested_rebalance(naive, 3))

    def test_janela_do_fim_de_trimestre(self) -> None:
        aware = pd.Timestamp("2026-03-27 18:00", tz="UTC")
        date, note = suggested_rebalance(aware, 3)
        self.assertEqual(date, "2026-03-30")
        self.assertIn("trimestral", note)


if __name__ == "__main__":
    unittest.main()
