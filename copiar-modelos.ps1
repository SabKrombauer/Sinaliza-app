param(
    [string]$Origem = (Join-Path $PSScriptRoot "..\DuoManos-git"),
    [switch]$IncluirGravacoes
)
$ErrorActionPreference = "Stop"
$destino = Join-Path $PSScriptRoot "backend"
if (-not (Test-Path $Origem -PathType Container)) {
    throw "Pasta DuoManos nao encontrada: $Origem. Use -Origem para apontar o caminho correto."
}
$nomes = @("hand_landmarker.task", "modelo_libras.pkl", "modelo_sequencias.pkl", "modelo_sequencias_info.json")
foreach ($nome in $nomes) {
    $fonte = Join-Path $Origem $nome
    if (Test-Path $fonte -PathType Leaf) {
        Copy-Item -LiteralPath $fonte -Destination (Join-Path $destino $nome) -Force
        Write-Host "Copiado: $nome"
    } else {
        Write-Host "Nao encontrado na origem (ignorado): $nome"
    }
}
if ($IncluirGravacoes) {
    $sequencias = Join-Path $Origem "sequencias"
    if (Test-Path $sequencias -PathType Container) {
        Copy-Item -LiteralPath $sequencias -Destination $destino -Recurse -Force
        Write-Host "Copiadas as gravacoes de sequencias para backend/sequencias (somente local)."
    }
    $dados = Join-Path $Origem "dados.csv"
    if (Test-Path $dados -PathType Leaf) {
        Copy-Item -LiteralPath $dados -Destination (Join-Path $destino "dados.csv") -Force
        Write-Host "Copiado dados.csv (somente local)."
    }
}
Write-Host "Concluido. Modelos e gravacoes nao foram publicados no GitHub."
