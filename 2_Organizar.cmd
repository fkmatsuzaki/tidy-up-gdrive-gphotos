@echo off
title Organizador de Fotos
set "ORG_APP=%~dp0app"
if not exist "%ORG_APP%\.venv\Scripts\python.exe" (
  echo O organizador ainda nao foi instalado. Abra primeiro o arquivo 1_Instalar.
  echo.
  pause
  exit /b 1
)
rem Le de novo a lista de programas, para achar o que acabou de ser instalado.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "$env:Path=[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User'); & (Join-Path $env:ORG_APP '.venv\Scripts\python.exe') (Join-Path $env:ORG_APP 'organizador.py'); exit $LASTEXITCODE"
if errorlevel 1 pause
