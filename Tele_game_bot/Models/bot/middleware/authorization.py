"""
bot/middleware/authorization.py

Checks that the resolved identity is permitted to perform the action.
Position: MiddlewarePosition.AUTHORIZATION (4)
Must run after AuthenticationMiddleware so request.identity is populated.
"""

from __future__ import annotations

import logging

from bot.middleware.base import BaseMiddleware, NextFunc
from bot.middleware.contracts import MiddlewareRequest, MiddlewareResponse
from bot.middleware.errors import AuthorizationError

logger = logging.getLogger(__name__)


class AuthorizationMiddleware(BaseMiddleware):
    """
    Checks request.identity against the injected authz_service policy.
    Raises AuthorizationError (a PipelineAbortedError) on denial.
    """

    def __init__(self, authz_service):
        self._authz = authz_service

    async def process(
        self,
        request: MiddlewareRequest,
        response: MiddlewareResponse,
        call_next: NextFunc,
    ) -> None:
        identity = request.identity
        if identity is None:
            # Should not happen if AuthenticationMiddleware ran first
            raise AuthorizationError("No identity on request — authentication may have been skipped.")

        allowed = await self._authz.is_allowed(identity, request.update)
        if not allowed:
            logger.warning(
                "Authorization denied for user_id=%s update_id=%s",
                request.user_id,
                request.update_id,
            )
            raise AuthorizationError(f"user_id={request.user_id} denied.")

        await call_next()