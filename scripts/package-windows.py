"""Create a portable Windows x64 release from the production renderer and frozen backend."""
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
if sys.platform != "win32":
    raise SystemExit("Build the Windows package on Windows x64.")
arch = subprocess.check_output(["node", "-p", "process.arch"], text=True).strip()
if arch != "x64":
    raise SystemExit("Install Windows x64 Node.js before building.")

def run(*args):
    subprocess.run(args, check=True)

def freeze_backend():
    venv = Path("out/release-venv")
    runtime = venv / "Scripts/python.exe"
    if not runtime.exists():
        run(sys.executable, "-m", "venv", "--without-pip", venv)
    run(sys.executable, "-m", "pip", "--python", venv, "install", "-r", "backend/requirements.txt", "pyinstaller>=6,<7")
    run(runtime, "-m", "PyInstaller", "--noconfirm", "--name", "ghostdesk-service",
        "--workpath", "out/freeze", "--distpath", "out/service", "--specpath", "out",
        "--paths", str(ROOT), "--add-data", str(ROOT / "backend/db/schema.sql") + ";backend/db",
        "--collect-submodules", "uvicorn", "--collect-data", "uiautomation",
        "--collect-data", "docx", "--collect-data", "pptx", "--collect-all", "google.genai",
        "--hidden-import", "websockets.legacy.server", "backend/main.py")


def package_desktop():
    run("npm.cmd", "run", "build")
    metadata = json.loads(Path("package.json").read_text(encoding="utf-8"))
    release = Path("website/downloads/GhostDesk-Windows-x64.zip")
    release.parent.mkdir(exist_ok=True)
    temp = release.with_suffix(".partial")
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as archive:
        def tree(source, target):
            for file in Path(source).rglob("*"):
                if file.is_file():
                    name = file.relative_to(source)
                    if source == "node_modules/electron/dist" and name.as_posix() == "electron.exe":
                        name = Path("GhostDesk.exe")
                    archive.write(file, Path("GhostDesk") / target / name)
        tree("node_modules/electron/dist", "")
        for part in ("main", "preload", "renderer", "auth"):
            tree("out/" + part, "resources/app/out/" + part)
        archive.writestr("GhostDesk/resources/app/package.json", json.dumps({
            "name": "ghostdesk", "productName": "GhostDesk", "main": metadata["main"], "version": metadata["version"]
        }))
        tree("out/service/ghostdesk-service", "resources/service")
    os.replace(temp, release)
    print(release.resolve())


if __name__ == "__main__":
    freeze_backend()
    package_desktop()
