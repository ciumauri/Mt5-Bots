"""Monta SniperSlot dinâmico a partir do Supabase + catálogo."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from didi_bot.pair_config import PairConfig

from backend.services.catalog import effective_risk_pct, magic_for_account


@dataclass
class SniperSlot:
    kind: str
    bot_slug: str
    pair: PairConfig
    engine: object
    magic: int


def resolve_symbol(symbol_default: str, symbol_map: dict) -> str:
    return symbol_map.get(symbol_default, symbol_default)


def build_slot(
    terminal,
    account: dict,
    config_row: dict,
    bot_row: dict,
    plano_max_risk: float,
    *,
    dry_run: bool = False,
) -> SniperSlot | None:
    if not config_row.get("is_enabled"):
        return None

    kind = bot_row["kind"]
    profile_name = bot_row["profile_name"]
    slug = bot_row["slug"]
    symbol = resolve_symbol(bot_row["symbol_default"], account.get("symbol_map") or {})
    risk = effective_risk_pct(
        config_row.get("risco_custom_pct"),
        float(bot_row["risk_default_pct"]),
        plano_max_risk,
    )
    magic = magic_for_account(account["id"], int(bot_row["magic_base"]))

    if kind == "didi":
        from didi_bot.engine import DidiBotEngine
        from didi_bot.profiles import apply as apply_didi
        from didi_bot.profiles import load as load_didi

        profile = load_didi(profile_name)
        apply_didi(profile)
        pair = PairConfig(
            symbol=symbol,
            magic_number=magic,
            risk_percent=risk,
            slippage=profile.SLIPPAGE,
            max_positions=profile.MAX_TOTAL_POSITIONS,
            label=slug,
        )
        engine = DidiBotEngine(terminal, pair=pair)
    elif kind == "breakout":
        from breakout_bot.engine import BreakoutEngine
        from breakout_bot.profiles import apply as apply_breakout
        from breakout_bot.profiles import load as load_breakout

        profile = load_breakout(profile_name)
        apply_breakout(profile)
        pair = PairConfig(
            symbol=symbol,
            magic_number=magic,
            risk_percent=risk,
            slippage=profile.SLIPPAGE,
            max_positions=profile.MAX_TOTAL_POSITIONS,
            label=slug,
        )
        engine = BreakoutEngine(terminal, pair=pair)
    elif kind == "orb":
        from orb_bot.engine import ORBEngine
        from orb_bot.profiles import apply as apply_orb
        from orb_bot.profiles import load as load_orb
        from orb_bot.strategy import macro_settings_from_config

        profile = load_orb(profile_name)
        apply_orb(profile)
        if profile_name != "us30_trend_h1":
            print(f"[AVISO] ORB SaaS perfil legado '{profile_name}' — usar us30_trend_h1")
        pair = PairConfig(
            symbol=symbol,
            magic_number=magic,
            risk_percent=risk,
            slippage=profile.SLIPPAGE,
            max_positions=profile.MAX_TOTAL_POSITIONS,
            label=slug,
        )
        engine = ORBEngine(terminal, pair=pair, macro=macro_settings_from_config())
    elif kind == "smc":
        from smc_bot.engine import SMCEngine
        from smc_bot.profiles import apply as apply_smc
        from smc_bot.profiles import load as load_smc

        profile = load_smc(profile_name)
        apply_smc(profile)
        pair = PairConfig(
            symbol=symbol,
            magic_number=magic,
            risk_percent=risk,
            slippage=profile.SLIPPAGE,
            max_positions=profile.MAX_TOTAL_POSITIONS,
            label=slug,
        )
        engine = SMCEngine(terminal, pair=pair)
    else:
        return None

    if dry_run:
        # Piloto MVP: só breakout_gold executa ticks reais
        if slug != "breakout_gold":
            return SniperSlot(kind=kind, bot_slug=slug, pair=pair, engine=_DryRunEngine(slug), magic=magic)

    return SniperSlot(kind=kind, bot_slug=slug, pair=pair, engine=engine, magic=magic)


class _DryRunEngine:
    """Placeholder — log only, sem ordens."""

    def __init__(self, slug: str):
        self.slug = slug

    def tick(self) -> None:
        pass


def build_slots_for_account(
    terminal,
    account: dict,
    configs: list[dict],
    catalog: dict[str, dict],
    plano_max_risk: float,
    *,
    dry_run: bool = True,
) -> list[SniperSlot]:
    slots = []
    for cfg in configs:
        bot = catalog.get(cfg["bot_slug"])
        if not bot:
            continue
        slot = build_slot(
            terminal,
            account,
            cfg,
            bot,
            plano_max_risk,
            dry_run=dry_run,
        )
        if slot:
            slots.append(slot)
    return slots
