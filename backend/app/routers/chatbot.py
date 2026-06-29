import logging
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from uuid import UUID
from app.database import get_db
from app.core.response import success_response, error_response
from app.core.rbac import get_current_user, CurrentUser
from app.schemas.chatbot import ChatbotMessageCreate, ChatbotMessageResponse
from app.services.chatbot_service import ChatbotService

logger = logging.getLogger("app.routers.chatbot")
router = APIRouter(prefix="/chatbot", tags=["Chatbot"])

@router.post("/message", status_code=status.HTTP_201_CREATED)
def log_chat_message(
    message_in: ChatbotMessageCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    logger.info(f"Received chatbot message payload for session: {message_in.session_id}")
    try:
        dummy_ai_response = "This is a placeholder response until the LLM generation chain is integrated."
        new_message = ChatbotService.log_message(
            db=db,
            message_data=message_in,
            user_id=UUID(current_user.user_id),
            ai_response=dummy_ai_response,
            resolved_intent="policy_query"
        )
        data_payload = ChatbotMessageResponse.model_validate(new_message).model_dump()
        return success_response(data=data_payload, status_code=201)
    except Exception as e:
        logger.error(f"Router failed to log chat message: {str(e)}")
        return error_response(message="Could not process chat message entry.", status_code=400)

@router.get("/history/{session_id}")
def get_chat_history(
    session_id: UUID,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    logger.info(f"Received request to pull chat history log records for session: {session_id}")
    try:
        history = ChatbotService.get_session_history(db=db, session_id=session_id)
        data_payload = [ChatbotMessageResponse.model_validate(msg).model_dump() for msg in history]
        return success_response(data=data_payload)
    except Exception as e:
        logger.error(f"Router failed to fetch chat history log records: {str(e)}")
        return error_response(message="Could not retrieve conversation history.", status_code=500)