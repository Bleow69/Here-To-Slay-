"""
bot/middleware/game_context.py

Injects an opaque session token for the current chat into the PTB context.
Position: MiddlewarePosition.GAME_CONTEXT (5)

Layer rule
----------
This middleware ONLY stores an opaque session reference (an ID or token).
It does NOT call service methods, resolve game state, or touch domain objects.
The session_service injected here must only expose a lightweight lookup that
returns a session identifier — not a full GameSession domain object.
That resolution happens in the Application Layer (services/), not here.
"""

from __future__ import annotations

import logging

from bot.middleware.base import BaseMiddleware, NextFunc
from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse

logger = logging.getLogger(__name__)

# Well-known key for the session token in PTB chat_data
SESSION_TOKEN_KEY = "__session_token__"


class GameContextMiddleware(BaseMiddleware):
    """
    Looks up the session token for the current chat and stores it in
    context.chat_data[SESSION_TOKEN_KEY]. Downstream handlers retrieve
    the token and pass it to the Application Layer to load the full session.

    If no session exists for the chat, the key is set to None — this is
    valid (e.g. lobby phase before a game starts).
    """

    def __init__(self, session_token_service):
        """
        Args:
            session_token_service: Must implement
                async def get_token(chat_id: int) -> str | None
        """
        self._tokens = session_token_service

    async def process(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        if request.chat_id is not None:
            token = await self._tokens.get_token(request.chat_id)
            request.context.chat_data[SESSION_TOKEN_KEY] = token
            logger.debug(
                "Session token for chat_id=%s: %s",
                request.chat_id,
                token,
            )
        await call_next()