$ErrorActionPreference = "Stop"

Write-Host "VIRALINMAS Web 1.0A - DEV setup" -ForegroundColor Cyan

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created root .env from example. Review DEV password before long-term use." -ForegroundColor Yellow
}

if (-not (Test-Path "backend\.env")) {
    Copy-Item "backend\.env.example" "backend\.env"
}

if (-not (Test-Path "frontend\.env.local")) {
    Copy-Item "frontend\.env.local.example" "frontend\.env.local"
}

Write-Host "Starting PostgreSQL DEV..."
docker compose up -d postgres

if (-not (Test-Path "backend\.venv\Scripts\python.exe")) {
    py -3.12 -m venv backend\.venv
}

backend\.venv\Scripts\python.exe -m pip install --upgrade pip
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

Push-Location frontend
npm install
Pop-Location

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Backend: cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
Write-Host "Frontend: cd frontend; npm run dev"
