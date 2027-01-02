import os
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="BâtiPro Construction — Assistant RAG",
    page_icon="🏗️",
    layout="wide",
)


def _api_base() -> str:
    return os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def fetch_documents() -> list[dict]:
    resp = requests.get(f"{_api_base()}/api/documents", timeout=15)
    resp.raise_for_status()
    return resp.json()


def ingest_sample_pdf(sample_name: str) -> dict:
    resp = requests.post(
        f"{_api_base()}/api/ingest",
        params={"sample_name": sample_name},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


def ingest_uploaded_pdf(uploaded_file) -> dict:
    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "application/pdf")}
    resp = requests.post(f"{_api_base()}/api/ingest", files=files, timeout=120)
    resp.raise_for_status()
    return resp.json()


def delete_document(source_id: str) -> dict:
    resp = requests.delete(f"{_api_base()}/api/documents/{source_id}", timeout=30)
    resp.raise_for_status()
    return resp.json()


def query_rag(
    question: str,
    top_k: int,
    source_filter: list[str] | None,
    estimated_amount_cad: float | None,
) -> dict:
    payload = {
        "question": question,
        "top_k": top_k,
        "source_filter": source_filter or None,
        "estimated_amount_cad": estimated_amount_cad,
    }
    resp = requests.post(f"{_api_base()}/api/query", json=payload, timeout=120)
    resp.raise_for_status()
    return resp.json()


def fetch_reviews(status: str | None = None) -> list[dict]:
    params = {"status": status} if status else {}
    resp = requests.get(f"{_api_base()}/api/reviews", params=params, timeout=15)
    resp.raise_for_status()
    return resp.json()


