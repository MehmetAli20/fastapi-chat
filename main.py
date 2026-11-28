from datetime import UTC, datetime
from enum import Enum
from fastapi import FastAPI, HTTPException, Request, status, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from typing import Annotated
from config import Settings, get_settings
import logging
from llm import FinishReason, LLMConfigError, LLMDep, LLMError, LLMTimeoutError, LLMUnavailableError
from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings()
    yield

app = FastAPI(lifespan=lifespan)


logger = logging.getLogger(__name__)

SettingsDep = Annotated[Settings, Depends(get_settings)]

FAKE_CONVERSATIONS = {1: "Ilk sohbet", 2: "Ikinci sohbet"}

class Role(str, Enum):
    user = "user"
    assistant = "assistant"
    system = "system"

class ChatRole(str, Enum):
    user = "user"
    assistant = "assistant"

class Message(BaseModel):
    role: ChatRole
    content: str = Field(min_length=1, max_length=4000)

class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1)
    max_tokens: int = Field(default=1024, gt=0, le=4096)
    @field_validator("messages")
    @classmethod
    def first_message_must_be_user(cls, messages: list[Message]) -> list[Message]:
        if messages[0].role is not ChatRole.user:
            raise ValueError("Ilk mesaj 'user' rolunde olmali")
        return messages
    
class ChatResponse(BaseModel):
    reply: str
    model: str
    message_count: int
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finish_reason: FinishReason
    input_tokens: int
    output_tokens: int

LLM_ERROR_RESPONSES = {
    LLMTimeoutError: (status.HTTP_504_GATEWAY_TIMEOUT, "LLM servisi zamaninda cevap vermedi."),
    LLMUnavailableError: (status.HTTP_503_SERVICE_UNAVAILABLE, "LLM servisi gecici olarak kullanilamiyor."),
    LLMConfigError: (status.HTTP_500_INTERNAL_SERVER_ERROR, "Sunucu yapilandirma hatasi."),
}

@app.exception_handler(LLMError)
async def llm_error_handler(request: Request, exc: LLMError):
    logger.error("LLM cagrisi basarisiz: %s", type(exc).__name__, exc_info=exc)
    status_code, detail = LLM_ERROR_RESPONSES.get(
        type(exc), (status.HTTP_502_BAD_GATEWAY, "LLM servisi beklenmeyen bir cevap verdi.")
    )
    headers = {"Retry-After": "10"} if status_code == status.HTTP_503_SERVICE_UNAVAILABLE else None
    return JSONResponse(status_code=status_code, content={"detail": detail}, headers=headers)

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
async def chat(request: ChatRequest, llm: LLMDep):

    messages = [{"role": m.role.value, "content": m.content} for m in request.messages]
    result = await llm.complete(messages, request.max_tokens)
    return {
        "reply": result.text,
        "model": result.model,
        "message_count": len(request.messages),
        "finish_reason": result.finish_reason,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
    }