@echo off
setlocal

set "ROOT=%~dp0"
set "SILENT=0"
set "FAILED=0"

if /I "%~1"=="--silencioso" set "SILENT=1"
if /I "%~1"=="/silencioso" set "SILENT=1"

if defined MEDIAMASTER_VENV (
    set "VENV_DIR=%MEDIAMASTER_VENV%"
) else (
    set "VENV_DIR=C:\venvs\mediamaster"
)

set "PYTHON_BIN=%VENV_DIR%\Scripts\python.exe"

if "%SILENT%"=="0" (
    echo ----------------------------------------------------
    echo MediaMaster Pro - Diagnostico rapido
    echo ----------------------------------------------------
    echo Proyecto: %ROOT%
    echo VENV: %VENV_DIR%
    echo.
)

if not exist "%PYTHON_BIN%" (
    if "%SILENT%"=="0" (
        echo ERROR: No existe el entorno en %VENV_DIR%.
        echo Ejecuta mantenimiento.bat para crearlo y preparar dependencias.
    ) else (
        echo FAIL: venv no encontrado en %VENV_DIR%
    )
    exit /b 1
)

if "%SILENT%"=="0" (
    echo [1/4] Python activo
    "%PYTHON_BIN%" --version || set "FAILED=1"
    echo.
) else (
    "%PYTHON_BIN%" --version >nul 2>&1 || set "FAILED=1"
)

if "%SILENT%"=="0" (
    echo [2/4] Paquetes criticos
    for %%P in (PyQt6 yt-dlp opencv-python openai-whisper deep-translator edge-tts ffmpeg-python requests) do (
        "%PYTHON_BIN%" -m pip show %%P 2>nul | findstr /R /C:"^Name" /C:"^Version"
        if errorlevel 1 set "FAILED=1" & echo Name: %%P ^(NO INSTALADO^)
        echo.
    )
) else (
    for %%P in (PyQt6 yt-dlp opencv-python openai-whisper deep-translator edge-tts ffmpeg-python requests) do (
        "%PYTHON_BIN%" -m pip show %%P >nul 2>&1 || set "FAILED=1"
    )
)

if "%SILENT%"=="0" (
    echo [3/4] Comprobacion de imports
    "%PYTHON_BIN%" -c "import cv2, yt_dlp, requests, PyQt6; print('Imports base: OK')" || set "FAILED=1"
    echo.
) else (
    "%PYTHON_BIN%" -c "import cv2, yt_dlp, requests, PyQt6" >nul 2>&1 || set "FAILED=1"
)

if "%SILENT%"=="0" (
    echo [4/4] FFmpeg
    where ffmpeg >nul 2>&1
    if errorlevel 1 (
        set "FAILED=1"
        echo ffmpeg: NO EN PATH
    ) else (
        for /f "delims=" %%F in ('where ffmpeg') do echo ffmpeg path: %%F
        ffmpeg -version 2>nul | findstr /B /C:"ffmpeg version"
    )
) else (
    where ffmpeg >nul 2>&1 || set "FAILED=1"
)

if "%SILENT%"=="0" (
    echo.
)

if "%FAILED%"=="0" (
    if "%SILENT%"=="0" (
        echo OK: diagnostico finalizado.
    ) else (
        echo PASS: diagnostico OK
    )
    endlocal
    exit /b 0
)

if "%SILENT%"=="0" (
    echo FAIL: diagnostico con incidencias.
) else (
    echo FAIL: diagnostico con incidencias
)

endlocal
exit /b 1
