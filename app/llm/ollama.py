import os
import httpx
from .base import LLM, LLMError


class OllamaLLM(LLM):
    name = "ollama"

    def __init__(self, model=None):
        self.model = model or os.getenv("LLM_MODEL") or "llama3.1"
        self.host = os.getenv("OLLAMA_HOST", "http://localhost:11434")

    def generate(self, messages, system=""):
        try:
            r = httpx.post(
                f"{self.host}/api/chat",
                json={"model": self.model, "stream": False,
                      "messages": [{"role": "system", "content": system}] + messages},
                timeout=120,
            )
            r.raise_for_status()
            return r.json()["message"]["content"]
        except Exception as e:  # noqa: BLE001
            raise LLMError(f"ollama: {e}") from e
