"""
bot/middleware/base.py

Core middleware abstraction for the bot's internal framework.

Extension rules — read before writing a new middleware
------------------------------------------------------
1. INHERIT from BaseMiddleware. Never write a raw callable as middleware.

2. IMPLEMENT `async def process(self, request, response, call_next)`.
   Do NOT override __call__; the framework owns that.

3. LAYER RULE: Middleware lives exclusively in the Interface Layer (bot/).
   It must never import from:
     - game/        (Domain Layer)
     - persistence/ (Infrastructure Layer)
     - services/    (Application Layer — except via injected abstractions)
   Inject dependencies through __init__; accept only abstract interfaces,
   never concrete implementations.

4. CALL NEXT exactly once, or raise a PipelineAbortedError subtype to
   short-circuit. Calling call_next() zero times without raising an error,
   or calling it more than once, is a ControlFlowViolationError and will
   be caught by MiddlewareStack.

5. WRITE RESPONSES via the MiddlewareResponse object (response.text, etc.).
   Never call Telegram API methods (update.message.reply_text, etc.) directly
   from middleware. That is the ResponseDispatcher's responsibility.

6. RAISE TYPED ERRORS from bot.middleware.errors. Never raise bare Exception,
   ValueError, or other generic types from middleware.

7. REGISTER via MiddlewareRegistry with an explicit MiddlewarePosition.
   Never append to a raw list in app.py.
"""

from __future__ import annotations

import abc
from typing import Callable, Awaitable

from telegram import Update
from telegram.ext import ContextTypes

from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse

# ---------------------------------------------------------------------------
# Type aliases
# ---------------------------------------------------------------------------

# Raw PTB handler signature (used by MiddlewareStack terminal call)
HandlerFunc = Callable[[Update, ContextTypes.DEFAULT_TYPE], Awaitable[None]]

# call_next signature passed into each middleware.process()
NextFunc = Callable[[], Awaitable[None]]


# ---------------------------------------------------------------------------
# BaseMiddleware
# ---------------------------------------------------------------------------

class BaseMiddleware(abc.ABC):
    """
    Abstract base for all middleware in the pipeline.

    Subclasses implement `process()`. The framework calls `__call__()` which
    is sealed — do not override it.
    """

    @abc.abstractmethod
    async def process(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        """
        Process the request.

        Args:
            request:    Read-only view of the incoming Telegram update.
            response:   Writable response slot. Populate this instead of
                        calling Telegram API methods directly.
            call_next:  Coroutine to invoke the next middleware in the chain.
                        Must be called exactly once, or a PipelineAbortedError
                        subtype must be raised to short-circuit cleanly.
        """

    async def __call__(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        """Sealed entry point called by MiddlewareStack. Do not override."""
        await self.process(request, response, call_next)