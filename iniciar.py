import os
import platform
import shutil
import subprocess
import sys


ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
SYSTEM = platform.system().lower()


def get_python_cmd():
    if SYSTEM == "windows":
        return ["py", "-3"] if shutil.which("py") else [sys.executable]
    return [sys.executable]


def get_venv_dir():
    if SYSTEM == "windows":
        base_dir = os.path.join(os.environ.get("LOCALAPPDATA", ROOT_DIR), "MediaMasterPro")
        os.makedirs(base_dir, exist_ok=True)
        return os.path.join(base_dir, "venv")
    return os.path.join(ROOT_DIR, ".venv")


def venv_python(venv_dir):
    if SYSTEM == "windows":
        return os.path.join(venv_dir, "Scripts", "python.exe")
    return os.path.join(venv_dir, "bin", "python")


def ensure_venv(venv_dir):
    python_in_venv = venv_python(venv_dir)
    if os.path.exists(python_in_venv):
        return python_in_venv

    print("Creando entorno virtual...")
    subprocess.check_call(get_python_cmd() + ["-m", "venv", venv_dir])
    return python_in_venv


def run_pip(python_bin, args):
    subprocess.check_call([python_bin, "-m", "pip"] + args)


def main():
    print("----------------------------------------------------")
    print(" MediaMaster Pro - Inicio multiplataforma")
    print("----------------------------------------------------")

    venv_dir = get_venv_dir()
    python_bin = ensure_venv(venv_dir)

    print("Actualizando pip...")
    run_pip(python_bin, ["install", "--upgrade", "pip"])

    print("Instalando dependencias...")
    run_pip(python_bin, ["install", "-r", os.path.join(ROOT_DIR, "requirements.txt")])

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("AVISO: FFmpeg no está en el PATH. Instálalo para descargar y convertir audio/video.")

    print("Iniciando MediaMaster Pro...")
    os.chdir(ROOT_DIR)
    subprocess.call([python_bin, os.path.join(ROOT_DIR, "main.py")])


if __name__ == "__main__":
    main()