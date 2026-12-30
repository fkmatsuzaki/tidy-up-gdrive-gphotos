@echo off
title Instalador do Organizador de Fotos
rem Libera apenas este script, so nesta janela. Nao muda a configuracao do Windows.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\instalar.ps1"
echo.
pause
