# VIRALINMAS API — Web 1.0A

Foundation only: FastAPI, PostgreSQL connection, health endpoint, Alembic.

## Run

```powershell
cd C:\viralinmas-web\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Health: `http://localhost:8000/api/v1/health`
