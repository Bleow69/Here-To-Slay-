"""
bot/app.py

TelegramBotApp — Initializes the PTB application, wires the middleware registry,
and registers handlers. Intentionally game-rule-agnostic.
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
from bot.middleware.lock_registry import LockRegistry
from bot.middleware.ordering import MiddlewarePosition, MiddlewareRegistry

if TYPE_CHECKING:
    from bot.command_router import CommandRouter
    from bot.callback_router import CallbackRouter

logger = logging.getLogger(__name__)


class TelegramBotApp:
    """
    Entry point for the Telegram bot.

    Responsibilities:
      - Build the PTB Application.
      - Build the middleware stack via MiddlewareRegistry (ordered, validated).
      - Register all handlers via the routers.
      - Provide run() / run_webhook() / shutdown() lifecycle methods.
    """

    def __init__(
        self,
        token: str,
        admin_chat_id: int,
        command_router: "CommandRouter",
        callback_router: "CallbackRouter",
        *,
        identity_service,
        authz_service,
        session_token_service,
        transaction_service,
        rate_limit_calls: int = 10,
        rate_limit_window: float = 10.0,
        lock_timeout_seconds: float = 30.0,
    ):
        self._token = token
        self._admin_chat_id = admin_chat_id
        self._command_router = command_router
        self._callback_router = callback_router

        # Shared lock registry — one instance for the lifetime of the app
        self._lock_registry = LockRegistry(timeout_seconds=lock_timeout_seconds)

        # Build PTB application
        self._app: Application = (
            ApplicationBuilder()
            .token(token)
            .arbitrary_callback_data(True)
            .build()
        )

        # Build ordered, validated middleware stack via registry
        registry = MiddlewareRegistry()
        (
            registry
            .register(MiddlewarePosition.EXCEPTION_HANDLING, ExceptionHandlingMiddleware(admin_chat_id))
            .register(MiddlewarePosition.EVENT_LOGGING,      EventLoggingMiddleware())
            .register(MiddlewarePosition.RATE_LIMIT,         RateLimitMiddleware(rate_limit_calls, rate_limit_window))
            .register(MiddlewarePosition.AUTHENTICATION,     AuthenticationMiddleware(identity_service))
            .register(MiddlewarePosition.AUTHORIZATION,      AuthorizationMiddleware(authz_service))
            .register(MiddlewarePosition.GAME_CONTEXT,       GameContextMiddleware(session_token_service))
            .register(MiddlewarePosition.CONCURRENCY_LOCK,   ConcurrencyLockMiddleware(self._lock_registry))
            .register(MiddlewarePosition.TRANSACTION,        TransactionMiddleware(transaction_service))
        )
        self._middlewares = registry.build()   # raises MiddlewareOrderingError if invalid

        self._register_handlers()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _wrap(self, handler: HandlerFunc) -> HandlerFunc:
        """Wrap a raw PTB handler with the full validated middleware stack."""
        return MiddlewareStack(handler, self._middlewares)

    def _register_handlers(self) -> None:
        app = self._app

        for command, handler_fn in self._command_router.command_map().items():
            app.add_handler(CommandHandler(command, self._wrap(handler_fn)))

        for pattern, handler_fn in self._callback_router.callback_map().items():
            app.add_handler(CallbackQueryHandler(self._wrap(handler_fn), pattern=pattern))

        app.add_handler(
            MessageHandler(
                filters.TEXT & ~filters.COMMAND,
                self._wrap(self._command_router.handle_unknown_text),
            )
        )

        app.add_error_handler(self._ptb_error_handler)

        logger.info(
            "Registered %d command(s) and %d callback pattern(s).",
            len(self._command_router.command_map()),
            len(self._callback_router.callback_map()),
        )

    async def _ptb_error_handler(
        self, update: object, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """PTB-native safety net for framework-level errors that bypass our pipeline."""
        logger.exception("PTB framework error: %s", context.error, exc_info=context.error)
        try:
            await context.bot.send_message(
                chat_id=self._admin_chat_id,
                text=f"🚨 <b>PTB Framework Error</b>\n<code>{context.error}</code>",
                parse_mode=ParseMode.HTML,
            )
        except Exception as e:
            logger.error("Failed to notify admin of PTB error: %s", e)

    # ------------------------------------------------------------------
    # Public lifecycle
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Start polling. Blocks until stop signal."""
        logger.info("Starting bot in polling mode.")
        self._app.run_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True,
        )

    async def run_webhook(
        self,
        webhook_url: str,
        listen: str = "0.0.0.0",
        port: int = 8443,
        secret_token: str | None = None,
    ) -> None:
        """Start webhook mode (preferred for production)."""
        logger.info("Starting bot in webhook mode on port %d.", port)
        await self._app.run_webhook(
            listen=listen,
            port=port,
            webhook_url=webhook_url,
            secret_token=secret_token,
            drop_pending_updates=True,
        )

    async def shutdown(self) -> None:
        logger.info("Shutting down TelegramBotApp.")
        await self._app.shutdown()

    @property
    def application(self) -> Application:
        return self._app