def update_review(query_id: str, status: str, note: str) -> dict:
    resp = requests.patch(
        f"{_api_base()}/api/reviews/{query_id}",
        json={"status": status, "reviewer_note": note or None},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


st.title("🏗️ BâtiPro Construction Inc.")
st.caption(
    "Assistant documentaire RAG — Loi 25 (FastAPI • Inngest • LlamaIndex • Qdrant • Gemini • PostgreSQL)"
)

tab_chat, tab_docs, tab_reviews = st.tabs(
    ["💬 Assistant RAG", "📁 Documents", "🛡️ Révision humaine & Audit"]
)

# --- Onglet 1 : Assistant RAG ---
with tab_chat:
    st.subheader("Poser une question sur vos documents")
    indexed_docs: list[str] = []
    try:
        indexed_docs = [doc["source_id"] for doc in fetch_documents()]
    except requests.RequestException:
        st.info("API non joignable ou Qdrant vide — importez un document dans l'onglet Documents.")

    with st.form("rag_query_form"):
        question = st.text_input(
            "Votre question",
            placeholder="Ex : Quels sont les EPI obligatoires sur le chantier Horizon ?",
        )
        col_a, col_b, col_c = st.columns([2, 1, 1])
        selected_docs = col_a.multiselect(
            "Filtrer par document (optionnel)",
            options=indexed_docs,
        )
        top_k = col_b.number_input("Passages (top_k)", min_value=1, max_value=20, value=5)
        estimated_amount = col_c.number_input(
            "Montant estimé CAD (optionnel)",
            min_value=0.0,
            value=0.0,
            step=100.0,
        )
        submitted = st.form_submit_button("Interroger l'assistant")

    if submitted and question.strip():
        with st.spinner("Masquage PII, recherche Qdrant et génération Gemini..."):
            try:
                amount_val = float(estimated_amount) if estimated_amount > 0 else None
                output = query_rag(
                    question.strip(),
                    int(top_k),
                    selected_docs or None,
                    amount_val,
                )
                if output.get("requires_human_review"):
                    reasons = ", ".join(output.get("review_reasons") or [])
                    st.warning(
                        f"⚠️ Validation humaine requise avant envoi externe ({reasons or 'politique Loi 25'})."
                    )

                st.markdown("### Réponse")
                st.write(output.get("answer") or "(Aucune réponse générée)")

                citations = output.get("citations") or []
                if citations:
                    st.caption(f"Sources ({output.get('num_contexts', 0)} extraits utilisés) :")
                    for cit in citations:
                        page = f" — p. {cit['page_label']}" if cit.get("page_label") else ""
                        st.write(f"- `{cit['source']}`{page}")

                st.caption(
                    f"Tokens Gemini : {output.get('input_tokens', 0)} in / "
                    f"{output.get('output_tokens', 0)} out • "
                    f"Coût estimé : ${output.get('estimated_cost_usd', 0.0):.6f} USD • "
                    f"PII masqués : {output.get('pii_redactions', 0)}"
                )
            except (requests.RequestException, RuntimeError, TimeoutError) as exc:
                st.error(f"Erreur lors de la requête : {exc}")

# --- Onglet 2 : Documents ---
with tab_docs:
    st.subheader("Importer et gérer les documents PDF")

    sample_dir = Path("data/sample_pdfs")
    sample_pdfs = sorted(sample_dir.glob("*.pdf")) if sample_dir.exists() else []
    if sample_pdfs:
        with st.expander("📄 Documents de démonstration BâtiPro", expanded=True):
            for pdf in sample_pdfs:
                c1, c2 = st.columns([4, 1])
                c1.write(f"• `{pdf.name}`")
                if c2.button("Indexer", key=f"ingest_{pdf.name}"):
                    with st.spinner(f"Indexation de {pdf.name}..."):
                        try:
                            res = ingest_sample_pdf(pdf.name)
                            st.success(f"`{pdf.name}` indexé ({res['ingested']} chunks).")
                        except requests.RequestException as exc:
                            st.error(f"Erreur d'indexation : {exc}")

    uploaded = st.file_uploader(
        "Téléverser un PDF (devis, guide sécurité, manuel qualité...)",
        type=["pdf"],
        accept_multiple_files=False,
    )
    if uploaded is not None and st.button("Indexer le PDF téléversé"):
        with st.spinner(f"Indexation de {uploaded.name}..."):
            try:
                res = ingest_uploaded_pdf(uploaded)
                st.success(f"`{uploaded.name}` indexé ({res['ingested']} chunks).")
            except requests.RequestException as exc:
                st.error(f"Erreur d'indexation : {exc}")

    st.divider()
    st.subheader("Documents actuellement indexés dans Qdrant")
    try:
        docs = fetch_documents()
        if not docs:
            st.info("Aucun document indexé pour le moment.")
        for doc in docs:
            c1, c2, c3 = st.columns([4, 2, 1])
            c1.write(f"📄 `{doc['source_id']}`")
            c2.write(f"{doc['chunk_count']} chunk(s)")
            if c3.button("Supprimer", key=f"del_{doc['source_id']}"):
                try:
                    delete_document(doc["source_id"])
                    st.success(f"Document `{doc['source_id']}` supprimé.")
                    st.rerun()
                except requests.RequestException as exc:
                    st.error(f"Erreur de suppression : {exc}")
    except requests.RequestException as exc:
        st.error(f"Impossible de charger la liste des documents : {exc}")

# --- Onglet 3 : Révision humaine & Audit ---
with tab_reviews:
    st.subheader("File de révision humaine & journal d'audit Loi 25")
    status_filter = st.selectbox(
        "Filtrer par statut",
        options=["pending_human_review", "all", "auto_approved", "approved", "rejected"],
        index=0,
    )
    try:
        reviews = fetch_reviews(None if status_filter == "all" else status_filter)
        total_cost = sum(float(r.get("estimated_cost_usd", 0.0)) for r in reviews)
        total_tokens = sum(
            int(r.get("input_tokens", 0)) + int(r.get("output_tokens", 0)) for r in reviews
        )
        m1, m2, m3 = st.columns(3)
        m1.metric("Entrées affichées", len(reviews))
        m2.metric("Tokens Gemini cumulés", total_tokens)
        m3.metric("Coût estimé (USD)", f"${total_cost:.6f}")

        if not reviews:
            st.info("Aucune entrée d'audit pour ce filtre.")
        for item in reviews:
            with st.container(border=True):
                st.write(
                    f"**Statut :** `{item['review_status']}` • **ID :** `{item['id']}` • "
                    f"**PII masqués :** {item.get('pii_redactions', 0)}"
                )
                st.write(f"**Question (sanitisée) :** {item['sanitized_question']}")
                st.write(f"**Réponse :** {item['answer']}")
                if item.get("review_reasons"):
                    st.caption(f"Raisons : {', '.join(item['review_reasons'])}")
                if item["review_status"] == "pending_human_review":
                    note = st.text_input(
                        "Note du réviseur (optionnelle)",
                        key=f"note_{item['id']}",
                    )
                    b1, b2 = st.columns(2)
                    if b1.button("✅ Approuver", key=f"approve_{item['id']}"):
                        update_review(item["id"], "approved", note)
                        st.success("Réponse approuvée.")
                        st.rerun()
                    if b2.button("❌ Rejeter", key=f"reject_{item['id']}"):
                        update_review(item["id"], "rejected", note)
                        st.warning("Réponse rejetée.")
                        st.rerun()
    except requests.RequestException as exc:
        st.error(f"Impossible de charger le journal d'audit : {exc}")
