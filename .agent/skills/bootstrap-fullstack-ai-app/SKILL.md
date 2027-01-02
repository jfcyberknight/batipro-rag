---
name: bootstrap-fullstack-ai-app
description: >-
  Guides development, hardening, testing, CI, and deployment of the BâtiPro RAG
  application (Python 3.13, uv, FastAPI, Inngest, LlamaIndex, Qdrant, Google Gemini API
  via Doppler, Streamlit) with Pydantic v2 validation, Pytest unit tests (schemas,
  PII masking, idempotency, human-review guardrails), Ruff linting, GitHub Actions CI,
  Loi 25 security defaults, and dev/staging/main Git workflow. Trigger when extending,
  hardening, testing, or deploying batipro-rag or a similar Python RAG AI app.
---

# BâtiPro Construction — RAG AI App Skill (`bootstrap-fullstack-ai-app`)

Ce skill adapte la stack JF Vallée et les principes de la **Loi 25 (Québec)** au projet **BâtiPro Construction Inc. (`batipro-rag`)** : une application RAG Python de niveau production prête pour un déploiement conteneurisé.

## Principes directeurs (Stack JF Vallée — adapté Python RAG)

- **Langue** : code, identifiants techniques, fichiers de config et logs structurés en anglais ; documentation métier, réponses RAG, commentaires Loi 25 et résumés opérationnels en français.
- **Typage strict** : annotations de type Python 3.13 (`list[...]`, `dict[...]`, `X | None`), validation explicite avec **Pydantic v2** (`custom_types.py`) aux frontières API et Inngest.
- **Déterminisme avant IA** : toujours valider les entrées, masquer les renseignements personnels (PII) et garantir l'idempotence (UUIDv5 déterministe par `source_id:chunk_index`) avant tout appel à l'API Gemini.
- **Human-in-the-loop** : toute soumission, devis ou recommandation critique (montant élevé, faible confiance, présence de PII ou mots-clés contractuels/sécurité sensibles) doit être marquée pour révision humaine avant envoi externe.
- **Gestion des secrets** : aucun secret dans le dépôt ; utiliser **Doppler CLI** (`doppler run -- ...`, projet `gemini-ai`) pour injecter `GEMINI_API_KEY`.
- **Workflow Git protégé** : 3 branches (`dev` → `staging` → `main`), avec **Pull Request obligatoire** sur `main` (aucun `git push` direct).

---

## Architecture & Arborescence du projet (`batipro-rag`)

Ne jamais écraser un fichier existant sans confirmation explicite.

```text
batipro-rag/
├── .agent/
│   └── skills/
│       └── bootstrap-fullstack-ai-app/
│           └── SKILL.md
├── .github/
│   └── workflows/
│       └── ci.yml                  # Ruff + Pytest sur dev, staging, main & PR
├── data/
│   └── sample_pdfs/                # PDF de démonstration BâtiPro
├── tests/
│   ├── test_schemas.py             # Validation Pydantic v2 (custom_types.py)
│   ├── test_pii.py                 # Masquage PII Loi 25 avant appel Gemini
│   ├── test_idempotency.py         # Déduplication UUIDv5 (source_id:index)
│   └── test_guardrails.py          # Règles déterministes human-in-the-loop
├── custom_types.py                 # Modèles Pydantic v2 (RAGChunkAndSrc, RAGQueryResult...)
├── data_loader.py                  # PDFReader, SentenceSplitter, Gemini embeddings (google-genai)
├── vector_db.py                    # Client Qdrant (upsert & query_points)
├── main.py                         # FastAPI (/health) + fonctions Inngest + Gemini chat
├── streamlit_app.py                # Interface web Streamlit
├── generate_sample_pdfs.py         # Générateur des PDF de démo
├── docker-compose.yml              # Qdrant local (ports 6333/6334)
├── Dockerfile                      # Image conteneur multi-stage Python 3.13 + uv
├── pyproject.toml                  # Dépendances Python gérées par uv
├── uv.lock
├── .env.example                    # Variables documentées sans secrets
├── .gitignore
└── README.md
```

---

## 1. Configuration & Secrets (Doppler + Gemini API)

Variables documentées dans `.env.example` (injectées en exécution via Doppler) :

```env
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_CHAT_MODEL=gemini-2.5-flash
GEMINI_EMBED_MODEL=gemini-embedding-001
GEMINI_EMBED_DIM=3072

QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=batipro_docs

INNGEST_API_BASE=http://127.0.0.1:8288/v1
INNGEST_DEV=1
```

Commandes de démarrage local (tout-en-un via Docker Compose + Doppler) :

