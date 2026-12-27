@echo off
rem Painel T3 web (FastAPI, paginas montadas no servidor) em http://localhost:3012 (ou PAINEL_PORTA).
rem Nao precisa de Node nem npm: so Python. Pode rodar junto com o Streamlit (rodar.bat): so um dos dois le o banco.
rem   rodar_web.bat        usa o banco do Manhattan (.env)
rem   rodar_web.bat demo   dados de exemplo (sem o banco)
setlocal
cd /d "%~dp0"
if /i "%1"=="demo" (
  set "PAINEL_DEMO=1"
  set "PAINEL_DADOS=%~dp0dados_demo"
  if "%PAINEL_PORTA%"=="" set PAINEL_PORTA=3013
) else (
  set "PAINEL_DEMO="
  if not exist .env (
    echo Falta o arquivo .env: copie o .env.example para .env e preencha os dados do banco.
    pause
    exit /b 1
  )
)
if "%PAINEL_PORTA%"=="" set PAINEL_PORTA=3012
echo Abrindo em http://localhost:%PAINEL_PORTA%  (Ctrl+C para parar)
start "" /b cmd /c "timeout /t 3 /nobreak >nul & start "" http://localhost:%PAINEL_PORTA%"
python -m uvicorn web.main:app --host 0.0.0.0 --port %PAINEL_PORTA% --log-level warning
if errorlevel 1 (
  echo.
  echo O servidor parou com erro. Se a mensagem fala em porta ocupada, use outra:  set PAINEL_PORTA=3020
  pause
)
