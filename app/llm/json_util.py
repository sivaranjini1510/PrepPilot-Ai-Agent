"""Robust 'LLM returns JSON' helper: strips fences, finds the first JSON value, retries."""
import json
import re

from app.safety.guardrails import safe_generate


def is_real(llm) -> bool:
    return getattr(llm, "name", "mock") != "mock"


def extract_json(text):
    if not text:
        return None
    t = re.sub(r"```(?:json)?", "", text)
    cands = sorted((t.find(o), o, c) for o, c in (("{", "}"), ("[", "]")) if t.find(o) != -1)
    for start, _, closer in cands:
        end = t.rfind(closer)
        if end > start:
            try:
                return json.loads(t[start:end + 1])
            except ValueError:
                continue
    return None


def ask_json(llm, prompt, system="", attempts=2):
    """Returns parsed JSON or None (caller must have a fallback)."""
    sys_ = (system + "\n" if system else "") + "Respond with ONLY valid JSON. No prose, no markdown fences."
    for _ in range(attempts):
        text, ok = safe_generate(llm, [{"role": "user", "content": prompt}], sys_, retries=2, base_delay=0.3)
        if not ok:
            return None
        obj = extract_json(text)
        if obj is not None:
            return obj
    return None
