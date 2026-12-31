"""Build the optional local authority's copy of the exact gameplay model."""
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[2]
SAVED = PROJECT / "Saved" / "ValeLife"
HEADER = PROJECT / "Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeLife.Model.h"
VILLAGE = HEADER.with_name("ValeVillage.Model.h")
BRIDGE = ROOT / "bridge.cpp"


def library_path():
    sources = b"".join(path.read_bytes() for path in (HEADER, VILLAGE, BRIDGE))
    fingerprint = hashlib.sha256(sources).hexdigest()[:16]
    suffix = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
    return SAVED / f"weirfold-{platform.machine()}-{fingerprint}{suffix}"


def msvc_environment():
    if shutil.which("cl"):
        return os.environ.copy()
    tools = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    installation = subprocess.check_output(
        [tools, "-latest", "-products", "*", "-requires",
         "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
        text=True,
    ).strip()
    if not installation:
        raise SystemExit("Install Visual Studio Build Tools with Desktop development with C++.")
    setup = Path(installation) / "VC/Auxiliary/Build/vcvars64.bat"
    # Use the installed SDK's own environment setup without modifying this shell.
    env = subprocess.check_output(
        [os.environ["COMSPEC"], "/d", "/c", "call vcvars64.bat >nul && set"], cwd=setup.parent,
        encoding="mbcs", errors="replace",
    )
    return dict(row.split("=", 1) for row in env.splitlines() if "=" in row and not row.startswith("="))


def build():
    SAVED.mkdir(parents=True, exist_ok=True)
    lib = library_path()
    if sys.platform == "win32":
        env = msvc_environment()
        compiler = shutil.which("cl.exe", path=env.get("Path", env.get("PATH")))
        if not compiler:
            raise SystemExit("Cannot find cl.exe in the Visual Studio toolchain.")
        cmd = [compiler, "/nologo", "/W4", "/WX", "/O2", "/MT", "/std:c++17", "/LD",
               str(BRIDGE), "/link", f"/OUT:{lib.name}"]
        subprocess.run(cmd, check=True, cwd=SAVED, env=env)
    else:
        mode = "-dynamiclib" if sys.platform == "darwin" else "-shared"
        subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fPIC",
                        "-O2", "-fvisibility=hidden", mode, str(BRIDGE), "-o", str(lib)],
                       check=True, cwd=SAVED)
    print(lib)


if __name__ == "__main__":
    build()
