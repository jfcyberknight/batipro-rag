from guardrails import evaluate_human_review


def test_clean_query_does_not_require_human_review() -> None:
    decision = evaluate_human_review(
        "Quelle est la résistance minimale du béton pour les fondations ?",
        num_contexts=3,
        estimated_amount_cad=500.0,
        redactions=0,
    )
    assert decision.requires_human_review is False
    assert decision.reasons == []


def test_amount_above_threshold_triggers_human_review() -> None:
    decision = evaluate_human_review(
        "Soumission pour coulage de dalle.",
        num_contexts=2,
        estimated_amount_cad=1500.0,
    )
    assert decision.requires_human_review is True
    assert "amount_above_threshold_1000" in decision.reasons


def test_missing_contexts_triggers_human_review() -> None:
    decision = evaluate_human_review(
        "Question hors documentation interne.",
        num_contexts=0,
    )
    assert decision.requires_human_review is True
    assert "insufficient_rag_contexts" in decision.reasons


def test_pii_and_high_risk_keywords_trigger_human_review() -> None:
    decision = evaluate_human_review(
        "Urgent : litige sur le contrat suite à un accident CNESST.",
        num_contexts=2,
        redactions=1,
    )
    assert decision.requires_human_review is True
    assert "pii_detected_before_llm" in decision.reasons
    assert "keyword_urgent" in decision.reasons
    assert "keyword_litige" in decision.reasons
    assert "keyword_contrat" in decision.reasons
    assert "keyword_accident" in decision.reasons
    assert "keyword_cnesst" in decision.reasons
