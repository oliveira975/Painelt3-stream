@echo off
rem Gera o dist\PainelT3.exe com o PyInstaller: o painel em Flask num arquivo so (o outro computador nao precisa de Python).
rem Precisa de Python 3.12 ou mais novo (64 bits) e de internet neste computador. Nao inicia o painel. Usa um ambiente proprio (.venv-exe), para nao mexer no Python da maquina nem levar pacote a mais.
setlocal
cd /d "%~dp0"
set "PY=.venv-exe\Scripts\python.exe"

rem Ambiente que ja funciona neste computador: reaproveita. Copiado de outro computador nao funciona: cria de novo.
if not exist "%PY%" goto criar
"%PY%" -c "import sys, pip" >nul 2>nul
if not errorlevel 1 goto instalar
echo O .venv-exe veio de outro computador ou esta incompleto: criando de novo.
rmdir /s /q .venv-exe

:criar
set "BASE="
for %%P in ("py -3" "python") do if not defined BASE call :testar %%P
if not defined BASE goto sem_python
echo [1/3] Criando o ambiente .venv-exe com %BASE% ...
%BASE% -m venv .venv-exe
if errorlevel 1 goto erro

:instalar
echo [2/3] Instalando os pacotes ...
"%PY%" -m pip install --quiet --disable-pip-version-check -r requirements-flask.txt "pyinstaller>=6.10"
if errorlevel 1 goto sem_pacotes

echo [3/3] Gerando o PainelT3.exe (leva alguns minutos) ...
"%PY%" -m PyInstaller --noconfirm --clean --log-level WARN --onefile --console --name PainelT3 ^
  --distpath dist --workpath build --specpath build ^
  --add-data "%CD%\web\templates;web/templates" ^
  --add-data "%CD%\web\static;web/static" ^
  --add-data "%CD%\static;static" ^
  --collect-submodules mysql.connector.plugins ^
  --collect-submodules mysql.connector.locales ^
  --hidden-import sqlalchemy.dialects.mysql.mysqlconnector ^
  --exclude-module tkinter --exclude-module streamlit --exclude-module fastapi ^
  painel_exe.py
if errorlevel 1 goto erro
copy /y .env.example dist\.env.example >nul

echo.
echo Pronto: dist\PainelT3.exe
echo Ponha o .env (e os certificados, se usar) na mesma pasta do .exe. Ele NAO vai dentro do .exe: tem a senha do banco.
echo Teste sem banco:  dist\PainelT3.exe demo
echo.
pause
exit /b 0

:testar
%~1 -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) and sys.maxsize > 2**32 else 1)" >nul 2>nul
if not errorlevel 1 set "BASE=%~1"
exit /b 0

:sem_python
echo.
echo Nao achei o Python 3.12 ou mais novo (64 bits). Instale de https://www.python.org/downloads/ marcando
echo "Add python.exe to PATH", feche esta janela e rode o gerar_exe.bat de novo.
pause
exit /b 1

:sem_pacotes
echo.
echo Nao instalou os pacotes: veja a mensagem acima. Precisa de internet. Na rede da empresa, o proxy pode bloquear o pip;
echo se tiver o endereco dele, rode antes nesta janela:  set HTTPS_PROXY=http://endereco:porta
pause
exit /b 1

:erro
echo.
echo Nao gerou o .exe: veja a mensagem acima. Se for "acesso negado", feche o PainelT3.exe aberto e tente de novo.
pause
exit /b 1
