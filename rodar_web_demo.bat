@echo off
rem Painel T3 web com dados de exemplo (sem o banco) em http://localhost:8002
rem Porta diferente da do rodar_web.bat (8000), para os dois rodarem juntos.
cd /d "%~dp0"
if "%PAINEL_PORTA%"=="" set PAINEL_PORTA=8002
call "%~dp0rodar_web.bat" demo
