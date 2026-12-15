@echo off
cd /d "%~dp0"
if not exist .env (
  echo Falta o arquivo .env: copie o .env.example para .env e preencha os dados do banco.
  pause
  exit /b 1
)
python -m streamlit run app.py --server.port 8501
