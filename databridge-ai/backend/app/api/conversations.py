from fastapi import APIRouter, Response

from app.api.deps import AppServices, Owner
from app.models.conversations import Conversation, ConversationDetail

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])


@router.get("")
def list_conversations(owner: Owner, service: AppServices) -> list[Conversation]:
    return service.conversations.list(owner)


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str, owner: Owner, service: AppServices) -> ConversationDetail:
    return service.conversations.get(owner, conversation_id)


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, owner: Owner, service: AppServices) -> Response:
    service.conversations.delete(owner, conversation_id)
    return Response(status_code=204)
