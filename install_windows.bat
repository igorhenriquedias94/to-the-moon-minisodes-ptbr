@echo off
chcp 65001 >nul
setlocal

echo ============================================================
echo   To the Moon: Sigmund Minisode 1 ^& 2 - Traducao PT-BR
echo ============================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python 3 nao encontrado no PATH.
    echo Instale em https://www.python.org/downloads/ marcando "Add Python to PATH".
    pause
    exit /b 1
)

set "TARGET=%~1"
if "%TARGET%"=="" (
    echo Informe o caminho da pasta "to_the_moon" ^(ex.: E:\ports\to_the_moon^)
    echo ou arraste a pasta para esta janela e aperte Enter:
    set /p "TARGET=> "
)

set "TARGET=%TARGET:"=%"
python "%~dp0install_ptbr.py" "%TARGET%"
echo.
pause
