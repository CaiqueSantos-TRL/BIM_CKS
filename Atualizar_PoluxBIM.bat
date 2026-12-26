@echo off
setlocal
title Atualizador Rapido - Extensao PoluxBIM (BIM_CKS)

echo ============================================================================
echo   BIM_CKS - Atualizacao Rapida da Extensao PoluxBIM
echo ============================================================================
echo.

if not exist "%~dp0scripts\install.ps1" (
    echo [ERRO] Arquivo scripts\install.ps1 nao encontrado!
    echo Extraia TODOS os arquivos da pasta ZIP antes de executar este atualizador.
    echo.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1" -SkipPyRevitInstall %*
set "EXIT_CODE=%ERRORLEVEL%"

echo.
pause
exit /b %EXIT_CODE%
