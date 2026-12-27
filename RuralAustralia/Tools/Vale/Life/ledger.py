"""Compile and exercise the real exchange-board lettering without Unreal."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from build_kernel import HEADER, PROJECT, msvc_environment

SOURCE = Path(__file__).with_suffix(".cpp")
SAVED = PROJECT / "Saved" / "ValeHamlet" / "Ledger"


def ortho(source):
    """Write a flat, unlit proof from the generated strokes for visual checks."""
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="915" height="523" '
           'viewBox="-91.5 -52.3 183 104.62">']
    for row in source.read_text(encoding="ascii").splitlines():
        field, *values = row.split()
        *corners, depth, red, green, blue = map(float, values)
        assert len(corners) == 8 and 5.6 < depth < 6
        ink = "".join(f"{round(255 * (.621 * v) ** .455):02x}" for v in (red, green, blue))
        points = " ".join(f"{v:.4f}" for v in corners)
        svg.append(f'<polygon data-field="{field}" fill="#{ink}" points="{points}"/>')
    svg.append("</svg>")
    (SAVED / source.with_suffix(".svg").name).write_text("\n".join(svg), encoding="utf-8")


def run(draw=False):
    SAVED.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=SAVED) as temp:
        env = None
        if sys.platform == "win32":
            env = msvc_environment()
            cc = shutil.which("cl.exe", path=env.get("Path", env.get("PATH")))
            if not cc:
                raise SystemExit("Install Visual Studio Build Tools with Desktop development with C++.")
            tool = Path(temp) / "ledger.exe"
            args = [cc, "/nologo", "/W4", "/WX", "/O2", "/MT", "/std:c++20", "/EHsc",
                    f"/I{HEADER.parent}", str(SOURCE), f"/Fe:{tool.name}"]
        else:
            tool = Path(temp) / "ledger"
            args = ["c++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-I", str(HEADER.parent), str(SOURCE), "-o", str(tool)]
        subprocess.run(args, cwd=temp, env=env, check=True)
        subprocess.run([str(tool)], cwd=temp, check=True)
        if draw:
            for source in sorted(Path(temp).glob("*.txt")):
                ortho(source)
            print("Orthographic proofs in", SAVED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draw", action="store_true", help="Save orthographic SVG views under Saved.")
    run(**vars(parser.parse_args()))
