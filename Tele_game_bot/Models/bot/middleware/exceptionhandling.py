"""
bot/middleware/exception_handling.py

Top-level exception catcher. Must be at MiddlewarePosition.EXCEPTION_HANDLING (0),
the outermost position, so it catches all errors from every layer beneath it.

Behaviour by error type
-----------------------
PipelineAbortedError    — caught by MiddlewareStack before reaching here;
                          this middleware only sees unrecoverable errors.
ControlFlowViolationError — programming bug; logged + admin notified + generic
                            user message written to MiddlewareResponse.
Any other Exception     — unrecoverable; same treatment as above.
"""

from __future__ import annotations

import logging

from telegram.constants import ParseMode

from bot.middleware.base import BaseMiddleware, NextFunc
from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse
from bot.middleware.errors import BotError

logger = logging.getLogger(__name__)

_ADMIN_TEMPLATE = (
    "🚨 <b>Unhandled Exception</b>\n"
    "Update ID: <code>{update_id}</code>\n"
    "Type: <code>{exc_type}</code>\n"
    "Detail: <code>{detail}</code>"
)


class ExceptionHandlingMiddleware(BaseMiddleware):
    """
    Outermost middleware. Catches all unrecoverable exceptions, logs them,
    notifies the admin, and writes a safe user_facing message to the response.
    Never raises — the pipeline always exits cleanly after this.
    """

    def __init__(self, admin_chat_id: int):
        self._admin_chat_id = admin_chat_id

    async def process(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        try:
            await call_next()
        except Exception as exc:
            logger.exception(
                "Unhandled exception for update_id=%s: %s",
                request.update_id,
                exc,
            )
            # Write safe user-facing text to response (ResponseDispatcher will send it)
            response.error = exc
            response.text = (
                exc.user_facing
                if isinstance(exc, BotError) and exc.user_facing
                else "⚠️ An internal error occurred. The admin has been notified."
            )

            # Notify admin — only place we call Telegram API directly from middleware
            # because the normal response path may itself be broken at this point.
            try:
                await request.context.bot.send_message(
                    chat_id=self._admin_chat_id,
                    text=_ADMIN_TEMPLATE.format(
                        update_id=request.update_id,
                        exc_type=type(exc).__name__,
                        detail=str(exc)[:300],
                    ),
                    parse_mode=ParseMode.HTML,
                )
            except Exception as notify_exc:
                logger.error("Failed to notify admin: %s", notify_exc)