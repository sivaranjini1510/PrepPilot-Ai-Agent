from .base import LLM, LLMError
from .mock import MockLLM


def get_llm(provider: str | None = None) -> LLM:
    """Single switch point for the model: set LLM_PROVIDER in .env."""
    from app import config
    p = (provider or config.provider()).lower()
    if p == "claude":
        from .claude import ClaudeLLM
        return ClaudeLLM()
    if p == "gemini":
        from .gemini import GeminiLLM
        return GeminiLLM()
    if p == "openai":
        from .openai import OpenAILLM
        return OpenAILLM()
    if p == "ollama":
        from .ollama import OllamaLLM
        return OllamaLLM()
    return MockLLM()


__all__ = ["LLM", "LLMError", "MockLLM", "get_llm"]
