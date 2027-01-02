# Guide d'utilisation — BâtiPro Construction Inc. (Assistant RAG)

Ce guide explique à qui s'adresse l'application **BâtiPro RAG** (`batipro-rag`), puis comment la démarrer, l'utiliser au quotidien, la tester, la déployer gratuitement et l'éteindre.

---

## Public cible & Rôles métier

**Aucune compétence informatique n'est requise pour utiliser l'interface web.** L'application s'adresse directement aux équipes métier d'une entreprise de construction ou d'ingénierie :

| Onglet / Espace | Métiers utilisateurs | Usage concret au quotidien |
| :--- | :--- | :--- |
| **💬 Assistant RAG** | Chefs de chantier, contremaîtres, surintendants, chargés de projet, estimateurs, ingénieurs & techniciens QA/QC | Retrouver en quelques secondes une consigne SST (EPI, échafaudages, urgences), un montant de lot, une pénalité de retard ou une norme béton (MPa, temps froid) avec **citation de la page**. |
| **📁 Documents** | Coordonnateurs de projet, adjoints administratifs, responsables SST ou qualité | Téléverser les nouveaux devis, addendas, guides de sécurité et manuels qualité ; supprimer les anciennes versions obsolètes en un clic. |
| **🛡️ Révision humaine & Audit** | Chargés de projet seniors, directeurs des opérations, responsables SST / conformité **Loi 25** | Approuver ou rejeter les réponses sensibles (montant `>= 1 000 $ CAD`, contrat, litige, accident/CNESST, PII masqués), conserver la piste d'audit et suivre le coût Gemini. |
| **Infrastructure & Secrets** *(en arrière-plan)* | Développeur / Intégrateur IA | Déploiement Docker/Cloud, secrets Doppler, Qdrant, PostgreSQL, tests CI et maintenance (transparent pour les utilisateurs finaux). |

---

## 1. Démarrage rapide en local (Docker + Doppler)

### Prérequis (déjà configurés sur votre poste)
- **Docker Desktop** démarré
- **Doppler CLI** authentifié et lié au projet `gemini-ai` (config `dev`, contenant `GEMINI_API_KEY`)

### Initialiser ou mettre à jour automatiquement les variables dans Doppler (`dev`, `stg`, `prd`)
```powershell
# Crée toutes les variables manquantes dans dev, stg et prd sans écraser GEMINI_API_KEY
.\deploy\setup-doppler.ps1 -Project gemini-ai

# Exemple pour injecter Qdrant Cloud + Neon PostgreSQL en staging/production
.\deploy\setup-doppler.ps1 -Project gemini-ai -Configs stg,prd -Force `
    -QdrantUrl "https://<cluster>.qdrant.io:6333" `
    -QdrantApiKey "<QDRANT_KEY>" `
    -DatabaseUrl "postgresql://<user>:<pass>@<host>/<db>?sslmode=require"
```

### Lancer toute la stack en une seule commande
Depuis le dossier `c:\repository\batipro-rag` :

```powershell
doppler run -- docker compose up --build -d
```

*(Si `doppler` n'est pas dans le `PATH` du terminal courant, ouvrir un nouveau terminal ou utiliser le chemin WinGet de `doppler.exe`.)*

### Services disponibles
| Service | URL | Rôle |
| :--- | :--- | :--- |
| **Interface Streamlit** | http://localhost:8501 | Interface utilisateur principale (3 onglets) |
| **API FastAPI (Hello World)** | http://localhost:8000/ | Vérification rapide de l'API |
| **API Healthcheck** | http://localhost:8000/health | État du backend (`{"status":"ok"}`) |
| **Documentation Swagger** | http://localhost:8000/docs | Tester tous les endpoints REST dans le navigateur |
| **Dashboard Qdrant** | http://localhost:6333/dashboard | Explorer la collection vectorielle `batipro_docs` |
| **PostgreSQL 16** | `localhost:5432` (`batipro_rag`) | Journal d'audit Loi 25 et révisions humaines |

### Arrêter la stack locale
```powershell
docker compose down
```
*(Les données Qdrant et PostgreSQL sont conservées dans `./qdrant_storage` et le volume Docker `pgdata`.)*

---

## 2. Utiliser l'interface Streamlit (http://localhost:8501)

L'interface comporte **3 onglets** :

### Onglet 1 — `📁 Documents` (commencer ici)
1. Ouvrez l'onglet **Documents**.
2. Sous **Documents de démonstration BâtiPro**, cliquez sur **Indexer** pour l'un ou plusieurs des 3 PDF fournis :
   - `guide_securite_chantier_batipro.pdf`
   - `soumission_projet_horizon_2027.pdf`
   - `manuel_procedures_qualite_beton.pdf`
3. Pour ajouter vos propres documents, téléversez un PDF via **Téléverser un PDF**, puis cliquez sur **Indexer le PDF téléversé**.
4. La section **Documents actuellement indexés dans Qdrant** affiche chaque fichier, son nombre de segments (*chunks*) et un bouton **Supprimer** pour le retirer de la base vectorielle.

> **Idempotence** : ré-indexer un PDF portant le même nom met à jour ses segments existants (UUIDv5 déterministe) sans créer de doublons.

### Onglet 2 — `💬 Assistant RAG`
1. Saisissez votre question (ex. : *« Quels sont les EPI obligatoires sur le chantier Horizon ? »*).
2. *(Optionnel)* Sélectionnez un ou plusieurs documents dans **Filtrer par document** pour restreindre la recherche Qdrant.
3. *(Optionnel)* Ajustez `top_k` (nombre d'extraits récupérés, par défaut `5`) et indiquez un **Montant estimé CAD** si la question porte sur une soumission.
4. Cliquez sur **Interroger l'assistant**.
5. L'assistant affiche :
   - un **bandeau d'avertissement Loi 25** si une validation humaine est recommandée ;
   - la **réponse générée par Gemini** (`gemini-3.5-flash-lite`) ;
   - les **citations avec numéros de page** (ex. `guide_securite_chantier_batipro.pdf — p. 1`) ;
   - les **tokens Gemini**, le **coût estimé en USD** et le nombre de **PII masqués**.

### Onglet 3 — `🛡️ Révision humaine & Audit`
Toutes les requêtes sont enregistrées dans PostgreSQL (`rag_audit_logs`) avec la question **déjà sanitisée** (aucune donnée personnelle brute stockée ni envoyée à Gemini).
1. Filtrez par statut (`pending_human_review`, `all`, `auto_approved`, `approved`, `rejected`).
2. Consultez les métriques cumulées (nombre d'entrées, tokens Gemini, coût estimé USD).
3. Pour toute réponse en statut `pending_human_review`, ajoutez si besoin une **Note du réviseur** et cliquez sur **✅ Approuver** ou **❌ Rejeter**.

---

## 3. Protection Loi 25 & Garde-fous automatiques

Avant **tout** appel à l'API Gemini (indexation et question) :
- **Masquage PII (`pii.py`)** remplace automatiquement :
  - les courriels par `[EMAIL_REDACTED]`
  - les téléphones nord-américains par `[PHONE_REDACTED]`
  - les numéros d'assurance sociale (NAS) par `[NAS_REDACTED]`
  - les codes postaux canadiens par `[POSTAL_REDACTED]`
- **Validation humaine (`guardrails.py`)** passe automatiquement la réponse en statut `pending_human_review` si au moins une condition est remplie :
  - montant estimé `>= 1 000 CAD` ;
  - au moins une donnée personnelle (PII) a été détectée dans la question ;
  - aucun extrait pertinent n'a été trouvé dans Qdrant (`num_contexts == 0`) ;
  - présence d'un mot-clé sensible : `urgent`, `litige`, `légal`, `contrat`, `remboursement`, `rabais`, `accident`, `cnesst`.

---

## 4. Utiliser l'API REST directement (PowerShell)

```powershell
# Hello World & Healthcheck
Invoke-RestMethod http://localhost:8000/
Invoke-RestMethod http://localhost:8000/health

