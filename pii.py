import re
from dataclasses import dataclass

EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE_RE = re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")
SIN_RE = re.compile(r"\b\d{3}[-\s]?\d{3}[-\s]?\d{3}\b")  # NAS canadien
POSTAL_RE = re.compile(
    r"\b[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z][ -]?\d[ABCEGHJ-NPRSTV-Z]\d\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class MaskedTextResult:
    """Result of PII redaction before sending text to an external LLM."""

    masked_text: str
    redactions: int


def mask_pii(text: str) -> MaskedTextResult:
    """Mask personal information (Loi 25) before external LLM calls."""
    redactions = 0

    def _sub(current: str, pattern: re.Pattern[str], token: str) -> str:
        nonlocal redactions
        updated, count = pattern.subn(token, current)
        redactions += count
        return updated

    masked = _sub(text, EMAIL_RE, "[EMAIL_REDACTED]")
    masked = _sub(masked, PHONE_RE, "[PHONE_REDACTED]")
    masked = _sub(masked, SIN_RE, "[NAS_REDACTED]")
    masked = _sub(masked, POSTAL_RE, "[POSTAL_REDACTED]")
    return MaskedTextResult(masked_text=masked, redactions=redactions)
