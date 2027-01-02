# BâtiPro Construction Inc. — Assistant Documentaire RAG

Application RAG de niveau production construite en Python selon le tutoriel de Tech With Tim (`https://youtu.be/AUQJ9eeP-Ls`), adaptée à une entreprise fictive de construction (**BâtiPro Construction Inc.**).

## Stack technique
- **FastAPI** (`main.py`) : API backend exposant les fonctions Inngest et `/health`
- **Inngest** : orchestration fiable, étapes durables (`ctx.step.run`), throttling et rate limiting
- **LlamaIndex** (`data_loader.py`) : lecture de PDF (`PDFReader`) et découpage (`SentenceSplitter`)
- **Qdrant** (`vector_db.py`) : base de données vectorielle
- **Gemini** : embeddings (`gemini-embedding-001`) et génération (`gemini-3.5-flash-lite`)
- **Streamlit** (`streamlit_app.py`) : interface web pour importer des PDF et poser des questions

## Prérequis & Configuration

### Option A — Avec Doppler CLI (recommandé)
1. Installer Doppler CLI (si absent) :
   ```powershell
   winget install Doppler.doppler
   ```
2. Authentifier et lier le dossier au projet Doppler :
   ```powershell
   doppler login
   doppler setup
   ```
   Variables attendues dans Doppler (voir `.env.example`) : `GEMINI_API_KEY`, `GEMINI_CHAT_MODEL`, `GEMINI_EMBED_MODEL`, `GEMINI_EMBED_DIM`, `QDRANT_URL`, `QDRANT_COLLECTION`, `INNGEST_API_BASE`, `INNGEST_DEV`.

3. Démarrer **Qdrant** (via Docker) :
   ```powershell
   docker compose up -d
   ```
   Dashboard Qdrant : http://localhost:6333/dashboard

4. Démarrer le backend **FastAPI** avec Doppler :
   ```powershell
   doppler run -- uv run uvicorn main:app --reload --port 8000
   ```

5. Démarrer le serveur de développement **Inngest** (dans un second terminal) :
   ```powershell
   npx inngest-cli@latest dev -u http://127.0.0.1:8000/api/inngest --no-discovery
   ```
   Dashboard Inngest : http://127.0.0.1:8288

6. Démarrer l'interface **Streamlit** avec Doppler (dans un troisième terminal) :
   ```powershell
   doppler run -- uv run streamlit run streamlit_app.py
   ```
   Interface Streamlit : http://localhost:8501

### Option B — Avec fichier `.env` local
1. Renseigner votre clé Gemini dans `.env` :
   ```env
   GEMINI_API_KEY=AIza...
   ```
2. Lancer les mêmes commandes sans le préfixe `doppler run --`.

## Documents de démonstration
Trois PDF réalistes pour **BâtiPro Construction Inc.** sont inclus dans `data/sample_pdfs/` :
- `guide_securite_chantier_batipro.pdf`
- `soumission_projet_horizon_2027.pdf`
- `manuel_procedures_qualite_beton.pdf`
