"""
bot/middleware/errors.py

Formal error hierarchy for the middleware framework.

All errors that can arise during pipeline execution are typed here.
Middleware must raise from this hierarchy rather than returning silently
or issuing ad-hoc Telegram API calls to signal failure.

Taxonomy
--------
BotError                        — root of all framework errors
├── PipelineAbortedError        — deliberate short-circuit by a middleware
│   ├── AuthenticationError     — identity could not be resolved
│   ├── AuthorizationError      — identity lacks permission
│   └── RateLimitError          — request exceeds allowed rate
├── ControlFlowViolationError   — middleware broke call_next contract
└── UnhandledUpdateError        — no handler matched the incoming update

Recoverable vs Unrecoverable
-----------------------------
- PipelineAbortedError and its subtypes are RECOVERABLE: the pipeline
  terminates cleanly and ExceptionHandlingMiddleware sends user feedback.
- ControlFlowViolationError and UnhandledUpdateError are UNRECOVERABLE:
  they indicate a programming error and must be escalated to the admin.
"""

from __future__ import annotations


class BotError(Exception):
    """Root of all bot framework errors."""

    def __init__(self, message: str, *, user_facing: str | None = None):
        """
        Args:
            message:      Internal/log message. Never shown to the user.
            user_facing:  Optional message safe to send to the Telegram user.
                          If None, a generic fallback will be used.
        """
        super().__init__(message)
        self.user_facing = user_facing


# ---------------------------------------------------------------------------
# Recoverable — deliberate pipeline short-circuits
# ---------------------------------------------------------------------------

class PipelineAbortedError(BotError):
    """
    Raised by middleware to deliberately terminate the pipeline.
    ExceptionHandlingMiddleware catches this, delivers user_facing to the
    user, and does NOT escalate to the admin.
    """


class AuthenticationError(PipelineAbortedError):
    """Raised when the incoming user cannot be resolved to a known identity."""

    def __init__(self, detail: str = "Identity could not be resolved."):
        super().__init__(
            f"Authentication failed: {detail}",
            user_facing="⛔ You are not recognised. Please use /start to register.",
        )


class AuthorizationError(PipelineAbortedError):
    """Raised when the resolved identity lacks permission for the action."""

    def __init__(self, detail: str = "Insufficient permissions."):
        super().__init__(
            f"Authorization failed: {detail}",
            user_facing="⛔ You are not authorised to do that.",
        )


class RateLimitError(PipelineAbortedError):
    """Raised when a user exceeds the allowed request rate."""

    def __init__(self, user_id: int, detail: str = ""):
        super().__init__(
            f"Rate limit exceeded for user_id={user_id}. {detail}".strip(),
            user_facing="⏳ Slow down! You're sending commands too fast.",
        )


# ---------------------------------------------------------------------------
# Unrecoverable — programming / framework errors
# ---------------------------------------------------------------------------

class ControlFlowViolationError(BotError):
    """
    Raised by MiddlewareStack when a middleware breaks the call_next contract,
    e.g. calling call_next() more than once.
    This always indicates a bug in a middleware implementation.
    """

    def __init__(self, middleware_name: str, detail: str):
        super().__init__(
            f"Control flow violation in {middleware_name!r}: {detail}",
            user_facing="⚠️ An internal error occurred. The admin has been notified.",
        )


class UnhandledUpdateError(BotError):
    """Raised when no handler in the pipeline matched the incoming update."""

    def __init__(self, update_id: int):
        super().__init__(
            f"No handler matched update_id={update_id}.",
            user_facing=None,  # silently ignored — not all updates need a response
        )