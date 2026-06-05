from strategytester5.trade_classes.Trade import CTrade

from didi_bot import config
from didi_bot.exit_manager import ExitManager
from didi_bot.helpers import calc_volume, count_bot_positions, ensure_symbol, pos_exists, risk_money_for_trade
from didi_bot.strategy import DidiAgulhadaStrategy, Signal


class DidiBotEngine:
    def __init__(self, terminal, symbols=None):
        self.terminal = terminal
        self.symbols = symbols or config.SYMBOLS
        self.strategy = DidiAgulhadaStrategy(terminal)
        self.exit_manager = ExitManager(terminal)
        self.trades: dict[str, CTrade] = {}

    def _trade(self, symbol: str) -> CTrade:
        if symbol not in self.trades:
            self.trades[symbol] = CTrade(
                magic_number=config.MAGIC_NUMBER,
                deviation_points=config.SLIPPAGE,
                filling_type_symbol=symbol,
                terminal=self.terminal,
            )
        return self.trades[symbol]

    def tick(self) -> None:
        self.exit_manager.manage(self.trades)

        if count_bot_positions(self.terminal, config.MAGIC_NUMBER) >= config.MAX_TOTAL_POSITIONS:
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

        if pos_exists(self.terminal, signal.symbol, config.MAGIC_NUMBER, pos_type):
            return

        sl_dist = abs(signal.entry - signal.sl)
        volume = calc_volume(self.terminal, signal.symbol, sl_dist)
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
            risk = risk_money_for_trade(self.terminal, signal.symbol, sl_dist)
            print(
                f"[TRADE] {signal.direction.upper()} {signal.symbol} "
                f"vol={volume} sl={signal.sl:.5f} tp={signal.tp:.5f} "
                f"risco~${risk:.2f}"
            )
        else:
            print(f"[ERRO] {signal.symbol}: {self.terminal.last_error()}")
