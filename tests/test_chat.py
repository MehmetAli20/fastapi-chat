import pytest
from fastapi.testclient import TestClient

from llm import (
    FinishReason,
    LLMConfigError,
    LLMError,
    LLMResult,
    LLMTimeoutError,
    LLMUnavailableError,
    get_llm_service,
    to_finish_reason,
)
from main import app

client = TestClient(app)
BODY = {"messages": [{"role": "user", "content": "Merhaba"}]}


class FakeLLM:
    def __init__(self):
        self.error: Exception | None = None
        self.calls = 0
        self.finish_reason: FinishReason = "complete"

    async def complete(self, messages: list[dict[str, str]], max_tokens: int) -> LLMResult:
        self.calls += 1
        if self.error:
            raise self.error
        return LLMResult(text="sahte cevap", model="fake-model", finish_reason=self.finish_reason, input_tokens=5, output_tokens=3)


@pytest.fixture
def fake_llm():
    fake = FakeLLM()
    app.dependency_overrides[get_llm_service] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


def test_chat_returns_reply(fake_llm):
    response = client.post("/chat", json=BODY)
    assert response.status_code == 200
    assert response.json()["reply"] == "sahte cevap"
    assert fake_llm.calls == 1


@pytest.mark.parametrize("role", ["system", "assistant"])
def test_bad_first_message_never_reaches_llm(fake_llm, role):
    response = client.post("/chat", json={"messages": [{"role": role, "content": "x"}]})
    assert response.status_code == 422
    assert fake_llm.calls == 0


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (LLMTimeoutError(), 504),
        (LLMUnavailableError(), 503),
        (LLMConfigError(), 500),
        (LLMError(), 502),
    ],
)
def test_llm_errors_map_to_status(fake_llm, error, expected_status):
    fake_llm.error = error
    response = client.post("/chat", json=BODY)
    assert response.status_code == expected_status


def test_unavailable_sets_retry_after(fake_llm):
    fake_llm.error = LLMUnavailableError()
    response = client.post("/chat", json=BODY)
    assert response.headers["retry-after"] == "10"


def test_truncated_reply_is_still_200(fake_llm):
    fake_llm.finish_reason = "truncated"
    response = client.post("/chat", json=BODY)
    assert response.status_code == 200
    assert response.json()["finish_reason"] == "truncated"


@pytest.mark.parametrize(
    ("stop_reason", "expected"),
    [
        ("end_turn", "complete"),
        ("max_tokens", "truncated"),
        ("model_context_window_exceeded", "truncated"),
        ("refusal", "refused"),
        ("tool_use", "other"),
        (None, "other"),
    ],
)
def test_to_finish_reason(stop_reason, expected):
    assert to_finish_reason(stop_reason) == expected
