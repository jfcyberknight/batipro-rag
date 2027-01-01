import asyncio
import os
import time
from pathlib import Path

import inngest
import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="BâtiPro Construction — Assistant RAG",
    page_icon="🏗️",
    layout="centered",
)


@st.cache_resource
def get_inngest_client() -> inngest.Inngest:
    return inngest.Inngest(app_id="batipro_rag_app", is_production=False)


def save_uploaded_pdf(uploaded_file) -> Path:
    uploads_dir = Path("uploads")
    uploads_dir.mkdir(parents=True, exist_ok=True)
    file_path = uploads_dir / uploaded_file.name
    file_path.write_bytes(uploaded_file.getbuffer())
    return file_path


async def send_rag_ingest_event(pdf_path: Path) -> str:
    client = get_inngest_client()
    result = await client.send(
        inngest.Event(
            name="rag/ingest_pdf",
            data={
                "pdf_path": str(pdf_path.resolve()),
                "source_id": pdf_path.name,
            },
        )
    )
    return result[0]


async def send_rag_query_event(question: str, top_k: int) -> str:
    client = get_inngest_client()
    result = await client.send(
        inngest.Event(
            name="rag/query_pdf_ai",
            data={
                "question": question,
                "top_k": top_k,
            },
        )
    )
    return result[0]


def _inngest_api_base() -> str:
    return os.getenv("INNGEST_API_BASE", "http://127.0.0.1:8288/v1")


def fetch_runs(event_id: str) -> list[dict]:
    url = f"{_inngest_api_base()}/events/{event_id}/runs"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    return data.get("data", [])


def wait_for_run_output(
    event_id: str,
    timeout_s: float = 120.0,
    poll_interval_s: float = 0.5,
) -> dict:
    start = time.time()
    last_status = None
    while True:
        runs = fetch_runs(event_id)
        if runs:
            run = runs[0]
            status = run.get("status")
            last_status = status or last_status
            if status in ("Completed", "Succeeded", "Success", "Finished"):
                return run.get("output") or {}
            if status in ("Failed", "Cancelled"):
                raise RuntimeError(f"Exécution Inngest terminée avec le statut : {status}")
        if time.time() - start > timeout_s:
            raise TimeoutError(
                f"Délai dépassé en attendant la réponse Inngest (dernier statut : {last_status})"
            )
        time.sleep(poll_interval_s)


st.title("🏗️ BâtiPro Construction Inc.")
st.caption("Assistant documentaire RAG (FastAPI • Inngest • LlamaIndex • Qdrant • Gemini)")

st.divider()

# --- Section 1 : Ingestion de documents ---
st.header("1. Importer un document PDF")

sample_dir = Path("data/sample_pdfs")
sample_pdfs = sorted(sample_dir.glob("*.pdf")) if sample_dir.exists() else []

if sample_pdfs:
    with st.expander("📁 Documents de démonstration BâtiPro disponibles", expanded=False):
        st.write(
            "Vous pouvez indexer en un clic les documents de notre entreprise fictive :"
        )
        for pdf in sample_pdfs:
            col1, col2 = st.columns([3, 1])
            col1.write(f"• `{pdf.name}`")
            if col2.button("Indexer", key=f"ingest_{pdf.name}"):
                with st.spinner(f"Envoi de {pdf.name} vers Inngest..."):
                    event_id = asyncio.run(send_rag_ingest_event(pdf))
                st.success(f"Ingestion déclenchée pour `{pdf.name}` (event: `{event_id}`).")

uploaded = st.file_uploader(
    "Téléverser un PDF (devis, guide sécurité, manuel qualité...)",
    type=["pdf"],
    accept_multiple_files=False,
)

if uploaded is not None:
    with st.spinner("Sauvegarde et déclenchement de l'ingestion..."):
        path = save_uploaded_pdf(uploaded)
        event_id = asyncio.run(send_rag_ingest_event(path))
        time.sleep(0.3)
    st.success(f"Ingestion déclenchée pour : `{path.name}` (event: `{event_id}`)")
    st.caption("Vous pouvez suivre l'exécution dans le tableau de bord Inngest (http://127.0.0.1:8288).")

st.divider()

# --- Section 2 : Questions / Réponses ---
st.header("2. Poser une question sur vos documents")

with st.form("rag_query_form"):
    question = st.text_input(
        "Votre question",
        placeholder="Ex : Quels sont les EPI obligatoires sur le chantier Horizon ?",
    )
    top_k = st.number_input(
        "Nombre de passages à récupérer (top_k)",
        min_value=1,
        max_value=20,
        value=5,
        step=1,
    )
    submitted = st.form_submit_button("Interroger l'assistant")

    if submitted and question.strip():
        with st.spinner("Recherche vectorielle et génération de la réponse..."):
            try:
                event_id = asyncio.run(send_rag_query_event(question.strip(), int(top_k)))
                output = wait_for_run_output(event_id)
                answer = output.get("answer", "")
                sources = output.get("sources", [])
                num_contexts = output.get("num_contexts", 0)
                requires_review = output.get("requires_human_review", False)
                review_reasons = output.get("review_reasons", [])

                if requires_review:
                    reasons_text = ", ".join(review_reasons) if review_reasons else "vérification requise"
                    st.warning(
                        f"⚠️ Validation humaine recommandée avant envoi externe ({reasons_text})."
                    )

                st.subheader("Réponse")
                st.write(answer or "(Aucune réponse générée)")

                if sources:
                    st.caption(f"Sources ({num_contexts} extraits utilisés) :")
                    for s in sources:
                        st.write(f"- `{s}`")
            except (requests.RequestException, RuntimeError, TimeoutError) as exc:
                st.error(f"Erreur lors de la requête : {exc}")
