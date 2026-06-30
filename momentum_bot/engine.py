"""Motor live Momentum — rebalance trimestral equal-weight via Python (magic 90017)."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from strategytester5.trade_classes.Trade import CTrade

from mt5_connect import server_now
from momentum_bot import config
from momentum_bot.helpers import (
    account_equity,
    bot_positions,
    calc_equal_weight_volume,
    count_bot_positions,
    ensure_symbol,
    position_volume,
)
from momentum_bot.live_rank import compute_top_picks
from momentum_bot.profiles import apply as apply_profile
from momentum_bot.rebalance import suggested_rebalance


class MomentumEngine:
    def __init__(self, terminal, *, pair, profile, universe: list[str] | None = None):
        self.terminal = terminal
        self.pair = pair
        self.profile = profile
        self.magic = pair.magic_number
        self.universe = list(universe or getattr(profile, "SYMBOLS", []))
        self.top_n = int(getattr(profile, "TOP_N", config.TOP_N))
        self.holding_months = int(getattr(profile, "HOLDING_MONTHS", config.HOLDING_MONTHS))
        self.comment_prefix = str(getattr(profile, "COMMENT_PREFIX", "MOMENTUM"))
        self.state_path: Path = getattr(profile, "DATA_DIR", config.DATA_DIR) / "live_state.json"
        self.trades: dict[str, CTrade] = {}
        self._last_check_day: date | None = None
        self._rank_cache_day: date | None = None
        self._rank_cache: tuple[list[str], pd.Timestamp] | None = None
        print(
            f"[MOMENTUM INIT] {pair.label} | magic={self.magic} | "
            f"universo={len(self.universe)} | top={self.top_n} | holding={self.holding_months}m"
        )

    def _trade(self, symbol: str) -> CTrade:
        if symbol not in self.trades:
            self.trades[symbol] = CTrade(
                magic_number=self.magic,
                deviation_points=self.pair.slippage,
                filling_type_symbol=symbol,
                terminal=self.terminal,
            )
        return self.trades[symbol]

    def _load_state(self) -> dict:
        if not self.state_path.is_file():
            return {}
        try:
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _save_state(self, state: dict) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def _months_since(self, iso_date: str, today: date) -> int:
        last = pd.Timestamp(iso_date)
        return (today.year - last.year) * 12 + (today.month - last.month)

    def _current_picks(self, today: date) -> tuple[list[str], pd.Timestamp]:
        if self._rank_cache_day == today and self._rank_cache is not None:
            return self._rank_cache
        picks, signal_date = compute_top_picks(self.terminal, self.universe)
        self._rank_cache_day = today
        self._rank_cache = (picks, signal_date)
        return picks, signal_date

    def _should_rebalance(self, now: datetime, picks: list[str], signal_date: pd.Timestamp) -> bool:
        _ = picks
        today = now.date()
        rebalance_date, _ = suggested_rebalance(signal_date, self.holding_months)
        if today < pd.Timestamp(rebalance_date).date():
            return False

        state = self._load_state()
        if state.get("last_rebalance_date") == today.isoformat():
            return False

        last_rb = state.get("last_rebalance_date")
        if not last_rb:
            return True

        return self._months_since(last_rb, today) >= self.holding_months

    def _set_symbol_volume(self, symbol: str, target_vol: float, *, buy_comment: str) -> None:
        info = self.terminal.symbol_info(symbol)
        vol_min = max(info.volume_min, getattr(config, "MIN_LOT", 0.01)) if info else 0.01
        vol_step = info.volume_step if info else 0.01
        current_vol = position_volume(self.terminal, symbol, self.magic)

        if abs(target_vol - current_vol) < vol_step:
            return

        trade = self._trade(symbol)
        for pos in [p for p in bot_positions(self.terminal, self.magic) if p.symbol == symbol]:
            trade.position_close(pos.ticket)

        if target_vol < vol_min:
            return

        if trade.buy(volume=target_vol, symbol=symbol, comment=buy_comment):
            print(
                f"[momentum] BUY {symbol} vol={target_vol:.2f} "
                f"(antes {current_vol:.2f}) magic={self.magic}"
            )
        else:
            print(f"[momentum] ERRO BUY {symbol}: {self.terminal.last_error()}")

    def _rebalance(self, targets: list[str], *, signal_date: pd.Timestamp, today: date) -> None:
        if not targets:
            print("[momentum] rebalance ignorado — top-N vazio")
            return

        equity = account_equity(self.terminal)
        if equity <= 0:
            print("[momentum] rebalance ignorado — equity indisponível")
            return

        weight_each = 1.0 / len(targets)
        target_notional = equity * weight_each
        buy_comment = f"{self.comment_prefix}|BUY|rebalance"

        for pos in bot_positions(self.terminal, self.magic):
            if pos.symbol not in targets:
                if self._trade(pos.symbol).position_close(pos.ticket):
                    print(
                        f"[momentum] SELL {pos.symbol} vol={pos.volume:.2f} "
                        f"(fora do top-{self.top_n})"
                    )
                else:
                    print(f"[momentum] ERRO fechar {pos.symbol}: {self.terminal.last_error()}")

        for symbol in targets:
            if not ensure_symbol(self.terminal, symbol):
                continue
            target_vol = calc_equal_weight_volume(self.terminal, symbol, target_notional)
            self._set_symbol_volume(symbol, target_vol, buy_comment=buy_comment)

        state = {
            "last_rebalance_date": today.isoformat(),
            "signal_month_end": signal_date.strftime("%Y-%m-%d"),
            "targets": targets,
            "equity_at_rebalance": round(equity, 2),
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        self._save_state(state)
        print(
            f"[momentum] rebalance {today} | {len(targets)} ativos @ {weight_each:.1%} | "
            f"pos={count_bot_positions(self.terminal, self.magic)}"
        )

    def tick(self) -> None:
        apply_profile(self.profile)

        now = server_now(self.terminal, [self.pair.symbol, *self.universe[:3]])
        today = now.date()
        if today.weekday() >= 5:
            return
        if self._last_check_day == today:
            return
        self._last_check_day = today

        try:
            picks, signal_date = self._current_picks(today)
        except Exception as exc:
            print(f"[momentum] ranking falhou: {exc}")
            return

        if not self._should_rebalance(now, picks, signal_date):
            return

        print(
            f"[momentum] rebalance devido | sinal={signal_date.date()} | "
            f"picks={', '.join(picks)}"
        )
        self._rebalance(picks, signal_date=signal_date, today=today)
