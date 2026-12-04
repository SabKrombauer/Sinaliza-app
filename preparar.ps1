# Primeira instalacao (Windows / PowerShell)
$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$python = Join-Path $raiz ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "Criando ambiente Python em .venv..."
    & py -3 -m venv (Join-Path $raiz ".venv")
    if ($LASTEXITCODE -ne 0) { throw "Falha ao criar .venv. Verifique a instalacao do Python." }
}
Write-Host "Instalando bibliotecas Python..."
& $python -m pip install -r (Join-Path $raiz "backend\requirements-api.txt")
if ($LASTEXITCODE -ne 0) { throw "Erro ao instalar bibliotecas Python." }

Write-Host "Instalando bibliotecas do Sinaliza..."
Push-Location (Join-Path $raiz "frontend")
try {
    & npm.cmd install --legacy-peer-deps
    if ($LASTEXITCODE -ne 0) { throw "Erro no npm install." }
} finally { Pop-Location }

$envPath = Join-Path $raiz "frontend\.env.local"
if (-not (Test-Path $envPath)) {
    Set-Content -Path $envPath -Value "VITE_LIBRAS_API_URL=http://127.0.0.1:8000" -Encoding UTF8
}
Write-Host ""
Write-Host "Preparacao concluida! Agora copie os modelos com copiar-modelos.ps1 e execute iniciar.ps1."
