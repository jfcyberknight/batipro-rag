param(
    [string]$ProjectId = "batipro-rag-jf-2027",
    [string]$Region = "northamerica-northeast1",
    [switch]$CleanRegistry
)

$ErrorActionPreference = "Continue"

Write-Host "Deleting Cloud Run services in $ProjectId ($Region) to guarantee `$0 cost..."
foreach ($svc in @("batipro-rag-api", "batipro-rag-ui")) {
    gcloud run services delete $svc --project $ProjectId --region $Region --quiet 2>$null
}

if ($CleanRegistry) {
    Write-Host "Cleaning Artifact Registry repository cloud-run-source-deploy..."
    gcloud artifacts repositories delete cloud-run-source-deploy `
        --project $ProjectId `
        --location $Region `
        --quiet 2>$null
}

Write-Host "Teardown complete. Remaining Cloud Run services:"
gcloud run services list --project $ProjectId --region $Region
