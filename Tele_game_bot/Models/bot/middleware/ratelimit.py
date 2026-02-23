"""
bot/middleware/rate_limit.py

Token-bucket rate limiter per user.
Position: MiddlewarePosition.RATE_LIMIT (2)
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict

from bot.middleware.base import BaseMiddleware, NextFunc
from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse
from bot.middleware.errors import RateLimitError

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseMiddleware):
    """
    Sliding-window rate limiter per user_id.
    Raises RateLimitError (a PipelineAbortedError) when the limit is exceeded.
    MiddlewareStack catches this and delivers the user_facing message via
    ResponseDispatcher — no Telegram API calls here.
    """

    def __init__(self, max_calls: int = 10, window_seconds: float = 10.0):
        self._max_calls = max_calls
        self._window = window_seconds
        self._buckets: dict[int, list[float]] = defaultdict(list)

    async def process(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        user_id = request.user_id
        if user_id is None:
            await call_next()
            return

        now = time.monotonic()
        self._buckets[user_id] = [
            t for t in self._buckets[user_id] if now - t < self._window
        ]

        if len(self._buckets[user_id]) >= self._max_calls:
            logger.warning("Rate limit exceeded for user_id=%s", user_id)
            raise RateLimitError(user_id)

        self._buckets[user_id].append(now)
        await call_next()