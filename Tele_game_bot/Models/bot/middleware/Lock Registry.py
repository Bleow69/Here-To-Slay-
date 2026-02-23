"""
bot/middleware/lock_registry.py

Centralised LockRegistry for per-chat concurrency control.

Design rules
------------
- Locks are owned by LockRegistry, NOT by ConcurrencyLockMiddleware.
  This means locks survive middleware re-instantiation and are shared
  across any component that needs them (e.g. background jobs).

- Acquisition is time-bounded. If a lock cannot be acquired within
  `timeout_seconds`, a LockTimeoutError is raised rather than blocking
  the chat queue forever.

- LockRegistry is injected into ConcurrencyLockMiddleware and
  TransactionMiddleware so that locking and transaction lifecycle
  can be formally coupled (lock is always held before transaction opens).
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict

logger = logging.getLogger(__name__)

_SENTINEL = object()


class LockTimeoutError(Exception):
    """Raised when a per-chat lock cannot be acquired within the timeout."""

    def __init__(self, chat_id: int, timeout: float):
        super().__init__(
            f"Could not acquire lock for chat_id={chat_id} within {timeout}s. "
            "A previous handler may be stuck."
        )
        self.chat_id = chat_id
        self.timeout = timeout


class LockRegistry:
    """
    Injectable registry of per-chat asyncio locks.

    One instance should be created at application startup and shared
    across ConcurrencyLockMiddleware and any other component that needs
    serialised access per chat.
    """

    def __init__(self, timeout_seconds: float = 30.0) -> None:
        self._locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._timeout = timeout_seconds

    def acquire(self, chat_id: int) -> "_LockContext":
        """
        Return an async context manager that acquires the lock for chat_id.

        Usage:
            async with registry.acquire(chat_id):
                ...
        """
        return _LockContext(self._locks[chat_id], chat_id, self._timeout)

    def is_locked(self, chat_id: int) -> bool:
        """True if the lock for chat_id is currently held (useful for diagnostics)."""
        return chat_id in self._locks and self._locks[chat_id].locked()


class _LockContext:
    """Internal async context manager returned by LockRegistry.acquire()."""

    __slots__ = ("_lock", "_chat_id", "_timeout")

    def __init__(self, lock: asyncio.Lock, chat_id: int, timeout: float) -> None:
        self._lock = lock
        self._chat_id = chat_id
        self._timeout = timeout

    async def __aenter__(self) -> "_LockContext":
        try:
            acquired = await asyncio.wait_for(
                self._lock.acquire(), timeout=self._timeout
            )
        except asyncio.TimeoutError:
            raise LockTimeoutError(self._chat_id, self._timeout)
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._lock.locked():
            self._lock.release()