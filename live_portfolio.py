"""Portfólio unificado — snipers locked + lab forward test (demo).

  ./run.sh live_portfolio.py --check     # valida MT5 + perfis, nao opera
  ./run.sh live_portfolio.py           # loop live (demo + Algotrading ON)

Bots:
  Didi v1.4 H1  EURUSD  magic 90002  1%
  Didi v1.4 H1  AUDUSD  magic 90003  1%
  Breakout H1     GOLD    magic 90004  1%  (locked purista)
  Breakout H1     GOLD    magic 90016  0.5% (lab BE @ 2R)
  ORB M15         US30    magic 90019  1%  (anti-whip + confirm2)
  SMC Sniper M15  USDJPY  magic 90011  0.5%  (locked baseline)
  SMC Anti-Panic  USDJPY  magic 90012  0.5%  (lab intraday)
  Cycles Theory   GOLD    magic 90015  0.5%  (v2 vol-guard)
  Momentum XM     MULTI   magic 90017  1%   (top-10 trimestral)
  HA Trend D1     US30    magic 90018  0.5% (Heiken Ashi — opcional)
"""

import argparse
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from breakout_bot.engine import BreakoutEngine
from breakout_bot.profiles import apply as apply_breakout
from breakout_bot.profiles import load as load_breakout
from didi_bot.engine import DidiBotEngine
from didi_bot.pair_config import PairConfig, from_profile
from didi_bot.profiles import apply as apply_didi
from didi_bot.profiles import load as load_didi
from cycles_bot.engine import CyclesEngine
from cycles_bot.profiles import apply as apply_cycles
from cycles_bot.profiles import load as load_cycles
from ha_trend_bot.engine import HATrendEngine
from ha_trend_bot.profiles import apply as apply_ha_trend
from ha_trend_bot.profiles import load as load_ha_trend
from momentum_bot.engine import MomentumEngine
from momentum_bot.profiles import apply as apply_momentum
from momentum_bot.profiles import load as load_momentum
from mt5_connect import connect_mt5, ensure_mt5_connected, server_now
from orb_bot.engine import ORBEngine
from orb_bot.profiles import apply as apply_orb
from orb_bot.profiles import load as load_orb
from smc_bot.engine import SMCEngine
from smc_bot.profiles import apply as apply_smc
from smc_bot.profiles import load as load_smc
from portfolio import sniper_locked as portfolio
from portfolio.live_status import print_heartbeat
from portfolio.session_guard import EngineSlot, default_guard

_TRADE_MODE = {0: "Demo", 1: "Contest", 2: "Real"}


@dataclass
class SniperSlot:
    kind: str
    pair: PairConfig
    engine: object


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Portfólio 5 snipers (locked)")
    p.add_argument(
        "--check",
        action="store_true",
        help="Só conecta, valida simbolos e perfis; nao entra no loop",
    )
    p.add_argument(
        "--no-heartbeat",
        action="store_true",
        help="Desliga o heartbeat periodico no terminal",
    )
    p.add_argument(
        "--probe",
        action="store_true",
        help="Antes do loop: envia limit de teste (magic 90999) e cancela — valida execucao",
    )
    return p.parse_args()


def _load_portfolio() -> list[SniperSlot]:
    apply_didi(load_didi("v14_strict_core"))
    apply_breakout(load_breakout("gold_locked"))

    slots: list[SniperSlot] = []
    for kind, profile_name, risk in portfolio.SNIPERS:
        if kind == "didi":
            profile = load_didi(profile_name)
            pair = from_profile(profile, risk_percent=risk)
            engine = DidiBotEngine(mt5, pair=pair)
        elif kind == "breakout":
            profile = load_breakout(profile_name)
            apply_breakout(profile)
            pair = from_profile(profile, risk_percent=risk)
            engine = BreakoutEngine(mt5, pair=pair, profile=profile)
        elif kind == "orb":
            profile = load_orb(profile_name)
            apply_orb(profile)
            pair = from_profile(profile, risk_percent=risk)
            engine = ORBEngine(mt5, pair=pair)
        elif kind == "smc":
            profile = load_smc(profile_name)
            apply_smc(profile)
            pair = from_profile(profile, risk_percent=risk)
            engine = SMCEngine(mt5, pair=pair)
        elif kind == "cycles":
            profile = load_cycles(profile_name)
            apply_cycles(profile)
            pair = from_profile(profile, risk_percent=risk)
            engine = CyclesEngine(mt5, pair=pair)
        elif kind == "momentum":
            profile = load_momentum(profile_name)
            apply_momentum(profile)
            pair = PairConfig(
                symbol=profile.BENCHMARK,
                magic_number=profile.MAGIC_NUMBER,
                risk_percent=risk,
                slippage=getattr(profile, "SLIPPAGE", 100),
                max_positions=profile.TOP_N,
                label=getattr(profile, "BOT_VERSION", "Momentum"),
            )
            engine = MomentumEngine(
                mt5,
                pair=pair,
                profile=profile,
                universe=list(profile.SYMBOLS),
            )
        elif kind == "ha_trend":
            profile = load_ha_trend(profile_name)
            apply_ha_trend(profile)
            pair = from_profile(profile, risk_percent=risk)
            engine = HATrendEngine(mt5, pair=pair, profile=profile)
        else:
            raise ValueError(f"kind desconhecido: {kind}")
        slots.append(SniperSlot(kind=kind, pair=pair, engine=engine))
    return slots


