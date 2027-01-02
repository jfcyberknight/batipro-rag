from main import build_chunk_id


def test_build_chunk_id_is_deterministic() -> None:
    first = build_chunk_id("guide_securite_chantier_batipro.pdf", 0)
    second = build_chunk_id("guide_securite_chantier_batipro.pdf", 0)
    assert first == second


def test_build_chunk_id_differs_across_sources_and_indices() -> None:
    id_a0 = build_chunk_id("doc_a.pdf", 0)
    id_a1 = build_chunk_id("doc_a.pdf", 1)
    id_b0 = build_chunk_id("doc_b.pdf", 0)

    assert len({id_a0, id_a1, id_b0}) == 3
