<#
.SYNOPSIS
    Remove a extensao PoluxBIM.extension da pasta de extensoes do usuario no pyRevit.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$TargetExtension = Join-Path $env:APPDATA "pyRevit\Extensions\PoluxBIM.extension"

if (Test-Path $TargetExtension) {
    Remove-Item -Recurse -Force $TargetExtension
    Write-Host "[OK] Extensao PoluxBIM removida de: $TargetExtension" -ForegroundColor Green
    Write-Host "Clique em 'pyRevit -> Reload' no Revit para atualizar a faixa de opcoes." -ForegroundColor Cyan
} else {
    Write-Host "[INFO] A extensao PoluxBIM nao estava instalada em: $TargetExtension" -ForegroundColor Yellow
}
