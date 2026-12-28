"""Run a material-only check or render an isolated contact fixture in UE."""
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes.Contact import author


def main():
    args = set(u.SystemLibrary.get_command_line().split())
    if "-RenderPressure" in args and "-nullrhi" in {s.lower() for s in args}:
        raise RuntimeError("The pressure comparison needs commandlet rendering")
    before = author.fingerprints()
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    result = dict(assets=author.assets(args), originals=before)
    if "-RenderPressure" in args:
        from Biomes.Contact import study
        result.update(study.render())
    assert before == author.fingerprints(), "The live material packages changed"
    path = author.SAVED/("PressureMotion.json" if "-RenderPressure" in args else "PressureKit.json")
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Pressure {result['assets']} verified {path}")


if __name__ == "__main__":
    main()
