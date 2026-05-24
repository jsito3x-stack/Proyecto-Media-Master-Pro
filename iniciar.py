import os
import platform
import shutil
import subprocess
import sys
from glob import glob


ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
SYSTEM = platform.system().lower()


def get_python_cmd():
    if SYSTEM == "windows":
        return ["py", "-3"] if shutil.which("py") else [sys.executable]
    return [sys.executable]


def get_venv_dir():
    if SYSTEM == "windows":
        # Ruta corta para evitar errores de Windows por longitud de ruta.
        preferred = os.environ.get("MEDIAMASTER_VENV", r"C:\venvs\mediamaster")
        if os.path.isabs(preferred):
            return preferred
        return os.path.join(ROOT_DIR, preferred)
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


def find_ffmpeg():
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path

    if SYSTEM == "windows":
        local_appdata = os.environ.get("LOCALAPPDATA", "")
        candidates = []

        if local_appdata:
            candidates.extend(
                glob(
                    os.path.join(
                        local_appdata,
                        "Microsoft",
                        "WinGet",
                        "Packages",
                        "*FFmpeg*",
                        "**",
                        "ffmpeg.exe",
                    ),
                    recursive=True,
                )
            )
            candidates.append(
                os.path.join(local_appdata, "Microsoft", "WindowsApps", "ffmpeg.exe")
            )

        program_data = os.environ.get("ProgramData", "")
        if program_data:
            candidates.append(os.path.join(program_data, "chocolatey", "bin", "ffmpeg.exe"))

        user_profile = os.environ.get("USERPROFILE", "")
        if user_profile:
            candidates.append(os.path.join(user_profile, "scoop", "shims", "ffmpeg.exe"))

        for candidate in candidates:
            if os.path.exists(candidate):
                return candidate

    return None


def register_ffmpeg_path(ffmpeg_path):
    ffmpeg_dir = os.path.dirname(ffmpeg_path)
    current_path = os.environ.get("PATH", "")
    path_entries = current_path.split(os.pathsep) if current_path else []
    if ffmpeg_dir not in path_entries:
        os.environ["PATH"] = ffmpeg_dir + os.pathsep + current_path if current_path else ffmpeg_dir


def get_ffmpeg_install_command():
    if SYSTEM == "windows":
        if shutil.which("winget"):
            return [
                "winget",
                "install",
                "--id",
                "Gyan.FFmpeg",
                "--exact",
                "--accept-source-agreements",
                "--accept-package-agreements",
            ]
        if shutil.which("choco"):
            return ["choco", "install", "ffmpeg", "-y"]
        if shutil.which("scoop"):
            return ["scoop", "install", "ffmpeg"]
        return None

    if shutil.which("apt-get"):
        return ["sudo", "apt-get", "update"], ["sudo", "apt-get", "install", "-y", "ffmpeg"]
    if shutil.which("dnf"):
        return ["sudo", "dnf", "install", "-y", "ffmpeg"]
    if shutil.which("pacman"):
        return ["sudo", "pacman", "-Sy", "--noconfirm", "ffmpeg"]
    if shutil.which("zypper"):
        return ["sudo", "zypper", "--non-interactive", "install", "ffmpeg"]
    return None


def ensure_ffmpeg():
    ffmpeg_path = find_ffmpeg()
    if ffmpeg_path:
        register_ffmpeg_path(ffmpeg_path)
        print(f"FFmpeg detectado: {ffmpeg_path}")
        return

    print("FFmpeg no está en el PATH. Intentando instalarlo automáticamente...")
    command = get_ffmpeg_install_command()
    if command is None:
        raise RuntimeError(
            "No se encontró un gestor compatible para instalar FFmpeg automáticamente. "
            "Instálalo manualmente y vuelve a ejecutar iniciar.py."
        )

    commands = command if isinstance(command[0], list) else [command]
    for cmd in commands:
        try:
            subprocess.check_call(cmd)
        except subprocess.CalledProcessError:
            ffmpeg_path = find_ffmpeg()
            if ffmpeg_path:
                register_ffmpeg_path(ffmpeg_path)
                print(f"FFmpeg detectado tras la instalación: {ffmpeg_path}")
                return
            raise

    ffmpeg_path = find_ffmpeg()
    if not ffmpeg_path:
        raise RuntimeError("FFmpeg se intentó instalar, pero sigue sin aparecer en el PATH.")

    register_ffmpeg_path(ffmpeg_path)
    print(f"FFmpeg instalado correctamente: {ffmpeg_path}")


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

    ensure_ffmpeg()

    print("Iniciando MediaMaster Pro...")
    os.chdir(ROOT_DIR)
    subprocess.call([python_bin, os.path.join(ROOT_DIR, "main.py")])


if __name__ == "__main__":
    main()