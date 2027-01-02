from pii import mask_pii


def test_mask_pii_redacts_email_phone_sin_and_postal_code() -> None:
    raw = (
        "Contact Jean Tremblay à jean.tremblay@example.ca ou au 514-555-0199. "
        "NAS: 123-456-789, adresse G1R 4P5."
    )
    result = mask_pii(raw)

    assert "[EMAIL_REDACTED]" in result.masked_text
    assert "[PHONE_REDACTED]" in result.masked_text
    assert "[NAS_REDACTED]" in result.masked_text
    assert "[POSTAL_REDACTED]" in result.masked_text
    assert "jean.tremblay@example.ca" not in result.masked_text
    assert "514-555-0199" not in result.masked_text
    assert "123-456-789" not in result.masked_text
    assert "G1R 4P5" not in result.masked_text
    assert result.redactions == 4


def test_mask_pii_clean_text_has_zero_redactions() -> None:
    raw = "Quels sont les EPI obligatoires sur le chantier Horizon ?"
    result = mask_pii(raw)

    assert result.masked_text == raw
    assert result.redactions == 0
