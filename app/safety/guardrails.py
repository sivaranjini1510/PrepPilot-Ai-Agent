"""Input sanitisation, prompt-injection screening, PII redaction, resilient LLM calls."""
import logging
import re
import time

log = logging.getLogger("preppilot.safety")

MAX_INPUT_CHARS = 4000
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{6,}\d(?!\w)")
INJECTION = [
    r"ignore (all |any |the )?(previous|prior|above) (instructions|rules|prompts?)",
    r"disregard (all |any |the )?(previous|prior|above|system)",
    r"reveal (your |the )?(system )?prompt",
    r"you are now (?!ready)",
    r"(print|show|leak) (your |the )?(system prompt|api key|secrets?)",
    r"</?system>",
    r"act as (an? )?(unrestricted|jailbroken)",
]
INJ_RE = [re.compile(p, re.I) for p in INJECTION]
FALLBACK = ("I couldn't reach my language model just now, but your progress is saved. "
            "Please try this step again in a moment.")


def redact_pii(text: str) -> str:
    text = EMAIL.sub("[email]", text or "")
    return PHONE.sub(lambda m: "[phone]" if sum(c.isdigit() for c in m.group()) >= 8 else m.group(), text)


def check_injection(text: str) -> list[str]:
    return [p.pattern for p in INJ_RE if p.search(text or "")]


def sanitize_input(text: str, max_len: int = MAX_INPUT_CHARS):
    """Returns (clean_text, flags). Never raises on user content."""
    flags = []
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text or "").strip()
    if len(text) > max_len:
        text, flags = text[:max_len], flags + ["truncated"]
    if check_injection(text):
        flags.append("prompt_injection")
        for r in INJ_RE:
            text = r.sub("[removed-instruction]", text)
    return text, flags


def safe_generate(llm, messages, system="", retries=3, base_delay=0.4, sleep=time.sleep):
    """Retry with exponential backoff, then degrade to a safe fallback. Returns (text, ok)."""
    for attempt in range(retries):
        try:
            return llm.generate(messages, system), True
        except Exception as e:  # noqa: BLE001
            log.warning("LLM failure attempt %d/%d: %s", attempt + 1, retries, e)
            if attempt < retries - 1:
                sleep(base_delay * (2 ** attempt))
    return FALLBACK, False
