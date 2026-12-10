import os
import httpx
from .base import LLM, LLMError


class ClaudeLLM(LLM):
    name = "claude"

    def __init__(self, model=None):
        self.model = model or os.getenv("LLM_MODEL") or "claude-sonnet-4-5"
        self.key = os.getenv("ANTHROPIC_API_KEY", "")

    def generate(self, messages, system=""):
        try:
            r = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": self.key, "anthropic-version": "2023-06-01"},
                json={"model": self.model, "max_tokens": 1000, "system": system, "messages": messages},
                timeout=60,
            )
            r.raise_for_status()
            return r.json()["content"][0]["text"]
        except Exception as e:  # noqa: BLE001
            raise LLMError(f"claude: {e}") from e
