---
title: BatiPro RAG API
emoji: 🏗️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 8000
pinned: false
---

# BâtiPro Construction Inc. — Assistant Documentaire RAG (Hugging Face Space)

Ce fichier sert de `README.md` pour déployer `batipro-rag` gratuitement (**0 $/mois, sans carte bancaire, 2 vCPU / 16 Go RAM**) sur **Hugging Face Spaces** avec le SDK Docker :

1. Créer un nouveau Space (SDK = **Docker**, template = **Blank**) sur https://huggingface.co/new-space.
2. Copier ce fichier en tant que `README.md` du Space et pousser le dépôt (`Dockerfile`, `pyproject.toml`, `uv.lock`, `*.py`, `migrations/`, `data/sample_pdfs/`).
3. Dans **Settings → Variables and secrets**, ajouter :
   - Secret : `GEMINI_API_KEY` (depuis Doppler `gemini-ai`)
   - Secrets optionnels : `QDRANT_URL`, `QDRANT_API_KEY`, `DATABASE_URL`
4. Tester `GET /` (`Hello World`) et `GET /health`.
