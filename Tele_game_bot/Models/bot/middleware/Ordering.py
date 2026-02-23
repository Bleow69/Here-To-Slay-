"""
bot/middleware/ordering.py

Formal ordering guarantees for the middleware pipeline.

Every position in the pipeline is named and assigned a fixed integer priority.
Lower numbers run first (outermost). The MiddlewareRegistry enforces that
the stack is always built in canonical order regardless of registration order.

Canonical pipeline
------------------
Position 0  EXCEPTION_HANDLING  — outermost; catches everything beneath it
Position 1  EVENT_LOGGING       — logs before any filtering or auth
Position 2  RATE_LIMIT          — drops abusive requests before DB hits
Position 3  AUTHENTICATION      — resolves identity; populates request.identity
Position 4  AUTHORIZATION       — policy check; identity must exist first
Position 5  GAME_CONTEXT        — injects session reference (opaque token only)
Position 6  CONCURRENCY_LOCK    — per-chat lock; must wrap the transaction
Position 7  TRANSACTION         — innermost; DB transaction wraps real work only

Extension rule: custom middleware added via MiddlewareRegistry.register()
must declare an explicit position. Two middleware at the same position are
rejected at registration time to prevent ambiguous ordering.
"""

from __future__ import annotations

from enum import IntEnum
from typing import Callable, Type

from bot.middleware.errors import BotError


class MiddlewarePosition(IntEnum):
    """Named positions in the canonical middleware pipeline."""
    EXCEPTION_HANDLING = 0
    EVENT_LOGGING      = 1
    RATE_LIMIT         = 2
    AUTHENTICATION     = 3
    AUTHORIZATION      = 4
    GAME_CONTEXT       = 5
    CONCURRENCY_LOCK   = 6
    TRANSACTION        = 7


class MiddlewareOrderingError(BotError):
    """Raised when a middleware is registered at a conflicting position."""


class MiddlewareRegistry:
    """
    Ordered registry of middleware instances.

    Usage
    -----
        registry = MiddlewareRegistry()
        registry.register(MiddlewarePosition.EXCEPTION_HANDLING, ExceptionHandlingMiddleware(admin_id))
        registry.register(MiddlewarePosition.EVENT_LOGGING, EventLoggingMiddleware())
        stack = registry.build()   # returns list sorted by position, validated
    """

    def __init__(self) -> None:
        self._entries: dict[int, object] = {}

    def register(self, position: MiddlewarePosition | int, middleware: object) -> "MiddlewareRegistry":
        """
        Register a middleware at a named position.
        Raises MiddlewareOrderingError if the position is already occupied.
        Returns self for fluent chaining.
        """
        pos = int(position)
        if pos in self._entries:
            existing = type(self._entries[pos]).__name__
            raise MiddlewareOrderingError(
                f"Position {pos} ({MiddlewarePosition(pos).name if pos in MiddlewarePosition._value2member_map_ else pos!r}) "  # noqa: E501
                f"is already occupied by {existing!r}. "
                f"Cannot register {type(middleware).__name__!r} at the same position.",
                user_facing=None,
            )
        self._entries[pos] = middleware
        return self

    def build(self) -> list[object]:
        """
        Return middleware instances sorted by position (ascending).
        Raises MiddlewareOrderingError if mandatory positions are missing.
        """
        self._validate()
        return [self._entries[pos] for pos in sorted(self._entries)]

    def _validate(self) -> None:
        mandatory = {
            MiddlewarePosition.EXCEPTION_HANDLING,
            MiddlewarePosition.AUTHENTICATION,
            MiddlewarePosition.AUTHORIZATION,
            MiddlewarePosition.CONCURRENCY_LOCK,
            MiddlewarePosition.TRANSACTION,
        }
        missing = mandatory - {MiddlewarePosition(p) for p in self._entries if p in MiddlewarePosition._value2member_map_}
        if missing:
            names = ", ".join(p.name for p in sorted(missing))
            raise MiddlewareOrderingError(
                f"Mandatory middleware positions are not registered: {names}",
                user_facing=None,
            )