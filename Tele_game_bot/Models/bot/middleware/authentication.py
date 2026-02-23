"""
bot/middleware/authentication.py

Resolves the Telegram user into a canonical identity.
Position: MiddlewarePosition.AUTHENTICATION (3)
"""

from __future__ import annotations

import logging

from bot.middleware.base import BaseMiddleware, NextFunc
from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse
from bot.middleware.errors import AuthenticationError

logger = logging.getLogger(__name__)


class AuthenticationMiddleware(BaseMiddleware):
    """
    Resolves the incoming Telegram user to a canonical identity via
    injected identity_service and stores it on request via _set_identity().

    Raises AuthenticationError (a PipelineAbortedError) if the user
    cannot be resolved — never returns silently.
    """

    def __init__(self, identity_service):
        self._identity = identity_service

    async def process(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        tg_user = request.update.effective_user
        if tg_user is None:
            raise AuthenticationError("Update carries no effective_user.")

        identity = await self._identity.resolve(tg_user)
        if identity is None:
            raise AuthenticationError(f"user_id={tg_user.id} could not be resolved.")

        request._set_identity(identity)
        await call_next()