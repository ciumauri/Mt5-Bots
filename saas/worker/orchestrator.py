"""LivePortfolioOrchestrator — loop dinâmico multi-conta."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from backend.config import get_settings
from backend.db import get_supabase_admin
from backend.services.catalog import get_plano, subscription_is_active
from execution.metaapi_terminal import MetaApiTerminal
from worker.governance import enforce_subscription_gates
from worker.sync_trades import sync_trades_for_account

logger = logging.getLogger(__name__)

PILOT_BOTS = {"breakout_gold"}


class LivePortfolioOrchestrator:
    def __init__(self, *, dry_run: bool | None = None):
        settings = get_settings()
        self.dry_run = settings.worker_dry_run if dry_run is None else dry_run
        self.poll_seconds = settings.worker_poll_seconds
        self.metaapi_token = settings.metaapi_token
        self._db = get_supabase_admin()

    def fetch_active_accounts(self) -> list[dict]:
        res = (
            self._db.table("contas_mt5")
            .select("*")
            .eq("is_active", True)
            .execute()
        )
        accounts = []
        for row in res.data or []:
            prof = (
                self._db.table("profiles")
                .select("*")
                .eq("id", row["user_id"])
                .maybe_single()
                .execute()
            )
            profile = prof.data or {}
            if subscription_is_active(profile):
                row["_profile"] = profile
                accounts.append(row)
            elif profile.get("status_assinatura") == "atrasado":
                logger.warning("Conta %s — assinatura atrasada, ignorando", row.get("num_conta"))
        return accounts

    def fetch_configs(self, conta_id: str) -> list[dict]:
        res = (
            self._db.table("config_portfolio")
            .select("*")
            .eq("conta_id", conta_id)
            .eq("is_enabled", True)
            .execute()
        )
        return res.data or []

    def fetch_catalog(self) -> dict[str, dict]:
        res = self._db.table("bot_catalog").select("*").eq("is_active", True).execute()
        return {r["slug"]: r for r in (res.data or [])}

    def process_account(self, account: dict, catalog: dict[str, dict]) -> None:
        if not account.get("metaapi_account_id"):
            logger.warning("Conta %s sem metaapi_account_id", account.get("id"))
            return

        if not self.metaapi_token:
            logger.error("METAAPI_TOKEN não configurado")
            return

        terminal = MetaApiTerminal(
            account["metaapi_account_id"],
            self.metaapi_token,
            region=account.get("metaapi_region") or "new-york",
        )

        profile = account.get("_profile") or {}
        plano = get_plano(profile.get("plano_id") or "basic")
        plano_max = float(plano["risco_max_pct"]) if plano else 1.0

        configs = self.fetch_configs(account["id"])
        from worker.slot_factory import build_slots_for_account

        slots = build_slots_for_account(
            terminal,
            account,
            configs,
            catalog,
            plano_max,
            dry_run=self.dry_run,
        )

        if not slots:
            return

        magic_map = {s.magic: s.bot_slug for s in slots}
        mode = "DRY-RUN" if self.dry_run else "LIVE"
        logger.info(
            "[%s] Conta %s — %d slot(s): %s",
            mode,
            account.get("num_conta"),
            len(slots),
            [s.bot_slug for s in slots],
        )

        for slot in slots:
            if self.dry_run and slot.bot_slug not in PILOT_BOTS:
                continue
            try:
                slot.engine.tick()
            except Exception as exc:
                logger.exception("Erro tick %s: %s", slot.bot_slug, exc)

        try:
            n = sync_trades_for_account(account, terminal, magic_to_slug=magic_map)
            if n:
                logger.info("Sync %d trade(s) para conta %s", n, account.get("num_conta"))
        except Exception as exc:
            logger.warning("Sync trades falhou: %s", exc)

        terminal.shutdown()

    def run_cycle(self) -> None:
        enforce_subscription_gates()
        catalog = self.fetch_catalog()
        accounts = self.fetch_active_accounts()
        if not accounts:
            logger.debug("Nenhuma conta ativa")
            return
        for account in accounts:
            try:
                self.process_account(account, catalog)
            except Exception as exc:
                logger.exception("Erro conta %s: %s", account.get("id"), exc)

    def run_forever(self) -> None:
        logger.info(
            "Orchestrator iniciado — poll=%ds dry_run=%s",
            self.poll_seconds,
            self.dry_run,
        )
        while True:
            try:
                self.run_cycle()
            except Exception as exc:
                logger.exception("Ciclo falhou: %s", exc)
            time.sleep(self.poll_seconds)
