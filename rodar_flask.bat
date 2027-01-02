@echo off
rem Painel T3 em Flask (sem Streamlit) em http://localhost:3016 (ou PAINEL_PORTA). So a Produtividade: /prod
rem   pip install -r requirements-flask.txt   antes da primeira vez
rem   rodar_flask.bat demo                    dados de exemplo, em http://localhost:3017
setlocal
cd /d "%~dp0"
if /i "%1"=="demo" (
  set "PAINEL_DEMO=1"
  set "PAINEL_DADOS=%~dp0dados_demo"
  if "%PAINEL_PORTA%"=="" set PAINEL_PORTA=3017
) else (
  set "PAINEL_DEMO="
  if not exist .env (
    echo Falta o arquivo .env: copie o .env.example para .env e preencha os dados do banco.
    pause
    exit /b 1
  )
)
if "%PAINEL_PORTA%"=="" set PAINEL_PORTA=3016
python -m web_flask
if errorlevel 1 (
  echo.
  echo O servidor parou com erro. Falta instalar?  pip install -r requirements-flask.txt
  echo Porta ocupada?  set PAINEL_PORTA=3020
  pause
)
