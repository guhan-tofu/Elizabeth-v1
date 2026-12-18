"""Deletes chats and traces older than `retention_days`, and expired cache
entries. Runs once at startup and then daily, or (serverless) when the daily
cron calls /cron/retention. Keeping user messages forever is
a liability, not an asset: the evals use the golden set, not old chats."""
import asyncio
import logging
import time

log = logging.getLogger(__name__)


async def purge_once(pipeline, retention_days: int, accounts=None, guards=None) -> dict:
    counts = {}
    if retention_days > 0:
        cutoff = time.time() - retention_days * 86400
        counts["turns"] = await pipeline.sessions.delete_before(cutoff)
        if pipeline.traces is not None:
            counts["traces"] = await pipeline.traces.delete_before(cutoff)
        if getattr(pipeline, "feedback", None) is not None:
            counts["feedback"] = await pipeline.feedback.delete_before(cutoff)
    if accounts is not None:
        counts["expired_logins"] = await accounts.purge_expired()
    if guards is not None:
        counts["rate_hits"] = await guards.purge_rate_hits()
    cache = getattr(pipeline.anilist, "cache", None)
    if cache is not None:
        counts["cache"] = await cache.purge_expired()
    return counts


async def run_daily(pipeline, retention_days: int, accounts=None, guards=None) -> None:
    while True:
        try:
            counts = await purge_once(pipeline, retention_days, accounts, guards)
            log.info("retention: deleted %s", counts)
        except Exception:  # noqa: BLE001 - never take the server down over cleanup
            log.exception("retention run failed")
        await asyncio.sleep(86400)
