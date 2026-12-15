from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from backend.api.deps import get_store
from backend.core.conversations.models import Conversation
from backend.core.conversations.store import (
    ConversationExistsError,
    ConversationNotFoundError,
    ConversationNotValid,
    ConversationStore,
)
from backend.schemas.conversation import (
    ConversationCreate,
    ConversationDetail,
    ConversationSummary,
    ConversationUpdate,
)

router = APIRouter(
    prefix="/conversations", tags=["conversations"], responses={404: {"description": "Not found"}}
)


@router.post("", status_code=201)
def create_conversation(
    body: ConversationCreate, store: ConversationStore = Depends(get_store)
) -> ConversationDetail:
    """Create a new conversation."""

    conversation = Conversation(**body.model_dump(exclude_unset=True))
    try:
        store.create(conversation)
    except ConversationExistsError:
        raise HTTPException(
            status_code=409, detail=f"Conversation {conversation.id} already exists."
        ) from None
    return ConversationDetail(**conversation.model_dump(), size_bytes=store.size(conversation.id))


@router.get("")
def list_conversations(store: ConversationStore = Depends(get_store)) -> list[ConversationSummary]:
    """List all conversations, each with its file size"""
    return [
        ConversationSummary(**c.model_dump(), size_bytes=store.size(c.id)) for c in store.list()
    ]


@router.get("/{conversation_id}")
def get_conversation(
    conversation_id: str, store: ConversationStore = Depends(get_store)
) -> ConversationDetail:
    """Get a conversation by ID."""

    try:
        conversation = store.get(conversation_id)
        return ConversationDetail(
            **conversation.model_dump(), size_bytes=store.size(conversation_id)
        )
    except ConversationNotFoundError:
        raise HTTPException(
            status_code=404, detail=f"Conversation {conversation_id} not found."
        ) from None
    except ConversationNotValid:
        raise HTTPException(
            status_code=422, detail=f"Conversation {conversation_id} is not valid."
        ) from None


@router.patch("/{conversation_id}")
def update_conversation(
    conversation_id: str, body: ConversationUpdate, store: ConversationStore = Depends(get_store)
) -> ConversationDetail:
    """Update a conversation by ID."""

    try:
        conversation = store.get(conversation_id)
        for key, value in body.model_dump(exclude_unset=True).items():
            setattr(conversation, key, value)
        store.save(conversation)
        return ConversationDetail(
            **conversation.model_dump(), size_bytes=store.size(conversation_id)
        )
    except ConversationNotFoundError:
        raise HTTPException(
            status_code=404, detail=f"Conversation {conversation_id} not found."
        ) from None
    except ConversationNotValid:
        raise HTTPException(
            status_code=422, detail=f"Conversation {conversation_id} is not valid."
        ) from None
    except ValidationError as exc:
        raise HTTPException(
            status_code=422, detail=exc.errors(include_context=False, include_url=False)
        ) from None


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: str, store: ConversationStore = Depends(get_store)
) -> None:
    """Delete a conversation by ID."""

    try:
        store.delete(conversation_id)
    except ConversationNotFoundError:
        raise HTTPException(
            status_code=404, detail=f"Conversation {conversation_id} not found."
        ) from None
