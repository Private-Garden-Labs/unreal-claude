"""Unreal-only writer for Weirfold. No external package is modified or saved."""
from datetime import datetime
import hashlib
from pathlib import Path
import shutil
import unreal as u
from Hamlet import weathering, patina

ROOT = "/Game/Vale/Hamlet"
MPC = "/Game/Vale/Climate/MPC_Vale"
SOURCE = "/Game/PostOffice"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SAVED = PROJECT / "Saved" / "ValeHamlet"
LIB = u.get_editor_subsystem(u.EditorAssetSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
M = u.MaterialEditingLibrary
BASE = dict(stone="large_sandstone_blocks", brick="red_brick", paving="cobblestone_square",
            render="white_rough_plaster", wood="rough_wood", boards="wood_floor_worn",
            siding="weathered_plank_siding", tile="clay_roof_tiles", mortar="concrete_floor",
            glass="glass", plain="flat")


def log(message):
    u.log(f"VALE_HAMLET {message}")


def _verified_copy(package, dest):
    if not dest.exists():
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(package, dest)
    def digest(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").digest()
    if dest.stat().st_size != package.stat().st_size or digest(dest) != digest(package):
        raise RuntimeError(f"Incomplete backup at {dest}")


def backup(asset_path):
    if not asset_path.startswith(ROOT + "/") or ".." in asset_path:
        raise ValueError(f"Outside the kit: {asset_path}")
    # Other systems can opt into mesh refresh *after* writer creation.
    # Snapshot everything before the first individual replacement so a
    # later house pass never compares a revised mesh to the original.
    protect_kit()
    src = PROJECT / "Content" / asset_path.removeprefix("/Game/")
    if not src.parent.exists():
        return
    for package in src.parent.glob(src.name + ".*"):
        dest = SAVED / "Backups" / STAMP / package.relative_to(PROJECT / "Content/Vale/Hamlet")
        if not dest.exists() and package.is_file():
            _verified_copy(package, dest)


_protected = False


def protect_kit():
    """Copy the entire installed kit before refreshing any of its packages."""
    global _protected
    if _protected:
        return
    root = PROJECT / "Content/Vale/Hamlet"
    destination = SAVED / "Backups" / STAMP
    count = 0
    if root.is_dir():
        for package in sorted(root.rglob("*")):
            if not package.is_file() or package.is_symlink():
                continue
            target = destination / package.relative_to(root)
            _verified_copy(package,target)
            count += 1
    log(f"Protected {count} installed Hamlet files under {destination}")
    _protected = True


def save(asset):
    if not asset.get_path_name().startswith(ROOT + "/") or not LIB.save_loaded_asset(asset, False):
        raise RuntimeError(f"Could not save Weirfold asset {asset}")
    return asset


def load(path):
    asset = u.load_asset(path)
    if not asset:
        raise RuntimeError(f"Missing kit dependency {path}")
    return asset


def mesh_path(name,folder="Meshes"):
    if not name or not name.replace("_", "").isalnum() or folder not in ("Meshes","Wardrobe","Residents","Millworks"):
        raise ValueError(f"Invalid mesh key {name} or folder {folder}")
    return f"{ROOT}/{folder}/SM_WF_{name}"


DENSE_FINISHES = ("Metal", "Cloth", "Millwood", "Rock", "Gneiss", "Slate", "Ember", "Lamp", "Lime", "Joinery")
BUCKET_FINISHES = ("Metal","Lime")
DENSE_SOURCES = ("flat", "rough_wood", "wood_floor_worn", "cobblestone_square",
                 "weathered_plank_siding", "large_sandstone_blocks", "red_brick")


def has_nanite_usage(material):
    return M.has_material_usage(material, u.MaterialUsage.MATUSAGE_NANITE)


def enable_instances(material):
    key="used_with_instanced_static_meshes"
    if material.get_editor_property(key):
        return False
    material.modify()
    material.set_editor_property(key,True)
    if not material.get_editor_property(key):
        raise RuntimeError(f"Unable to enable instancing on {material.get_path_name()}")
    return True


def enable_nanite_usage(material):
    if has_nanite_usage(material):
        return False
    material.modify()
    M.set_base_material_usage(material, u.MaterialUsage.MATUSAGE_NANITE, True)
    if not has_nanite_usage(material):
        raise RuntimeError(f"Unable to enable Nanite usage on {material.get_path_name()}")
    return True


def new_surface(name, refresh=False, *, preview=False):
    """Regional responses to the shared climate collection. Existing maps are read-only."""
    folder, label = f"{ROOT}/Finishes", "M_WF_" + name.capitalize()
    path = folder + "/" + label
    if preview:
        material = u.Material()
    elif LIB.does_asset_exist(path):
        material = load(path)
        if not refresh:
            return material
        backup(path)
        material.modify()
        M.delete_all_material_expressions(material)
    else:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset(label, folder, u.Material, u.MaterialFactoryNew())
    if not material:
        raise RuntimeError(f"Missing material {name}")

    def node(expr, **properties):
        result = M.create_material_expression(material, getattr(u, "MaterialExpression"+expr), -400, 0)
        for key, value in properties.items():
            result.set_editor_property(key, value)
        return result

    def wire(value, dest, pin="", output=""):
        if not M.connect_material_expressions(value, output, dest, pin):
            raise RuntimeError(f"Could not connect {value} to {dest}.{pin}")
        return dest

    def finish(value, channel):
        if not M.connect_material_property(value, "", getattr(u.MaterialProperty, "MP_"+channel)):
            raise RuntimeError(f"Could not write {channel}")

    def product(a, b):
        return wire(b, wire(a,node("Multiply"),"A"),"B")

    def climate(mask, dry, wet):
        if not LIB.does_asset_exist(MPC):
            return node("Constant", r=dry)
        weather = node("CollectionParameter", collection=load(MPC), parameter_name="Weather")
        swizzle = node("ComponentMask", r=False, g=mask=="g", b=False, a=mask=="a")
        return wire(wire(weather, swizzle), node("LinearInterpolate", const_a=dry, const_b=wet), "Alpha")

    colour = node("VertexColor")
    if name in weathering.MOVING:
        weathering.material(name,u,material,node,wire,finish,load(MPC))
        rough = None
    elif name == "ember":
        # Heat travels through the charcoal and fades between cracks.
        pins=[]
        for key in ("Pixel","Seconds","Glow"):
            pin=u.CustomInput()
            pin.set_editor_property("input_name",key)
            pins.append(pin)
        heat=node("Custom",description="Heat beneath the logs",inputs=pins,code="""
float3 p=Pixel.xyz;
float wave=.58+.24*sin(.34*p.x+.17*p.y+Seconds*1.63)+.136*cos(.7*p.z-Seconds*3.1+.53*p.y);
float grit=.59+.21*sin(p.x*3.12+p.z*.41)+.176*cos(p.y*4.22+p.x*.719+p.z*2.83);
return Glow.rgb * max(.078,grit) * pow(saturate(wave),1.84) * 6.37;
""",output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        wire(node("WorldPosition"),heat,"Pixel")
        wire(node("Time"),heat,"Seconds")
        wire(colour,heat,"Glow")
        finish(heat, "EMISSIVE_COLOR")
        finish(product(colour,node("Constant",r=.082)), "BASE_COLOR")
        rough = .89
    elif name == "lamp":
        finish(colour, "BASE_COLOR")
        finish(product(colour, climate("a", 9., .12)), "EMISSIVE_COLOR")
        rough = .42
    elif name == "metal":
        finish(colour, "BASE_COLOR")
        finish(node("Constant", r=.73), "METALLIC")
        rough = .47
    elif name == "cloth":
        # Derivative-filtered warp and weft stay subtle when seen at a distance.
        uv = node("TextureCoordinate")
        pin = u.CustomInput()
        pin.set_editor_property("input_name","UV")
        linen = node("Custom",description="Handwoven linen",inputs=[pin],code="""
float2 phase = UV * 921.;
float2 woven = sin(phase) * saturate(1.-fwidth(phase)*.24);
return .824 + .048*(woven.x+woven.y) + .019*sin(UV.x*93.+sin(UV.y*42.));
""",output_type=u.CustomMaterialOutputType.CMOT_FLOAT1)
        finish(product(colour,wire(uv,linen,"UV")), "BASE_COLOR")
        rough = .91
    else:
        source = {"slate":"concrete_floor", "lime":"white_rough_plaster",
                  "joinery":"rough_wood", "millwood":"rough_wood",
                  "gneiss":"concrete_floor", "rock":"large_sandstone_blocks"}[name]
        def scan(path,role):
            texture=load(path)
            if texture.get_editor_property("virtual_texture_streaming"):
                role="VIRTUAL_"+role
            return node("TextureSample",texture=texture,
                        sampler_type=getattr(u.MaterialSamplerType,"SAMPLERTYPE_"+role))
        base_path,relief_path=f"{SOURCE}/T_{source}_diff",f"{SOURCE}/T_{source}_dx"
        if name=="gneiss":
            # Use the same stone as the upper valley, broken into smaller beds.
            quarry="/Game/Megascans/Surfaces/IcelandicQuarryRock/T_IcelandicQuarryRock_01_BC"
            relief="/Game/Megascans/Surfaces/RockCliff/T_RockCliff_01_N"
            if LIB.does_asset_exist(quarry) and LIB.does_asset_exist(relief):
                base_path,relief_path=quarry,relief
        albedo=scan(base_path,"COLOR")
        normal=scan(relief_path,"NORMAL")
        if name in patina.FINISH:
            patina.shade(name,u,node,wire,finish,albedo,colour,load(MPC))
        else:
            neutral = wire(albedo, node("Desaturation"))
            dry = .635 if name=="slate" else .802
            finish(product(product(neutral,colour), climate("g", dry, dry*.61)), "BASE_COLOR")
        if name == "lime":
            flat = node("Constant3Vector",constant=u.LinearColor(0,0,1,1))
            mixed = wire(normal,wire(flat,node("LinearInterpolate",const_alpha=.32),"A"),"B")
            finish(wire(mixed,node("Normalize")), "NORMAL")
            rough = .842
        else:
            finish(normal, "NORMAL")
            finish(climate("g", .67 if name=="millwood" else .78, .35), "ROUGHNESS")
            rough = None
    if rough is not None:
        finish(node("Constant",r=rough), "ROUGHNESS")
    if name.capitalize() in DENSE_FINISHES and not preview:
        enable_nanite_usage(material)
    if name.capitalize() in BUCKET_FINISHES and not preview:
        enable_instances(material)
    M.layout_material_expressions(material)
    # The standard authoring commandlet has no renderer. Compilation follows
    # on load in the rendered fixture and in the project cook.
    if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
        M.recompile_material(material)
    return material if preview else save(material)


def nanite_recipe(triangles, labels, folder="Meshes"):
    """Reserve conventional rendering for glass, wind deformation and small assemblies."""
    return (folder!="Wardrobe" and triangles>2000 and "glass" not in labels and "meadow" not in labels
            and not weathering.MOVING.intersection(labels))


def _settings(enabled):
    values={"enabled":bool(enabled)}
    if enabled:
        # Keep the entire fallback for ordinary mesh collision and non-Nanite targets.
        values.update(fallback_percent_triangles=1.,fallback_relative_error=0.)
        if hasattr(u,"NaniteFallbackTarget"):
            values["fallback_target"]=u.NaniteFallbackTarget.PERCENT_TRIANGLES
        if hasattr(u,"NaniteGenerateFallback"):
            values["generate_fallback"]=u.NaniteGenerateFallback.ENABLED
    return values


def nanite_options(opt, enabled, existing=False):
    """Apply both Geometry Script gates. In UE 5.9 the outer flag alone is insufficient."""
    field = "new_nanite_settings" if existing else "nanite_settings"
    settings = opt.get_editor_property(field)
    settings.set_editor_properties(_settings(enabled))
    opt.set_editor_property(field,settings)
    if existing:
        opt.apply_nanite_settings=True
    else:
        opt.enable_nanite=bool(enabled)
    return opt


def set_nanite(mesh, enabled=True):
    """Change render settings only. Caller owns the package backup and save."""
    # The static mesh editor subsystem isn't initialized by all commandlets.
    settings=mesh.get_editor_property("nanite_settings").copy()
    target=_settings(enabled)
    if all(settings.get_editor_property(k)==v for k,v in target.items()):
        return False
    mesh.modify()
    settings.set_editor_properties(target)
    mesh.set_editor_property("nanite_settings",settings)
    check=mesh.get_editor_property("nanite_settings")
    if any(check.get_editor_property(k)!=v for k,v in target.items()):
        raise RuntimeError(f"Unable to apply Nanite settings to {mesh.get_name()}")
    return True


def sockets(asset, geometry):
    """Keep author sockets, replacing only named points owned by this kit."""
    mounts = getattr(geometry, "mounts", {})
    if not mounts:
        return
    names = set(mounts)
    if getattr(geometry, "pitches", 0):
        names.update(f"Vale_Eave{i:02}{side}" for i in range(16) for side in "ABC")
    asset.modify()
    for name in sorted(names):
        old = asset.find_socket(name)
        if name not in mounts:
            if old:
                asset.remove_socket(old)
            continue
        socket = old or u.new_object(u.StaticMeshSocket, outer=asset)
        socket.modify()
        socket.set_editor_property("socket_name", name)
        socket.set_editor_property("relative_location", u.Vector(*(100.*x for x in mounts[name])))
        if not old:
            asset.add_socket(socket)
        if not asset.find_socket(name):
            raise RuntimeError(f"Could not set {name} on {asset.get_name()}")


class Writer:
    """One cache per settlement pass. Repeated pieces reference a single static mesh."""
    def __init__(self, refresh=False, refresh_materials=False, *, folder="Meshes",existing_only=False):
        if existing_only and (refresh or refresh_materials):
            raise ValueError("A read-only placement cannot refresh assets")
        self.existing_only = existing_only
        if refresh or refresh_materials:
            self.protect()
        self.folder = folder
        self.refresh = refresh
        self.refresh_materials = refresh_materials
        self.materials, self.assets = {}, {}
        self.written = 0

    def protect(self):
        protect_kit()

    def path(self, name):
        return mesh_path(name,self.folder)

    def preserve(self, path):
        backup(path)

    def save_mesh(self, asset):
        save(asset)

    def surface(self, key):
        if key not in self.materials:
            if key=="meadow":
                from Biomes.Botany import plants
                self.materials[key] = load(plants.MATERIAL)
            else:
                self.materials[key] = (load(f"{SOURCE}/M_PO_{BASE[key]}") if key in BASE else
                                       new_surface(key, self.refresh_materials))
        return self.materials[key]

    def bake(self, name, geometry):
        path = self.path(name)
        if name in self.assets:
            return self.assets[name]
        exists = LIB.does_asset_exist(path)
        if self.existing_only and not exists:
            raise RuntimeError(f"Read-only placement needs the installed mesh {path}")
        if exists and not self.refresh:
            asset = load(path)
        else:
            if exists:
                self.preserve(path)
            data = u.DynamicMesh()
            materials, labels, triangles = [], [], 0
            for key, src in sorted(geometry.sections.items()):
                if not src.triangles:
                    continue
                buf = u.GeometryScriptSimpleMeshBuffers()
                buf.vertices = [u.Vector(x*100.,y*100.,z*100.) for x,y,z in src.positions]
                buf.normals = [u.Vector(*p) for p in src.normals]
                buf.triangles = [u.IntVector(*p) for p in src.triangles]
                buf.uv0 = [u.Vector2D(*p) for p in src.uv]
                buf.vertex_colors = [u.LinearColor(*c,1.) if len(c)==3 else u.LinearColor(*c) for c in src.colours]
                data.append_buffers_to_mesh(buf, len(materials))
                triangles += len(src.triangles)
                materials.append(self.surface(key))
                labels.append(key)
            if triangles == 0:
                raise ValueError(f"Empty mesh {name}")
            dense = nanite_recipe(triangles,labels,self.folder)
            if dense:
                missing = [m.get_path_name() for m in materials if not has_nanite_usage(m)]
                if missing:
                    raise RuntimeError(f"{name} needs Nanite materials {missing}. Check material_usage.py before authoring.")
            collision = u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
            if exists:
                asset = load(path)
                opt = nanite_options(u.GeometryScriptCopyMeshToAssetOptions(),dense,existing=True)
                opt.enable_recompute_normals = False
                opt.enable_recompute_tangents = True
                opt.enable_remove_degenerates = True
                opt.generate_lightmap_u_vs = u.GeometryScriptGenerateLightmapUVOptions.DO_NOT_GENERATE_LIGHTMAP_U_VS
                opt.replace_materials, opt.new_materials, opt.new_material_slot_names = True, materials, labels
                _, state = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(data,asset,opt,u.GeometryScriptMeshWriteLOD())
            else:
                opt = nanite_options(u.GeometryScriptCreateNewStaticMeshAssetOptions(),dense)
                opt.enable_collision = geometry.collision
                opt.collision_mode = collision
                opt.enable_recompute_normals = False
                opt.enable_recompute_tangents = True
                asset, state = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(data,path,opt)
            if not asset or "SUCCESS" not in str(state).upper():
                raise RuntimeError(f"Failed to bake {name} with {state}")
            asset.modify()
            for index, material in enumerate(materials):
                # Replacing an unchanged slot needlessly requeues the full
                # mesh distance field. The refresh path already wrote slots.
                if asset.get_material(index)!=material:
                    asset.set_material(index, material)
            if geometry.collision:
                asset.get_editor_property("body_setup").set_editor_property("collision_trace_flag", collision)
            slots = asset.get_editor_property("static_materials")
            if len(slots) != len(labels):
                raise RuntimeError(f"{name} expected {labels}, got {len(slots)} slots")
            if asset.get_path_name().split(".", 1)[0] != path:
                raise RuntimeError(f"Unexpected package for mesh {name}")
            sockets(asset, geometry)
            self.save_mesh(asset)
            self.written += 1
            log(f"{name} {triangles} triangles in {len(materials)} sections, nanite={dense}, collision={geometry.collision}")
        self.assets[name] = asset
        return asset

    def bake_all(self, design):
        for name, geometry in design.meshes.items():
            self.bake(name, geometry)
