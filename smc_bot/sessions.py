"""CBDR, sessoes e Killzones — Aulas OED 061, 062 e 063.

Conversao deterministica XM servidor -> relogio NY (EST/EDT):
    horario_servidor = horario_ny + 7 horas

Validado contra ORB US30 (09:30 NY = 16:30 XM, EOD 23:00 XM).
Sem dependencia de pytz — offset fixo mantido pela XM.
"""

from __future__ import annotations

from datetime import datetime, time, timezone
from enum import Enum


class Killzone(str, Enum):
    NY = "NY_KILLZONE"
    LONDON = "LONDON_KILLZONE"
    NONE = "NO_ZONE"


# Killzones no relogio do servidor XM (NY + 7h)
# Londres EST 03:00-05:00 -> XM 10:00-12:00
LONDON_START = time(10, 0)
LONDON_END = time(12, 0)

# NY estendida EST 08:00-11:30 -> XM 15:00-18:30 (pre-market + abertura 09:30)
NY_START = time(15, 0)
NY_END = time(18, 30)

# Time-stop EOD: EST 16:00 -> XM 23:00
XM_EOD = time(23, 0)

NY_EST_OFFSET_HOURS = 7


class SessionManager:
    """Gerencia tempo algoritmico institucional (IPDA / killzones OED)."""

    LONDRES_INICIO = LONDON_START
    LONDRES_FIM = LONDON_END
    NY_INICIO = NY_START
    NY_FIM = NY_END
    XM_EOD_TIME = XM_EOD

    @staticmethod
    def bar_datetime(ts: int) -> datetime:
        """Converte timestamp unix do MT5 em datetime naive (servidor XM)."""
        return datetime.fromtimestamp(int(ts), tz=timezone.utc).replace(tzinfo=None)

    @classmethod
    def _in_window(cls, t: time, start: time, end: time) -> bool:
        return start <= t <= end

    @classmethod
    def obter_killzone_atual(cls, dt_servidor: datetime) -> Killzone:
        """Retorna a killzone ativa com base no datetime do candle M15."""
        horario = dt_servidor.time()

        if cls._in_window(horario, cls.NY_INICIO, cls.NY_FIM):
            return Killzone.NY

        if cls._in_window(horario, cls.LONDRES_INICIO, cls.LONDRES_FIM):
            return Killzone.LONDON

        return Killzone.NONE

    @classmethod
    def filtrar_janela_operacional(
        cls,
        dt_servidor: datetime,
        *,
        aceita_london: bool = False,
        aceita_ny: bool = True,
    ) -> bool:
        """Autoriza novos gatilhos. Baseline v1.0: NY only (aceita_london=False)."""
        zona = cls.obter_killzone_atual(dt_servidor)
        if aceita_ny and zona == Killzone.NY:
            return True
        if aceita_london and zona == Killzone.LONDON:
            return True
        return False

    @classmethod
    def alcancou_fim_do_dia(cls, dt_servidor: datetime) -> bool:
        """True apos 16:00 NY (23:00 XM) — cancelar pendentes / fechar dia."""
        return dt_servidor.time() >= cls.XM_EOD_TIME

    @classmethod
    def ny_time_from_server(cls, dt_servidor: datetime) -> time:
        """Converte horario servidor -> relogio NY (para logs/debug)."""
        total_min = dt_servidor.hour * 60 + dt_servidor.minute - NY_EST_OFFSET_HOURS * 60
        if total_min < 0:
            total_min += 24 * 60
        return time(total_min // 60, total_min % 60)
