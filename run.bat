@echo off
set "PYTHON="
set "PYVER="
py -3.15-64 --version >nul 2>nul
if not errorlevel 1 (
  set "PYTHON=py -3.15-64"
  set "PYVER=315"
)
if not defined PYTHON (
  py -3.14-64 --version >nul 2>nul
  if not errorlevel 1 (
    set "PYTHON=py -3.14-64"
    set "PYVER=314"
  )
)
if not defined PYTHON (
  echo ERRO: OuveTag requer Python 3.14 ou 3.15 de 64 bits.
  exit /b 1
)
set "VENV=.venv-py%PYVER%"
if not exist "%VENV%\Scripts\python.exe" %PYTHON% -m venv "%VENV%"
call "%VENV%\Scripts\activate.bat"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
where ffmpeg >nul 2>nul || echo AVISO: instale ffmpeg
start "" http://127.0.0.1:8770
python -m uvicorn app.main:app --host 127.0.0.1 --port 8770
