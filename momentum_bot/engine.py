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
    atr_daily,
    bot_positions,
    calc_buy_stop_loss,
    calc_equal_weight_volume,
    count_bot_positions,
    ensure_symbol,
    is_symbol_tradeable,
    margin_budget_per_asset,
    market_ask,
    position_volume,
    send_market_buy,
)
from momentum_bot.live_rank import compute_top_picks
from momentum_bot.profiles import apply as apply_profile
from momentum_bot.rebalance import next_rebalance_after, suggested_rebalance
from momentum_bot.risk_manager import monitor_emergency_stops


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
        self._adopt_existing_book()

    def _held_symbols(self) -> set[str]:
        positions = bot_positions(self.terminal, self.magic)
        if not positions:
            return set()
        return {p.symbol for p in positions}

    def _targets_satisfied(self, targets: list[str]) -> bool:
        held = self._held_symbols()
        return bool(targets) and set(targets) <= held

    def _adopt_existing_book(self) -> None:
        """Sincroniza estado com posições 90017 já abertas no broker."""
        from mt5_connect import terminal_ready

        if not terminal_ready():
            return

        positions = bot_positions(self.terminal, self.magic)
        if positions is None:
            return
        if not positions:
            return

        oldest_ts = min(int(p.time) for p in positions)
        open_date = datetime.utcfromtimestamp(oldest_ts).date().isoformat()
        symbols = sorted(self._held_symbols())
        state = self._load_state()
        last_rb = state.get("last_rebalance_date")

        if not last_rb:
            state.update(
                {
                    "last_rebalance_date": open_date,
                    "targets": symbols,
                    "watch_targets": symbols,
                    "adopted_from_book": True,
                    "updated_at": datetime.utcnow().isoformat() + "Z",
                }
            )
            self._save_state(state)
            print(
                f"[momentum] book existente adotado | pos={len(positions)} | "
                f"ultimo_rb={open_date} | {', '.join(symbols)}"
            )
            return

        if open_date < last_rb:
            state.update(
                {
                    "last_rebalance_date": open_date,
                    "targets": symbols,
                    "watch_targets": symbols,
                    "healed_rb_date": last_rb,
                    "updated_at": datetime.utcnow().isoformat() + "Z",
                }
            )
            self._save_state(state)
            print(
                f"[momentum] ultimo_rb corrigido {last_rb} -> {open_date} "
                f"(abertura real das {len(positions)} pos)"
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
        held = state.get("targets") or []
        watch = state.get("watch_targets") or held
        last_rb = state.get("last_rebalance_date")

        if last_rb:
            prox_rb, prox_note = next_rebalance_after(last_rb, self.holding_months)
        else:
            raw_signal = state.get("signal_month_end")
            if raw_signal:
                prox_rb, prox_note = suggested_rebalance(
                    pd.Timestamp(raw_signal), self.holding_months
                )
            else:
                prox_rb, prox_note = "—", ""

        pos_n = count_bot_positions(self.terminal, self.magic)
        pos_txt = str(pos_n) if pos_n is not None else "?"

        risk_on = getattr(self.profile, "USE_EMERGENCY_STOP", config.USE_EMERGENCY_STOP)
        max_dd = getattr(
            self.profile,
            "MAX_DRAWDOWN_PER_POSITION_PERCENT",
            config.MAX_DRAWDOWN_PER_POSITION_PERCENT,
        )
        atr_on = getattr(self.profile, "USE_ATR_STOP", config.USE_ATR_STOP)
        atr_mult = float(getattr(self.profile, "ATR_SL_MULT", config.ATR_SL_MULT))
        risk_parts = []
        if atr_on:
            risk_parts.append(f"atr_sl={atr_mult:.0f}x")
        if risk_on:
            risk_parts.append(f"emerg=-{max_dd:.0f}%")
        risk_tag = f" | {' '.join(risk_parts)}" if risk_parts else ""

        carteira = f"pos={pos_txt}"
        if watch:
            carteira += f"/{len(watch)}"

        if not last_rb:
            return f"{carteira} prox_rb={prox_rb} ultimo_rb=nunca{risk_tag}"

        rb_part = f"ultimo_rb={last_rb} prox_rb={prox_rb}"
        if prox_note:
            rb_part += f" ({prox_note})"
        return f"{carteira} {rb_part}{risk_tag}"

    def _close_position(self, pos) -> bool:
        return bool(self._trade(pos.symbol).position_close(pos.ticket))

    def _monitor_emergency_stops(self) -> list[dict]:
        enabled = bool(getattr(self.profile, "USE_EMERGENCY_STOP", config.USE_EMERGENCY_STOP))
        max_dd = float(
            getattr(
                self.profile,
                "MAX_DRAWDOWN_PER_POSITION_PERCENT",
                config.MAX_DRAWDOWN_PER_POSITION_PERCENT,
            )
        )
        closed = monitor_emergency_stops(
            self.terminal,
            magic=self.magic,
            max_drawdown_pct=max_dd,
            enabled=enabled,
            close_fn=self._close_position,
            comment_prefix=self.comment_prefix,
        )
        if closed:
            state = self._load_state()
            history = list(state.get("emergency_closes") or [])
            history.extend(closed)
            state["emergency_closes"] = history[-50:]
            self._save_state(state)
        return closed

    def _atr_stop_params(self) -> tuple[bool, int, float]:
        enabled = bool(getattr(self.profile, "USE_ATR_STOP", config.USE_ATR_STOP))
        period = int(getattr(self.profile, "ATR_PERIOD", config.ATR_PERIOD))
        mult = float(getattr(self.profile, "ATR_SL_MULT", config.ATR_SL_MULT))
        return enabled, period, mult

    def _calc_entry_sl(self, symbol: str, entry_price: float) -> float | None:
        enabled, period, mult = self._atr_stop_params()
        if not enabled:
            return None
        return calc_buy_stop_loss(
            self.terminal,
            symbol,
            entry_price,
            atr_period=period,
            atr_mult=mult,
        )

    def _ensure_atr_stops_on_open_positions(self) -> None:
        """Aplica SL ATR em posições abertas que ainda não têm stop no broker."""
        enabled, period, mult = self._atr_stop_params()
        if not enabled:
            return

        state = self._load_state()
        patched = set(state.get("atr_sl_applied") or [])

        for pos in bot_positions(self.terminal, self.magic):
            ticket = int(pos.ticket)
            if ticket in patched:
                continue
            if float(pos.sl or 0) > 0:
                patched.add(ticket)
                continue

            sl = calc_buy_stop_loss(
                self.terminal,
                pos.symbol,
                float(pos.price_open),
                atr_period=period,
                atr_mult=mult,
            )
            if sl is None:
                print(f"[momentum][ATR] skip {pos.symbol} — sem ATR D1")
                continue

            atr = atr_daily(self.terminal, pos.symbol, period=period)
            if self._trade(pos.symbol).position_modify(ticket, sl, float(pos.tp)):
                patched.add(ticket)
                atr_txt = f"{atr:.4f}" if atr is not None else "?"
                print(
                    f"[momentum][ATR] SL aplicado {pos.symbol} ticket={ticket} "
                    f"open={float(pos.price_open):.5f} sl={sl:.5f} ({mult}x ATR={atr_txt})"
                )
            else:
                print(
                    f"[momentum][ATR] ERRO position_modify {pos.symbol} ticket={ticket} "
                    f"sl={sl:.5f}: {self.terminal.last_error()}"
                )

        if patched:
            state["atr_sl_applied"] = sorted(patched)[-200:]
            self._save_state(state)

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
        from mt5_connect import terminal_ready

        if not terminal_ready():
            return

        state = self._load_state()
        if not state.get("last_rebalance_date"):
            return

        pos_n = count_bot_positions(self.terminal, self.magic)
        if pos_n is None:
            return
        if pos_n > 0:
            return

        state.pop("last_rebalance_date", None)
        state.pop("targets", None)
        self._save_state(state)
        print("[momentum] rebalance anterior sem posicoes — estado limpo para nova tentativa")

    def _tradeable_targets(self, targets: list[str]) -> list[str]:
        return [s for s in targets if is_symbol_tradeable(self.terminal, s)]

    def _set_symbol_volume(
        self, symbol: str, target_vol: float, *, buy_comment: str, bar_ts: int
    ) -> bool:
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

        sl = self._calc_entry_sl(symbol, price)
        atr_on, _, _ = self._atr_stop_params()
        if atr_on and (sl is None or sl <= 0):
            print(
                f"[momentum] skip {symbol} — stop ATR indisponivel; "
                "nao abre sem SL na corretora"
            )
            return False

        from portfolio.advisor import accept_entry

        decision = accept_entry(
            self.magic,
            symbol=symbol,
            bar_ts=bar_ts,
        )
        if not decision.allow:
            print(f"[momentum] veto {symbol}: {decision.reason}")
            return False

        from portfolio.ai_gate import authorize_entry

        if not authorize_entry(
            self.terminal,
            kind="momentum",
            magic=self.magic,
            symbol=symbol,
            side="buy",
            entry=price,
            sl=sl or 0,
            tp=0,
            timeframe=getattr(self.terminal, "TIMEFRAME_D1", 16408),
            timeframe_label="D1",
            exit_plan="rebalance",
        ):
            return False

        ok, reason = send_market_buy(
            self.terminal,
            magic=self.magic,
            symbol=symbol,
            volume=target_vol,
            price=price,
            comment=buy_comment,
            slippage=self.pair.slippage,
            sl=sl,
        )
        if ok:
            sl_txt = f" sl={sl:.5f}" if sl else ""
            print(
                f"[momentum] BUY {symbol} vol={target_vol:.2f} @ {price:.5f}{sl_txt} "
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

        for pos in bot_positions(self.terminal, self.magic):
            if pos.symbol not in targets:
                if self._trade(pos.symbol).position_close(pos.ticket):
                    print(
                        f"[momentum] SELL {pos.symbol} vol={pos.volume:.2f} "
                        f"(fora do top-{self.top_n})"
                    )
                else:
                    print(f"[momentum] ERRO fechar {pos.symbol}")

        weight_each = 1.0 / len(targets)
        max_margin_pct = float(
            getattr(self.profile, "MAX_MARGIN_USAGE_PERCENT", config.MAX_MARGIN_USAGE_PERCENT)
        )
        snap, margin_budget_total, margin_per_symbol = margin_budget_per_asset(
            self.terminal,
            weight_each,
            max_margin_usage_percent=max_margin_pct,
        )
        if margin_budget_total <= 0:
            print("[momentum] rebalance ignorado — equity indisponível para sizing")
            return False

        print(
            f"[momentum] sizing equity={snap['equity']:.2f} saldo={snap['balance']:.2f} "
            f"margem_usada={snap['margin']:.2f} margem_livre={snap['margin_free']:.2f} "
            f"nivel={snap['margin_level']:.0f}% | "
            f"budget_total={margin_budget_total:.2f} ({max_margin_pct}% equity) "
            f"per_asset={margin_per_symbol:.2f} ({weight_each:.1%} x {len(targets)})"
        )
        buy_comment = f"{self.comment_prefix}|BUY|rebalance"
        opened = 0
        skipped_margin = 0

        for symbol in targets:
            if symbol not in tradeable:
                continue
            if not ensure_symbol(self.terminal, symbol):
                continue
            try:
                target_vol = calc_equal_weight_volume(
                    self.terminal, symbol, margin_per_symbol
                )
                if target_vol <= 0:
                    skipped_margin += 1
                    print(
                        f"[momentum] skip {symbol} — margem insuficiente para lote minimo "
                        f"(budget={margin_per_symbol:.2f})"
                    )
                    continue
                if self._set_symbol_volume(
                    symbol,
                    target_vol,
                    buy_comment=buy_comment,
                    bar_ts=int(today.toordinal()),
                ):
                    opened += 1
            except Exception as exc:
                print(f"[momentum] ERRO rebalance {symbol}: {exc}")

        pos_n = count_bot_positions(self.terminal, self.magic)
        if pos_n is None:
            print("[momentum] rebalance adiado — IPC/posicoes indisponivel")
            return False
        if pos_n == 0:
            state = self._load_state()
            state.pop("last_rebalance_date", None)
            state.pop("targets", None)
            self._save_state(state)
            print(f"[momentum] rebalance falhou — 0 posicoes (tentativas ok={opened})")
            return False

        if not self._targets_satisfied(targets):
            missing = sorted(set(targets) - self._held_symbols())
            print(
                f"[momentum] rebalance incompleto — pos={pos_n} faltam={missing} "
                f"(skips_margem={skipped_margin})"
            )
            return False

        if opened == 0 and skipped_margin > 0:
            print(
                f"[momentum] rebalance adiado — carteira ok mas sem margem para ajustar "
                f"(skips={skipped_margin})"
            )
            return False

        state = self._load_state()
        state.update(
            {
                "last_rebalance_date": today.isoformat(),
                "signal_month_end": signal_date.strftime("%Y-%m-%d"),
                "targets": targets,
                "watch_targets": targets,
                "equity_at_rebalance": round(equity, 2),
                "margin_free_at_rebalance": round(snap["margin_free"], 2),
                "margin_used_at_rebalance": round(snap["margin"], 2),
                "max_margin_usage_percent": max_margin_pct,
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
        from mt5_connect import ensure_mt5_connected, terminal_ready

        apply_profile(self.profile)
        if not terminal_ready() and not ensure_mt5_connected(quiet=True):
            return

        self._heal_stale_rebalance_state()
        self._adopt_existing_book()

        symbols = [self.pair.symbol, *self.universe[:3]]
        now = broker_now(self.terminal, symbols)
        today = broker_today(self.terminal, symbols)
        if today.weekday() >= 5:
            return

        pos_n = count_bot_positions(self.terminal, self.magic)
        if pos_n is None:
            return
        if pos_n > 0:
            self._ensure_atr_stops_on_open_positions()
            self._monitor_emergency_stops()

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
