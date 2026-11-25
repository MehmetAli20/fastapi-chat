import sys
import anthropic
from config import get_settings

settings = get_settings()
client = anthropic.Anthropic(
    api_key=settings.llm_api_key.get_secret_value(),
    timeout = settings.llm_timeout_seconds,
)

if len(sys.argv) > 1 and sys.argv[1] == "models":
    for model in client.models.list():
        print(model.id, "-", model.display_name)
    sys.exit(0)

response = client.messages.create(
    model = settings.llm_model,
    max_tokens = 16000,
    messages = [{"role": "user", "content": "FastAPI nedir? Tek cumleyle anlat."}]
)

for block in response.content:
    if block.type == "text":
        print(block.text)

print("stop reason:", response.stop_reason)
print("usage:" , response.usage)