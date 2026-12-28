"""Plant paths for PCG and thin Geometry Script authoring entry points.

The path helpers are pure Python and can be used in a survey outside Unreal.
Run this module as a UE Python commandlet to build or refresh the assets.
"""
from pathlib import Path
import sys


ROOT = "/Game/Vale/Biomes/Botany"
MATERIAL = ROOT + "/M_Vale_Meadow"
FLOWER = ROOT + "/MI_Vale_Wildflower"
CEREAL = ROOT + "/M_Vale_Oat"
# Radius to reserve outside paths in metres, including blade tips and gusts.
MARGINS = {"Grass": .83, "Lupin": .51, "Oxeye": .46, "Reed": .89, "Cattail": .78, "Verge": .34}


def path(species, variation):
    return ROOT + f"/SM_Vale_{species}_{variation}"


def palette():
    """Layer-specific entries suitable for Biomes.vale_biomes.bake."""
    def entries(species, weights, sink=.01, draw=74.):
        return [dict(mesh=path(species, v), weight=w, sink=sink, draw=draw,
                     clearance_radius=MARGINS[species], collision=False)
                for v, w in zip(("A", "B"), weights)]

    return {
        "grass": entries("Grass", (.59, .41), draw=69.),
        "flower": entries("Oxeye", (.38, .32), draw=78.) + entries("Lupin", (.14, .16), draw=78.),
        "reed": entries("Reed", (.41, .32), sink=.03, draw=94.) +
                entries("Cattail", (.16, .11), sink=.03, draw=94.),
    }


def crops():
    return [path("Oat", "A"), path("Oat", "B")]


def roadside():
    """Short fescue with clover or plantain on verges and field headlands."""
    return [dict(mesh=path("Verge", v), weight=w, sink=.006, draw=41.,
                 clearance_radius=MARGINS["Verge"], collision=False)
            for v, w in (("A", .61), ("B", .39))]


def build(refresh=False):
    from Biomes.Botany import author
    return author.build(refresh)


if __name__ == "__main__":
    import unreal as u
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    sys.path.insert(0, str(project / "Tools" / "Vale"))
    build(refresh="-RefreshBotany" in u.SystemLibrary.get_command_line())

