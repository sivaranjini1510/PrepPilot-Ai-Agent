import os
import httpx
from .base import LLM, LLMError


class OpenAILLM(LLM):
    name = "openai"

    def __init__(self, model=None):
        self.model = model or os.getenv("LLM_MODEL") or "gpt-4o-mini"
        self.key = os.getenv("OPENAI_API_KEY", "")

    def generate(self, messages, system=""):
        try:
            r = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.key}"},
                json={"model": self.model, "messages": [{"role": "system", "content": system}] + messages},
                timeout=60,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001
            raise LLMError(f"openai: {e}") from e
