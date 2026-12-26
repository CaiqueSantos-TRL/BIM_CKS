<#
.SYNOPSIS
    Instalador autonomo do ambiente pyRevit + extensao PoluxBIM (BIM_CKS).

.DESCRIPTION
    Executa automaticamente em qualquer computador Windows com Autodesk Revit:
      1. Verifica se o pyRevit ja esta instalado; caso nao esteja, baixa e instala
         silenciosamente a versao oficial mais recente (via Winget ou GitHub Releases).
      2. Vincula (attach) o clone master do pyRevit as versoes do Revit instaladas
         na maquina (incluindo o Autodesk Revit 2026).
      3. Copia a extensao PoluxBIM.extension para %AppData%\pyRevit\Extensions e
         registra o diretorio no pyRevit_config.ini.

.PARAMETER SkipPyRevitInstall
    Pula o download/instalacao do pyRevit e atualiza apenas os arquivos da PoluxBIM.extension.

.PARAMETER ForcePyRevitInstall
    Forca o download e reinstalacao da versao mais recente do pyRevit mesmo se ja instalado.

.PARAMETER CloseRevit
    Encerra automaticamente processos Revit.exe abertos caso seja necessario instalar o pyRevit.

.PARAMETER NonInteractive
    Nao solicita confirmacoes interativas no terminal.
#>
[CmdletBinding()]
param(
    [switch]$SkipPyRevitInstall,
    [switch]$ForcePyRevitInstall,
    [switch]$CloseRevit,
    [switch]$NonInteractive
)

$ErrorActionPreference = "Stop"

function Write-Step {
    param([string]$Message)
    Write-Host "`n==> $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "    [OK] $Message" -ForegroundColor Green
}

function Write-Warn {
    param([string]$Message)
    Write-Host "    [AVISO] $Message" -ForegroundColor Yellow
}

function Refresh-SessionPath {
    $machinePath = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
    $userPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
    $combined = "$machinePath;$userPath"

    $candidateBins = @(
        (Join-Path $env:APPDATA "pyRevit-Master\bin"),
        "C:\Program Files\pyRevit-Master\bin",
        (Join-Path $env:ProgramData "pyRevit-Master\bin")
    )
    foreach ($binDir in $candidateBins) {
        if ((Test-Path $binDir) -and ($combined -notlike "*$binDir*")) {
            $combined = "$combined;$binDir"
        }
    }
    $env:Path = $combined
}

function Find-PyRevitCli {
    Refresh-SessionPath
    $cmd = Get-Command pyrevit -ErrorAction SilentlyContinue
    if ($cmd -and (Test-Path $cmd.Source)) {
        return $cmd.Source
    }

    $candidates = @(
        (Join-Path $env:APPDATA "pyRevit-Master\bin\pyrevit.exe"),
        "C:\Program Files\pyRevit-Master\bin\pyrevit.exe",
        (Join-Path $env:ProgramData "pyRevit-Master\bin\pyrevit.exe")
    )
    foreach ($path in $candidates) {
        if (Test-Path $path) {
            return $path
        }
    }
    return $null
}

function Ensure-RevitClosedForInstall {
    $revitProcs = Get-Process Revit -ErrorAction SilentlyContinue
    if (-not $revitProcs) {
        Write-Ok "Nenhum processo Revit.exe em execucao."
        return
    }

    if ($CloseRevit) {
        Write-Warn "Encerrando processos Revit.exe abertos (-CloseRevit)..."
        $revitProcs | Stop-Process -Force
        Start-Sleep -Seconds 2
        Write-Ok "Processos Revit.exe finalizados."
        return
    }

    if ($NonInteractive) {
        throw "O Autodesk Revit esta aberto. Feche o Revit antes de instalar o pyRevit ou use o parametro -CloseRevit."
    }

    Write-Warn "O Autodesk Revit esta aberto ($($revitProcs.Count) instancia(s))."
    Write-Host "    Salve seus projetos no Revit antes de prosseguir com a instalacao do pyRevit." -ForegroundColor Yellow
    $answer = Read-Host "    Deseja fechar o Revit agora para continuar? (S/N)"
    if ($answer -match "^[sSyY]") {
        $revitProcs | Stop-Process -Force
        Start-Sleep -Seconds 2
        Write-Ok "Processos Revit.exe finalizados."
    } else {
        throw "Instalacao cancelada pelo usuario para preservar sessao aberta do Revit."
    }
}

