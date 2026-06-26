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
def send_chatbot_message(message_in: ChatbotMessageCreate, db: Session = Depends(get_db)):
    # Explicitly using the static User ID placeholder provided in your original template
    dummy_user_id = UUID("00000000-0000-0000-0000-000000000000")
    logger.info(f"Processing live chatbot response query for session: {message_in.session_id}")
    
    try:
        # Calls your new service layer function which handles:
        # 1. Semantic HNSW search via match_policy_chunks in Supabase
        # 2. Context assembly
        # 3. Model completion with Gemini (gemini-2.5-flash)
        # 4. Recording transaction to the database
        processed_message = ChatbotService.generate_chat_response(
            db=db,
            message_data=message_in,
            user_id=dummy_user_id
        )
        
        # Validates output and formats the standard JSON envelope
        data_payload = ChatbotMessageResponse.model_validate(processed_message).model_dump()
        return success_response(data=data_payload, status_code=201)
        
    except Exception as e:
        logger.error(f"Router failed to generate or log live chatbot response: {str(e)}")
        return error_response(message="Could not process chat message entry.", status_code=400)

@router.get("/history/{session_id}")
def get_chat_history(session_id: UUID, db: Session = Depends(get_db)):
    logger.info(f"Received request to pull chat history log records for session: {session_id}")
    try:
        history = ChatbotService.get_session_history(db=db, session_id=session_id)
        data_payload = [ChatbotMessageResponse.model_validate(msg).model_dump() for msg in history]
        return success_response(data=data_payload)
    except Exception as e:
        logger.error(f"Router failed to fetch chat history log records: {str(e)}")
        return error_response(message="Could not retrieve conversation history.", status_code=500)