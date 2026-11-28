from functools import lru_cache
from typing import Annotated, Literal
import anthropic
from fastapi import Depends
from pydantic import BaseModel
from config import get_settings
from anthropic.types import MessageParam

SYSTEM_PROMPT = "Kisa ve net cevap ver. Duz metin yaz, markdown kullanma."

class LLMError(Exception):
    pass

class LLMTimeoutError(LLMError):
    pass

class LLMUnavailableError(LLMError):
    pass

class LLMConfigError(LLMError):
    pass

FinishReason = Literal["complete", "truncated", "refused", "other"]

def to_finish_reason(stop_reason: str | None) -> FinishReason:
    match stop_reason:
        case "end_turn" | "stop_sequence":
            return "complete"
        case "max_tokens" | "model_context_window_exceeded":
            return "truncated"
        case "refusal":
            return "refused"
        case _:
            return "other"

def to_message_param(role: str, content: str) -> MessageParam:
    match role:
        case "user":
            return {"role": "user", "content": content}
        case "assistant":
            return {"role": "assistant", "content": content}
        case _:
            raise ValueError(f"Desteklenmeyen rol: {role}")
        
class LLMResult(BaseModel):
    text: str
    model: str
    finish_reason: FinishReason
    input_tokens: int
    output_tokens: int

class LLMService:
    def __init__(self, client: anthropic.AsyncAnthropic, model: str):
        self.client = client
        self.model = model

    async def complete(self, messages: list[dict[str, str]], max_tokens: int) -> LLMResult:
        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=SYSTEM_PROMPT,
                messages=[to_message_param(m["role"], m["content"]) for m in messages],
            )
        except anthropic.APITimeoutError as e:
            raise LLMTimeoutError() from e
        
        except (anthropic.RateLimitError, anthropic.InternalServerError, anthropic.APIConnectionError) as e:
            raise LLMUnavailableError() from e
        
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.PaymentRequiredError, anthropic.NotFoundError) as e:
            raise LLMConfigError() from e
        
        except anthropic.APIStatusError as e:
            raise LLMError() from e
        
        text = "".join(block.text for block in response.content if block.type == "text")
        return LLMResult(
            text = text,
            model = response.model,
            finish_reason=to_finish_reason(response.stop_reason),
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )

@lru_cache
def get_client() -> anthropic.AsyncAnthropic:
    settings = get_settings()
    return anthropic.AsyncAnthropic(
        api_key=settings.llm_api_key.get_secret_value(),
        timeout = settings.llm_timeout_seconds,
    )

def get_llm_service() -> LLMService:
    return LLMService(client= get_client(), model= get_settings().llm_model)

LLMDep = Annotated[LLMService, Depends(get_llm_service)]
