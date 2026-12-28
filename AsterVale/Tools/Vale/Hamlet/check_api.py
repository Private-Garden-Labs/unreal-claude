"""Read back the generated material and section assets without modifying any package."""
import json
from pathlib import Path
import sys
import unreal as u
if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/Vale"))
from Hamlet import workshop, headwear, outfits, waterfowl, weirfold
from Hamlet.workshop import log, load, mesh_path


def preview():
    """Exercise all generated finishes and the resident palette without a package save."""
    from Hamlet import fitting
    world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
    create=workshop.nanite_options(u.GeometryScriptCreateNewStaticMeshAssetOptions(),True)
    replace=workshop.nanite_options(u.GeometryScriptCopyMeshToAssetOptions(),True,True)
    for opt,flag,field in ((create,"enable_nanite","nanite_settings"),
                           (replace,"apply_nanite_settings","new_nanite_settings")):
        values=opt.get_editor_property(field)
        assert opt.get_editor_property(flag) and values.get_editor_property("enabled")
        assert values.get_editor_property("fallback_percent_triangles")==1.
    old=load(mesh_path("Farm_Walls")).get_editor_property("nanite_settings").copy()
    transient=u.Material()
    transient.set_editor_property("used_with_skeletal_mesh",True)
    transient.set_editor_property("used_with_morph_targets",True)
    assert transient.get_editor_property("used_with_morph_targets")
    log(f"Creation and refresh settings PASS. Current Farm_Walls enabled={old.get_editor_property('enabled')}.")
    for name in ("gneiss","lime","joinery","millwood","ember","wash","rock","slate","cloth"):
        material=workshop.new_surface(name,preview=True)
        if not material.get_path_name().startswith("/Engine/Transient") or not workshop.M.get_num_material_expressions(material):
            raise RuntimeError(f"Missing transient graph {name}")
        log("Temporary graph OK "+name)
    for key in outfits.LOOKS:
        fitting.fitting(world,key,None)
    log("Transient finishes and resident palette PASS")


def check_source(obj, geometry):
    """Check editor source data. Nanite fallback geometry can be much smaller."""
    options = u.GeometryScriptCopyMeshFromAssetOptions()
    options.apply_build_settings = False
    options.request_tangents = False
    mesh, state = u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        obj, u.DynamicMesh(), options, u.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(state).upper():
        raise RuntimeError(f"Unable to read the source geometry of {obj.get_name()}")
    have = mesh.get_triangle_count()
    want = sum(len(section.triangles) for section in geometry.sections.values())
    if have != want:
        raise RuntimeError(f"{obj.get_name()} contains {have} source triangles. Current recipe expects {want}.")
    return have


def main():
    if "-hamletpreview" in u.SystemLibrary.get_command_line().lower().split():
        return preview()
    designs = [weirfold.library(),waterfowl.library()]
    designs.extend(weirfold.design(kind) for kind in weirfold.FOOTPRINT)
    if "-hamletdress" in u.SystemLibrary.get_command_line().lower().split() or \
       "-hamletdressbake" in u.SystemLibrary.get_command_line().lower().split():
        from Hamlet import dressing
        designs.append(dressing.recipe())
    count=0
    inventory={}
    source="-hamletreadback" in u.SystemLibrary.get_command_line().lower().split()
    triangles=0
    for design in designs+[headwear.collection()]:
        for name,geometry in design.meshes.items():
            folder="Wardrobe" if design.kind=="Headwear" else "Meshes"
            obj=load(mesh_path(name,folder))
            count_tris=sum(len(buf.triangles) for buf in geometry.sections.values())
            expected_dense=workshop.nanite_recipe(count_tris,geometry.sections,folder)
            settings=obj.get_editor_property("nanite_settings")
            if expected_dense!=settings.get_editor_property("enabled"):
                raise RuntimeError(f"Incorrect Nanite enable flag for {name}. Refresh the generated kit.")
            if expected_dense and (settings.get_editor_property("fallback_percent_triangles")!=1. or
                                   settings.get_editor_property("fallback_relative_error")!=0.):
                raise RuntimeError(f"Expected full collision and fallback triangles on {name}.")
            slots=obj.get_editor_property("static_materials")
            expected=len(geometry.sections)
            if obj.get_num_sections(0)!=expected or len(slots)!=expected:
                raise RuntimeError(f"Stale section data for {name}. Refresh the generated kit.")
            for key,slot in zip(sorted(geometry.sections),slots):
                if not slot.material_interface:
                    raise RuntimeError(f"Missing material {key} on {name}")
                want = ("M_PO_"+workshop.BASE[key] if key in workshop.BASE else
                        "M_Vale_Meadow" if key=="meadow" else "M_WF_"+key.capitalize())
                if slot.material_interface.get_name()!=want:
                    raise RuntimeError(f"Expected {want} on {name} but found {slot.material_interface}")
                if expected_dense and not workshop.has_nanite_usage(slot.material_interface):
                    raise RuntimeError(f"{name} requires saved Nanite usage on {want}. Run material_usage.py.")
            if source:
                triangles += check_source(obj,geometry)
                if name in inventory:
                    raise RuntimeError(f"Duplicate mesh key in inventory {name}")
                points = [p for section in geometry.sections.values() for p in section.positions]
                inventory[name] = dict(
                    package=mesh_path(name,folder), family=design.kind,
                    triangles=count_tris, nanite=expected_dense, collision=geometry.collision,
                    bounds_m=[[round(min(axis),5),round(max(axis),5)] for axis in zip(*points)],
                    materials={key:slot.material_interface.get_path_name().partition(".")[0]
                               for key,slot in zip(sorted(geometry.sections),slots)})
            count+=1
    parent=load(outfits.ROOT+"/M_WF_Worsted")
    if not parent.get_editor_property("used_with_skeletal_mesh"):
        raise RuntimeError("The costume shader needs skeletal mesh usage")
    if not parent.get_editor_property("used_with_morph_targets"):
        raise RuntimeError("The costume shader needs morph target usage")
    for key in outfits.FINISHES:
        mat=load(outfits.ROOT+"/MI_WF_"+key)
        if mat.get_editor_property("parent")!=parent:
            raise RuntimeError(f"Incorrect garment parent for {key}")
        for name,expected in zip(("Wear","Plaid"),outfits.WEAR[key]):
            actual=workshop.M.get_material_instance_scalar_parameter_value(mat,name)
            if actual is None or abs(actual-expected)>.0001:
                raise RuntimeError(f"Unexpected {name} on garment {key}. Refresh the wardrobe.")
    if source:
        workshop.SAVED.mkdir(exist_ok=True,parents=True)
        report = dict(source_triangles=triangles, meshes=inventory,
                      finishes=[outfits.ROOT+"/MI_WF_"+key for key in outfits.FINISHES])
        (workshop.SAVED/"Readback.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        log(f"Source triangle counts PASS {triangles} triangles in {count} meshes.")
    log(f"Readback PASS {count} meshes, {len(outfits.FINISHES)} clothing finishes.")


if __name__=="__main__":
    main()
