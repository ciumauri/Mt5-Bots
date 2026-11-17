from strategytester5.trade_classes.Trade import CTrade

from mt5_connect import server_now

from cycles_bot import config
from cycles_bot.exit_manager import ExitManager
from cycles_bot.helpers import calc_volume, count_bot_positions, ensure_symbol, pos_exists, points_to_price
from cycles_bot.strategy import CyclesStrategy, Signal


class CyclesEngine:
    def __init__(self, terminal, symbols=None, pair=None):
        self.terminal = terminal
        self.pair = pair
        self.magic = pair.magic_number if pair else config.MAGIC_NUMBER
        self.risk_percent = pair.risk_percent if pair else config.RISK_PERCENT
        self.symbols = symbols or ([pair.symbol] if pair else config.SYMBOLS)
        self.strategy = CyclesStrategy(terminal)
        self.exit_manager = ExitManager(terminal, magic_number=self.magic)
        self.trades: dict[str, CTrade] = {}
        self._had_position: dict[str, bool] = {}

    def _trade(self, symbol: str) -> CTrade:
        if symbol not in self.trades:
            slippage = self.pair.slippage if self.pair else config.SLIPPAGE
            self.trades[symbol] = CTrade(
                magic_number=self.magic,
                deviation_points=slippage,
                filling_type_symbol=symbol,
                terminal=self.terminal,
            )
        return self.trades[symbol]

    def tick(self) -> None:
        if getattr(config, "USE_EXIT_MANAGER", False):
            for symbol in self.symbols:
                self._trade(symbol)
            self.exit_manager.manage(self.trades)

        for symbol in self.symbols:
            if not ensure_symbol(self.terminal, symbol):
                continue

            now = server_now(self.terminal)
            session_date = now.date()
            self.strategy.reset_day_if_needed(symbol, session_date)
            self.strategy.sync_trades_today(symbol, self.magic, session_date)

            self._sync_position(symbol)

            if count_bot_positions(self.terminal, self.magic) >= config.MAX_TOTAL_POSITIONS:
                continue

            signal = self.strategy.analyze(symbol)
            if signal is None:
                continue
            self._execute(signal)

    def _sync_position(self, symbol: str) -> None:
        from datetime import datetime, timedelta, timezone

        has_pos = count_bot_positions(self.terminal, self.magic) > 0
        had = self._had_position.get(symbol, False)
        if had and not has_pos:
            now = datetime.now(timezone.utc)
            deals = self.terminal.history_deals_get(now - timedelta(hours=12), now)
            if deals:
                outs = [
                    d
                    for d in deals
                    if d.magic == self.magic and d.symbol == symbol and d.entry == 1
                ]
                if outs:
                    last = sorted(outs, key=lambda x: x.time)[-1]
                    if last.profit < 0:
                        self.strategy.arm_virada(symbol)
        self._had_position[symbol] = has_pos

    def _execute(self, signal: Signal) -> None:
        pos_type = (
            self.terminal.POSITION_TYPE_BUY
            if signal.direction == "buy"
            else self.terminal.POSITION_TYPE_SELL
        )
        if pos_exists(self.terminal, signal.symbol, self.magic, pos_type):
            return

        from portfolio.ai_gate import authorize_entry

        if not authorize_entry(
            self.terminal,
            kind="cycles",
            magic=self.magic,
            symbol=signal.symbol,
            side=signal.direction,
            entry=signal.entry,
            sl=signal.sl,
            tp=signal.tp,
            timeframe=config.TIMEFRAME,
            timeframe_label="M15",
        ):
            return

        sl_dist = abs(signal.entry - signal.sl)
        info = self.terminal.symbol_info(signal.symbol)
        min_sl_pts = float(getattr(config, "MIN_SL_POINTS", 0) or 0)
        if min_sl_pts > 0 and info is not None:
            min_dist = points_to_price(info, min_sl_pts)
            if sl_dist < min_dist:
                print(
                    f"[CYCLES] SL muito curto ({sl_dist:.2f} < {min_dist:.2f}) — trade pulado "
                    f"| {signal.comment}"
                )
                return

        volume = calc_volume(self.terminal, signal.symbol, sl_dist, self.risk_percent)
        trade = self._trade(signal.symbol)

        if signal.direction == "buy":
            ok = trade.buy(
                volume=volume,
                symbol=signal.symbol,
                price=signal.entry,
                sl=signal.sl,
                tp=signal.tp,
                comment=signal.comment,
            )
        else:
            ok = trade.sell(
                volume=volume,
                symbol=signal.symbol,
                price=signal.entry,
                sl=signal.sl,
                tp=signal.tp,
                comment=signal.comment,
            )

        if ok:
            day_n = self.strategy.register_entry(signal.symbol)
            print(
                f"[TRADE] magic={self.magic} {signal.direction.upper()} {signal.symbol} "
                f"vol={volume} sl={signal.sl:.2f} tp={signal.tp:.2f} | {signal.comment} "
                f"| day={day_n}/{config.MAX_TRADES_PER_DAY}"
            )
        else:
            print(f"[ERRO] magic={self.magic} {signal.symbol}: {self.terminal.last_error()}")
