from dataclasses import dataclass, field


@dataclass(frozen=True)
class ReviewDecision:
    """Deterministic human-in-the-loop review decision."""

    requires_human_review: bool
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ReviewPolicy:
    """Policy thresholds triggering mandatory human review."""

    max_auto_approve_amount_cad: float = 1000.0
    min_contexts: int = 1
    high_risk_keywords: tuple[str, ...] = (
        "urgent",
        "litige",
        "légal",
        "contrat",
        "remboursement",
        "rabais",
        "accident",
        "cnesst",
    )


DEFAULT_REVIEW_POLICY = ReviewPolicy()


def evaluate_human_review(
    text: str,
    *,
    num_contexts: int | None = None,
    estimated_amount_cad: float | None = None,
    redactions: int = 0,
    policy: ReviewPolicy = DEFAULT_REVIEW_POLICY,
) -> ReviewDecision:
    """Deterministically evaluate whether a query or submission needs human review."""
    reasons: list[str] = []

    if (
        estimated_amount_cad is not None
        and estimated_amount_cad >= policy.max_auto_approve_amount_cad
    ):
        reasons.append(f"amount_above_threshold_{int(policy.max_auto_approve_amount_cad)}")

    if num_contexts is not None and num_contexts < policy.min_contexts:
        reasons.append("insufficient_rag_contexts")

    if redactions > 0:
        reasons.append("pii_detected_before_llm")

    normalized = text.lower()
    for keyword in policy.high_risk_keywords:
        if keyword.lower() in normalized:
            reasons.append(f"keyword_{keyword}")

    return ReviewDecision(
        requires_human_review=len(reasons) > 0,
        reasons=reasons,
    )
