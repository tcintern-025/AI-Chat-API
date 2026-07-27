"""
llm_service.py
--------------
All communication with the OpenAI API lives here, and nowhere else.

Why isolate this?
    - Routes stay "thin": they only handle HTTP concerns (status codes,
      request/response shapes), not how to talk to a specific AI provider.
    - If you ever swap providers, you change one file.
    - Easier to reason about and test in isolation.

Architecture reminder (matches the request flow described in the README):
    Client -> FastAPI route -> Pydantic validation -> this service -> OpenAI -> back up
"""

from typing import List, Optional

from openai import (
    OpenAI,
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
)

from chat_schemas import ChatMessage
from config import settings

# A fixed instruction sent with EVERY request, steering how the model responds.
# It's a plain constant (not something the client can override) so behavior
# stays predictable and can't be hijacked by user input. Easy to tweak later —
# just edit this one string.
SYSTEM_PROMPT = (
    "You are a helpful AI assistant. Answer clearly and accurately. "
    "Explain technical concepts in beginner-friendly language."
)


class LLMServiceError(Exception):
    """
    Raised for ANY problem talking to the LLM. The route only needs to catch
    this one exception type and map it to an HTTP status code, instead of
    knowing about every individual OpenAI SDK exception.
    """

    def __init__(self, message: str, status_code: int = 503):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _get_client() -> OpenAI:
    """
    Build an OpenAI client using the key loaded in config.py.

    If the key is missing entirely, that's a SERVER misconfiguration
    (not something the user did), so we raise a 500 — not a 401, which
    would incorrectly imply the user's request was the problem.
    """
    if not settings.openai_api_key:
        raise LLMServiceError(
            "The AI service is not configured correctly on the server.",
            status_code=500,
        )
    return OpenAI(api_key=settings.openai_api_key)


def _build_messages(prompt: str, history: Optional[List[ChatMessage]]) -> list[dict]:
    """
    Assemble the structured message list: system prompt, then any prior
    conversation turns, then the new user prompt.

    This is also where the "simple conversation history" feature lives:
    the client sends back the previous turns each time (see ChatRequest.history
    in chat_schemas.py), and we just prepend them before the new message.
    The server itself stores nothing between requests — no database or
    in-memory session needed for this first version.
    """
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        for turn in history:
            messages.append({"role": turn.role, "content": turn.content})
    messages.append({"role": "user", "content": prompt})
    return messages


def get_ai_response(prompt: str, history: Optional[List[ChatMessage]] = None) -> str:
    """
    Send the prompt (+ optional history) to OpenAI and return the reply text.
    Used by the normal, non-streaming POST /chat endpoint.
    """
    client = _get_client()
    messages = _build_messages(prompt, history)

    try:
        completion = client.chat.completions.create(
            model=settings.openai_model,
            messages=messages,
            max_completion_tokens=500,
        )
    except AuthenticationError:
        raise LLMServiceError("AI service credentials are invalid.", status_code=401)
    except RateLimitError:
        raise LLMServiceError("AI service rate limit reached. Please try again shortly.", status_code=429)
    except APITimeoutError:
        raise LLMServiceError("The AI service timed out. Please try again.", status_code=503)
    except APIConnectionError:
        raise LLMServiceError("Could not reach the AI service.", status_code=503)
    except APIStatusError:
        # Catches other non-2xx responses from OpenAI not covered above.
        raise LLMServiceError("The AI service returned an error.", status_code=503)
    except Exception:
        # Last-resort catch-all: an unexpected SDK error should never turn
        # into a raw Python traceback in the API response.
        raise LLMServiceError("An unexpected error occurred contacting the AI service.", status_code=500)

    return completion.choices[0].message.content


def get_ai_response_stream(prompt: str, history: Optional[List[ChatMessage]] = None):
    """
    Same as get_ai_response, but returns a GENERATOR that yields the reply
    piece by piece as OpenAI produces it, for POST /chat/stream.

    Important design detail: this function is NOT itself a generator
    (it has no top-level `yield`). It does the eager setup — getting the
    client, building messages — immediately when called, so that a missing
    API key raises LLMServiceError right away and can be caught normally by
    the route. Only the actual token-by-token streaming happens lazily,
    inside the small inner `_generate()` generator that gets returned.

    (If this whole function were a generator instead, none of its code would
    run until the first chunk was requested — which happens AFTER the route
    has already returned a StreamingResponse, too late to cleanly convert
    an error into a normal HTTPException.)
    """
    client = _get_client()
    messages = _build_messages(prompt, history)

    def _generate():
        try:
            stream = client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                max_completion_tokens=500,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception:
            # A failure mid-stream can't be turned into a clean HTTP status
            # code anymore (headers are already sent), so we send a visible
            # error marker in the stream itself instead of crashing silently.
            yield "\n[error: the AI service was interrupted]"

    return _generate()