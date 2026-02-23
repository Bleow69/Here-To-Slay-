"""
bot/middleware/__init__.py

Public surface of the middleware framework. Import everything from here.

    from bot.middleware import (
        # Abstractions
        BaseMiddleware, HandlerFunc, NextFunc,
        MiddlewareStack,

        # Contracts
        MiddlewareRequest, MiddlewareResponse,

        # Error hierarchy
        BotError, PipelineAbortedError,
        AuthenticationError, AuthorizationError, RateLimitError,
        ControlFlowViolationError, UnhandledUpdateError,

        # Ordering
        MiddlewarePosition, MiddlewareRegistry,

        # Lock
        LockRegistry,

        # Concrete middleware
        ExceptionHandlingMiddleware,
        EventLoggingMiddleware,
        RateLimitMiddleware,
        AuthenticationMiddleware,
        AuthorizationMiddleware,
        GameContextMiddleware,
        ConcurrencyLockMiddleware,
        TransactionMiddleware,
    )
"""

from bot.middleware.base import BaseMiddleware, HandlerFunc, NextFunc
from bot.middleware.stack import MiddlewareStack
from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse, attach_contracts, get_request, get_response
from bot.middleware.errors import (
    BotError,
    PipelineAbortedError,
    AuthenticationError,
    AuthorizationError,
    RateLimitError,
    ControlFlowViolationError,
    UnhandledUpdateError,
)
from bot.middleware.ordering import MiddlewarePosition, MiddlewareRegistry
from bot.middleware.lock_registry import LockRegistry
from bot.middleware.exception_handling import ExceptionHandlingMiddleware
from bot.middleware.event_logging import EventLoggingMiddleware
from bot.middleware.rate_limit import RateLimitMiddleware
from bot.middleware.authentication import AuthenticationMiddleware
from bot.middleware.authorization import AuthorizationMiddleware
from bot.middleware.game_context import GameContextMiddleware, SESSION_TOKEN_KEY
from bot.middleware.concurrency_lock import ConcurrencyLockMiddleware
from bot.middleware.transaction import TransactionMiddleware

__all__ = [
    # Abstractions
    "BaseMiddleware", "HandlerFunc", "NextFunc", "MiddlewareStack",
    # Contracts
    "MiddlewareRequest", "MiddlewareResponse",
    "attach_contracts", "get_request", "get_response",
    # Errors
    "BotError", "PipelineAbortedError",
    "AuthenticationError", "AuthorizationError", "RateLimitError",
    "ControlFlowViolationError", "UnhandledUpdateError",
    # Ordering
    "MiddlewarePosition", "MiddlewareRegistry",
    # Lock
    "LockRegistry",
    # Middleware
    "ExceptionHandlingMiddleware", "EventLoggingMiddleware",
    "RateLimitMiddleware", "AuthenticationMiddleware",
    "AuthorizationMiddleware", "GameContextMiddleware", "SESSION_TOKEN_KEY",
    "ConcurrencyLockMiddleware", "TransactionMiddleware",
]