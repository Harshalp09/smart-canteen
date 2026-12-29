$ErrorActionPreference = 'Stop'
if (-not (Test-Path '.\venv\Scripts\Activate.ps1')) { throw 'Virtual environment not found. Run .\setup_windows.ps1 first.' }
. .\venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
