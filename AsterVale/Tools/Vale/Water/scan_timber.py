"""Fit the migrated log to the buoyancy example, then verify an instance without editing a map."""

import sys
from pathlib import Path
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import timber, assets
from Water import vale_water as W


def main():
    cmd = u.SystemLibrary.get_command_line().lower()
    read_only = "-valewaterread" in cmd
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    bp, edit = assets.prepare("BP_Driftwood", refresh=not read_only)
    if not bp:
        raise RuntimeError("Build the Epic buoyancy derivative first")
    if edit:
        assert timber.add_scan(bp), f"Missing migrated mesh {timber.SCAN}"
        u.BlueprintEditorLibrary.compile_blueprint(bp)
    actor = W.EDITOR.spawn_actor_from_class(bp.generated_class(), u.Vector(150., 1200., 381.))
    skin = timber.verify_skin(actor)
    assert len(actor.buoyancy.buoyancy_data.pontoons) == 4
    assert abs(actor.static_mesh.get_editor_property("body_instance").get_editor_property("MassInKgOverride") - 49.) < .01
    if edit:
        assets.save(bp)
    u.log(f"VALE_WATER timber fresh={read_only} scan={skin.static_mesh.get_path_name()} "
          f"root={actor.static_mesh.static_mesh.get_path_name()} mass=49 pontoons=4")


if __name__ == "__main__":
    main()
