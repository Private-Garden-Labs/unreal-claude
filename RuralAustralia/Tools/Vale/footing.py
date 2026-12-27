"""Rebuild only the CPU ground mask after an acoustic setup change."""
from pathlib import Path
import json
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from common import SAVED,log
from surfaces import footing
from unreal import TextureAvailability

if __name__=="__main__":
    texture=footing(json.loads((SAVED/"Inputs"/"maps.json").read_text())["texture"])
    assert texture.get_editor_property("availability")==TextureAvailability.CPU
    log(f"Foot surface reference {texture.get_name()} ready")
