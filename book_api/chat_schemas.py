"""
chat_schemas.py
---------------
Pydantic schemas for the AI chat feature — what the client sends to
POST /chat, and what it gets back.

Kept in a separate file from schemas.py so the unrelated Book schemas
and the new Chat schemas don't get mixed together.
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ChatMessage(BaseModel):
    """
    One turn in a conversation history.

    `role` is restricted to "user" or "assistant" (via Literal) so a
    client can't accidentally — or deliberately — inject a fake "system"
    message into the history and override our fixed system prompt.
    """

    role: Literal["user", "assistant"] = Field(..., description="Who sent this message")
    content: str = Field(..., min_length=1, description="The message text")


class ChatRequest(BaseModel):
    """
    Request body for POST /chat and POST /chat/stream.

    - `prompt`: the user's new message. Required, can't be empty, capped
      at a reasonable length so one request can't send a huge wall of text.
    - `history`: OPTIONAL previous turns of the conversation. See the note
      in the README about why this is a simple, stateless approach — the
      client re-sends the history each time, the server doesn't store it.
    """

    prompt: str = Field(..., min_length=1, max_length=2000, description="The user's message")
    history: Optional[List[ChatMessage]] = Field(
        default=None, description="Optional prior conversation turns, oldest first"
    )

    @field_validator("prompt")
    @classmethod
    def prompt_must_not_be_blank(cls, v: str) -> str:
        # min_length=1 blocks "", but not "   " (whitespace only) — same
        # gotcha as the Book title/author validators in schemas.py.
        if not v.strip():
            raise ValueError("prompt cannot be empty or blank")
        return v.strip()


class ChatResponse(BaseModel):
    """Response body returned from POST /chat."""

    response: str = Field(..., description="The AI's reply")