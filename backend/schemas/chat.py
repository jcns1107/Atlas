"""Chat request/response models (GUIDE.md, Phases 1–2).

Pydantic models validate the JSON coming from the browser, so your route
handlers receive typed, checked data instead of raw dicts. If a request is
malformed, FastAPI rejects it for you with a clear error.

What you'll likely need:
  - A Message     : role ("system" | "user" | "assistant") + content (str).
  - A ChatRequest : a list of messages, an optional model name, a stream flag.

"""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.core.llm.base import Message


class ChatRequest(BaseModel):
    """Body of POST /api/chat. If `model` is omitted, the default from settings is used."""

    # The unique identifier of the conversation, which can be None if not specified.
    conversation_id: str | None = Field(
        default=None, description="Saved chat this message belongs to, if any."
    )

    # A list of messages in the chat, which must contain at least one message.
    messages: list[Message] = Field(min_length=1, description="A list of messages in the chat.")

    # An optional model name for the chat request, which can be None if not specified.
    model: str | None = Field(default=None, description="Optional model name")

    # A boolean flag indicating whether to stream the response, which defaults to True.
    stream: bool = Field(default=True, description="Whether to stream the response")

    think: bool | None = Field(
        default=None, description="Whether to enable thinking mode (if supported by the model)"
    )