```powershell
# Démarrer toute la stack en local dans Docker (Qdrant + PostgreSQL + FastAPI + Streamlit)
doppler run -- docker compose up --build -d
```
- API Hello World : http://localhost:8000/
- API Health / Docs : http://localhost:8000/health et http://localhost:8000/docs
- Interface Streamlit : http://localhost:8501
- Qdrant Dashboard : http://localhost:6333/dashboard

*(Mode développement natif sans Docker pour l'app : `docker compose up -d qdrant postgres`, puis `doppler run -- uv run uvicorn main:app --reload --port 8000` et `doppler run -- uv run streamlit run streamlit_app.py`.)*

---

## 2. Garde-fous Loi 25 & Déterminisme avant Gemini

Lorsque vous ajoutez des modules de durcissement dans ce projet (ex. `pii.py` et `guardrails.py`) :

### Masquage PII avant appel LLM (`pii.py`)

Toujours exécuter `mask_pii()` sur les extraits de PDF et questions utilisateur contenant potentiellement des données personnelles avant d'appeler `embed_texts()` ou `client.models.generate_content()` :

```python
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
    masked_text: str
    redactions: int


def mask_pii(text: str) -> MaskedTextResult:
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
```

### Garde-fous Human-in-the-Loop (`guardrails.py`)

Évaluer de manière déterministe si une réponse ou soumission requiert une validation humaine (montant `>= 1000 CAD`, aucun contexte RAG trouvé, PII détectées ou mots-clés à risque : `urgent`, `litige`, `légal`, `contrat`, `remboursement`, `rabais`, `accident`, `CNESST`).

### Idempotence d'ingestion

- L'ingestion dans `main.py` génère des identifiants déterministes `uuid.uuid5(uuid.NAMESPACE_URL, f"{source_id}:{i}")` : ré-ingérer le même PDF met à jour les points existants dans Qdrant sans créer de doublons.
- Le rate limiting Inngest est configuré par `event.data.source_id`.

---

## 3. Tests unitaires & Qualité (Pytest + Ruff)

Ajouter les outils de dev avec `uv add --dev pytest ruff httpx` et maintenir 4 suites ciblées sous `tests/` :

- `tests/test_schemas.py` : valider `RAGChunkAndSrc`, `RAGUpsertResult`, `RAGSearchResult`, `RAGQueryResult` (`custom_types.py`) et l'endpoint `GET /health` via `fastapi.testclient.TestClient`.
- `tests/test_pii.py` : vérifier le masquage des courriels, téléphones nord-américains, NAS et codes postaux canadiens ainsi que le compteur `redactions`.
- `tests/test_idempotency.py` : vérifier que `uuid5(NAMESPACE_URL, f"{source_id}:{i}")` produit des IDs stables pour un même document et distincts pour deux documents différents.
- `tests/test_guardrails.py` : vérifier le déclenchement de `requires_human_review=True` pour montant `>= 1000 CAD`, absence de contextes RAG, PII détectées ou mots-clés sensibles.

Commandes de vérification avant commit :

```powershell
uv run ruff check .
uv run pytest
```

---

## 4. GitHub Actions CI (`.github/workflows/ci.yml`)

```yaml
name: CI

on:
  push:
    branches: ["dev", "staging", "main"]
  pull_request:
    branches: ["staging", "main"]

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v5

      - name: Set up Python 3.13
        run: uv python install 3.13

      - name: Install dependencies
        run: uv sync --frozen --dev

      - name: Lint (Ruff)
        run: uv run ruff check .

      - name: Unit tests (Pytest)
        run: uv run pytest
```

---

## 5. Sécurité, Loi 25 & Workflow Git

- **Aucun secret dans le repo** : `.env` reste dans `.gitignore`. Les clés (`GEMINI_API_KEY`) proviennent de **Doppler** (`gemini-ai` / `dev`, `stg`, `prd`) ou d'un gestionnaire de secrets cloud.
- **Minimisation et masquage PII (Loi 25)** : masquer les PII avant tout envoi à l'API Gemini et ne jamais logger de données personnelles brutes dans Uvicorn/FastAPI.
- **Politique `ask_user` (commandes destructives)** : exiger une confirmation explicite avant toute action destructive (`rm -rf`, suppression de collection Qdrant, `docker volume rm`, `git reset --hard`, `git push --force`, changement de visibilité de dépôt).
- **Branches protégées** :
  - Développer sur `dev` → promouvoir vers `staging` → ouvrir une **Pull Request** vers `main` (protection active sur `main`, `enforce_admins: true`).

---

## 6. Déploiement (Dockerfile & Checklist)

### `Dockerfile` multi-stage (Python 3.13 + `uv`)

```dockerfile
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY custom_types.py data_loader.py vector_db.py main.py ./

FROM python:3.13-slim-bookworm AS runner
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/*.py ./
RUN useradd --create-home appuser
USER appuser
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Checklist pré-mise en ligne & Déploiement Hello World automatique

Dès l'initialisation d'un nouveau projet (avant même d'ajouter des fonctionnalités avancées), configurer et déployer immédiatement un squelette **Hello World** fonctionnel pour valider toute la chaîne CI/CD de bout en bout :

1. **Endpoints de base obligatoires** :
   - `GET /` → `{"message": "Hello World — <Nom Projet>", "status": "ok", "health": "/health", "docs": "/docs"}`
   - `GET /health` → `{"status": "ok", ...}` (HTTP 200)
2. **Configuration automatique du dépôt & secrets** :
   - Automatiser la création des entrées Doppler (`dev`, `stg`, `prd`) sans écraser les secrets existants :
     ```powershell
     doppler login
     .\deploy\setup-doppler.ps1 -Project <projet>
     # Pour un nouveau projet : .\deploy\setup-doppler.ps1 -Project <projet> -CreateProject -GeminiApiKey <CLE>
     ```
   - Créer le dépôt GitHub, les 3 branches (`dev`, `staging`, `main`), protéger `main` (PR obligatoire, `enforce_admins: true`) et activer `.github/workflows/ci.yml`.
3. **Déploiement initial automatique 100 % gratuit (0 \$/mois — 3 options supportées)** :
   - **Option 1 — Google Cloud Run (Always Free, Montréal `northamerica-northeast1`, scale-to-zero)** :
     ```powershell
     gcloud auth login
     .\deploy\cloudrun.ps1 -ProjectId <VOTRE_PROJECT_ID> -Region northamerica-northeast1
     ```
     *(Nécessite un compte de facturation GCP actif ; reste à 0 \$/mois sous les quotas Always Free : 2 M requêtes, 180k vCPU-s, 360k GiB-s, `--max-instances 2`.)*
     **Extinction fin de session (0 \$ garanti)** :
     ```powershell
     .\deploy\teardown-cloudrun.ps1 -ProjectId <VOTRE_PROJECT_ID> -CleanRegistry
     ```
   - **Option 2 — Render.com (Free Web Service, 0 \$ sans carte bancaire)** :
     - Utiliser le Blueprint `render.yaml` à la racine du dépôt (déploiement automatique depuis GitHub `main`, `plan: free`, `healthCheckPath: /health`).
   - **Option 3 — Hugging Face Spaces (Docker SDK, 0 \$ sans carte bancaire, 2 vCPU / 16 Go RAM)** :
     - Créer un Space Docker pointant vers `Dockerfile` (`app_port: 8000`) et définir `GEMINI_API_KEY` dans les Secrets du Space.
   - *(Bonus portable : `fly.toml` pour Fly.io région `yul` et `railway.toml` si abonnement Railway actif.)*
4. **Vérifications pré-mise en ligne** :
   - `docker build -t batipro-rag:latest .` réussit sans erreur.
   - Variables injectées depuis Doppler (`stg`/`prd`) ou la plateforme cloud (`GEMINI_API_KEY`, `GEMINI_CHAT_MODEL`, `GEMINI_EMBED_MODEL`, `GEMINI_EMBED_DIM`, `QDRANT_URL`, `QDRANT_API_KEY`, `QDRANT_COLLECTION`, `DATABASE_URL`).
   - `GET <URL_DEPLOYEE>/` retourne HTTP 200 (`Hello World`) et `GET <URL_DEPLOYEE>/health` retourne HTTP 200 (`{"status": "ok"}`).
   - Politique de rétention Loi 25 documentée (données hébergées au Canada : Montréal `northamerica-northeast1` / `yul`, Qdrant Cloud + Neon PostgreSQL).

---

## 7. Notes d'utilisation (Google Antigravity)

- **Emplacement dans ce projet** : `.agent/skills/bootstrap-fullstack-ai-app/SKILL.md`.
- **Exemples d'invocation** :
  - `/plan utilise le skill bootstrap-fullstack-ai-app pour ajouter pii.py, guardrails.py, les tests Pytest et le workflow GitHub Actions CI`
  - `/swarm utilise bootstrap-fullstack-ai-app pour implémenter le masquage PII, les tests Pytest et le Dockerfile en parallèle`
- **Vérification finale attendue** : `uv run ruff check .` et `uv run pytest` passent à 100 % avant tout commit/PR vers `staging` puis `main`.
