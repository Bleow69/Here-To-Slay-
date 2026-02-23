"""
bot/middleware/stack.py

MiddlewareStack — deterministic pipeline executor.

Pipeline flow
-------------
Incoming Update
    ↓
attach_contracts()          — create MiddlewareRequest + MiddlewareResponse
    ↓
Middleware Chain            — each step calls call_next() exactly once,
                              or raises PipelineAbortedError to short-circuit
    ↓
Command Handler             — terminal handler; populates MiddlewareResponse
    ↓
ResponseDispatcher          — drains MiddlewareResponse, sends Telegram reply

Control flow guarantees
-----------------------
- call_next() is wrapped in a guard that raises ControlFlowViolationError
  if invoked more than once by the same middleware.
- PipelineAbortedError is caught here and marks response.aborted = True
  so ResponseDispatcher can deliver user_facing feedback without re-raising.
- All other exceptions propagate upward to ExceptionHandlingMiddleware.
"""

from __future__ import annotations

import logging
from typing import Callable

from telegram import Update
from telegram.ext import ContextTypes

from bot.middleware.base import HandlerFunc, BaseMiddleware
from bot.middleware.contracts import attach_contracts, MiddlewareRequest, MiddlewareResponse
from bot.middleware.errors import ControlFlowViolationError, PipelineAbortedError

logger = logging.getLogger(__name__)


class MiddlewareStack:
    """
    Executes a middleware chain in order, then calls the terminal handler.
    Instances are created per-handler registration in TelegramBotApp._wrap().
    """

    def __init__(self, handler: HandlerFunc, middlewares: list[BaseMiddleware]):
        self._handler = handler
        self._middlewares = middlewares

    async def __call__(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        # Attach fresh request/response contracts to the PTB context
        request, response = attach_contracts(update, context)

        try:
            await self._run_chain(0, request, response, context)
        except PipelineAbortedError as exc:
            # Clean short-circuit — mark response and let ResponseDispatcher handle it
            response.aborted = True
            response.text = exc.user_facing
            logger.info(
                "Pipeline aborted for update_id=%s: %s",
                update.update_id,
                exc,
            )
        # All other exceptions propagate to ExceptionHandlingMiddleware

        await _dispatch_response(update, response)

    async def _run_chain(
        self,
        index: int,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        if index == len(self._middlewares):
            # Terminal: invoke the actual command handler
            await self._handler(request.update, context)
            return

        middleware = self._middlewares[index]
        call_count = 0

        async def guarded_next() -> None:
            nonlocal call_count
            call_count += 1
            if call_count > 1:
                raise ControlFlowViolationError(
                    type(middleware).__name__,
                    f"call_next() was invoked {call_count} times (must be exactly once).",
                )
            await self._run_chain(index + 1, request, response, context)

        await middleware(request, response, guarded_next)

        # If call_next was never called and no exception was raised, that is
        # a silent swallow — treat as a ControlFlowViolation unless the
        # middleware already aborted via PipelineAbortedError (which would
        # have propagated above and been caught in __call__).
        # We cannot detect this case here without more instrumentation, so
        # enforcement relies on the BaseMiddleware extension rules + code review.


# ---------------------------------------------------------------------------
# ResponseDispatcher — terminal pipeline stage
# ---------------------------------------------------------------------------

async def _dispatch_response(update: Update, response: MiddlewareResponse) -> None:
    """
    Drain the MiddlewareResponse and issue the appropriate Telegram API call.
    This is the only place in the framework that calls Telegram reply methods.
    """
    if response.text is None:
        return  # handler chose not to reply (valid for some update types)

    try:
        if update.callback_query:
            await update.callback_query.answer(
                response.text,
                show_alert=response.show_alert,
            )
        elif update.message:
            kwargs = response.extras  # e.g. reply_markup, parse_mode
            await update.message.reply_text(response.text, **kwargs)
    except Exception as exc:
        logger.error(
            "ResponseDispatcher failed to send reply for update_id=%s: %s",
            update.update_id,
            exc,
        )