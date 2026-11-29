param(
    [string]$Origem = (Join-Path $PSScriptRoot "..\DuoManos-git")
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
Write-Host "Concluido. Nao copiamos a pasta sequencias/ nem publicamos modelos no GitHub."
