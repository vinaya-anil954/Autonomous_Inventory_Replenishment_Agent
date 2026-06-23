import logging
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from uuid import UUID

from app.database import get_db
from app.core.response import success_response, error_response
from app.schemas.chatbot import ChatbotMessageCreate, ChatbotMessageResponse
from app.services.chatbot_service import ChatbotService

logger = logging.getLogger("app.routers.chatbot")
router = APIRouter(prefix="/chatbot", tags=["Chatbot"])

@router.post("/message", status_code=status.HTTP_201_CREATED)
def log_chatbot_message(message_in: ChatbotMessageCreate, db: Session = Depends(get_db)):
    dummy_user_id = UUID("11111111-1111-1111-1111-111111111111")
    
    logger.info(f"Received request to log chatbot message for session: {message_in.session_id}")
    try:
        resolved_intent = "CHECK_INVENTORY_LEVEL"
        
        new_msg = ChatbotService.log_message(
            db=db, 
            message_data=message_in, 
            user_id=dummy_user_id, 
            resolved_intent=resolved_intent
        )
        data_payload = ChatbotMessageResponse.from_orm(new_msg).dict()
        return success_response(data=data_payload, status_code=201)
    except Exception as e:
        logger.error(f"Router failed to log chatbot conversation message: {str(e)}")
        return error_response(message="Could not record chat transaction history entry.", status_code=400)

@router.get("/history/{session_id}")
def get_session_history(session_id: UUID, db: Session = Depends(get_db)):
    logger.info(f"Received request to retrieve history records for session ID: {session_id}")
    history = ChatbotService.get_session_history(db=db, session_id=session_id)
    data_payload = [ChatbotMessageResponse.from_orm(m).dict() for m in history]
    return success_response(data=data_payload)