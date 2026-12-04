# Inicia os dois servidores em janelas separadas no Windows.
$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$backend = Join-Path $raiz "backend"
$frontend = Join-Path $raiz "frontend"
$python = Join-Path $raiz ".venv\Scripts\python.exe"
if (-not (Test-Path $python -PathType Leaf)) {
    throw "Python da .venv nao encontrado. Execute preparar.ps1 antes."
}
if (-not (Test-Path (Join-Path $frontend "node_modules") -PathType Container)) {
    throw "Dependencias do frontend nao encontradas. Execute preparar.ps1 antes."
}
if (-not (Test-Path (Join-Path $backend "hand_landmarker.task") -PathType Leaf)) {
    throw "Falta hand_landmarker.task no backend. Execute copiar-modelos.ps1."
}
if (-not ((Test-Path (Join-Path $backend "modelo_libras.pkl")) -or
          (Test-Path (Join-Path $backend "modelo_sequencias.pkl")))) {
    throw "Falta modelo de reconhecimento no backend. Execute copiar-modelos.ps1."
}
if (-not (Test-Path (Join-Path $frontend ".env.local"))) {
    Set-Content -Path (Join-Path $frontend ".env.local") -Encoding UTF8 -Value "VITE_LIBRAS_API_URL=http://127.0.0.1:8000"
}
$cmdPython = 'cd /d "' + $backend + '" && "' + $python + '" -m uvicorn api:app --host 127.0.0.1 --port 8000'
$cmdNode = 'cd /d "' + $frontend + '" && npm run dev'
Start-Process -FilePath "cmd.exe" -ArgumentList @("/k", $cmdPython)
Start-Process -FilePath "cmd.exe" -ArgumentList @("/k", $cmdNode)
Write-Host "Sinaliza: http://localhost:3000"
Write-Host "API Python: http://127.0.0.1:8000/saude"
Write-Host "Dois terminais abertos. Para parar, pressione Ctrl+C em cada um."
