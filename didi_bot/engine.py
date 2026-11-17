from strategytester5.trade_classes.Trade import CTrade

from didi_bot import config
from didi_bot.exit_manager import ExitManager
from didi_bot.helpers import calc_volume, count_bot_positions, ensure_symbol, pos_exists, risk_money_for_trade
from didi_bot.pair_config import PairConfig
from didi_bot.strategy import DidiAgulhadaStrategy, Signal


class DidiBotEngine:
    def __init__(self, terminal, symbols=None, pair: PairConfig | None = None):
        self.terminal = terminal
        self.pair = pair
        self.magic = pair.magic_number if pair else config.MAGIC_NUMBER
        self.risk_percent = pair.risk_percent if pair else config.RISK_PERCENT
        self.symbols = symbols or ( [pair.symbol] if pair else config.SYMBOLS )
        self.strategy = DidiAgulhadaStrategy(terminal)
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
            kind="didi",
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
            risk = risk_money_for_trade(self.terminal, signal.symbol, sl_dist, self.risk_percent)
            print(
                f"[TRADE] magic={self.magic} {signal.direction.upper()} {signal.symbol} "
                f"vol={volume} sl={signal.sl:.5f} tp={signal.tp:.5f} "
                f"risco~${risk:.2f}"
            )
        else:
            print(f"[ERRO] magic={self.magic} {signal.symbol}: {self.terminal.last_error()}")
