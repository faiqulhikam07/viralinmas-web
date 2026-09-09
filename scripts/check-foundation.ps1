$ErrorActionPreference = "Stop"

Write-Host "Checking PostgreSQL..." -ForegroundColor Cyan
docker compose ps postgres

Write-Host "Checking backend health..."
$health = Invoke-RestMethod http://localhost:8000/api/v1/health
$health | ConvertTo-Json -Depth 6

if ($health.data.database.status -ne "ok") {
    throw "Database is not connected."
}

Write-Host "WEB 1.0A FOUNDATION CHECK PASS" -ForegroundColor Green
