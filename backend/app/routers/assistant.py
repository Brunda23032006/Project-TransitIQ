from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services import assistant_service

router = APIRouter(prefix="/assistant", tags=["AI Transport Assistant"])


class ChatRequest(BaseModel):
    message: str = Field(..., examples=["Can I board at Mysore Palace today?"])


class ChatResponse(BaseModel):
    reply: str
    intents: list[str]
    entities: dict
    cards: list[dict]
    timestamp: str


@router.post("/chat", response_model=ChatResponse, summary="Chat with grounded Transport AI Assistant")
def chat_with_assistant(payload: ChatRequest, db: Session = Depends(get_db)):
    return assistant_service.process_chat_message(db, payload.message)
