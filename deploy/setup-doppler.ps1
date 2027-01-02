param(
    [string]$Project = "gemini-ai",
    [string[]]$Configs = @("dev", "stg", "prd"),
    [switch]$CreateProject,
    [switch]$Force,
    [string]$GeminiApiKey = "",
    [string]$QdrantUrl = "",
    [string]$QdrantApiKey = "",
    [string]$DatabaseUrl = "",
    [string]$ApiBaseUrl = ""
)

$ErrorActionPreference = "Stop"

$dopplerCmd = Get-Command doppler -ErrorAction SilentlyContinue
$dopplerExe = if ($dopplerCmd) {
    $dopplerCmd.Source
} else {
    Get-ChildItem -Path "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Filter "doppler.exe" -Recurse -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty FullName
}

if (-not $dopplerExe) {
    throw "Doppler CLI introuvable. Installez-le avec: winget install Doppler.doppler"
}

if ($CreateProject) {
    $existingProjects = (& $dopplerExe projects --json | ConvertFrom-Json) | ForEach-Object { $_.name }
    if ($existingProjects -notcontains $Project) {
        Write-Host "Creating Doppler project '$Project'..."
        & $dopplerExe projects create $Project
    }
}

foreach ($cfg in $Configs) {
    Write-Host "`nConfiguring Doppler project='$Project' config='$cfg'..."
    $existingJson = & $dopplerExe secrets --project $Project --config $cfg --only-names --json
    $existingNames = @()
    if ($existingJson) {
        $existingNames = ($existingJson | ConvertFrom-Json).PSObject.Properties.Name
    }

    $isDev = ($cfg -eq "dev")
    $defaults = [ordered]@{
        GEMINI_CHAT_MODEL  = "gemini-3.5-flash-lite"
        GEMINI_EMBED_MODEL = "gemini-embedding-001"
        GEMINI_EMBED_DIM   = "3072"
        QDRANT_COLLECTION  = "batipro_docs"
        QDRANT_URL         = if ($QdrantUrl) { $QdrantUrl } elseif ($isDev) { "http://localhost:6333" } else { "" }
        QDRANT_API_KEY     = if ($QdrantApiKey) { $QdrantApiKey } else { "" }
        DATABASE_URL       = if ($DatabaseUrl) { $DatabaseUrl } elseif ($isDev) { "postgresql://postgres:postgres@localhost:5432/batipro_rag" } else { "" }
        API_BASE_URL       = if ($ApiBaseUrl) { $ApiBaseUrl } elseif ($isDev) { "http://127.0.0.1:8000" } else { "" }
    }

    if ($isDev) {
        $defaults["INNGEST_API_BASE"] = "http://127.0.0.1:8288/v1"
        $defaults["INNGEST_DEV"] = "1"
    }

    if ($GeminiApiKey) {
        $defaults["GEMINI_API_KEY"] = $GeminiApiKey
    }

    $toSet = @()
    foreach ($key in $defaults.Keys) {
        if ($Force -or ($existingNames -notcontains $key)) {
            $toSet += "$key=$($defaults[$key])"
        }
    }

    if ($toSet.Count -eq 0) {
        Write-Host "  All expected entries already exist in '$cfg' (use -Force to overwrite)."
        continue
    }

    Write-Host "  Setting $($toSet.Count) entries in '$cfg'..."
    & $dopplerExe secrets set @toSet --project $Project --config $cfg --silent
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to set secrets in Doppler config '$cfg'"
    }
}

Write-Host "`nLinking current workspace to '$Project' / 'dev'..."
& $dopplerExe setup --project $Project --config dev --no-interactive

Write-Host "`nDone! Current secret names in '$Project' / 'dev':"
& $dopplerExe secrets --project $Project --config dev --only-names
