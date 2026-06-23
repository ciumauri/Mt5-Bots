"""Engine de validacao institucional — Monte Carlo, estagnacao, WFE, vizinhanca."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class ValidationCriteria:
    max_mc_drawdown_95ci: float = -0.15
    min_recovery_factor: float = 4.0
    min_profit_factor: float = 1.2
    min_wfe_pct: float = 70.0
    min_trades_for_verdict: int = 8
    min_oos_trades_for_wfe: int = 5


class PortfolioValidationEngine:
    """Recebe trades normalizados (date + pnl_percent) de qualquer estrategia."""

    def __init__(self, trades_df: pd.DataFrame, *, deposit: float = 10_000.0):
        if trades_df.empty:
            self.df = trades_df.copy()
            self.returns = np.array([], dtype=float)
            self.deposit = float(deposit)
            return

        self.df = trades_df.copy()
        self.df["date"] = pd.to_datetime(self.df["date"])
        self.df = self.df.sort_values("date").reset_index(drop=True)
        self.returns = self.df["pnl_percent"].astype(float).values
        self.deposit = float(deposit)

    @staticmethod
    def calcular_drawdown_maximo(returns_vector: np.ndarray) -> float:
        if returns_vector.size == 0:
            return 0.0
        equity = np.cumsum(returns_vector) + 1.0
        peak = np.maximum.accumulate(equity)
        drawdowns = (equity - peak) / peak
        return float(np.min(drawdowns))

    def simular_monte_carlo(
        self,
        num_simulacoes: int = 5000,
        confidence_level: float = 0.95,
        *,
        seed: int | None = 42,
    ) -> dict:
        if self.returns.size == 0:
            return {}

        rng = np.random.default_rng(seed)
        mc_drawdowns = np.empty(num_simulacoes, dtype=float)
        n_trades = len(self.returns)

        for i in range(num_simulacoes):
            shuffled = rng.choice(self.returns, size=n_trades, replace=True)
            mc_drawdowns[i] = self.calcular_drawdown_maximo(shuffled)

        cutoff_index = max(0, int(num_simulacoes * (1 - confidence_level)) - 1)
        sorted_dd = np.sort(mc_drawdowns)

        return {
            "mc_max_drawdown_historical": self.calcular_drawdown_maximo(self.returns),
            "mc_expected_drawdown_95ci": float(sorted_dd[cutoff_index]),
            "mc_worst_case_simulated": float(np.min(mc_drawdowns)),
            "mc_median_drawdown": float(np.median(mc_drawdowns)),
            "num_simulacoes": num_simulacoes,
        }

    def analisar_estagnacao_e_metricas(self) -> dict:
        if self.returns.size == 0:
            return {}

        equity = np.cumsum(self.returns) + 1.0
        lucro_liquido = float(np.sum(self.returns))
        dd_max = abs(self.calcular_drawdown_maximo(self.returns))
        fator_recuperacao = lucro_liquido / dd_max if dd_max > 0 else 0.0

        wins = self.returns[self.returns > 0]
        losses = self.returns[self.returns < 0]
        gross_profit = float(np.sum(wins)) if wins.size else 0.0
        gross_loss = float(abs(np.sum(losses))) if losses.size else 0.0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

        peak = np.maximum.accumulate(equity)
        is_new_high = equity >= peak - 1e-12

        max_stagnation_trades = 0
        current = 0
        for at_high in is_new_high:
            if at_high:
                current = 0
            else:
                current += 1
                max_stagnation_trades = max(max_stagnation_trades, current)

        max_stagnation_days = 0
        if len(self.df) > 1:
            last_high_date = self.df["date"].iloc[0]
            streak_days = 0
            for i, at_high in enumerate(is_new_high):
                if at_high:
                    if streak_days > max_stagnation_days:
                        max_stagnation_days = streak_days
                    last_high_date = self.df["date"].iloc[i]
                    streak_days = 0
                else:
                    streak_days = (self.df["date"].iloc[i] - last_high_date).days
            max_stagnation_days = max(max_stagnation_days, streak_days)

        win_rate = float(np.mean(self.returns > 0)) if self.returns.size else 0.0

        return {
            "total_trades": int(self.returns.size),
            "total_return_percent": lucro_liquido * 100,
            "total_return_usd": lucro_liquido * self.deposit,
            "fator_recuperacao": fator_recuperacao,
            "fator_lucro_bruto": profit_factor,
            "win_rate": win_rate,
            "max_estagnacao_trades": max_stagnation_trades,
            "max_estagnacao_dias": int(max_stagnation_days),
        }

    @staticmethod
    def walk_forward_efficiency(
        is_net_usd: float,
        oos_net_usd: float,
        is_days: int,
        oos_days: int,
        *,
        deposit: float = 10_000.0,
    ) -> dict:
        """WFE = lucro anualizado OOS / lucro anualizado IS (padrao institucional)."""
        if is_days <= 0 or oos_days <= 0 or deposit <= 0:
            return {"wfe_pct": 0.0, "is_annual_pct": 0.0, "oos_annual_pct": 0.0}

        is_annual = (is_net_usd / deposit) / (is_days / 365.0)
        oos_annual = (oos_net_usd / deposit) / (oos_days / 365.0)
        wfe = (oos_annual / is_annual * 100.0) if is_annual > 0 else 0.0

        return {
            "wfe_pct": float(wfe),
            "is_annual_pct": is_annual * 100,
            "oos_annual_pct": oos_annual * 100,
        }

    @staticmethod
    def analisar_vizinhanca_parametro(
        grid_df: pd.DataFrame,
        param_col: str,
        metric_col: str = "net",
        *,
        best_value: float | None = None,
        tolerance: float = 0.05,
    ) -> dict:
        """Detecta pico isolado vs regiao plana em resultados de grid search."""
        if grid_df.empty or param_col not in grid_df.columns or metric_col not in grid_df.columns:
            return {"robusto": False, "motivo": "grid vazio ou colunas ausentes"}

        df = grid_df.sort_values(param_col).reset_index(drop=True)
        best_idx = int(df[metric_col].idxmax())
        if best_value is None:
            best_value = float(df.loc[best_idx, param_col])

        best_metric = float(df.loc[df[param_col] == best_value, metric_col].max())
        neighbors = df[df[param_col].between(best_value * (1 - tolerance), best_value * (1 + tolerance))]
        if len(neighbors) <= 1:
            neighbors = df.iloc[max(0, best_idx - 2) : best_idx + 3]

        neighbor_mean = float(neighbors[metric_col].mean())
        neighbor_min = float(neighbors[metric_col].min())
        plateau_ratio = neighbor_min / best_metric if best_metric > 0 else 0.0
        robusto = plateau_ratio >= 0.70 and neighbor_min > 0

        return {
            "parametro": param_col,
            "melhor_valor": best_value,
            "melhor_metrica": best_metric,
            "media_vizinhanca": neighbor_mean,
            "min_vizinhanca": neighbor_min,
            "plateau_ratio": plateau_ratio,
            "robusto": robusto,
        }

    def veredito(self, criteria: ValidationCriteria | None = None) -> dict:
        criteria = criteria or ValidationCriteria()
        mc = self.simular_monte_carlo()
        curve = self.analisar_estagnacao_e_metricas()

        if not mc or not curve:
            return {"aprovada": False, "motivo": "sem trades", "mc": mc, "curve": curve}

        n = curve["total_trades"]
        if n < criteria.min_trades_for_verdict:
            return {
                "aprovada": None,
                "motivo": "amostra_insuficiente",
                "checks": {},
                "mc": mc,
                "curve": curve,
                "criteria": criteria,
            }

        checks = {
            "mc_dd_95ci_ok": mc["mc_expected_drawdown_95ci"] >= criteria.max_mc_drawdown_95ci,
            "recovery_ok": curve["fator_recuperacao"] >= criteria.min_recovery_factor,
            "profit_factor_ok": curve["fator_lucro_bruto"] >= criteria.min_profit_factor,
        }
        aprovada = all(checks.values())

        return {
            "aprovada": aprovada,
            "checks": checks,
            "mc": mc,
            "curve": curve,
            "criteria": criteria,
        }