function Install-PyRevitLatest {
    Ensure-RevitClosedForInstall

    # Opcao A: Winget
    $wingetCmd = Get-Command winget -ErrorAction SilentlyContinue
    if ($wingetCmd) {
        Write-Step "Tentando instalar pyRevit silenciosamente via Winget..."
        try {
            & $wingetCmd.Source install --id pyRevitLabs.pyRevit --silent --accept-package-agreements --accept-source-agreements
            $foundAfterWinget = Find-PyRevitCli
            if ($foundAfterWinget) {
                Write-Ok "pyRevit instalado com sucesso via Winget."
                return $foundAfterWinget
            }
        } catch {
            Write-Warn "Winget nao concluiu a instalacao ($($_.Exception.Message)). Acionando fallback via GitHub Releases..."
        }
    }

    # Opcao B: Fallback oficial via GitHub Releases
    Write-Step "Consultando a versao oficial mais recente do pyRevit no GitHub..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    $releaseUrl = "https://api.github.com/repos/pyrevitlabs/pyRevit/releases/latest"
    $release = Invoke-RestMethod -Uri $releaseUrl -Headers @{ "User-Agent" = "BIM_CKS-PoluxBIM-Installer" }

    # Seleciona o instalador completo assinado Per-User (nao-CLI e nao-admin)
    $asset = $release.assets | Where-Object {
        $_.name -match "^pyRevit_[0-9].*_signed\.exe$" -and
        $_.name -notmatch "CLI" -and
        $_.name -notmatch "admin"
    } | Select-Object -First 1

    if (-not $asset) {
        $asset = $release.assets | Where-Object {
            $_.name -like "*.exe" -and $_.name -notmatch "CLI" -and $_.name -notmatch "doctor"
        } | Select-Object -First 1
    }

    if (-not $asset) {
        throw "Nao foi possivel localizar o instalador .exe do pyRevit na release $($release.tag_name)."
    }

    $installerPath = Join-Path $env:TEMP $asset.name
    Write-Host "    Versao encontrada : $($release.tag_name)"
    Write-Host "    Instalador        : $($asset.name)"
    Write-Host "    Destino temporario: $installerPath"

    $curlExe = Join-Path $env:SystemRoot "System32\curl.exe"
    if (Test-Path $curlExe) {
        & $curlExe -fSL $asset.browser_download_url -o $installerPath
        if ($LASTEXITCODE -ne 0) {
            throw "Falha no download do instalador via curl.exe (codigo $LASTEXITCODE)."
        }
    } else {
        Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $installerPath -UseBasicParsing
    }

    if ($asset.digest -and ($asset.digest -match "^sha256:([0-9a-fA-F]{64})$")) {
        $expectedHash = $Matches[1].ToUpperInvariant()
        $actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $installerPath).Hash.ToUpperInvariant()
        if ($actualHash -ne $expectedHash) {
            throw "Falha de integridade SHA-256 no instalador baixado! Esperado: $expectedHash | Obtido: $actualHash"
        }
        Write-Ok "Integridade SHA-256 do instalador verificada."
    }

    Write-Step "Executando instalacao silenciosa do pyRevit ($($release.tag_name))..."
    $proc = Start-Process -FilePath $installerPath -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-" -Wait -PassThru
    if ($proc.ExitCode -ne 0) {
        throw "O instalador do pyRevit retornou codigo de erro $($proc.ExitCode)."
    }

    $cli = Find-PyRevitCli
    if (-not $cli) {
        throw "Instalacao concluida, mas pyrevit.exe nao foi encontrado nos caminhos padrao."
    }

    Write-Ok "pyRevit instalado em: $cli"
    return $cli
}

