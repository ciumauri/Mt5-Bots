"""Maquina de estados SMC Sniper — Aulas OED 024-025, 036 e 038."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum, auto
from types import ModuleType
from typing import Mapping, Sequence

from smc_bot.fvg import FVGSide, mapear_fvg_m15
from smc_bot.liquidity import SweepType, checar_liquidity_sweep
from smc_bot.sessions import SessionManager

Candle = Mapping[str, float]
OrderSnapshot = Mapping[str, object]


class BotState(Enum):
    IDLE = auto()
    SWEPT = auto()
    PENDING = auto()
    IN_TRADE = auto()


@dataclass
class TradeContext:
    direction: str
    entry: float
    sl: float
    tp: float
    sweep: SweepType
    fvg_tipo: str
    sweep_high: float
    sweep_low: float


@dataclass
class StrategyResult:
    action: str
    state: BotState
    context: TradeContext | None = None
    comment: str = ""
    new_sl: float | None = None


@dataclass
class CycleMemory:
    sweep: SweepType | None = None
    sweep_candle: Candle | None = None
    context: TradeContext | None = None
    traded_today: bool = False


class SMCSniperStrategy:
    """Orquestra sweep -> FVG -> limit -> gestao (mitigacao purista)."""

    def __init__(self, symbol: str, config_profile: ModuleType | None = None):
        from smc_bot import config as default_cfg

        self.symbol = symbol
        self.p = config_profile or default_cfg
        self.state = BotState.IDLE
        self._session_date: date | None = None
        self._memory = CycleMemory()

    @property
    def contexto_trade(self) -> TradeContext | None:
        return self._memory.context

    @property
    def sweep_ativo(self) -> SweepType | None:
        return self._memory.sweep

    @contexto_trade.setter
    def contexto_trade(self, value: TradeContext | None) -> None:
        self._memory.context = value

    @sweep_ativo.setter
    def sweep_ativo(self, value: SweepType | None) -> None:
        self._memory.sweep = value

    def reset_ciclo(self, motivo: str) -> None:
        self.state = BotState.IDLE
        self._memory = CycleMemory(traded_today=self._memory.traded_today)

    def on_new_session(self, session_date: date) -> StrategyResult | None:
        if self._session_date == session_date:
            return None

        prev = self._session_date
        self._session_date = session_date
        self._memory.traded_today = False

        if prev is not None and self.state != BotState.IN_TRADE:
            self.reset_ciclo("NOVO_DIA")
            return StrategyResult(action="SKIP", state=self.state, comment="NOVO_DIA")
        return None

    def _symbol_point(self) -> float:
        return float(getattr(self.p, "POINT", 0.00001))

    def _spread_pad(self) -> float:
        padding = int(getattr(self.p, "SPREAD_PADDING", 2))
        return padding * self._symbol_point()

    def _min_gap_points(self) -> float:
        pips = float(getattr(self.p, "MIN_FVG_PIPS", 0.0))
        if pips <= 0:
            return 0.0
        return pips * 10.0 * self._symbol_point()

    def _fvg_params(self) -> dict:
        return {
            "min_body_ratio": float(getattr(self.p, "MIN_BODY_RATIO", 0.6)),
            "min_body_points": float(getattr(self.p, "MIN_BODY_POINTS", 0.0)),
            "min_gap_points": self._min_gap_points(),
            "require_displacement": bool(getattr(self.p, "REQUIRE_DISPLACEMENT", True)),
        }

    def _target_rr(self) -> float:
        return float(getattr(self.p, "TARGET_RR", 2.5))

    def _rr_bounds(self) -> tuple[float, float]:
        rr_max = float(getattr(self.p, "RR_MAX", self._target_rr()))
        rr_min = float(getattr(self.p, "RR_MIN", 1.0))
        return rr_min, rr_max

    def _calculate_adaptive_rr(
        self,
        atr_d1_atual: float,
        atr_historico_mediano: float,
    ) -> float:
        rr_min, rr_max = self._rr_bounds()
        ratio_floor = float(getattr(self.p, "ATR_RATIO_FLOOR", 0.5))
        ratio_ceil = float(getattr(self.p, "ATR_RATIO_CEIL", 1.0))

        if atr_historico_mediano <= 0:
            return rr_max

        atr_ratio = atr_d1_atual / atr_historico_mediano
        if atr_ratio >= ratio_ceil:
            return rr_max
        if atr_ratio <= ratio_floor:
            return rr_min

        span = ratio_ceil - ratio_floor
        posicao = (atr_ratio - ratio_floor) / span if span > 0 else 0.0
        return rr_min + posicao * (rr_max - rr_min)

    def _effective_rr(
        self,
        atr_d1_atual: float | None,
        atr_historico_mediano: float | None,
    ) -> float:
        if not bool(getattr(self.p, "USE_REGIME_ADAPTIVE_TP", False)):
            return self._target_rr()
        if atr_d1_atual is None or atr_historico_mediano is None:
            return self._target_rr()
        return self._calculate_adaptive_rr(atr_d1_atual, atr_historico_mediano)

    def _usar_alvo_estrutural(self) -> bool:
        return bool(getattr(self.p, "USAR_ALVO_ESTRUTURAL", True))

    def _use_structural_trailing(self) -> bool:
        return bool(getattr(self.p, "USE_STRUCTURAL_TRAILING", False))

    def _use_regime_conditional_trailing(self) -> bool:
        return bool(getattr(self.p, "USE_REGIME_CONDITIONAL_TRAILING", False))

    def _atr_ratio(
        self,
        atr_d1_atual: float | None,
        atr_historico_mediano: float | None,
    ) -> float | None:
        if atr_d1_atual is None or atr_historico_mediano is None or atr_historico_mediano <= 0:
            return None
        return atr_d1_atual / atr_historico_mediano

    def _d1_vol_allows(
        self,
        atr_d1_atual: float | None,
        atr_historico_mediano: float | None,
        day_range: float | None = None,
    ) -> bool:
        """Bloqueia entrada quando ATR D1 está em regime de pânico (ratio >= limiar)."""
        if bool(getattr(self.p, "USE_INTRADAY_PANIC_BLOCK", False)):
            if (
                day_range is not None
                and atr_d1_atual is not None
                and atr_d1_atual > 0
            ):
                mult = float(getattr(self.p, "INTRADAY_RANGE_ATR_MULT", 1.0))
                if day_range >= atr_d1_atual * mult:
                    return False

        if not bool(getattr(self.p, "USE_D1_VOL_ENTRY_BLOCK", False)):
            return True

        ratio = self._atr_ratio(atr_d1_atual, atr_historico_mediano)
        if ratio is None:
            return True

        threshold = float(getattr(self.p, "ATR_THRESHOLD_ENTRY_BLOCK", 1.0))
        return ratio < threshold

    def _should_apply_structural_trailing(
        self,
        atr_d1_atual: float | None,
        atr_historico_mediano: float | None,
    ) -> bool:
        """R2 incondicional ou R2b: trailing apenas se atr_ratio D1 < limiar."""
        if not self._use_structural_trailing():
            return False
        if not self._use_regime_conditional_trailing():
            return True

        ratio = self._atr_ratio(atr_d1_atual, atr_historico_mediano)
        if ratio is None:
            return False

        threshold = float(getattr(self.p, "ATR_THRESHOLD_TRAILING", 0.90))
        return ratio < threshold

    def _structural_trailing_sl(
        self,
        candles_m15: Sequence[Candle],
        direction: str,
        current_sl: float,
        bars_after_entry: int,
    ) -> float | None:
        """Sprint R2 — SL na min/max da barra M15 anterior (-/+ padding)."""
        if bars_after_entry < 1 or len(candles_m15) < 2:
            return None

        pad = self._spread_pad()
        prev = candles_m15[-2]

        if direction == "buy_limit":
            candidate = float(prev["low"]) - pad
            if candidate > current_sl:
                return candidate
            return None

        if direction == "sell_limit":
            candidate = float(prev["high"]) + pad
            if candidate < current_sl:
                return candidate
            return None

        return None

    def _take_profit(
        self,
        direction: str,
        entry: float,
        sl: float,
        *,
        atr_d1_atual: float | None = None,
        atr_historico_mediano: float | None = None,
    ) -> float:
        risk = abs(entry - sl)
        rr = self._effective_rr(atr_d1_atual, atr_historico_mediano)
        if direction == "sell_limit":
            return entry - risk * rr
        return entry + risk * rr

    def _aceita_london(self) -> bool:
        return bool(getattr(self.p, "ACEITA_LONDON", False))

    def _aceita_ny(self) -> bool:
        return bool(getattr(self.p, "ACEITA_NY", True))

    def _build_trade_context(
        self,
        *,
        sweep: SweepType,
        sweep_candle: Candle,
        fvg: dict,
        pdh: float,
        pdl: float,
        atr_d1_atual: float | None = None,
        atr_historico_mediano: float | None = None,
    ) -> TradeContext | None:
        pad = self._spread_pad()

        if sweep == SweepType.PDH and fvg["tipo"] == FVGSide.BEAR.value:
            sl = float(sweep_candle["high"]) + pad
            entry = float(fvg["entrada_proximal"])
            tp = (
                float(pdl)
                if self._usar_alvo_estrutural()
                else self._take_profit(
                    "sell_limit",
                    entry,
                    sl,
                    atr_d1_atual=atr_d1_atual,
                    atr_historico_mediano=atr_historico_mediano,
                )
            )
            return TradeContext(
                direction="sell_limit",
                entry=entry,
                sl=sl,
                tp=tp,
                sweep=sweep,
                fvg_tipo=fvg["tipo"],
                sweep_high=float(sweep_candle["high"]),
                sweep_low=float(sweep_candle["low"]),
            )

        if sweep == SweepType.PDL and fvg["tipo"] == FVGSide.BULL.value:
            sl = float(sweep_candle["low"]) - pad
            entry = float(fvg["entrada_proximal"])
            tp = (
                float(pdh)
                if self._usar_alvo_estrutural()
                else self._take_profit(
                    "buy_limit",
                    entry,
                    sl,
                    atr_d1_atual=atr_d1_atual,
                    atr_historico_mediano=atr_historico_mediano,
                )
            )
            return TradeContext(
                direction="buy_limit",
                entry=entry,
                sl=sl,
                tp=tp,
                sweep=sweep,
                fvg_tipo=fvg["tipo"],
                sweep_high=float(sweep_candle["high"]),
                sweep_low=float(sweep_candle["low"]),
            )

        return None

    def processar_tick(
        self,
        dt_servidor: datetime,
        candles_m15: Sequence[Candle],
        pdh: float,
        pdl: float,
        ordem_ativa: OrderSnapshot | None = None,
        atr_d1_atual: float | None = None,
        atr_historico_mediano: float | None = None,
        day_range: float | None = None,
    ) -> StrategyResult:
        """Processa um candle M15 fechado contra o estado atual."""
        if len(candles_m15) < 3:
            return StrategyResult(action="SKIP", state=self.state, comment="CANDLES_INSUFICIENTES")

        self.on_new_session(dt_servidor.date())

        if SessionManager.alcancou_fim_do_dia(dt_servidor):
            if self.state in (BotState.PENDING, BotState.IN_TRADE):
                self.reset_ciclo("EOD_FORCE_FLATTEN")
                return StrategyResult(
                    action="CANCEL_OR_CLOSE_ALL",
                    state=BotState.IDLE,
                    comment="EOD_FORCE_FLATTEN",
                )
            self.reset_ciclo("EOD_CLEANUP")
            return StrategyResult(action="SKIP", state=self.state, comment="EOD_CLEANUP")

        if self.state == BotState.IN_TRADE:
            if not ordem_ativa:
                self.reset_ciclo("TRADE_CONCLUIDO")
                return StrategyResult(action="SKIP", state=self.state, comment="TRADE_CONCLUIDO")

            ctx = self._memory.context
            if ctx is not None and self._should_apply_structural_trailing(
                atr_d1_atual,
                atr_historico_mediano,
            ):
                bars_after = int(ordem_ativa.get("bars_after_entry", 0))
                current_sl = float(ordem_ativa.get("sl", ctx.sl))
                new_sl = self._structural_trailing_sl(
                    candles_m15,
                    ctx.direction,
                    current_sl,
                    bars_after,
                )
                if new_sl is not None:
                    return StrategyResult(
                        action="UPDATE_SL",
                        state=self.state,
                        context=ctx,
                        new_sl=new_sl,
                        comment="STRUCTURAL_TRAIL_M15",
                    )

            return StrategyResult(action="MONITOR_TRADE", state=self.state)

        if self.state == BotState.PENDING:
            if not ordem_ativa:
                self.reset_ciclo("PENDING_EXPIRADA_OU_REMOVIDA")
                return StrategyResult(action="SKIP", state=self.state, comment="PENDING_EXPIRADA_OU_REMOVIDA")
            if str(ordem_ativa.get("status", "")).upper() == "FILLED":
                self.state = BotState.IN_TRADE
                self._memory.traded_today = True
                return StrategyResult(
                    action="LOG_TRADE_OPENED",
                    state=self.state,
                    context=self._memory.context,
                    comment="LIMIT_PREENCHIDO",
                )
            return StrategyResult(action="WAITING_FILL", state=self.state, context=self._memory.context)

        in_zone = SessionManager.filtrar_janela_operacional(
            dt_servidor,
            aceita_london=self._aceita_london(),
            aceita_ny=self._aceita_ny(),
        )
        if not in_zone:
            if self.state == BotState.SWEPT:
                self.reset_ciclo("SAIU_DA_KILLZONE_SEM_FVG")
                return StrategyResult(action="SKIP", state=self.state, comment="SAIU_DA_KILLZONE_SEM_FVG")
            return StrategyResult(action="SKIP", state=self.state, comment="FORA_KILLZONE")

        if self._memory.traded_today and bool(getattr(self.p, "MAX_TRADES_PER_DAY", 1)) <= 1:
            return StrategyResult(action="SKIP", state=self.state, comment="LIMITE_DIARIO")

        if self.state == BotState.IDLE:
            candle_atual = candles_m15[-1]
            sweep = checar_liquidity_sweep(candle_atual, pdh, pdl)
            if sweep is None:
                return StrategyResult(action="SEARCHING_LIQUIDITY", state=self.state)

            self.state = BotState.SWEPT
            self._memory.sweep = sweep
            self._memory.sweep_candle = dict(candle_atual)
            return StrategyResult(
                action=f"LOG_SWEEP_DETECTADO_{sweep.value}",
                state=self.state,
                comment=sweep.value,
            )

        if self.state == BotState.SWEPT:
            fvg = mapear_fvg_m15(list(candles_m15[-3:]), **self._fvg_params())
            if fvg is None:
                return StrategyResult(action="WAITING_DISPLACEMENT_FVG", state=self.state)

            sweep = self._memory.sweep
            sweep_candle = self._memory.sweep_candle
            if sweep is None or sweep_candle is None:
                self.reset_ciclo("SWEEP_SEM_MEMORIA")
                return StrategyResult(action="SKIP", state=self.state, comment="SWEEP_SEM_MEMORIA")

            ctx = self._build_trade_context(
                sweep=sweep,
                sweep_candle=sweep_candle,
                fvg=fvg,
                pdh=pdh,
                pdl=pdl,
                atr_d1_atual=atr_d1_atual,
                atr_historico_mediano=atr_historico_mediano,
            )
            if ctx is None:
                self.reset_ciclo("FVG_INCOERENTE_COM_SWEEP")
                return StrategyResult(action="SKIP", state=self.state, comment="FVG_INCOERENTE_COM_SWEEP")

            if not self._d1_vol_allows(atr_d1_atual, atr_historico_mediano, day_range):
                self.reset_ciclo("D1_VOL_PANICO")
                return StrategyResult(action="SKIP", state=self.state, comment="D1_VOL_PANICO")

            self._memory.context = ctx
            self.state = BotState.PENDING
            action = "DISPARAR_SELL_LIMIT" if ctx.direction == "sell_limit" else "DISPARAR_BUY_LIMIT"
            return StrategyResult(action=action, state=self.state, context=ctx)

        return StrategyResult(action="SKIP", state=self.state, comment="ESTADO_DESCONHECIDO")
