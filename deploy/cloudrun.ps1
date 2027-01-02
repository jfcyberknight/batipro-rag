param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectId,
    [string]$Region = "northamerica-northeast1",
    [string]$DopplerConfig = "prd"
)

$ErrorActionPreference = "Stop"

Write-Host "Deploying batipro-rag-api to Cloud Run ($Region)..."
gcloud run deploy batipro-rag-api `
    --project $ProjectId `
    --region $Region `
    --source . `
    --allow-unauthenticated `
    --port 8000

$ApiUrl = (gcloud run services describe batipro-rag-api `
    --project $ProjectId `
    --region $Region `
    --format "value(status.url)")

Write-Host "API deployed at: $ApiUrl"
Write-Host "Next: configure GEMINI_API_KEY, QDRANT_URL, QDRANT_API_KEY, DATABASE_URL via Doppler ($DopplerConfig) or Secret Manager."
