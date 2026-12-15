"""Chat endpoint — POST /api/chat (GUIDE.md, Phases 1–2).

Goal: accept a list of chat messages, send them to a model through your LLM
provider, and stream the reply back to the browser so it appears token by token.

What to build here:
  - A `POST /api/chat` route.
  - Read and validate the request body (design the schema in
    backend/schemas/chat.py).
  - Call your provider's streaming chat method (backend/core/llm/).
  - Return the chunks as a live stream.

Why stream? Local models generate one token at a time; streaming makes the UI
feel instant instead of waiting for the whole answer. Server-Sent Events
(media_type "text/event-stream") is the simplest transport the browser can read
incrementally — each frame looks like  `data: <text>\n\n`.

Keep this route THIN: parse the request, call core, stream the result. All the
real model logic belongs in core/llm/, not here.

"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from backend.api.deps import get_store, provider
from backend.core.conversations.store import (
    ConversationNotFoundError,
    ConversationNotValid,
    ConversationStore,
)
from backend.core.llm.base import Message
from backend.schemas.chat import ChatRequest

router = APIRouter(tags=["chat"])


@router.post("/chat")
async def chat(
    req: ChatRequest, store: ConversationStore = Depends(get_store)
) -> StreamingResponse:
    """Accept a list of messages, send them to the model, and stream the reply back."""

    # Loading Chat
    conv = None
    if req.conversation_id:
        try:
            conv = await asyncio.to_thread(store.get, req.conversation_id)
        except ConversationNotValid:
            raise HTTPException(status_code=422, detail="Broken conversation: not valid.") from None
        except ConversationNotFoundError:
            raise HTTPException(
                status_code=404, detail=f"Conversation {req.conversation_id} not found."
            ) from None

    to_send = req.messages
    if conv and conv.system_prompt:
        # Prepend the system prompt as a system message if it exists
        to_send = [Message(role="system", content=conv.system_prompt)] + req.messages

    async def event_stream():
        # Each SSE frame carries ONE line of JSON. Raw text would break the
        # framing: model chunks often contain "\n" (new paragraphs), and SSE
        # treats a blank line as "end of event" — so the newlines got lost.
        # json.dumps escapes them, and the `kind` field gets the frontend ready
        # now the provider labels the chunks with "text", "thinking", and "done"
        # so the UI can show them differently.
        parts: list[str] = []
        saw_done = False
        failed = False
        try:
            async for chunk in provider.stream_chat(to_send, req.model, req.think):
                if chunk.kind == "text":
                    # The provider sent a text chunk; append it to the list of parts
                    parts.append(chunk.text)
                if chunk.kind == "done":
                    # The provider finished the reply; send the final chunk
                    # and records done so the browser knows the stream ended.
                    saw_done = True
                yield f"data: {chunk.model_dump_json(exclude_none=True)}\n\n"

        except Exception as exc:  # `exc`, not `exec` — that name is a Python builtin
            failed = True
            yield f"data: {json.dumps({'kind': 'error', 'message': str(exc)})}\n\n"
        if not saw_done:
            # If the provider didn't yield a "done" chunk,
            # send one now so the browser always knows the stream ended.
            yield f"data: {json.dumps({'kind': 'done'})}\n\n"

        reply = "".join(parts).strip()
        if conv and not failed and reply:
            # If the conversation exists and the request was successful,
            # save the messages to the conversation store.
            conv.messages = [*req.messages, Message(role="assistant", content=reply)]
            await asyncio.to_thread(store.save, conv)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
