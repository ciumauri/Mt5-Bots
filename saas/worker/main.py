"""Entry point do worker de execução."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# Garante imports de backend/, execution/, worker/ e repo root (bots)
SAAS_ROOT = Path(__file__).resolve().parent.parent
if str(SAAS_ROOT) not in sys.path:
    sys.path.insert(0, str(SAAS_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

from worker.orchestrator import LivePortfolioOrchestrator


def main() -> None:
    orch = LivePortfolioOrchestrator()
    orch.run_forever()


if __name__ == "__main__":
    main()
