"""Verify the assembled spruce, real scan dimensions, material and instance authoring."""
from pathlib import Path
import sys
import unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from common import load,log,MAPS,SAVED
import strata,uplands
from Water.field import HydroField
from landform import Terrain


def test():
    area=MAPS.new_blank_map(False)
    assert area
    conifer=uplands.inspect_tree()
    assert conifer.get_editor_property("nanite_settings").shape_preservation==u.NaniteShapePreservation.VOXELIZE
    strata.validate_scans()
    terrain=Terrain(HydroField.load(SAVED/"Aster.json"))
    layout=list(strata.placements(terrain))
    assert len(set(layout))==len(layout)
    counts=strata.groups(area,layout)
    assert sum(counts.values())==len(layout)
    log(f"Measured {len(layout)} outcrops in {len(counts)} groups")
    rows=[(strata.package(k),(x*4.,0.,0.),0.,0.,0.,(1.,1.,1.)) for x,k in enumerate((
        "SandstoneBoulder_02","SandstoneBoulder_04","SandstoneBoulder_05","MossyForestBoulder_02",
        "MossyForestBoulder_03","MossyForestBoulder_07","MassiveSandstoneCliff_01","SmallStonesPack_09"))]
    strata.groups(area,rows,name="Sample")
    counts=strata.weathering(area)
    assert len(counts)>10,counts
    log("Outcrop writer verified on a transient level")


if __name__=="__main__":
    test()
