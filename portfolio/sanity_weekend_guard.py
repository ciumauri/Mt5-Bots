"""Sanity check dry-run do WeekendGuard — sem MT5, sem ordens reais.

  python3 portfolio/sanity_weekend_guard.py
  ./run.sh portfolio/sanity_weekend_guard.py
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from portfolio.session_guard import EngineSlot, WeekendGuard


@dataclass
class _MockBook:
    ticket: int
    magic: int


class _MockTerminal:
    def __init__(self, orders: list[_MockBook], positions: list[_MockBook]):
        self._orders = orders
        self._positions = positions
        self.deleted: list[int] = []
        self.closed: list[int] = []

    def orders_get(self, symbol=None):
        return list(self._orders)

    def positions_get(self, symbol=None):
        return list(self._positions)


def _mock_engines() -> list[EngineSlot]:
    terminal = _MockTerminal(
        orders=[
            _MockBook(ticket=101, magic=90002),
            _MockBook(ticket=102, magic=90004),
            _MockBook(ticket=999, magic=11111),
        ],
        positions=[
            _MockBook(ticket=201, magic=90003),
            _MockBook(ticket=202, magic=90005),
        ],
    )
    return [
        EngineSlot("didi/EURUSD", 90002, "EURUSD", 100, terminal),
        EngineSlot("didi/AUDUSD", 90003, "AUDUSD", 100, terminal),
        EngineSlot("breakout/GOLD", 90004, "GOLD", 100, terminal),
        EngineSlot("orb/US30Cash", 90005, "US30Cash", 100, terminal),
    ]


def _assert(name: str, condition: bool) -> None:
    status = "OK" if condition else "FAIL"
    print(f"  [{status}] {name}")
    if not condition:
        raise AssertionError(name)


def main() -> None:
    engines = _mock_engines()
    guard = WeekendGuard()
    mock_friday = datetime(2026, 6, 12, 21, 5, 0)

    print("=== SANITY WeekendGuard (dry_run=True) ===\n")
    print(f"Mock time (sexta 21:05 XM): {mock_friday}\n")

    run1 = guard.monitor(engines, mock_friday, dry_run=True)
    _assert("sexta 21:05 bloqueia engines (run=False)", run1 is False)
    _assert("is_weekend_active apos flatten", guard.is_weekend_active is True)

    run2 = guard.monitor(engines, datetime(2026, 6, 13, 10, 0, 0), dry_run=True)
    _assert("sabado bloqueia sem re-flatten", run2 is False)
    _assert("is_weekend_active sabado", guard.is_weekend_active is True)

    run3 = guard.monitor(engines, datetime(2026, 6, 14, 21, 0, 0), dry_run=True)
    _assert("domingo 21h bloqueia", run3 is False)

    run4 = guard.monitor(engines, datetime(2026, 6, 14, 22, 30, 0), dry_run=True)
    _assert("domingo 22:30 libera engines", run4 is True)
    _assert("guard reset domingo reopen", guard.is_weekend_active is False)

    run5 = guard.monitor(engines, datetime(2026, 6, 10, 15, 0, 0), dry_run=True)
    _assert("quarta opera normal", run5 is True)

    terminal = engines[0].terminal
    _assert("dry_run nao deletou ordens MT5", len(terminal.deleted) == 0)
    _assert("dry_run nao fechou posicoes MT5", len(terminal.closed) == 0)

    print("\n=== TODOS OS CHECKS PASSARAM ===")


if __name__ == "__main__":
    main()
