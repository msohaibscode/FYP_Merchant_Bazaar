import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class StoreKnowledge(Base):
    """
    RAG Knowledge base for an individual store's AI Salesman.
    Stores store details, selling pitch, return/refund policies, discount limit, and raw document text.
    """
    __tablename__ = "store_knowledge"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    store_id = Column(UUID(as_uuid=True), ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, unique=True)
    business_description = Column(Text, nullable=True)
    return_policy = Column(Text, nullable=True)
    sales_pitch = Column(Text, nullable=True)
    raw_content = Column(Text, nullable=True)
    salesman_name = Column(String(100), nullable=True)
    salesman_gender = Column(String(20), default="male", nullable=True)
    voice_mode = Column(String(20), default="pipeline", server_default="pipeline", nullable=False)
    max_discount_percent = Column(Integer, default=0, server_default="0", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

