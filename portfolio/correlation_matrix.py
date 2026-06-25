"""Matriz de correlacao operacional entre estrategias (retornos diarios)."""

from __future__ import annotations

import glob
import os
from pathlib import Path

import pandas as pd


class PortfolioCorrelationAnalyzer:
    def __init__(self, output_folder: str | Path = "ValidationExports"):
        self.output_folder = Path(output_folder)
        self.master_df = pd.DataFrame()

    def carregar_retornos_estrategias(self, pattern: str = "*_is2025.csv") -> bool:
        all_files = sorted(glob.glob(str(self.output_folder / pattern)))
        if not all_files:
            all_files = sorted(glob.glob(str(self.output_folder / "*.csv")))
        if not all_files:
            print(f"Nenhum CSV em {self.output_folder}")
            return False

        dfs: list[pd.DataFrame] = []
        for file_path in all_files:
            bot_name = Path(file_path).stem
            df = pd.read_csv(file_path)
            if "date" not in df.columns or "pnl_percent" not in df.columns:
                continue
            df["date"] = pd.to_datetime(df["date"]).dt.date
            daily = df.groupby("date")["pnl_percent"].sum().reset_index()
            daily.rename(columns={"pnl_percent": bot_name}, inplace=True)
            daily.set_index("date", inplace=True)
            dfs.append(daily)

        if not dfs:
            return False

        self.master_df = pd.concat(dfs, axis=1).fillna(0.0)
        return True

    def gerar_matriz(self) -> pd.DataFrame | None:
        if self.master_df.empty and not self.carregar_retornos_estrategias():
            return None

        matrix = self.master_df.corr(method="pearson")
        print("\n" + "=" * 55)
        print("MATRIZ DE CORRELACAO INTER-ESTRATEGIAS (DIARIA)")
        print("=" * 55)
        print(matrix.round(2).to_string())
        print("=" * 55)
        self._verificar_gargalos(matrix)
        return matrix

    def _verificar_gargalos(self, matrix: pd.DataFrame) -> None:
        high_corr: list[tuple[str, str, float]] = []
        bots = list(matrix.columns)

        for i in range(len(bots)):
            for j in range(i + 1, len(bots)):
                score = float(matrix.iloc[i, j])
                if score > 0.6:
                    high_corr.append((bots[i], bots[j], score))
                elif score < -0.3:
                    print(f"[HEDGE NATURAL] {bots[i]} x {bots[j]} = {score:.2f}")

        if high_corr:
            print("\n[ALERTA] Estrategias altamente correlacionadas (> 0.60):")
            for b1, b2, score in high_corr:
                print(f"   • {b1} x {b2} -> {score:.2f} (risco de stop duplo)")