def _preflight(slots: list[SniperSlot]) -> None:
    account = mt5.account_info()
    if account is None:
        raise RuntimeError(f"account_info() falhou: {mt5.last_error()}")

    terminal = mt5.terminal_info()
    if terminal is None:
        raise RuntimeError(f"terminal_info() falhou: {mt5.last_error()}")

    if not terminal.trade_allowed:
        raise RuntimeError(
            "AutoTrading desligado no MT5. Ative Algo Trading (botao verde na toolbar)."
        )

    mode = _TRADE_MODE.get(account.trade_mode, str(account.trade_mode))
    if account.trade_mode == 2:
        print("[AVISO] Conta REAL - forward test recomendado em DEMO primeiro.")

    symbols: set[str] = set()
    for slot in slots:
        symbols.add(slot.pair.symbol)
        if slot.kind == "momentum":
            symbols.update(slot.engine.universe)
    for symbol in sorted(symbols):
        info = mt5.symbol_info(symbol)
        if info is None or not info.visible:
            if not mt5.symbol_select(symbol, True):
                raise RuntimeError(f"Nao foi possivel selecionar {symbol}: {mt5.last_error()}")

    print("=== PORTFOLIO SNIPERS + LAB [DEMO] ===")
    print(f"Conta: {account.login} @ {account.server} [{mode}] | saldo={account.balance:.2f}")
    print(f"Poll={portfolio.POLL_SECONDS}s\n")

    total_risk = 0.0
    for slot in slots:
        alvo = account.balance * (slot.pair.risk_percent / 100)
        total_risk += slot.pair.risk_percent
        print(
            f"  [{slot.kind}] {slot.pair.symbol} | magic={slot.pair.magic_number} | "
            f"risco={slot.pair.risk_percent}% (~${alvo:.2f}/trade) | {slot.pair.label}"
        )

    print(f"\nRisco agregado (stops simultaneos): ~{total_risk:.1f}% do saldo")
    from portfolio.ai_gate import describe

    print(describe())
    print(
        "Didi: BE+trailing | Breakout GOLD: 90004 purista + 90016 BE@2R lab | "
        "ORB US30: NY R15 + anti-whip (SL extreme/EMA50) | "
        "SMC USDJPY: locked 90011 + anti_panic 90012 @0.5% | Cycles GOLD: v2 vol-guard 90015 @0.5% | "
        "Momentum XM broad: top-10 trimestral 90017 @1% | "
        "HA Trend D1: Heiken Ashi 90018 (opcional)"
    )
    if getattr(portfolio, "FORCE_WEEKEND_LIQUIDATION", False):
        print(
            "[INIT] Weekend guard system: ENABLED "
            "(Flatten: 21:00 XM | Resume: 22:00 XM)"
        )
    print(
        "ORB: janela NY 16:30-20:00 | Cycles: CA 01:00-02:00 XM (4×M15). Ctrl+C para parar."
    )
    hb = getattr(portfolio, "HEARTBEAT_SECONDS", 60)
    if hb > 0:
        print(f"[LIVE] Heartbeat a cada {hb}s — confirma que o loop esta vivo.\n")
    else:
        print()


