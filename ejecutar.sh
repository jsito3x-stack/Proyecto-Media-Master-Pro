#!/bin/bash

# Configuración de rutas
ENV_DIR="entorno"
MAIN_FILE="main.py"

echo "----------------------------------------------------"
echo " 🚀 MediaMaster Pro - Sistema de Inicio Integrado"
echo "----------------------------------------------------"

# --- PASO 0: Validar dependencias del sistema (Fuera del venv) ---
# Necesario para yt-dlp (unión de formatos) y Whisper (procesamiento de audio)
if ! command -v ffmpeg &> /dev/null; then
    echo "⚙️  FFmpeg no encontrado. Instalando componentes de sistema..."
    sudo apt update && sudo apt install -y ffmpeg
else
    echo "✅ FFmpeg detectado (Sistema)."
fi

# Deno es el motor JS recomendado por yt-dlp para Ubuntu
if ! command -v deno &> /dev/null; then
    echo "⚙️  Instalando Deno para resolver retos de YouTube..."
    curl -fsSL https://deno.land | sh > /dev/null
    # Exportar temporalmente para esta sesión si es la primera vez
    export DENO_INSTALL="$HOME/.deno"
    export PATH="$DENO_INSTALL/bin:$PATH"
else
    echo "✅ Deno detectado (Motor JS)."
fi

# --- PASO 1: Gestión del Entorno Virtual ---
if [ ! -d "$ENV_DIR" ]; then
    echo "📂 Creando entorno virtual nuevo..."
    python3 -m venv $ENV_DIR
else
    source $ENV_DIR/bin/activate 2> /dev/null
    if ! pip --version &> /dev/null; then
        echo "⚠️  Entorno corrupto. Regenerando..."
        deactivate 2> /dev/null
        rm -rf $ENV_DIR
        python3 -m venv $ENV_DIR
    fi
fi

source $ENV_DIR/bin/activate
echo "✅ Entorno virtual listo."
echo ""

# --- PASO 2: Instalación y Actualización de Librerías ---
echo "🔄 Sincronizando dependencias..."
echo "----------------------------------------------------"

# Librerías base y motor de descarga
echo "📦 [1/2] Actualizando Interfaz y yt-dlp..."
pip install --upgrade pip --progress-bar on
# Incluimos setuptools y ffmpeg-python para que la IA no dé errores de ruta
pip install -U "setuptools<82" PyQt6 yt-dlp quickjs requests pyperclip ffmpeg-python --progress-bar on

# Librerías de Inteligencia Artificial
echo ""
echo "🧠 [2/2] Actualizando Motores de IA (Whisper/TTS)..."
pip install -U openai-whisper deep-translator edge-tts --progress-bar on

echo "----------------------------------------------------"
echo "✅ Todo listo para despegar."
echo ""

# --- PASO 3: Ejecución ---
# Aseguramos que Deno esté en el PATH para el proceso hijo de Python
export DENO_INSTALL="$HOME/.deno"
export PATH="$DENO_INSTALL/bin:$PATH"

echo "▶️  Iniciando MediaMaster Pro..."
echo "----------------------------------------------------"
python $MAIN_FILE

