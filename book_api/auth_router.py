"""
auth_router.py
--------------
Defines POST /signup and POST /login as an APIRouter, included into the
main app in main.py — same pattern as chat_router.py.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

import auth
import models
from auth_schemas import Token, UserCreate, UserResponse
from database import get_db

router = APIRouter(tags=["Auth"])


@router.post(
    "/signup",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user account",
)
def signup(user: UserCreate, db: Session = Depends(get_db)):
    """
    Create a new user account.

    - `UserCreate` validation runs first (username length, password length)
      before this function body runs — invalid input never reaches here.
    - We check for an existing username ourselves and return a clean 400,
      rather than letting a database uniqueness error surface as a raw 500.
    - The password is hashed via `auth.hash_password()` before it ever
      touches the database — the plain password is never stored anywhere.
    """
    existing_user = db.query(models.User).filter(models.User.username == user.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered",
        )

    new_user = models.User(
        username=user.username,
        hashed_password=auth.hash_password(user.password),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.post(
    "/login",
    response_model=Token,
    summary="Log in and receive a JWT access token",
)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """
    Verify username + password, and if correct, issue a JWT access token.

    Uses `OAuth2PasswordRequestForm`, which expects the login data as
    FORM fields (`username`, `password`) rather than JSON. This is what
    makes Swagger UI's "Authorize" button work out of the box — click it,
    fill in username/password, and every protected endpoint in /docs will
    automatically send the resulting token from then on.

    Testing with curl looks like:
        curl -X POST http://127.0.0.1:8000/login \\
             -d "username=alice&password=secret123"
    (form-encoded, NOT -H "Content-Type: application/json")
    """
    user = db.query(models.User).filter(models.User.username == form_data.username).first()

    # Checking `not user` first means verify_password() is skipped entirely
    # when the username doesn't exist -- and either way we return the exact
    # same error message, so a client can't tell "wrong username" apart
    # from "wrong password" (a small but standard security precaution).
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = auth.create_access_token(data={"sub": user.username})
    return Token(access_token=access_token, token_type="bearer")