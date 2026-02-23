"""
bot/middleware/concurrency_lock.py

Per-chat concurrency lock using the shared LockRegistry.
Position: MiddlewarePosition.CONCURRENCY_LOCK (6)

Must run at position 6, BEFORE TransactionMiddleware (7), so that
the lock is always held before any transaction opens. This coupling
is enforced by MiddlewareRegistry's mandatory position validation.
"""

from __future__ import annotations

import logging

from bot.middleware.base import BaseMiddleware, NextFunc
from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse
from bot.middleware.errors import BotError
from bot.middleware.lock_registry import LockRegistry, LockTimeoutError

logger = logging.getLogger(__name__)


class ConcurrencyLockMiddleware(BaseMiddleware):
    """
    Acquires a per-chat lock from the shared LockRegistry before allowing
    the pipeline to proceed. Guarantees serialised access to game state
    per chat, and that the lock is always held before the transaction opens.

    Raises LockTimeoutError (wrapped as BotError) if the lock cannot be
    acquired within the configured timeout.
    """

    def __init__(self, lock_registry: LockRegistry):
        self._registry = lock_registry

    async def process(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        # Use chat_id if available, fall back to user_id for private updates
        lock_key = request.chat_id or request.user_id or 0

        try:
            async with self._registry.acquire(lock_key):
                logger.debug("Lock acquired for key=%s", lock_key)
                await call_next()
        except LockTimeoutError as exc:
            logger.error("Lock timeout for key=%s: %s", lock_key, exc)
            raise BotError(
                str(exc),
                user_facing="⏳ The bot is busy processing another action for this chat. Please try again.",
            ) from exc