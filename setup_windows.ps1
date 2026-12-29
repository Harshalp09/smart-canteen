$ErrorActionPreference = 'Stop'
Write-Host 'Smart Canteen - Windows setup' -ForegroundColor Green
if (-not (Test-Path '.\venv\Scripts\Activate.ps1')) {
    py -3.12 -m venv venv
}
. .\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if (-not (Test-Path '.env')) {
    Copy-Item '.env.example' '.env'
    $secret = python -c "import secrets; print(secrets.token_urlsafe(48))"
    (Get-Content '.env') -replace '^SECRET_KEY=.*$', "SECRET_KEY=$secret" | Set-Content '.env'
    Write-Host 'Created .env and generated SECRET_KEY. Review DATABASE_URL and optional integration settings.' -ForegroundColor Yellow
}
Write-Host 'Next: run database/schema.sql in MySQL Workbench, then python -m backend.create_admin.' -ForegroundColor Green