# ---------------------------------------------------------------------------
# Fluxo Principal
# ---------------------------------------------------------------------------

$RepoRoot = Split-Path -Parent $PSScriptRoot
$SourceExtension = Join-Path $RepoRoot "PoluxBIM.extension"

if (-not (Test-Path (Join-Path $SourceExtension "PoluxBIM.tab"))) {
    throw "Pasta 'PoluxBIM.extension' nao encontrada em '$RepoRoot'. Extraia todo o arquivo ZIP antes de executar."
}

Write-Step "1/4 - Verificando instalacao do pyRevit..."
$pyrevitExe = Find-PyRevitCli

if ($ForcePyRevitInstall -or ((-not $pyrevitExe) -and (-not $SkipPyRevitInstall))) {
    $pyrevitExe = Install-PyRevitLatest
} elseif ($pyrevitExe) {
    $ver = (& $pyrevitExe --version 2>&1 | Select-Object -First 1)
    Write-Ok "pyRevit ja instalado: $ver"
} else {
    Write-Warn "pyRevit CLI nao encontrado e -SkipPyRevitInstall foi informado. Prosseguindo apenas com a copia da extensao."
}

if ($pyrevitExe -and (-not $SkipPyRevitInstall)) {
    Write-Step "2/4 - Vinculando pyRevit ao Autodesk Revit (attach master default --installed)..."
    & $pyrevitExe attach master default --installed
    Write-Ok "Clone master vinculado as versoes do Revit instaladas."
} else {
    Write-Step "2/4 - Etapa de vinculo do pyRevit ignorada (-SkipPyRevitInstall)."
}

Write-Step "3/4 - Instalando extensao PoluxBIM.extension..."
$ExtensionsRoot = Join-Path $env:APPDATA "pyRevit\Extensions"
$TargetExtension = Join-Path $ExtensionsRoot "PoluxBIM.extension"

New-Item -ItemType Directory -Force -Path $ExtensionsRoot | Out-Null
if (Test-Path $TargetExtension) {
    Remove-Item -Recurse -Force $TargetExtension
}
Copy-Item -Path $SourceExtension -Destination $TargetExtension -Recurse -Force
Write-Ok "Extensao copiada para: $TargetExtension"

if ($pyrevitExe) {
    & $pyrevitExe extensions paths add $ExtensionsRoot | Out-Null
    Write-Ok "Diretorio de extensoes registrado no pyRevit_config.ini."
}

Write-Step "4/4 - Validando instalacao e manifestos .addin..."
$addinPaths = @()
foreach ($baseAddinDir in @(
    (Join-Path $env:APPDATA "Autodesk\Revit\Addins"),
    "C:\ProgramData\Autodesk\Revit\Addins"
)) {
    if (Test-Path $baseAddinDir) {
        $found = Get-ChildItem -Path $baseAddinDir -Filter "*pyRevit*.addin" -Recurse -ErrorAction SilentlyContinue
        if ($found) {
            $addinPaths += $found.FullName
        }
    }
}

Write-Host "`n============================================================================" -ForegroundColor Green
Write-Host "  RESUMO DA INSTALACAO - PoluxBIM (BIM_CKS)" -ForegroundColor Green
Write-Host "============================================================================" -ForegroundColor Green
if ($pyrevitExe) {
    $verOut = (& $pyrevitExe --version 2>&1 | Select-Object -First 1)
    Write-Host "  pyRevit CLI        : $verOut"
}
Write-Host "  Extensao instalada : $TargetExtension"
if ($addinPaths.Count -gt 0) {
    Write-Host "  Manifestos .addin  :"
    foreach ($ap in $addinPaths) {
        Write-Host "    - $ap"
    }
}
Write-Host "`n  COMO USAR NO REVIT:" -ForegroundColor Cyan
Write-Host "  1. Abra o Autodesk Revit (ou clique em pyRevit -> Reload se ja estiver aberto)."
Write-Host "  2. Acesse a aba 'PoluxBIM' -> painel 'Documentacao' -> botao 'Cotar Laje'."
Write-Host "============================================================================" -ForegroundColor Green
