import os
import subprocess
from pathlib import Path


def find_visual_studio():
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if vswhere.is_file():
        found = subprocess.check_output(
            [str(vswhere), "-latest", "-products", "*", "-requires",
             "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
            text=True,
        ).strip()
        if found:
            return Path(found)
    fallback = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft Visual Studio" / "18" / "Community"
    if (fallback / "VC" / "Auxiliary" / "Build" / "vcvars64.bat").is_file():
        return fallback
    raise SystemExit("нужна Visual Studio с компилятором C++ x64")


def compiler_env():
    vcvars = find_visual_studio() / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
    done = subprocess.run(f'call "{vcvars}" >nul && set', shell=True, capture_output=True)
    if done.returncode:
        raise SystemExit("не удалось включить среду Visual Studio")
    env = {key.upper(): value for key, value in os.environ.items()}
    for line in done.stdout.decode("mbcs", errors="replace").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            env[key.upper()] = value
    os.environ.update(env)
    return env
