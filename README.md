# Proyecto-Media-Master-Pro

Proyecto de Media Master Pro.

## Arranque

Windows:

```bat
iniciar.bat
```

El arranque en Windows prioriza un entorno virtual en ruta corta:

`C:\venvs\mediamaster`

Esto evita fallos de instalación por rutas largas. Si no existe, `iniciar.py` lo crea automáticamente.

Preparación manual opcional (solo primera vez):

```bat
py -3 -m venv C:\venvs\mediamaster
C:\venvs\mediamaster\Scripts\python.exe -m pip install -r requirements.txt
```

Si quieres usar otra ruta, define la variable de entorno `MEDIAMASTER_VENV`.

### Mantenimiento rapido (Windows)

Para actualizar dependencias y validar el entorno en un solo paso:

```bat
mantenimiento.bat
```

Este script:

- crea el venv en `C:\venvs\mediamaster` (o en `MEDIAMASTER_VENV`),
- actualiza `pip`,
- reinstala dependencias desde `requirements.txt`,
- compila modulos clave para comprobar sintaxis.

### Diagnostico rapido (Windows)

Para revisar estado de entorno, paquetes y ffmpeg en una sola salida:

```bat
diagnostico.bat
```

Modo resumen (solo PASS/FAIL):

```bat
diagnostico.bat --silencioso
```

Este script verifica:

- Python activo del venv corto,
- version de paquetes criticos,
- imports base (`cv2`, `yt_dlp`, `requests`, `PyQt6`),
- disponibilidad y version de `ffmpeg` en `PATH`.

Linux:

```bash
./ejecutar.sh
```

Comando único en ambos sistemas:

```bash
python iniciar.py
```

El lanzador intenta detectar e instalar `ffmpeg` automáticamente si encuentra un gestor compatible en el sistema.

## Recuperar el proyecto

Si pierdes la carpeta local, puedes bajarla otra vez desde GitHub con:

```bash
git clone https://github.com/jsito3x-stack/Proyecto-Media-Master-Pro.git
```

Si ya tienes una copia descargada y solo quieres traer cambios nuevos:

```bash
git pull
```

## Archivos locales que no se suben

El entorno virtual y los archivos temporales se ignoran para no llenar el repositorio con contenido generado localmente.
