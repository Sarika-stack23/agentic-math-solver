"""
Firebase Authentication Middleware.

Validates Firebase ID tokens passed in the Authorization header.
Used as a FastAPI dependency for protected routes.
"""

import logging
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.src.services.firebase_service import get_auth
from backend.src.config import settings

logger = logging.getLogger("math_assistant.auth")
security = HTTPBearer(auto_error=False)

def verify_firebase_token(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> str:
    """Verify the Firebase ID token and return the user's UID.

    - If USE_FIREBASE=false, returns 'anonymous'.
    - If USE_FIREBASE=true and Firebase Admin is not initialized, fails closed (HTTP 503).
    - A dummy 'test-token' is strictly restricted to development/testing environments
      and is NEVER accepted in production or staging.
    - Missing or invalid tokens raise HTTP 401.
    """
    if not settings.use_firebase:
        return "anonymous"

    env = (settings.environment or "").strip().lower()

    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    # Strict allowlist: dev test-token bypass is ONLY allowed in local dev/test
    if token == "test-token" and env in {"development", "testing"}:
        return "test-user-uid"

    auth = get_auth()
    if not auth:
        logger.error("Firebase auth requested (USE_FIREBASE=true) but Firebase Admin SDK is not initialized.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not properly configured.",
        )

    try:
        decoded_token = auth.verify_id_token(token)
        uid = decoded_token.get("uid")
        if not uid:
            raise ValueError("Token does not contain a UID")
        return uid
    except Exception as e:
        logger.warning(f"Firebase token verification failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
