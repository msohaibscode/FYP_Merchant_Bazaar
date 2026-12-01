from pydantic import BaseModel, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime


class StoreKnowledgeUpdate(BaseModel):
    salesman_name: Optional[str] = Field(None, max_length=100)
    salesman_gender: Optional[str] = Field("male", max_length=20)
    business_description: Optional[str] = Field(None, max_length=5000)
    return_policy: Optional[str] = Field(None, max_length=3000)
    sales_pitch: Optional[str] = Field(None, max_length=2000)
    raw_content: Optional[str] = Field(None, max_length=15000)


class StoreKnowledgeResponse(BaseModel):
    id: UUID
    store_id: UUID
    salesman_name: Optional[str] = None
    salesman_gender: Optional[str] = "male"
    business_description: Optional[str] = None
    return_policy: Optional[str] = None
    sales_pitch: Optional[str] = None
    raw_content: Optional[str] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class SalesmanChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    history: List[ChatMessage] = Field(default_factory=list)
    session_id: Optional[str] = Field(None, description="Optional conversation session ID for persistent session context")
    language: Optional[str] = Field("ur-PK", description="Language preference: ur-PK or en-US")


class SalesmanChatResponse(BaseModel):
    reply: str
    spoken_text: str
    suggested_action: Optional[str] = None
    audio_url: Optional[str] = None

