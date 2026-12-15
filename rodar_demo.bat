@echo off
cd /d "%~dp0"
set PAINEL_DEMO=1
set PAINEL_DADOS=%~dp0dados_demo
python -m streamlit run app.py --server.port 8502
