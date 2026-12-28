"""Child finishes for the Smart Asset cliff slots of the Dreams stamps.

The warm oxide in these materials is independent of the Megascans material
instances. Keep the slot's original fracture masks, normal, moss and AO.
"""
from collections import Counter
import unreal as u
from common import M,log,new,save

SOURCES="/Game/SmartAssets/AssetMaterials/MI_Cliff_"
DERIVED="/Game/Vale/Materials/Stone/MI_Fell_"


def targets(world):
    for actor in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
        if not any(str(n).startswith(("ValeBiome.","ValeDreams.")) for n in actor.tags):
            continue
        for group in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            mesh=group.static_mesh
            if mesh and mesh.get_path_name().startswith("/Game/SmartAssets/AssetMeshes/SM_Cliff_"):
                for slot in range(group.get_num_materials()):
                    current=group.get_material(slot)
                    if current and current.get_path_name().startswith(DERIVED):
                        parent=current.get_editor_property("parent")
                    else:
                        parent=current
                    if parent and parent.get_path_name().startswith(SOURCES):
                        yield group,slot,current,parent


def tone(parent):
    colour=M.get_material_instance_vector_parameter_value(parent,"Oxidation Color")
    assert colour.r>1. and colour.g>.5, parent.get_name()
    # Coarse gneiss with occasional staining. Preserve differences between
    # the warmer and cooler oxide seams in the original high-frequency masks.
    return u.LinearColor(.352+.162*colour.r,.378+.202*colour.g,.449+.26*colour.b,colour.a)


def apply(world,refresh=False,read=False):
    cache={}
    counts=Counter()
    for group,slot,current,parent in targets(world):
        source=parent.get_path_name()
        if source not in cache:
            path=DERIVED+parent.get_name().removeprefix("MI_")
            desired=tone(parent)
            if read:
                mi=current
            else:
                mi,edit=new(path,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew,refresh=refresh)
                if edit:
                    M.set_material_instance_parent(mi,parent)
                    assert M.set_material_instance_vector_parameter_value(mi,"Oxidation Color",desired)
                    assert M.set_material_instance_vector_parameter_value(mi,"Fuzz Color",u.LinearColor(.052,.073,.021,1.))
                    M.update_material_instance(mi)
                    save(mi)
            assert mi.get_path_name().partition(".")[0]==path and mi.get_editor_property("parent")==parent
            actual=M.get_material_instance_vector_parameter_value(mi,"Oxidation Color")
            assert all(abs(getattr(actual,q)-getattr(desired,q))<.0002 for q in "rgb")
            cache[source]=mi
        mi=cache[source]
        if current!=mi:
            if read:
                raise RuntimeError(f"Unchanged material slot on {group.get_path_name()}")
            group.modify()
            group.set_material(slot,mi)
        counts[mi.get_name()]+=group.get_instance_count()
    log(f"Fell surfaces {len(cache)} variants, {sum(counts.values())} instance slots")
    return dict(counts)
