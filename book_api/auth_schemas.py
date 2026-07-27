"""
auth_schemas.py
---------------
Pydantic schemas for the authentication feature: what the client sends to
sign up / log in, and what it gets back.
"""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class UserCreate(BaseModel):
    """Request body for POST /signup."""

    username: str = Field(..., min_length=3, max_length=50, description="Unique login name")
    password: str = Field(..., min_length=6, description="Plain-text password (hashed before storage)")

    @field_validator("username")
    @classmethod
    def username_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("username cannot be empty or blank")
        return v.strip()


class UserResponse(BaseModel):
    """
    Response body for POST /signup.

    Deliberately has NO password field of any kind — not the plain
    password, not even the hash. The client never needs it, and it should
    never appear in an API response.
    """

    id: int
    username: str
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    """Response body for POST /login — the JWT the client will use on future requests."""

    access_token: str
    token_type: str = "bearer"