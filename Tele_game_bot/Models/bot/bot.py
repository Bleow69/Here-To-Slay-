#Telegram communication

"""
bot/app.py

TelegramBotApp — Initializes the PTB application, wires middleware, and registers handlers.
This layer is intentionally game-rule-agnostic; it only knows about Telegram plumbing.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from bot.middleware import (
    ExceptionHandlingMiddleware,
    EventLoggingMiddleware,
    RateLimitMiddleware,
    AuthenticationMiddleware,
    AuthorizationMiddleware,
    GameContextMiddleware,
    ConcurrencyLockMiddleware,
    TransactionMiddleware,
    MiddlewareStack,
    HandlerFunc,
)

if TYPE_CHECKING:
    from bot.command_router import CommandRouter
    from bot.callback_router import CallbackRouter

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# TelegramBotApp
# ---------------------------------------------------------------------------

class TelegramBotApp:
    """
    Entry point for the Telegram bot.

    Responsibilities:
      - Build the PTB Application with appropriate settings.
      - Compose the middleware stack in the correct order.
      - Register all command / callback / message handlers via the routers.
      - Provide run() and shutdown() lifecycle methods.

    This class is intentionally game-rule-agnostic. It knows nothing about
    Here To Slay mechanics; those details live in game/ and services/.
    """

    def __init__(
        self,
        token: str,
        admin_chat_id: int,
        command_router: "CommandRouter",
        callback_router: "CallbackRouter",
        *,
        # Services injected from the DI root (main.py)
        identity_service,
        authz_service,
        session_service,
        transaction_service,
        rate_limit_calls: int = 10,
        rate_limit_window: float = 10.0,
        concurrency_per_chat: bool = True,
    ):
        self._token = token
        self._admin_chat_id = admin_chat_id
        self._command_router = command_router
        self._callback_router = callback_router

        # Build PTB application
        self._app: Application = (
            ApplicationBuilder()
            .token(token)
            .arbitrary_callback_data(True)      # allow non-string callback payloads
            .build()
        )

        # Build ordered middleware stack (outermost → innermost)
        self._middlewares: list[Callable] = [
            ExceptionHandlingMiddleware(admin_chat_id),
            EventLoggingMiddleware(),
            RateLimitMiddleware(rate_limit_calls, rate_limit_window),
            AuthenticationMiddleware(identity_service),
            AuthorizationMiddleware(authz_service),
            GameContextMiddleware(session_service),
            *(
                [ConcurrencyLockMiddleware()]
                if concurrency_per_chat
                else []
            ),
            TransactionMiddleware(transaction_service),
        ]

        self._register_handlers()



    
class CommandRouter:
    
class CallbackRouter:

class PrivateChatHandler:
    
class GroupChatHandler:





