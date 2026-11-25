from datetime import UTC, datetime
from enum import Enum
from fastapi import FastAPI, HTTPException, Request, status, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Annotated
from config import Settings, get_settings


app = FastAPI()

SettingsDep = Annotated[Settings, Depends(get_settings)]

FAKE_CONVERSATIONS = {1: "Ilk sohbet", 2: "Ikinci sohbet"}
class LLMUnavailableError(Exception):
    pass

class Role(str, Enum):
    user = "user"
    assistant = "assistant"
    system = "system"

class Message(BaseModel):
    role: Role
    content: str = Field(min_length=1, max_length=4000)

class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1)
    max_tokens: int = Field(default=256, gt=0, le=1024)

class ChatResponse(BaseModel):
    reply: str
    model: str
    message_count: int
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

@app.exception_handler(LLMUnavailableError)
async def llm_unavailable_exception_handler(request: Request, exc: LLMUnavailableError):
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "LLM service is currently unavailable. Please try again later."},
    )

@app.get("/info")
async def get_info(settings: SettingsDep):
    return {"app": settings.app_name, "model": settings.llm_model,"key": settings.llm_api_key, "timeout": settings.llm_timeout_seconds }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

@app.get("/")
async def root():
    return {"message": "Hello, World!"}

@app.get("/conversations/me")
async def my_conversations():
    return {"owner": "current user"}

@app.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: int, limit: int = 10, q: str | None = None, stream: bool = False):
    if conversation_id not in FAKE_CONVERSATIONS:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"conversation_id": conversation_id, "limit": limit, "q": q, "stream": stream}

@app.get("/roles/{role}")
async def get_role(role: Role):
    return {"role": role, "is_system": role is Role.system}

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, settings: SettingsDep):
    last = request.messages[-1]
    
    if last.content == "fail":
        raise LLMUnavailableError()
    if last.content == "crash":
        raise ValueError("db baglantisi koptu")
    
    return{
        "reply": f"echo: {last.content}",
        "model": settings.llm_model,
        "message_count": len(request.messages),
        "internal_note": "bu alan disari sizmamali",
    }