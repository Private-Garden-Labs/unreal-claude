"""Read the supplied characters' supported controls. Never edit their source packages."""
import json
from Hamlet.workshop import u, M, log, load, SAVED, PROJECT


def palette():
    """The editor and game share the same resident material adjustments."""
    path = PROJECT / "Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeOutfit.Palette.inl"
    for row in path.read_text(encoding="utf-8").splitlines():
        if row.startswith("{") and row.endswith("},"):
            yield json.loads("["+row[1:-2]+"]")


def tint(component,mesh,key):
    index={"FieldHat":0,"MillCap":1,"KeeperBonnet":2}[key]
    table=list(palette())
    for i,slot in enumerate(mesh.get_editor_property("materials")):
        original=slot.get_editor_property("material_interface")
        if not original:
            continue
        dynamic=None
        for who,surface,name,*values in table:
            if who!=index or surface!=original.get_name():
                continue
            if not dynamic:
                dynamic=component.create_dynamic_material_instance(i)
            if len(values)==1:
                dynamic.set_scalar_parameter_value(name,float(values[0]))
            else:
                dynamic.set_vector_parameter_value(name,u.LinearColor(*values))
    if mesh.get_name()=="SKM_Echo":
        # Relaxed reference expression. The runtime varies the eyes and mouth.
        farm=index==0
        shapes={"browDownLeft":.124 if farm else .012, "browOuterUpRight":.009 if farm else .155,
                "browInnerUp":.018 if farm else .088,"eyeSquintLeft":.148 if farm else .037,
                "eyeSquintRight":.139 if farm else .022,"cheekSquintLeft":.136 if farm else .007,
                "cheekSquintRight":.12 if farm else .011,"mouthDimpleLeft":.064 if farm else .132,
                "mouthSmileLeft":.15 if farm else .039, "mouthSmileRight":.122 if farm else .032}
        for name,value in shapes.items():
            component.set_morph_target(name,value)


def options(mat):
    return_data = {}
    instance = isinstance(mat,u.MaterialInstanceConstant)
    for kind in ("scalar","vector","texture","static_switch"):
        names = getattr(M,"get_"+kind+"_parameter_names")(mat)
        accessor = getattr(M,("get_material_instance_" if instance else "get_material_default_")
                           +kind+"_parameter_value")
        values = {}
        for name in names:
            value = accessor(mat,name)
            if kind=="vector":
                value = [round(getattr(value,k),5) for k in "rgba"]
            elif kind=="texture":
                value = value.get_path_name() if value else None
            values[str(name)] = value
        return_data[kind] = values
    return return_data


def regions(data,head,count):
    """Report separate UV islands above the collar in shared material slots."""
    names={n.replace("_",""):n for n in dir(data)}
    need=("gettrianglecount","gettrianglepositions","gettriangleuvs","gettrianglematerialid")
    if not all(name in names for name in need):
        log("Triangle query names "+str([n for n in names if "triangl" in n]))
        return {}
    triangles,pos,coords,slot=[getattr(data,names[n]) for n in need]
    out={}
    for i in range(triangles()):
        material,valid=slot(i)
        if not valid or material>=count:
            continue
        positions=[p for p in pos(i) if hasattr(p,"z")]
        if not positions:
            continue
        x,y,z = tuple(sum(getattr(p,k)-getattr(head,k) for p in positions)/len(positions)
                      for k in ("x","y","z"))
        if abs(x)>17. or not -8.<z<16. or y<-.65:
            continue
        uv=[v for v in coords(0,i) if hasattr(v,"x")]
        if not uv:
            continue
        a,b = (sum(getattr(p,k) for p in uv)/len(uv) for k in ("x","y"))
        key=str(material)
        bins=out.setdefault(key,{})
        key2=f"{int(z//2.)*2:+d}cm"
        stats=bins.setdefault(key2,[0,1e3,-1e3,1e3,-1e3,1e3,-1e3,1e3,-1e3])
        stats[0]+=1
        for j,value in enumerate((x,y,a,b)):
            low=1+2*j
            stats[low]=min(stats[low],round(value,5))
            stats[low+1]=max(stats[low+1],round(value,5))
    return out


def inspect(paths):
    report={}
    for path in paths:
        mesh=load(path)
        modifier=u.SkeletonModifier()
        assert modifier.set_skeletal_mesh(mesh)
        bones=[str(n) for n in modifier.get_all_bone_names()]
        head=modifier.get_bone_transform("head",True).translation
        materials=mesh.get_editor_property("materials")
        report[mesh.get_name()]=entry=dict(morphs=list(mesh.get_all_morph_target_names()),
            face_bones=[b for b in bones if any(q in b.lower() for q in (
                "face","eye","lip","ear","nose","jaw","lid","mouth","teeth","cheek","brow","glass"))],
            materials={})
        for i,slot in enumerate(materials):
            mat=slot.get_editor_property("material_interface")
            if mat:
                entry["materials"][str(i)]=dict(name=mat.get_name(),path=mat.get_path_name(),**options(mat))
        data,state=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh,u.DynamicMesh(),
                    u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
        assert "SUCCESS" in str(state).upper()
        entry["ranges"]=regions(data,head,len(materials))
        log(f"{mesh.get_name()} has {len(entry['morphs'])} shapes, {len(materials)} original slots.")
    SAVED.mkdir(exist_ok=True,parents=True)
    (SAVED/"Portrait.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    log("Portrait survey PASS")
