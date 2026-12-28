"""Curated Electric Dreams assemblies and their ground anchors in metres."""
from dataclasses import dataclass

ROOT = "/Game/Vale/Biomes/Dreams"
SOURCE = "/Game/PCG/Assets/PCGAssemblies"
GRAPH = "/Game/PCG/Graphs/SmallAssembly/SmallAssemblyGraph"
HIERARCHY = "/Game/PCG/Assets/PCGCustomNodes/SG_CopyPointsWithHierarchy"


@dataclass(frozen=True)
class Recipe:
    source: str
    layer: str
    include: str
    move: tuple = (0., 0., 0.)
    yaw: float = 0.
    note: str = ""

    @property
    def legacy(self):
        return f"{SOURCE}/{self.source}_PCG"

    @property
    def level(self):
        return f"{SOURCE}/{self.source}"

    def accepts(self, mesh):
        # The only selected species are temperate. Clip the source's tropical
        # understorey while retaining attached roots, ferns, moss and ivy.
        return family(mesh) in self.include.split()


def family(path):
    return path.rsplit("/", 1)[-1].rsplit(".", 1)[-1].removeprefix("SM_").split("_")[0]


def asset(name):
    if name not in RECIPES:
        raise ValueError(f"Unknown assembly {name!r}")
    return f"{ROOT}/PA_{name}"


def recipe_graph(name):
    return f"{ROOT}/Recipes/PCG_{name}"


def placement_graph(name):
    return f"{ROOT}/Placements/PCG_Set{name}"


RECIPES = {
    # Low-frequency variations in the region's PCG Biome asset tables.
    "OldHornbeam": Recipe("Ditch/ASM_HornBeamJungle_02", "canopy",
                           "EuropeanHornbeam IvyForTrees", (-.11886, .05799, 0.)),
    "YoungHornbeam": Recipe("Ditch/ASM_HornBeamJungle_04", "sapling",
                             "EuropeanHornbeam BeechFern Elderberry"),
    "NurseLog": Recipe("LargeAssembly/FallenTree", "fallen",
                        "FallenSpruce BeechFern Ivy", (2.96, 0., -.05)),
    "Shingle": Recipe("Ground/Asmbl_RiverbedRocks_00", "scree",
                       "LichenedForestBoulder MossyRocks MossyForestBoulder", (0., 0., -.12)),
    "Sandstone": Recipe("LargeAssembly/RockLayer2", "rock", "SandstoneBoulder"),
    "Coppice": Recipe("LargeAssembly/HornbeamJungleV1", "sapling",
                       "EuropeanHornbeam YellowArchangel BeechFern Periwinkle Elderberry "
                       "ForestTerrain DeadLeaves MossyForestBoulder", (0., 0., -.19)),
    # Grounded hero pieces. Both banks face local +Y. Their tops are on -Y.
    "RootBank": Recipe("LargeAssembly/EmbankmentRoots_01", "",
                        "DryRiverBed MossyForestBoulder DeadTree OldTreeBranch ErosionRoots "
                        "MossyEmbankment HugeSandstoneCliff BeachSandPebbles NordicBeach "
                        "SandstoneBoulder BeechFern MassiveSandstoneCliff Elderberry Embankment EnglishIvy",
                        (0., 0., -.31), note="Toe on the shore, +Y toward the water, tall bank on -Y."),
    "IvyBank": Recipe("Ditch/ASM_RiverEmbankment_02B", "",
                       "Elderberry Embankment HugeSandstoneCliff EnglishIvy NordicBeach OldTreeBranch "
                       "BeechFern RockyForestPath MossyForestBoulder MassiveSandstoneCliff SandstoneCliff "
                       "Roots RottenTreeStump", (0., 0., -.59), 180.,
                       "Layered outcrop. Set the toe on shore with +Y toward the water."),
    "Boulder": Recipe("Forest/PL_LargeBoulder_01", "",
                       "MossyForestRock Elderberry TundraRockyGround MossyForestBoulder DeadLeaves Roots "
                       "MossyEmbankment LichenedForestBoulder Periwinkle OakBranch OldTreeBranch "
                       "MossyRocks ForestTerrain NordicBoulder", (0., 0., -.64),
                       note="Ground level at centre. Elderberry, roots and mossy talus on +Y."),
    "Rapids": Recipe("Ground/PL_DriedRapid_01", "",
                      "ForestTerrain MossyForestBoulder LichenedForestBoulder MossyForestRock OldTreeBranch "
                      "TundraMossyBoulder BrokenStump OakBranch", (0., 0., -1.02),
                      note="Set level slightly below water. Long axis along local Y."),
    "Tor": Recipe("Ditch/ASM_SmallCliff_02", "",
                   "EuropeanHornbeam TundraRockyGround OldTreeBranch MossyForestBoulder DeadLeaves Periwinkle "
                   "Cliff YellowArchangel MossyForestRock MassiveTundraRockFormation OakBranch CliffPart",
                   (0., 0., -.22), note="Small isolated cliff, base at ground, front on +Y."),
    "Escarpment": Recipe("Forest/PL_LargeCliff_01b", "",
                         "NordicBeachRocks DryRiverBed EuropeanHornbeam Cliff MassiveSandstoneCliff MossyForestRoots "
                         "MossyRocks ForestRoots RockyForestPath ForestTerrain MossyEmbankment MossyForestBoulder "
                         "MassiveTundraRockFormation Elderberry", (0., 0., -2.72), 180.,
                         "Tall buttress. Embed the rear in a steep bank. Local +Y faces downhill."),
}


# Relative shares within each existing layer, before competition.
MIX = {
    "OldHornbeam": (.095, .97, .16),
    "YoungHornbeam": (.075, .82, .09),
    "Coppice": (.008, .93, .10),
    "NurseLog": (.28, .93, .065),
    "Shingle": (.014, .22, .024),
    "Sandstone": (.094, .72, .12),
}

