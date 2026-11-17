from strategytester5.trade_classes.Trade import CTrade

from breakout_bot import config
from breakout_bot.exit_manager import ExitManager
from breakout_bot.helpers import (
    calc_volume,
    count_bot_positions,
    ensure_symbol,
    pos_exists,
    send_market_deal,
)
from breakout_bot.profiles import apply as apply_profile
from breakout_bot.strategy import BreakoutStrategy, Signal


class BreakoutEngine:
    def __init__(self, terminal, symbols=None, pair=None, profile=None):
        self.terminal = terminal
        self.pair = pair
        self.profile = profile
        self.magic = pair.magic_number if pair else config.MAGIC_NUMBER
        self.risk_percent = pair.risk_percent if pair else config.RISK_PERCENT
        self.symbols = symbols or ([pair.symbol] if pair else [])
        self.strategy = BreakoutStrategy(terminal)
        self.exit_manager = ExitManager(terminal, magic_number=self.magic)
        self.trades: dict[str, CTrade] = {}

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
        if self.profile is not None:
            apply_profile(self.profile)

        if getattr(config, "USE_EXIT_MANAGER", False):
            # Precisa existir CTrade por símbolo — senão ExitManager pula o SL
            for symbol in self.symbols:
                self._trade(symbol)
            self.exit_manager.manage(self.trades)

        max_pos = self.pair.max_positions if self.pair else config.MAX_TOTAL_POSITIONS
        if count_bot_positions(self.terminal, self.magic) >= max_pos:
            return

        for symbol in self.symbols:
            if not ensure_symbol(self.terminal, symbol):
                continue

            signal = self.strategy.analyze(symbol)
            if signal is None:
                continue

            self._execute(signal)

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
            kind="breakout",
            magic=self.magic,
            symbol=signal.symbol,
            side=signal.direction,
            entry=signal.entry,
            sl=signal.sl,
            tp=signal.tp,
            timeframe=config.TIMEFRAME,
            timeframe_label="H1",
        ):
            return

        sl_dist = abs(signal.entry - signal.sl)
        volume = calc_volume(self.terminal, signal.symbol, sl_dist, self.risk_percent)
        tick = self.terminal.symbol_info_tick(signal.symbol)
        if tick is None:
            print(f"[ERRO] magic={self.magic} {signal.symbol}: sem quote")
            return

        price = float(tick.ask if signal.direction == "buy" else tick.bid)
        slippage = self.pair.slippage if self.pair else config.SLIPPAGE
        ok, detail = send_market_deal(
            self.terminal,
            magic=self.magic,
            direction=signal.direction,
            volume=volume,
            symbol=signal.symbol,
            price=price,
            sl=signal.sl,
            tp=signal.tp,
            comment=signal.comment,
            slippage=slippage,
        )

        if ok:
            print(
                f"[TRADE] magic={self.magic} {signal.direction.upper()} {signal.symbol} "
                f"vol={volume} sl={signal.sl:.5f} tp={signal.tp:.5f}"
            )
        else:
            print(f"[ERRO] magic={self.magic} {signal.symbol}: {detail}")
