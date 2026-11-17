from ha_trend_bot import config
from ha_trend_bot.helpers import (
    calc_volume_from_percent_sl,
    count_bot_positions,
    ensure_symbol,
    pos_exists,
    send_market_deal,
)
from ha_trend_bot.profiles import apply as apply_profile
from ha_trend_bot.strategy import HATrendStrategy, Signal


class HATrendEngine:
    def __init__(self, terminal, symbols=None, pair=None, profile=None):
        self.terminal = terminal
        self.pair = pair
        self.profile = profile
        self.magic = pair.magic_number if pair else config.MAGIC_NUMBER
        self.risk_percent = pair.risk_percent if pair else config.RISK_PERCENT
        self.symbols = symbols or ([pair.symbol] if pair else list(config.SYMBOLS))
        self.strategy = HATrendStrategy(terminal)

    def tick(self) -> None:
        if self.profile is not None:
            apply_profile(self.profile)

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

    def status_line(self) -> str:
        symbol = self.symbols[0] if self.symbols else "?"
        scan = self.strategy.last_scan(symbol)
        sl = float(getattr(config, "PERCENT_SL", 0))
        tp = float(getattr(config, "PERCENT_TP", 0))
        tf = config.BACKTEST_RANGE.get("timeframe", "D1")
        ema = ""
        if getattr(config, "USE_MACRO_TREND_FILTER", False):
            span = int(getattr(config, "MACRO_TREND_EMA_SPAN", 200))
            ema = f" ema{span}=on"
        return f"{tf} scan={scan}{ema} sl={sl:.1f}% tp={tp:.1f}%"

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
            kind="ha_trend",
            magic=self.magic,
            symbol=signal.symbol,
            side=signal.direction,
            entry=signal.entry,
            sl=signal.sl,
            tp=signal.tp,
            timeframe=config.TIMEFRAME,
            timeframe_label="D1",
        ):
            return

        volume = calc_volume_from_percent_sl(
            self.terminal, signal.symbol, signal.entry, self.risk_percent
        )
        slippage = self.pair.slippage if self.pair else config.SLIPPAGE
        ok, detail = send_market_deal(
            self.terminal,
            magic=self.magic,
            direction=signal.direction,
            volume=volume,
            symbol=signal.symbol,
            price=signal.entry,
            sl=signal.sl,
            tp=signal.tp,
            comment=signal.comment,
            slippage=slippage,
        )

        if ok:
            print(
                f"[TRADE] magic={self.magic} {signal.direction.upper()} {signal.symbol} "
                f"vol={volume} sl={signal.sl:.5f} tp={signal.tp:.5f} "
                f"({signal.ha_color} sem pavio)"
            )
        else:
            print(f"[ERRO] magic={self.magic} {signal.symbol}: {detail}")
