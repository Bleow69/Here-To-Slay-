"""
bot/middleware/contracts.py

Request/response contract objects for the middleware pipeline.

Design rules
------------
- MiddlewareRequest is a READ-ONLY view over the incoming Telegram Update.
  Middleware must never mutate the underlying PTB Update object.
  All readable fields are exposed as properties.

- MiddlewareResponse is the WRITABLE response slot that middleware and
  handlers populate. ExceptionHandlingMiddleware and the ResponseDispatcher
  drain this at the end of the pipeline.

- Both objects are attached to PTB's context.chat_data under well-known keys
  (REQUEST_KEY, RESPONSE_KEY) so every layer in the chain shares the same
  instance without passing them as extra arguments.

Mutability contract
-------------------
Field               | MiddlewareRequest | MiddlewareResponse
--------------------|-------------------|--------------------
update (raw PTB)    | read-only         | —
user_id             | read-only         | —
chat_id             | read-only         | —
text / data         | read-only         | —
identity            | read-only *       | —
text (reply)        | —                 | writable
alert_text          | —                 | writable
show_alert          | —                 | writable
aborted             | —                 | writable (set by pipeline)
error               | —                 | writable (set by pipeline)

* identity is set once by AuthenticationMiddleware and is then read-only
  for all downstream middleware.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from telegram import Update
from telegram.ext import ContextTypes

# Well-known keys for attaching to PTB context
REQUEST_KEY = "__mw_request__"
RESPONSE_KEY = "__mw_response__"


# ---------------------------------------------------------------------------
# MiddlewareRequest — read-only input contract
# ---------------------------------------------------------------------------

class MiddlewareRequest:
    """
    Immutable view over an incoming Telegram Update.
    Middleware reads from this; it must never mutate the raw PTB Update.
    """

    __slots__ = ("_update", "_context", "_identity")

    def __init__(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        self._update = update
        self._context = context
        self._identity: Any = None  # set once by AuthenticationMiddleware

    # --- Telegram primitives (read-only) ---

    @property
    def update(self) -> Update:
        """Raw PTB Update. Treat as read-only."""
        return self._update

    @property
    def update_id(self) -> int:
        return self._update.update_id

    @property
    def user_id(self) -> int | None:
        u = self._update.effective_user
        return u.id if u else None

    @property
    def username(self) -> str | None:
        u = self._update.effective_user
        return u.username if u else None

    @property
    def chat_id(self) -> int | None:
        c = self._update.effective_chat
        return c.id if c else None

    @property
    def chat_type(self) -> str | None:
        c = self._update.effective_chat
        return c.type if c else None

    @property
    def text(self) -> str | None:
        """Command/message text, or callback data — whichever is present."""
        if self._update.message:
            return self._update.message.text
        if self._update.callback_query:
            return self._update.callback_query.data
        return None

    @property
    def is_callback(self) -> bool:
        return self._update.callback_query is not None

    @property
    def is_command(self) -> bool:
        return bool(
            self._update.message
            and self._update.message.text
            and self._update.message.text.startswith("/")
        )

    # --- Identity (set once by AuthenticationMiddleware) ---

    @property
    def identity(self) -> Any:
        return self._identity

    def _set_identity(self, identity: Any) -> None:
        """
        Package-private. Only AuthenticationMiddleware may call this.
        Raises if called more than once.
        """
        if self._identity is not None:
            raise RuntimeError("Identity has already been set — cannot overwrite.")
        self._identity = identity

    # --- Context passthrough (read-only access to PTB context) ---

    @property
    def context(self) -> ContextTypes.DEFAULT_TYPE:
        return self._context

    def __repr__(self) -> str:
        return (
            f"<MiddlewareRequest update_id={self.update_id} "
            f"user_id={self.user_id} chat_id={self.chat_id} "
            f"text={self.text!r:.40}>"
        )


# ---------------------------------------------------------------------------
# MiddlewareResponse — writable output contract
# ---------------------------------------------------------------------------

@dataclass
class MiddlewareResponse:
    """
    Writable response slot populated by middleware and handlers.
    The ResponseDispatcher (terminal pipeline stage) drains this
    and sends the appropriate Telegram API call.
    """

    # Text reply to send back to the user (message or callback answer)
    text: str | None = None

    # For callback queries: whether to show as a popup alert
    show_alert: bool = False

    # Set by ExceptionHandlingMiddleware when the pipeline aborts cleanly
    aborted: bool = False

    # Set by ExceptionHandlingMiddleware when an unrecoverable error occurs
    error: BaseException | None = None

    # Arbitrary extra data handlers may attach (e.g. inline keyboard markup)
    extras: dict[str, Any] = field(default_factory=dict)

    def is_empty(self) -> bool:
        """True if no response has been populated yet."""
        return self.text is None and not self.aborted and self.error is None


# ---------------------------------------------------------------------------
# Helpers — attach/retrieve from PTB context
# ---------------------------------------------------------------------------

def attach_contracts(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> tuple[MiddlewareRequest, MiddlewareResponse]:
    """
    Create and attach fresh request/response objects to the PTB context.
    Called once at the top of MiddlewareStack before the chain runs.
    """
    req = MiddlewareRequest(update, context)
    resp = MiddlewareResponse()
    context.chat_data[REQUEST_KEY] = req
    context.chat_data[RESPONSE_KEY] = resp
    return req, resp


def get_request(context: ContextTypes.DEFAULT_TYPE) -> MiddlewareRequest:
    return context.chat_data[REQUEST_KEY]


def get_response(context: ContextTypes.DEFAULT_TYPE) -> MiddlewareResponse:
    return context.chat_data[RESPONSE_KEY]