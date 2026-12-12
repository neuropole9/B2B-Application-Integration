
import logging
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from clerk_backend_api import (
    AuthenticateRequestOptions,
    authenticate_request,
)

from app.core.config import get_clerk_settings


logger = logging.getLogger("uvicorn.error")


def require_authenticated_user(request: Request) -> str:
    secret_key, jwt_key, frontend_origin = get_clerk_settings()

    authorization = request.headers.get(
        "authorization", ""
    )

    if (
        not authorization.lower().startswith("bearer ")
        or not authorization[7:].strip()
    ):
        raise HTTPException(
            status_code=401,
            detail="Missing authentication token",
        )

    try:
        state = authenticate_request(
            request,
            AuthenticateRequestOptions(
                secret_key=secret_key,
                jwt_key=jwt_key,
                authorized_parties=[frontend_origin],
            ),
        )

    except Exception:
        logger.exception(
            "CLERK DEBUG: Authentication verification failed"
        )
        raise HTTPException(
            status_code=401,
            detail="Authentication verification failed",
        ) from None

    if not state.is_signed_in or not state.payload:
        reason = getattr(state, "reason", None)

        logger.warning(
            "CLERK DEBUG: rejected_reason=%s",
            getattr(reason, "name", str(reason)),
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired Clerk session",
        )

    user_id = state.payload.get("sub")

    if not isinstance(user_id, str) or not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid session identity",
        )

    logger.info(
        "Clerk authentication successful"
    )

    return user_id


CurrentUser = Annotated[
    str,
    Depends(require_authenticated_user),
]
