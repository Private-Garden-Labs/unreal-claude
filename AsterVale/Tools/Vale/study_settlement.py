"""Headless sandbox for the settlement layout. Never open or save the game map."""
import os
import sys
from pathlib import Path

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project / "Tools/Vale"))
from Hamlet import capture, fixture, study, weirfold
from Hamlet.workshop import ACTORS, load
import settlement


def main():
    spec, sites = settlement.read(os.environ["VALE_STUDY_RECIPE"])
    world = fixture.MAPS.new_blank_map(False)
    if not world:
        raise RuntimeError("Could not create temporary world")
    radius = max(abs(s["y"]) + weirfold.FOOTPRINT[s["kind"]][1] for s in sites) + 6
    pad = ACTORS.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0))
    pad.static_mesh_component.set_editor_property(
        "static_mesh", load("/Game/Vale/Hamlet/Meshes/SM_WF_StudyPad"))
    pad.set_actor_scale3d(u.Vector(1.6, radius * 2 / 35, 1))
    tags = [weirfold.site_tag(site) for site in sites]

    def build():
        actors = weirfold.build(world, sites, existing_only=True)
        actual = [a for a in ACTORS.get_all_level_actors() if a.actor_has_tag(weirfold.TAG)]
        counts = [sum(a.actor_has_tag(tag) for a in actual) for tag in tags]
        if not all(counts) or sum(counts) != len(actors) or len(actual) != len(actors):
            raise RuntimeError(f"Unexpected actor counts {counts}")
        return counts

    counts = build()
    if build() != counts:
        raise RuntimeError("Study changed after replay")
    study.inspection_proxy()
    capture.illuminate(world)
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    folder = project / "Saved/Vale/Studies" / spec["name"]
    folder.mkdir(exist_ok=True, parents=True)
    for label, eye, target in [
        ("Overview", (-radius * 1.25, -radius * .55, radius * 1.15), (0, 0, 1)),
        ("Lane", (0, -radius + 2, 1.8), (0, 0, 2.4)),
    ]:
        def cm(point):
            return u.Vector(*(v * 100 for v in point))
        capture.camera_view(world, label, cm(eye), cm(target), 76, folder, 1200)
    u.log(f"VALE_STUDY {spec['name']} plots={len(sites)} actors={sum(counts)} replay=PASS {folder}")


if __name__ == "__main__":
    main()
