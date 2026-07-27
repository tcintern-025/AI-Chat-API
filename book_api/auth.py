"""
auth.py
-------
ALL authentication logic lives here, in one module, separate from routing:

    - Password hashing/verification (passlib)
    - JWT creation and decoding (PyJWT)
    - The `get_current_user` dependency that protects routes

Why isolate this?
    Same reasoning as llm_service.py for the chat feature: routes should
    stay thin (HTTP concerns only), and if you ever need to change how
    passwords are hashed or how tokens are verified, there's exactly one
    file to touch.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

import models
from config import settings
from database import get_db

# ---------------------------------------------------------------------------
# PASSWORD HASHING
# ---------------------------------------------------------------------------
# CryptContext handles picking a strong hashing algorithm (bcrypt) and safely
# comparing hashes later. We NEVER store or compare raw passwords directly.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Turn a plain-text password into a one-way bcrypt hash for storage."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Check a plain-text password against a stored hash.
    Returns True/False — never reveals *why* a password is wrong (that's
    what makes it safe to store only the hash).
    """
    return pwd_context.verify(plain_password, hashed_password)


# ---------------------------------------------------------------------------
# JWT CREATION
# ---------------------------------------------------------------------------
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Build a signed JWT containing `data` (typically {"sub": username}) plus
    an expiration claim ("exp"). "sub" (subject) is the standard JWT field
    for "who this token is about".

    Because the token is SIGNED with jwt_secret_key, the server can later
    verify a token wasn't tampered with, without needing to store sessions
    in the database at all.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


# ---------------------------------------------------------------------------
# PROTECTING ROUTES
# ---------------------------------------------------------------------------
# OAuth2PasswordBearer tells FastAPI/Swagger: "clients should send
# `Authorization: Bearer <token>`, and they get a token from POST /login."
# This is also what makes Swagger UI's "Authorize" button show up and work.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    """
    A FastAPI dependency that any route can require with:

        current_user: models.User = Depends(get_current_user)

    It reads the bearer token, verifies its signature and expiry, looks up
    the matching user in the database, and returns that user object — or
    raises a 401 if anything about the token is invalid, expired, or
    doesn't match a real user.
    """
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired, please log in again",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        # Covers a malformed token, a bad signature (tampered/forged), etc.
        raise unauthorized

    username: Optional[str] = payload.get("sub")
    if username is None:
        raise unauthorized

    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None:
        raise unauthorized

    return user