param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectId,
    [string]$Region = "northamerica-northeast1",
    [string]$DopplerProject = "gemini-ai",
    [string]$DopplerConfig = "dev",
    [switch]$DeployUi
)

$ErrorActionPreference = "Stop"

$dopplerCmd = Get-Command doppler -ErrorAction SilentlyContinue
$dopplerExe = if ($dopplerCmd) {
    $dopplerCmd.Source
} else {
    Get-ChildItem -Path "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Filter "doppler.exe" -Recurse -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty FullName
}

$envFile = Join-Path $env:TEMP "batipro-cloudrun-env-$([guid]::NewGuid().ToString('N')).yaml"
try {
    $geminiKey = ""
    if ($dopplerExe) {
        $geminiKey = (& $dopplerExe secrets get GEMINI_API_KEY --project $DopplerProject --config $DopplerConfig --plain).Trim()
    }
    $lines = @(
        "GEMINI_CHAT_MODEL: `"gemini-3.5-flash-lite`"",
        "GEMINI_EMBED_MODEL: `"gemini-embedding-001`"",
        "GEMINI_EMBED_DIM: `"3072`"",
        "QDRANT_COLLECTION: `"batipro_docs`""
    )
    if ($geminiKey) {
        $lines += "GEMINI_API_KEY: `"$geminiKey`""
    }
    Set-Content -Path $envFile -Value ($lines -join "`n") -Encoding UTF8

    Write-Host "Enabling Cloud Run & Cloud Build APIs on $ProjectId..."
    gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com compute.googleapis.com --project $ProjectId

    $projectNumber = (gcloud projects describe $ProjectId --format "value(projectNumber)").Trim()
    $computeSa = "$projectNumber-compute@developer.gserviceaccount.com"
    Write-Host "Ensuring Cloud Build IAM roles on $computeSa..."
    foreach ($role in @("roles/cloudbuild.builds.builder", "roles/artifactregistry.writer", "roles/storage.objectViewer", "roles/logging.logWriter")) {
        gcloud projects add-iam-policy-binding $ProjectId `
            --member "serviceAccount:$computeSa" `
            --role $role `
            --quiet | Out-Null
    }

    Write-Host "Deploying batipro-rag-api to Cloud Run ($Region, Always Free Tier 1)..."
    gcloud run deploy batipro-rag-api `
        --project $ProjectId `
        --region $Region `
        --source . `
        --allow-unauthenticated `
        --port 8000 `
        --max-instances 2 `
        --env-vars-file $envFile `
        --quiet
    if ($LASTEXITCODE -ne 0) {
        throw "Cloud Run deployment failed with exit code $LASTEXITCODE"
    }

    $ApiUrl = (gcloud run services describe batipro-rag-api `
        --project $ProjectId `
        --region $Region `
        --format "value(status.url)")

    Write-Host "API deployed at: $ApiUrl"
    Write-Host "Hello World check: $ApiUrl/"
    Write-Host "Health check: $ApiUrl/health"

    if ($DeployUi) {
        $uiImage = "$Region-docker.pkg.dev/$ProjectId/cloud-run-source-deploy/batipro-rag-ui:latest"
        Write-Host "Building batipro-rag-ui image ($uiImage)..."
        gcloud builds submit . `
            --project $ProjectId `
            --region $Region `
            --config deploy/cloudbuild.ui.yaml `
            --substitutions "_IMAGE=$uiImage" `
            --quiet
        if ($LASTEXITCODE -ne 0) {
            throw "UI Cloud Build failed with exit code $LASTEXITCODE"
        }

        Write-Host "Deploying batipro-rag-ui to Cloud Run ($Region)..."
        gcloud run deploy batipro-rag-ui `
            --project $ProjectId `
            --region $Region `
            --image $uiImage `
            --allow-unauthenticated `
            --port 8501 `
            --max-instances 2 `
            --set-env-vars "API_BASE_URL=$ApiUrl" `
            --quiet
        if ($LASTEXITCODE -ne 0) {
            throw "UI Cloud Run deployment failed with exit code $LASTEXITCODE"
        }

        $UiUrl = (gcloud run services describe batipro-rag-ui `
            --project $ProjectId `
            --region $Region `
            --format "value(status.url)")
        Write-Host "Frontend Streamlit deployed at: $UiUrl"
    }
} finally {
    if (Test-Path $envFile) {
        Remove-Item -Path $envFile -Force
    }
}
