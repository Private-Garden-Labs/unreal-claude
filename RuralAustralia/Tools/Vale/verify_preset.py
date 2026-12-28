"""Validate the preserved Game Animation Sample and the active game configuration."""
from pathlib import Path
import re
import sys
import unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from common import load,log,PROJECT
import basin


def run():
    mode=u.get_default_object(load("/Game/Blueprints/GM_Sandbox").generated_class())
    pawn_class=load("/Game/Blueprints/SandboxCharacter_CMC").generated_class()
    pc=load("/Game/Blueprints/PC_Sandbox").generated_class()
    pawn=u.get_default_object(pawn_class)
    assert mode.default_pawn_class==pawn_class and mode.player_controller_class==pc
    def paths(items):
        # UE arrays print full soft paths even when a target is not loaded.
        values=tuple(re.findall(r'(/Game/[\w./]+_C)\b',str(items)))
        assert len(values)==len(items),items
        return values
    assert paths(mode.pawn_classes_soft)==(pawn_class.get_path_name(),), mode.pawn_classes_soft
    expected=("/Game/Blueprints/RetargetedCharacters/BP_Twinblast",
              "/Game/MetaHumans/Kellan/BP_Kellan",
              "/Game/Blueprints/RetargetedCharacters/BP_Echo")
    order=tuple(path+"."+path.rsplit("/",1)[1]+"_C" for path in expected)
    assert paths(mode.visual_overrides_soft)==order,mode.visual_overrides_soft
    scale=pawn.mesh.get_relative_transform().scale3d
    assert all(abs(n-1.00313)<.00001 for n in (scale.x,scale.y,scale.z)),scale
    assert pawn.capsule_component.get_scaled_capsule_half_height()==94.
    log(f"Character order, controller, pawn, capsule and scale verified {order}, {scale}")
    config=PROJECT/"Config"
    engine=(config/"DefaultEngine.ini").read_text(encoding="utf-8-sig")
    controls=(config/"DefaultInput.ini").read_text(encoding="utf-8-sig")
    cook=(config/"DefaultGame.ini").read_text(encoding="utf-8-sig")
    setting,=[line for line in engine.splitlines() if 'Name="DDCvar.PawnClass"' in line]
    assert 'DefaultValueInt=0,' in setting
    assert "GlobalDefaultGameMode=/Game/Blueprints/GM_Sandbox.GM_Sandbox_C" in engine
    for key in ("GameDefaultMap","EditorStartupMap"):
        assert re.findall(r"(?m)^"+key+r"=(.+)$",engine)==[basin.LEVEL+".L_AsterVale"],key
    content=PROJECT/"Content"
    regions=content/"Vale"/"Regions"
    assert list(regions.rglob("*.umap"))==[regions/"L_AsterVale.umap"]
    for retired in ("RuralAustralia","RuralMenu","RuralPlayer","PostOffice"):
        assert not any((content/retired).rglob("*.umap")),retired
    assert re.findall(r'(?m)^\+MapsToCook=\(FilePath="([^"]+)"\)',cook)==[basin.LEVEL]
    assert "DefaultPlayerInputClass=/Script/RuralExplorer.ExplorerPlayerInput" in controls
    assert list(map(int,re.findall(r'Command="ExplorerMap (\d+)"',controls)))==list(range(1,len(basin.STOPS)+1))
    assert not re.search(r'(?m)^\+DebugExecBindings=.*Escape',controls)
    assert load("/Game/Input/IMC_Sandbox")
    assert load("/Game/Vale/Travel/T_AsterSurvey")
    for kind in ("Riffles","Falls"):
        assert isinstance(load("/Game/Vale/Sound/S_Vale"+kind),u.SoundWave)
    assert load("/Game/Vale/Sound/T_AsterFooting").get_editor_property("availability")==u.TextureAvailability.CPU
    assert all('/Game/'+folder+'/' not in engine+controls+cook
               for folder in ('RuralAustralia','RuralMenu','RuralPlayer','PostOffice'))
    log("Aster Vale is the sole player region. Survey, bindings and cook configuration verified")


if __name__=="__main__":
    run()
