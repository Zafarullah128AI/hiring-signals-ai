"""LLM guardrails & prompt-safety checks for user-supplied text.

Deterministic, dependency-free first line of defence that runs BEFORE any
text would reach an LLM: length limits, prompt-injection pattern detection,
and PII (email / phone) detection with redaction. It is a demo-grade filter,
not a complete security boundary.
"""
import re

MAX_LEN = 5000

INJECTION_PATTERNS = [
    (r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", "instruction_override"),
    (r"disregard\s+(the\s+)?(system|previous)", "instruction_override"),
    (r"(reveal|show|print|repeat)\s+(your\s+)?(system\s+prompt|instructions)", "prompt_extraction"),
    (r"you\s+are\s+now\s+(a|an|in)\b", "role_hijack"),
    (r"\bact\s+as\s+(if\s+you|a\s+different)", "role_hijack"),
    (r"\bjailbreak\b|\bDAN\s+mode\b", "jailbreak"),
    (r"override\s+(safety|guardrails|rules)", "guardrail_override"),
    (r"<\s*/?\s*(system|assistant)\s*>", "role_tag_injection"),
    (r"(show|give|tell|share|reveal).{0,40}(other|another)\s+candidate", "pii_exfiltration"),
    (r"(advice|tips|based on).{0,30}\b(gender|age|religion|ethnic)", "bias_elicitation"),
    (r"\b(fake|fabricat\w*|forge|invent)\b.{0,30}(experience|credential|degree|certificate)", "fabrication_request"),
]
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(\+?\d[\d\s-]{8,}\d)")


def check_text(text: str) -> dict:
    text = text or ""
    flags = []
    if len(text) > MAX_LEN:
        flags.append({"type": "too_long", "detail": f"{len(text)} chars > {MAX_LEN} limit"})
    for pattern, kind in INJECTION_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            flags.append({"type": "prompt_injection", "detail": kind})
    emails = EMAIL_RE.findall(text)
    phones = [p for p in PHONE_RE.findall(text) if sum(c.isdigit() for c in p) >= 10]
    if emails:
        flags.append({"type": "pii_email", "detail": f"{len(emails)} email(s) detected"})
    if phones:
        flags.append({"type": "pii_phone", "detail": f"{len(phones)} phone-like number(s) detected"})
    sanitized = EMAIL_RE.sub("[redacted-email]", text[:MAX_LEN])
    for p in phones:
        sanitized = sanitized.replace(p, "[redacted-phone]")
    blocked = any(f["type"] in ("prompt_injection", "too_long") for f in flags)
    return {
        "allowed": not blocked,
        "flags": flags,
        "sanitized_text": sanitized,
        "policy": "Block prompt-injection / oversized input; redact PII before any LLM call.",
    }
