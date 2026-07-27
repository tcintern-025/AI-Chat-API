"""
config.py
---------
Centralizes ALL environment-variable loading in one place.

Why a separate file?
    Without this, every file that needs the OpenAI key would call
    os.getenv("OPENAI_API_KEY") independently — easy to typo the variable
    name in one spot and not another. Centralizing it here means every
    other file just does:

        from config import settings
        settings.openai_api_key

    One source of truth, one place to check if something's misconfigured.

This file NEVER contains an actual API key. It only reads whatever value
is present in the environment at runtime (populated from `.env` locally,
or from your hosting provider's dashboard in production).
"""

import os
from dotenv import load_dotenv

# load_dotenv() reads the local .env file (if one exists) and copies its
# key=value pairs into the process environment, as if you'd run
# `export OPENAI_API_KEY=...` in your terminal before starting the app.
# On a production host with no .env file, this line simply does nothing —
# env vars are expected to already be set by the platform itself.
load_dotenv()


class Settings:
    """
    A small settings object. Every value is read once, when the app starts.

    `openai_api_key` is Optional on purpose: if it's missing, we don't want
    the whole app to crash on import — we want the /chat endpoint to fail
    gracefully with a clear error, while /books keeps working normally.
    """

    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")

    # Lets you change which OpenAI model is used without touching any code —
    # just edit the env var. Defaults to a low-cost model if not set.
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # --- JWT / authentication settings ---
    # SECRET KEY used to sign JWTs. If this leaks, anyone can forge valid
    # tokens for any user, so it must NEVER be hardcoded or committed —
    # it comes from the environment only. The fallback value here is only
    # so the app doesn't outright crash if you forget to set it locally;
    # you should always set a real, random value in your .env file.
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "insecure-dev-secret-change-me")
    jwt_algorithm: str = "HS256"

    # How long a login token stays valid before the user must log in again.
    access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))


settings = Settings()