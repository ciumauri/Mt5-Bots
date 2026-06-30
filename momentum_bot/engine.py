"""Motor live Momentum — rebalance trimestral equal-weight via Python (magic 90017)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from strategytester5.trade_classes.Trade import CTrade

from mt5_connect import broker_now, broker_today
from momentum_bot import config
from momentum_bot.helpers import (
    account_equity,
    bot_positions,
    calc_equal_weight_volume,
    count_bot_positions,
    ensure_symbol,
    is_symbol_tradeable,
    market_ask,
    position_volume,
    send_market_buy,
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
        self._last_watch_day: date | None = None
        self._rebalance_retry_after: datetime | None = None
        self._rank_cache_day: date | None = None
        self._rank_cache: tuple[list[str], pd.Timestamp] | None = None
        print(
            f"[MOMENTUM INIT] {pair.label} | magic={self.magic} | "
            f"universo={len(self.universe)} | top={self.top_n} | holding={self.holding_months}m"
        )

    def _picks_from_disk(self) -> tuple[list[str], pd.Timestamp] | None:
        """Cache lab (.pkl ou JSON) — evita scan MT5 no heartbeat."""
        pkl_path = Path(getattr(self.profile, "PKL_TOP_ETFS", config.PKL_TOP_ETFS))
        if pkl_path.is_file():
            top = pd.read_pickle(pkl_path)
            if not top.empty:
                signal_date = pd.Timestamp(top.index[-1])
                picks = list(top.iloc[-1])
                if picks:
                    return picks[: self.top_n], signal_date

        reports = Path(getattr(self.profile, "REPORTS_DIR", config.REPORTS_DIR))
        matches = sorted(reports.glob("momentum_mt5_signal_*.json"))
        if matches:
            try:
                data = json.loads(matches[-1].read_text(encoding="utf-8"))
                picks = [
                    x["symbol"] if isinstance(x, dict) else str(x)
                    for x in data.get("comprar", [])
                ]
                raw_date = data.get("signal_month_end")
                if picks and raw_date:
                    return picks[: self.top_n], pd.Timestamp(raw_date)
            except (json.JSONDecodeError, OSError, TypeError, ValueError):
                pass
        return None

    def bootstrap_status(self) -> None:
        """Preenche live_state a partir de cache lab (sem scan MT5)."""
        apply_profile(self.profile)
        cached = self._picks_from_disk()
        if cached is None:
            print(
                "[momentum] sem cache lab — rode ./run_momentum_mt5.sh antes ou aguarde "
                "o scan diario (~5-15 min na 1a vez)"
            )
            return

        picks, signal_date = cached
        symbols = [self.pair.symbol, *self.universe[:3]]
        now = broker_now(self.terminal, symbols)
        rebalance_date, rebalance_note = suggested_rebalance(signal_date, self.holding_months)
        self._save_watch_state(
            picks=picks,
            signal_date=signal_date,
            rebalance_date=rebalance_date,
            rebalance_note=rebalance_note,
            today=now.date(),
        )
        print(
            f"[momentum] bootstrap cache | top-{len(picks)} | "
            f"sinal={signal_date.date()} | prox_rb={rebalance_date}"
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

    def _save_watch_state(
        self,
        *,
        picks: list[str],
        signal_date: pd.Timestamp,
        rebalance_date: str,
        rebalance_note: str,
        today: date,
    ) -> None:
        state = self._load_state()
        state.update(
            {
                "watch_date": today.isoformat(),
                "signal_month_end": signal_date.strftime("%Y-%m-%d"),
                "suggested_rebalance": rebalance_date,
                "rebalance_note": rebalance_note,
                "watch_targets": picks,
                "updated_at": datetime.utcnow().isoformat() + "Z",
            }
        )
        self._save_state(state)

    def status_line(self) -> str:
        """Resumo para heartbeat (sem novo fetch MT5)."""
        state = self._load_state()
        targets = state.get("targets") or state.get("watch_targets") or []
        last_rb = state.get("last_rebalance_date") or "nunca"
        prox_rb = state.get("suggested_rebalance") or "—"
        if last_rb == "nunca" and targets:
            return f"top-{len(targets)} prox_rb={prox_rb} ultimo_rb=nunca"
        if targets:
            return f"top-{len(targets)} ultimo_rb={last_rb} prox_rb={prox_rb}"
        return f"aguardando_scan prox_rb={prox_rb} ultimo_rb={last_rb}"

    def _months_since(self, iso_date: str, today: date) -> int:
        last = pd.Timestamp(iso_date)
        return (today.year - last.year) * 12 + (today.month - last.month)

    def _current_picks(self, today: date, *, force_mt5: bool = False) -> tuple[list[str], pd.Timestamp]:
        if self._rank_cache_day == today and self._rank_cache is not None:
            return self._rank_cache

        if not force_mt5:
            cached = self._picks_from_disk()
            if cached is not None:
                self._rank_cache_day = today
                self._rank_cache = cached
                print(f"[momentum] ranking via cache lab ({cached[1].date()})")
                return cached

        print(
            f"[momentum] scan MT5 em {len(self.universe)} simbolos "
            f"(1a vez ou rebalance — pode demorar varios minutos)..."
        )
        picks, signal_date = compute_top_picks(self.terminal, self.universe)
        self._rank_cache_day = today
        self._rank_cache = (picks, signal_date)
        return picks, signal_date

    def _should_rebalance(
        self, today: date, picks: list[str], signal_date: pd.Timestamp
    ) -> bool:
        _ = picks
        rebalance_date, _ = suggested_rebalance(signal_date, self.holding_months)
        rebalance_d = pd.Timestamp(rebalance_date).date()
        if today < rebalance_d:
            return False

        state = self._load_state()
        if state.get("last_rebalance_date") == today.isoformat():
            return False

        last_rb = state.get("last_rebalance_date")
        if not last_rb:
            return True

        return self._months_since(last_rb, today) >= self.holding_months

    def _heal_stale_rebalance_state(self) -> None:
        state = self._load_state()
        if not state.get("last_rebalance_date"):
            return
        if count_bot_positions(self.terminal, self.magic) > 0:
            return
        state.pop("last_rebalance_date", None)
        state.pop("targets", None)
        self._save_state(state)
        print("[momentum] rebalance anterior sem posicoes — estado limpo para nova tentativa")

    def _tradeable_targets(self, targets: list[str]) -> list[str]:
        return [s for s in targets if is_symbol_tradeable(self.terminal, s)]

    def _set_symbol_volume(self, symbol: str, target_vol: float, *, buy_comment: str) -> bool:
        info = self.terminal.symbol_info(symbol)
        vol_min = max(info.volume_min, getattr(config, "MIN_LOT", 0.01)) if info else 0.01
        vol_step = info.volume_step if info else 0.01
        current_vol = position_volume(self.terminal, symbol, self.magic)

        if abs(target_vol - current_vol) < vol_step:
            return True

        for pos in [p for p in bot_positions(self.terminal, self.magic) if p.symbol == symbol]:
            self._trade(symbol).position_close(pos.ticket)

        if target_vol < vol_min:
            return True

        price = market_ask(self.terminal, symbol)
        if price is None:
            print(f"[momentum] ERRO BUY {symbol}: sem tick/ask")
            return False

        ok, reason = send_market_buy(
            self.terminal,
            magic=self.magic,
            symbol=symbol,
            volume=target_vol,
            price=price,
            comment=buy_comment,
            slippage=self.pair.slippage,
        )
        if ok:
            print(
                f"[momentum] BUY {symbol} vol={target_vol:.2f} @ {price:.5f} "
                f"(antes {current_vol:.2f}) magic={self.magic}"
            )
            return True

        print(f"[momentum] ERRO BUY {symbol}: {reason} vol={target_vol:.2f}")
        return False

    def _rebalance(self, targets: list[str], *, signal_date: pd.Timestamp, today: date) -> bool:
        if not targets:
            print("[momentum] rebalance ignorado — top-N vazio")
            return False

        equity = account_equity(self.terminal)
        if equity <= 0:
            print("[momentum] rebalance ignorado — equity indisponível")
            return False

        tradeable = self._tradeable_targets(targets)
        if not tradeable:
            print(
                "[momentum] rebalance adiado — mercado fechado nos alvos "
                f"({', '.join(targets[:4])}...). Nova tentativa em 30 min."
            )
            return False

        weight_each = 1.0 / len(targets)
        target_notional = equity * weight_each
        buy_comment = f"{self.comment_prefix}|BUY|rebalance"
        opened = 0

        for pos in bot_positions(self.terminal, self.magic):
            if pos.symbol not in targets:
                if self._trade(pos.symbol).position_close(pos.ticket):
                    print(
                        f"[momentum] SELL {pos.symbol} vol={pos.volume:.2f} "
                        f"(fora do top-{self.top_n})"
                    )
                else:
                    print(f"[momentum] ERRO fechar {pos.symbol}")

        for symbol in targets:
            if symbol not in tradeable:
                continue
            if not ensure_symbol(self.terminal, symbol):
                continue
            try:
                target_vol = calc_equal_weight_volume(self.terminal, symbol, target_notional)
                if self._set_symbol_volume(symbol, target_vol, buy_comment=buy_comment):
                    opened += 1
            except Exception as exc:
                print(f"[momentum] ERRO rebalance {symbol}: {exc}")

        pos_n = count_bot_positions(self.terminal, self.magic)
        if pos_n == 0:
            state = self._load_state()
            state.pop("last_rebalance_date", None)
            state.pop("targets", None)
            self._save_state(state)
            print(f"[momentum] rebalance falhou — 0 posicoes (tentativas ok={opened})")
            return False

        state = self._load_state()
        state.update(
            {
                "last_rebalance_date": today.isoformat(),
                "signal_month_end": signal_date.strftime("%Y-%m-%d"),
                "targets": targets,
                "watch_targets": targets,
                "equity_at_rebalance": round(equity, 2),
                "updated_at": datetime.utcnow().isoformat() + "Z",
            }
        )
        self._save_state(state)
        print(
            f"[momentum] rebalance {today} | {len(targets)} alvos @ {weight_each:.1%} | "
            f"pos={pos_n}"
        )
        return True

    def tick(self) -> None:
        apply_profile(self.profile)
        self._heal_stale_rebalance_state()

        symbols = [self.pair.symbol, *self.universe[:3]]
        now = broker_now(self.terminal, symbols)
        today = broker_today(self.terminal, symbols)
        if today.weekday() >= 5:
            return

        picks: list[str] = []
        signal_date = pd.Timestamp.utcnow()

        if self._last_watch_day != today:
            self._last_watch_day = today
            try:
                picks, signal_date = self._current_picks(
                    today, force_mt5=self._picks_from_disk() is None
                )
            except Exception as exc:
                print(f"[momentum] ranking falhou: {exc}")
                return

            rebalance_date, rebalance_note = suggested_rebalance(signal_date, self.holding_months)
            self._save_watch_state(
                picks=picks,
                signal_date=signal_date,
                rebalance_date=rebalance_date,
                rebalance_note=rebalance_note,
                today=today,
            )
        else:
            state = self._load_state()
            picks = list(state.get("watch_targets") or state.get("targets") or [])
            raw_signal = state.get("signal_month_end")
            if raw_signal:
                signal_date = pd.Timestamp(raw_signal)
            if not picks:
                return

        rebalance_date, _ = suggested_rebalance(signal_date, self.holding_months)

        if not self._should_rebalance(today, picks, signal_date):
            return

        if self._rebalance_retry_after and now < self._rebalance_retry_after:
            return

        print(
            f"[momentum] rebalance devido | hoje_xm={today} | sinal={signal_date.date()} | "
            f"picks={', '.join(picks)}"
        )
        if self._rebalance(picks, signal_date=signal_date, today=today):
            self._rebalance_retry_after = None
        else:
            self._rebalance_retry_after = now + timedelta(minutes=30)
