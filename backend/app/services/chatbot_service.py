import logging
from sqlalchemy.orm import Session
from app.models.chatbot_message import ChatbotMessage
from app.schemas.chatbot import ChatbotMessageCreate
from uuid import UUID

logger = logging.getLogger("app.services.chatbot_service")

class ChatbotService:
    @staticmethod
    def log_message(db: Session, message_data: ChatbotMessageCreate, user_id: UUID, ai_response: str, resolved_intent: str = None) -> ChatbotMessage:
        logger.info(f"Logging chatbot session entry for session: {message_data.session_id} by user: {user_id}")
        try:
            db_message = ChatbotMessage(
                session_id=message_data.session_id,
                user_id=user_id,
                message_text=message_data.message_text,
                ai_response=ai_response,
                resolved_intent=resolved_intent
            )
            db.add(db_message)
            db.commit()
            db.refresh(db_message)
            logger.info(f"Successfully recorded chat message row ID: {db_message.message_id}")
            return db_message
        except Exception as e:
            logger.error(f"Failed to save message interaction to database for session {message_data.session_id}: {str(e)}")
            db.rollback()
            raise e

    @staticmethod
    def get_session_history(db: Session, session_id: UUID) -> list[ChatbotMessage]:
        logger.info(f"Retrieving historical log records for chat session ID: {session_id}")
        return db.query(ChatbotMessage).filter(ChatbotMessage.session_id == session_id).order_by(ChatbotMessage.created_at.asc()).all()