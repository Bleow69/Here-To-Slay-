"""
bot/middleware/event_logging.py

Logs every incoming update with user/chat metadata.
Position: MiddlewarePosition.EVENT_LOGGING (1)
"""

from __future__ import annotations

import logging

from bot.middleware.base import BaseMiddleware, NextFunc
from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse

logger = logging.getLogger(__name__)


class EventLoggingMiddleware(BaseMiddleware):
    """Logs every incoming update before any filtering or auth occurs."""

    async def process(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        logger.info(
            "UPDATE | user_id=%s username=%s chat_id=%s chat_type=%s | %s",
            request.user_id,
            request.username,
            request.chat_id,
            request.chat_type,
            (request.text or "<no text>")[:120],
        )
        await call_next()