# Indexer un PDF de démonstration
Invoke-RestMethod -Method Post "http://localhost:8000/api/ingest?sample_name=guide_securite_chantier_batipro.pdf"

# Lister les documents indexés
Invoke-RestMethod http://localhost:8000/api/documents

# Poser une question RAG (avec filtre document optionnel)
$body = @{
    question = "Quels sont les EPI obligatoires sur les chantiers BâtiPro ?"
    top_k = 3
    source_filter = @("guide_securite_chantier_batipro.pdf")
} | ConvertTo-Json
Invoke-RestMethod -Method Post http://localhost:8000/api/query -ContentType "application/json" -Body $body

# Consulter les réponses en attente de révision humaine
Invoke-RestMethod "http://localhost:8000/api/reviews?status=pending_human_review"

# Approuver une réponse (remplacer <QUERY_ID>)
$review = @{ status = "approved"; reviewer_note = "Validé" } | ConvertTo-Json
Invoke-RestMethod -Method Patch "http://localhost:8000/api/reviews/<QUERY_ID>" -ContentType "application/json" -Body $review

# Supprimer un document de Qdrant
Invoke-RestMethod -Method Delete "http://localhost:8000/api/documents/guide_securite_chantier_batipro.pdf"
```

---

## 5. Déploiement Cloud gratuit (0 $) & Extinction fin de session

### Option A — Google Cloud Run (Montréal `northamerica-northeast1`, Always Free)
Déployer l'API **et** le frontend Streamlit (injecte `GEMINI_API_KEY` depuis Doppler sans l'exposer dans le dépôt) :
```powershell
.\deploy\cloudrun.ps1 -ProjectId batipro-rag-jf-2027 -Region northamerica-northeast1 -DeployUi
```
**Éteindre et nettoyer en fin de session (0 $ garanti)** :
```powershell
.\deploy\teardown-cloudrun.ps1 -ProjectId batipro-rag-jf-2027 -CleanRegistry
```

### Option B — Render.com (0 $ sans carte bancaire)
Connecter le dépôt GitHub `jfcyberknight/batipro-rag` en tant que **Blueprint** : Render détecte automatiquement `render.yaml` (`plan: free`, `Dockerfile`, healthcheck `/health`).

### Option C — Hugging Face Spaces (0 $ sans carte bancaire, 2 vCPU / 16 Go RAM)
Suivre les 4 étapes dans `deploy/huggingface_README.md`.

> **En cloud (staging/production)** : configurez `QDRANT_URL` + `QDRANT_API_KEY` (cluster gratuit **Qdrant Cloud**) et `DATABASE_URL` (base gratuite **Neon PostgreSQL**) dans les secrets de la plateforme ou dans Doppler (`stg`/`prd`). Sans `DATABASE_URL`, l'API bascule automatiquement sur un stockage d'audit en mémoire.

---

## 6. Développement, Tests & Workflow Git

### Lancer le linter et les tests unitaires
```powershell
uv run ruff check .
uv run pytest -v
```

### Workflow de branches protégées
- **`dev`** : branche de développement quotidien (CI GitHub Actions automatique à chaque push).
- **`staging`** : branche de pré-production (alimentée par Pull Request depuis `dev`).
- **`main`** : branche de production **protégée** (aucun `git push` direct autorisé ; fusion uniquement par Pull Request depuis `staging` après validation CI).
