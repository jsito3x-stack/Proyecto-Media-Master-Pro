@echo off
setlocal

set "ROOT=%~dp0"

if defined MEDIAMASTER_VENV (
    set "VENV_DIR=%MEDIAMASTER_VENV%"
) else (
    set "VENV_DIR=C:\venvs\mediamaster"
)

set "PYTHON_BIN=%VENV_DIR%\Scripts\python.exe"

echo ----------------------------------------------------
echo MediaMaster Pro - Mantenimiento de entorno
echo ----------------------------------------------------
echo VENV: %VENV_DIR%

if not exist "%PYTHON_BIN%" (
    echo Creando entorno virtual...
    py -3 -m venv "%VENV_DIR%" || python -m venv "%VENV_DIR%"
)

if not exist "%PYTHON_BIN%" (
    echo ERROR: no se pudo crear el entorno virtual en %VENV_DIR%.
    exit /b 1
)

echo Actualizando pip...
"%PYTHON_BIN%" -m pip install --upgrade pip || exit /b 1

echo Instalando/actualizando dependencias...
"%PYTHON_BIN%" -m pip install -r "%ROOT%requirements.txt" || exit /b 1

echo Validando sintaxis de modulos principales...
"%PYTHON_BIN%" -m py_compile "%ROOT%iniciar.py" "%ROOT%main.py" "%ROOT%downloader.py" "%ROOT%video_enhancer.py" "%ROOT%translator.py" "%ROOT%styles.py" || exit /b 1

echo.
echo OK: mantenimiento completado correctamente.
echo Puedes iniciar la app con iniciar.bat

endlocal
exit /b 0
