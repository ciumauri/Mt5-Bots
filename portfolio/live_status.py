"""Status operacional do portfólio live — heartbeat legível no terminal."""

from __future__ import annotations

from datetime import datetime

import MetaTrader5 as mt5

from orb_bot import config as orb_config
from orb_bot.helpers import minutes_of_day
from smc_bot.sessions import SessionManager

_WD = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")


def _count_magic(magic: int) -> tuple[int, int]:
    positions = mt5.positions_get()
    orders = mt5.orders_get()
    pos_n = sum(1 for p in (positions or []) if p.magic == magic)
    ord_n = sum(1 for o in (orders or []) if o.magic == magic)
    return pos_n, ord_n


def _orb_phase(now: datetime) -> str:
    m = minutes_of_day(now.hour, now.minute)
    box = minutes_of_day(orb_config.BOX_OPEN_HOUR, orb_config.BOX_OPEN_MINUTE)
    deadline = minutes_of_day(orb_config.ENTRY_DEADLINE_HOUR, orb_config.ENTRY_DEADLINE_MINUTE)
    eod = minutes_of_day(orb_config.EOD_HOUR, orb_config.EOD_MINUTE)
    range_min = int(getattr(orb_config, "RANGE_MINUTES", 15))

    if now.weekday() >= 5:
        return "fim_de_semana"
    if m < box:
        return f"pre_caixote (abre {orb_config.BOX_OPEN_HOUR:02d}:{orb_config.BOX_OPEN_MINUTE:02d})"
    if m < box + range_min:
        return "montando_caixote"
    if m <= deadline:
        return "janela_entrada"
    if m < eod:
        return "pos_entrada_eod"
    return "apos_eod"


def _smc_killzone(now: datetime) -> str:
    zone = SessionManager.obter_killzone_atual(now)
    return zone.value if hasattr(zone, "value") else str(zone)


def format_slot_status(slot, now: datetime) -> str:
    magic = slot.pair.magic_number
    pos_n, ord_n = _count_magic(magic)
    label = f"  [{slot.kind}] {slot.pair.symbol:<9} pos={pos_n} ord={ord_n}"

    if slot.kind == "didi":
        return f"{label} | H1 scan (agulhada + compressao)"
    if slot.kind == "breakout":
        return f"{label} | H1 scan (rompimento W18)"
    if slot.kind == "orb":
        st = slot.engine.strategy._state(slot.pair.symbol)
        extra = _orb_phase(now)
        if st.traded:
            extra = "trade_hoje_ok"
        elif st.box_ready:
            extra = f"caixote_pronto/{extra}"
        return f"{label} | ORB {extra}"
    if slot.kind == "smc":
        state = slot.engine.strategy.state.name
        in_zone = SessionManager.filtrar_janela_operacional(
            now, aceita_london=False, aceita_ny=True
        )
        zone_hint = "NY_ativa" if in_zone else f"fora_killzone ({_smc_killzone(now)})"
        return f"{label} | SMC state={state} {zone_hint}"
    if slot.kind == "cycles":
        from cycles_bot import config as cycles_config

        st = slot.engine.strategy._context(slot.pair.symbol).state
        if st.ca_ready:
            mode = "FATIADO" if st.is_fatiado else "NORMAL"
            extra = f"CA_{mode}"
            max_trades = int(getattr(cycles_config, "MAX_TRADES_PER_DAY", 2))
            extra += f" trades_hoje={st.trades_today}/{max_trades}"
        else:
            extra = "aguardando_CA"
        return f"{label} | Cycles {extra}"
    if slot.kind == "momentum":
        extra = slot.engine.status_line()
        return f"{label} | Momentum {extra}"
    if slot.kind == "ha_trend":
        extra = slot.engine.status_line()
        return f"{label} | HA {extra}"
    return label


def print_heartbeat(
    slots,
    now: datetime,
    *,
    cycle: int,
    guard_active: bool,
    poll_seconds: int,
) -> None:
    wd = _WD[now.weekday()]
    guard = "HIBERNANDO" if guard_active else "ATIVO"
    print(
        f"\n[HEARTBEAT] {now:%Y-%m-%d %H:%M:%S} {wd} XM | "
        f"guard={guard} | poll={poll_seconds}s | ciclo={cycle}"
    )
    for slot in slots:
        print(format_slot_status(slot, now))
    print(
        "[INFO] Zero trades e normal: bots sniper (~15-30/ano). "
        "ORB so NY 16:30-20:00 | SMC so killzone NY | Didi/Breakout fecham H1. "
        "Momentum: rebalance trimestral (risk ATR + emergencia)."
    )
