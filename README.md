# BâtiPro Construction Inc. — Assistant Documentaire RAG

Application RAG de niveau production en Python 3.13 conforme aux principes de la **Loi 25 (Québec)**, construite pour **BâtiPro Construction Inc.** avec gestion des secrets via **Doppler** et déploiement conteneurisé gratuit.

📘 **Guide complet d'utilisation** : voir [docs/GUIDE_UTILISATION.md](docs/GUIDE_UTILISATION.md).

## Stack technique
- **FastAPI** (`main.py`) : API REST (`/`, `/health`, `/api/ingest`, `/api/query`, `/api/documents`, `/api/reviews`) + fonctions Inngest
- **Inngest** : orchestration durable, throttling et rate limiting
- **LlamaIndex** (`data_loader.py`) : lecture PDF avec numéros de page (`PDFReader`) et découpage (`SentenceSplitter`)
- **Qdrant** (`vector_db.py`) : base vectorielle avec filtre par document, citations par page et suppression par `source_id`
- **Google Gemini (`google-genai`)** : embeddings (`gemini-embedding-001`, 3072 dims) et génération (`gemini-3.5-flash-lite`) avec suivi des tokens/coûts
- **PostgreSQL 16** (`audit_db.py`, `migrations/`) : journal d'audit Loi 25 et file de révision humaine (`pending_human_review` → `approved` / `rejected`)
- **Garde-fous Loi 25** (`pii.py`, `guardrails.py`) : masquage PII avant Gemini + règles déterministes *human-in-the-loop*
- **Streamlit** (`streamlit_app.py`) : interface 3 onglets (*Assistant RAG*, *Documents*, *Révision humaine & Audit*)
- **Qualité & CI** : `uv`, `pytest` (15 tests), `ruff`, GitHub Actions (`.github/workflows/ci.yml`), workflow Git `dev` → `staging` → `main` (protégée)

## Démarrage rapide (Docker + Doppler)

```powershell
# 1. Authentifier et lier Doppler (une seule fois)
doppler login
doppler setup --project gemini-ai --config dev

# 2. Démarrer toute la stack en local (Qdrant + PostgreSQL + API + Streamlit)
doppler run -- docker compose up --build -d
```

- **Interface Streamlit** : http://localhost:8501
- **API Hello World / Docs** : http://localhost:8000/ et http://localhost:8000/docs
- **Qdrant Dashboard** : http://localhost:6333/dashboard

Pour arrêter la stack locale :
```powershell
docker compose down
```

## Déploiement Cloud (0 $/mois) & Extinction fin de session
- **Google Cloud Run (Montréal `northamerica-northeast1`)** :
  - Déployer : `.\deploy\cloudrun.ps1 -ProjectId <PROJECT_ID> -Region northamerica-northeast1`
  - Éteindre en fin de session (0 $ garanti) : `.\deploy\teardown-cloudrun.ps1 -ProjectId <PROJECT_ID> -CleanRegistry`
- **Render.com (0 $ sans carte)** : Blueprint `render.yaml`
- **Hugging Face Spaces (0 $ sans carte)** : `deploy/huggingface_README.md`

## Tests & Lint
```powershell
uv run ruff check .
uv run pytest -v
```

## Documents de démonstration
Trois PDF réalistes pour **BâtiPro Construction Inc.** sont inclus dans `data/sample_pdfs/` :
- `guide_securite_chantier_batipro.pdf`
- `soumission_projet_horizon_2027.pdf`
- `manuel_procedures_qualite_beton.pdf`
