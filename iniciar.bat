@echo off
set "ROOT=%~dp0"
set "SHORT_PY=C:\venvs\mediamaster\Scripts\python.exe"

if exist "%SHORT_PY%" (
	"%SHORT_PY%" "%ROOT%iniciar.py"
) else (
	py -3 "%ROOT%iniciar.py" || python "%ROOT%iniciar.py"
)