def _print_dq_tiers() -> None:
    root = Path(__file__).resolve().parent
    try:
        from portfolio.promotion_criteria import evaluate_fleet

        promos = evaluate_fleet(
            validation_dir=root / "ValidationExports",
            journal_path=root / "Reports" / "forward_journal.csv",
        )
    except Exception as exc:
        print(f"[DQ] Tiers Cap.10 indisponiveis: {exc}")
        return

    print("--- Governanca DQ (Cap.10) ---")
    for p in promos:
        fwd = f" | fwd {p.forward_trades}t {p.forward_net:+.0f}" if p.forward_trades else ""
        print(f"  {p.slug:<16} {p.tier:<8} {p.risk_pct:.1f}%{fwd}")
    print()


def _engine_slots(slots: list[SniperSlot]) -> list[EngineSlot]:
    out: list[EngineSlot] = []
    for slot in slots:
        symbol = "*" if slot.kind == "momentum" else slot.pair.symbol
        out.append(
            EngineSlot(
                name=f"{slot.kind}/{slot.pair.symbol}",
                magic=slot.pair.magic_number,
                symbol=symbol,
                slippage=slot.pair.slippage,
                terminal=mt5,
            )
        )
    return out


def main() -> None:
    args = _parse_args()
    slots = _load_portfolio()

    connect_mt5()
    _preflight(slots)

    for slot in slots:
        if slot.kind == "momentum":
            slot.engine.bootstrap_status()

    if args.check:
        _print_dq_tiers()
        print("[CHECK] Portfólio validado. Nenhuma ordem enviada.")
        mt5.shutdown()
        return

    if not args.probe:
        print("[LIVE] 1a subida do dia? Use --probe para validar execucao antes do loop.")

    if args.probe:
        from portfolio.execution_probe import run_startup_probe

        run_startup_probe(force=False)

    engine_slots = _engine_slots(slots)
    portfolio_symbols: list[str] = []
    for slot in slots:
        portfolio_symbols.append(slot.pair.symbol)
        if slot.kind == "momentum":
            portfolio_symbols.extend(slot.engine.universe)
    portfolio_symbols = sorted(set(portfolio_symbols))
    weekend_enabled = getattr(portfolio, "FORCE_WEEKEND_LIQUIDATION", True)
    heartbeat_secs = 0 if args.no_heartbeat else int(getattr(portfolio, "HEARTBEAT_SECONDS", 60))
    guard = default_guard()
    cycle = 0
    last_heartbeat = time.monotonic()

    if heartbeat_secs > 0:
        now0 = server_now(mt5, portfolio_symbols)
        print_heartbeat(
            slots,
            now0,
            cycle=0,
            guard_active=guard.is_weekend_active,
            poll_seconds=portfolio.POLL_SECONDS,
        )

    try:
        while True:
            if not ensure_mt5_connected(quiet=True):
                time.sleep(portfolio.POLL_SECONDS)
                cycle += 1
                continue

            now = server_now(mt5, portfolio_symbols)
            guard_active = not guard.monitor(engine_slots, now, enabled=weekend_enabled)
            if guard_active:
                time.sleep(portfolio.POLL_SECONDS)
                cycle += 1
                if heartbeat_secs > 0 and (time.monotonic() - last_heartbeat) >= heartbeat_secs:
                    print_heartbeat(
                        slots,
                        now,
                        cycle=cycle,
                        guard_active=True,
                        poll_seconds=portfolio.POLL_SECONDS,
                    )
                    last_heartbeat = time.monotonic()
                continue

            for slot in slots:
                slot.engine.tick()
            time.sleep(portfolio.POLL_SECONDS)
            cycle += 1

            if heartbeat_secs > 0 and (time.monotonic() - last_heartbeat) >= heartbeat_secs:
                print_heartbeat(
                    slots,
                    now,
                    cycle=cycle,
                    guard_active=False,
                    poll_seconds=portfolio.POLL_SECONDS,
                )
                last_heartbeat = time.monotonic()
    except KeyboardInterrupt:
        print(f"\n[{datetime.now(timezone.utc).strftime('%H:%M:%S')} UTC] Encerrando...")
    finally:
        try:
            from portfolio.forward_journal import sync_journal

            sync_journal(30)
            print("[JOURNAL] Forward sync -> Reports/forward_journal.csv")
        except Exception as exc:
            print(f"[JOURNAL] Sync ignorado: {exc}")
        mt5.shutdown()


if __name__ == "__main__":
    main()
