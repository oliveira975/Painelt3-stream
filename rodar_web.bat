@echo off
rem Painel T3 web (React + API) em http://localhost:3012 (ou PAINEL_PORTA). Leve para muitos acessos ao mesmo tempo.
rem Pode rodar junto com o Streamlit (rodar.bat): só um dos dois lê o banco, o outro usa o que ele gravou.
rem   rodar_web.bat        usa o banco do Manhattan (.env)
rem   rodar_web.bat demo   dados de exemplo (sem o banco)
setlocal
cd /d "%~dp0"
if /i "%1"=="demo" (
  set "PAINEL_DEMO=1"
  set "PAINEL_DADOS=%~dp0dados_demo"
) else (
  set "PAINEL_DEMO="
  if not exist .env (
    echo Falta o arquivo .env: copie o .env.example para .env e preencha os dados do banco.
    pause
    exit /b 1
  )
)
if "%PAINEL_PORTA%"=="" set PAINEL_PORTA=3012
if not exist frontend\dist\index.html (
  echo Compilando o front...
  pushd frontend
  if not exist node_modules call npm install || goto erro
  call npm run build || goto erro
  popd
)
echo Abrindo em http://localhost:%PAINEL_PORTA%  (Ctrl+C para parar)
start "" http://localhost:%PAINEL_PORTA%
python -m uvicorn painel.web.main:app --host 0.0.0.0 --port %PAINEL_PORTA% --log-level warning
goto :eof
:erro
echo Falhou. Veja a mensagem acima.
pause
