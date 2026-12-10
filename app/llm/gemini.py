import os
import httpx
from .base import LLM, LLMError


class GeminiLLM(LLM):
    name = "gemini"

    def __init__(self, model=None):
        self.model = model or os.getenv("LLM_MODEL") or "gemini-2.5-flash"
        self.key = os.getenv("GEMINI_API_KEY", "").strip()

    def generate(self, messages, system=""):
        contents = [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in messages
        ]
        body = {"contents": contents}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        try:
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                headers={"x-goog-api-key": self.key, "Content-Type": "application/json"},
                json=body,
                timeout=90,
            )
        except Exception as e:  # noqa: BLE001
            raise LLMError(f"gemini network error: {e}") from e
        if r.status_code >= 400:
            raise LLMError(f"gemini HTTP {r.status_code}: {r.text[:300]}")
        try:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:  # noqa: BLE001
            raise LLMError(f"gemini bad response: {r.text[:300]}") from e