"""
chat_router.py
--------------
Defines the /chat and /chat/stream endpoints as an APIRouter.
main.py imports this router and includes it into the main app with a
single `app.include_router(chat_router.router)` call.
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

import llm_service
from chat_schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["Chat"])


@router.post("/chat", response_model=ChatResponse, summary="Send a message to the AI assistant")
def chat(request: ChatRequest):
    """
    Send a prompt (and optional conversation history) to the LLM and return
    its reply as a single, complete response.

    Request flow:
        1. FastAPI parses the JSON body and validates it against
           `ChatRequest` (empty/too-long prompt -> automatic 422, before
           this function body even runs).
        2. `llm_service.get_ai_response()` builds the structured prompt and
           calls OpenAI.
        3. If anything goes wrong talking to OpenAI, the service raises
           `LLMServiceError`, which we translate into the matching
           HTTPException here.
        4. Otherwise, the reply is wrapped in `ChatResponse` and returned
           with the default 200 status.
    """
    try:
        answer = llm_service.get_ai_response(request.prompt, request.history)
    except llm_service.LLMServiceError as exc:
        # Translate our internal error into a proper HTTP error response.
        # exc.message is always a safe, user-facing string — never a raw
        # OpenAI error object or Python traceback.
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    return ChatResponse(response=answer)


@router.post("/chat/stream", summary="Send a message to the AI assistant (streamed response)")
def chat_stream(request: ChatRequest):
    """
    Same idea as /chat, but the reply streams back piece by piece instead of
    waiting for the whole thing.

        Normal (/chat):        request -> [wait for the full answer] -> response
        Streaming (/stream):   request -> response arrives in small chunks,
                                as the model generates them (like watching
                                ChatGPT "type" live in a browser)

    Note this returns plain text chunks (media_type="text/plain"), not JSON —
    that's normal for a streaming endpoint, since the client is expected to
    just append each chunk as it arrives rather than parse one final object.
    """
    try:
        generator = llm_service.get_ai_response_stream(request.prompt, request.history)
    except llm_service.LLMServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    return StreamingResponse(generator, media_type="text/plain")