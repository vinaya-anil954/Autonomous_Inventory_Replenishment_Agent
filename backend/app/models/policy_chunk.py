from sqlalchemy import Column, String, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from pgvector.sqlalchemy import Vector
from app.models.base import Base

class PolicyChunk(Base):
    __tablename__ = "policy_document_chunks"

    chunk_id = Column(UUID(as_uuid=True), primary_key=True, index=True)
    # ForeignKey omitted — table was created without FK in Supabase SQL editor
    policy_id = Column(UUID(as_uuid=True), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    text_content = Column(String, nullable=False)
    embedding = Column(Vector(768), nullable=False)   # Google text-embedding-004: 768-dim