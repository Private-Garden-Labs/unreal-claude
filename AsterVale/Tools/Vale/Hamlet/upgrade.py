"""Upgrade an installed Weirfold kit without replacing shared regional meshes.

Run fixture.py with -HamletUpgrade -HamletReadback. Only the geometry keys
below, the gneiss and wardrobe masters, and render settings on dense pieces
in weirfold.library() or weirfold.design() may change.
"""
import unreal as u
from Hamlet import outfits, weirfold, workshop
from Hamlet.workshop import log, load, mesh_path, save


REVISE={"Handcart","Bearings","Mill_Walls","Mill_Interior","Farm_Roof","Farm_Walls",
        "Farm_Interior","Cottage_Walls","Keeper_Interior","Exchange_Wares"}


def apply():
    plans=[weirfold.library()]+[weirfold.design(kind) for kind in weirfold.FOOTPRINT]
    pieces={key:mesh for plan in plans for key,mesh in plan.meshes.items()}
    if not REVISE <= pieces.keys():
        raise RuntimeError(f"Unknown kit geometry {REVISE-pieces.keys()}")
    # Preflight the names before performing any write. External crossings,
    # signage and trade goods are not part of this recipe.
    installed={name:load(mesh_path(name)) for name in pieces}
    parent=load(outfits.ROOT+"/M_WF_Worsted")
    workshop.protect_kit()
    if not parent.get_editor_property("used_with_morph_targets"):
        parent.modify()
        parent.set_editor_property("used_with_morph_targets",True)
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            workshop.M.recompile_material(parent)
        save(parent)
    workshop.new_surface("gneiss",refresh=True)
    writer=workshop.Writer(refresh=True)
    changed=0
    dense=0
    for name,mesh in pieces.items():
        count=sum(len(buf.triangles) for buf in mesh.sections.values())
        enable=workshop.nanite_recipe(count,mesh.sections)
        obj=installed[name]
        if name in REVISE:
            obj=writer.bake(name,mesh)
        if enable:
            dense+=1
            if workshop.set_nanite(obj):
                save(obj)
                changed+=1
    log(f"Upgrade PASS. {writer.written} geometry updates. {changed} render settings updates. "
        f"{dense} of {len(pieces)} static meshes use Nanite.")
