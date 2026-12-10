class LLMError(Exception):
    """Raised by providers on any transport/API failure."""


class LLM:
    name = "base"

    def generate(self, messages: list[dict], system: str = "") -> str:
        """messages: [{'role': 'user'|'assistant', 'content': str}]"""
        raise NotImplementedError
