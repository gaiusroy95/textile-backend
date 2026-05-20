Set-Location $PSScriptRoot\..

if (-not (Test-Path "venv")) { python -m venv venv }
& .\venv\Scripts\pip install -q -r requirements.txt
if (-not (Test-Path ".env")) { Copy-Item .env.example .env }
& .\venv\Scripts\uvicorn main:app --reload --host 0.0.0.0 --port 8000
