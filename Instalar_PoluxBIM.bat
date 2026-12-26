@echo off
setlocal
title Instalador Completo - PoluxBIM + pyRevit (BIM_CKS)

echo ============================================================================
echo   BIM_CKS - Instalador Automatico (pyRevit + Extensao PoluxBIM)
echo ============================================================================
echo.

if not exist "%~dp0scripts\install.ps1" (
    echo [ERRO] Arquivo scripts\install.ps1 nao encontrado!
    echo Extraia TODOS os arquivos da pasta ZIP antes de executar este instalador.
    echo.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1" %*
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if "%EXIT_CODE%"=="0" (
    echo [SUCESSO] Processo finalizado com exito!
) else (
    echo [ATENCAO] O instalador retornou o codigo %EXIT_CODE%. Verifique as mensagens acima.
)
echo.
pause
exit /b %EXIT_CODE%
