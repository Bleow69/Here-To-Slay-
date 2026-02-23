"""
bot/middleware/transaction.py

Wraps the handler in a DB transaction via the injected transaction_service.
Position: MiddlewarePosition.TRANSACTION (7) — innermost middleware.

Transaction + locking coupling
-------------------------------
TransactionMiddleware is always innermost (position 7).
ConcurrencyLockMiddleware is always position 6.
The MiddlewareRegistry enforces both positions exist, guaranteeing the lock
is ALWAYS acquired before the transaction opens. This prevents the race
condition window that would exist if these were ever reordered.

Layer rule
----------
TransactionMiddleware belongs at the boundary of the Interface and
Infrastructure layers. It does not open connections itself — it delegates
entirely to the injected transaction_service, which lives in persistence/.
This keeps the Interface Layer free of Infrastructure concerns.
"""

from __future__ import annotations

import logging

from bot.middleware.base import BaseMiddleware, NextFunc
from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse

logger = logging.getLogger(__name__)


class TransactionMiddleware(BaseMiddleware):
    """
    Opens a transaction before the handler runs and commits on success.
    On any exception the transaction_service is expected to roll back
    within its own __aexit__.
    """

    def __init__(self, transaction_service):
        """
        Args:
            transaction_service: Must implement async context manager:
                async with transaction_service.begin(): ...
        """
        self._tx = transaction_service

    async def process(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        async with self._tx.begin():
            logger.debug("Transaction opened for update_id=%s", request.update_id)
            await call_next()
            logger.debug("Transaction committed for update_id=%s", request.update_id)