"""UE 5.9 commandlet authoring for Aster Vale's PCG Biome layers.

The sampler and data assets are region-local derivatives of Epic's Biome Sample.
The LocalBiomeCore and BiomeCore graphs stay pristine. Their static mesh output
is stamped with ClearPCGLink for cooking. The caller owns map backup and saving.
"""
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json
import math
import shutil
import struct
import time
import zlib

import unreal as u

if __package__:
    from . import habitat
    from .hillside import DRAW as HILL_DRAW, RATES as HILL_RATES
    from .moor import DRAW as MOOR_DRAW, RATES as MOOR_RATES
    from .audit_biomes import assembly_manifest
    from .scope import asset_scope as _asset_scope, profile_region as _profile_region
else:
    import habitat
    from hillside import DRAW as HILL_DRAW, RATES as HILL_RATES
    from moor import DRAW as MOOR_DRAW, RATES as MOOR_RATES
    from audit_biomes import assembly_manifest
    from scope import asset_scope as _asset_scope, profile_region as _profile_region


ROOT = "/Game/Vale/Biomes"
SAMPLE = "/PCGBiomeSample"
CORE = "/PCGBiomeCore"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SAVED = PROJECT / "Saved" / "ValeBiome"
LIB = u.EditorAssetLibrary
PARAM = u.PCGGraphParametersHelpers
V = u.Vector


@dataclass(frozen=True)
class Layer:
    # Density is the candidate count per square metre before the habitat test.
    # Offsets and draw distances use metres. Relative mesh scale is dimensionless.
    density: float
    spacing: float
    scale: tuple
    sink: float
    draw: int
    tilt: float
    upright: bool = False
    collision: bool = False
    shadow: bool = False


LAYERS = {
    "rock":    Layer(.038, 1.12, (.6, 1.63), .14, 340, 23, False, True, True),
    "canopy":  Layer(.032, 2.45, (.76, 1.20), .19, 800, 2, True, True, True),
    "conifer": Layer(.038, 2.17, (.71, 1.24), .18, 850, 2, True, True, True),
    "fallen":  Layer(.002, 2.08, (.67, 1.16), .10, 162, 5, False, False, True),
    "sapling": Layer(.044, .79, (.62, 1.19), .08, 196, 4, True, False, True),
    "shrub":   Layer(.084, .51, (.56, 1.21), .07, 143, 5, True, False, True),
    "fern":    Layer(.22, .30, (.60, 1.25), .04, 90, 6),
    "reed":    Layer(1.33, .20, (.75, 1.43), .04, 98, 4, True),
    "grass":   Layer(.91, .21, (.66, 1.25), .03, 80, 5),
    "flower":  Layer(.19, .23, (.65, 1.24), .03, 73, 4, True),
    "scree":   Layer(.57, .15, (.47, 1.24), .045, 94, 13),
    "crop":    Layer(4.4, .18, (.82, 1.18), .02, 111, 3, True),
    "dune":    Layer(1.47, .24, (.78, 1.35), .03, 89, 6),
    "wrack":   Layer(.17, .45, (.56, 1.12), .04, 130, 9),
    "verge":   Layer(6.6, .16, (.79, 1.25), .006, 41, 5),
    "thicket": Layer(HILL_RATES["thicket"], .86, (.72, 1.26), .126, HILL_DRAW["thicket"], 4, True, False, True),
    "scrub":   Layer(HILL_RATES["scrub"], .51, (.65, 1.35), .089, HILL_DRAW["scrub"], 5),
    "moss":    Layer(HILL_RATES["moss"], .43, (.73, 1.25), .037, HILL_DRAW["moss"], 3),
    "heath":   Layer(MOOR_RATES["heath"], 1.18, (.82, 1.38), .052, MOOR_DRAW["heath"], 1.4),
    "bracken": Layer(MOOR_RATES["bracken"], .88, (.76, 1.23), .044, MOOR_DRAW["bracken"], 1.8),
}

# Biome Core processes low priority numbers first. Hard stone and mature tree
# trunks compete for space. Soil litter and grasses can occupy overlapping bounds.
BIOMES = {
    "Talus": ("Landslide", (.52, .43, .29), ("rock", "scree")),
    "Gallery": ("BroadleafForest", (.12, .47, .24), ("canopy", "fallen", "fern")),
    "Upland": ("ConiferousForest", (.04, .26, .21), ("conifer", "sapling", "shrub")),
    "Fen": ("MountainForest", (.15, .41, .47), ("reed",)),
    "Glade": ("BroadleafForest", (.54, .62, .22), ("grass", "flower")),
    "Field": ("BroadleafForest", (.76, .64, .29), ("crop",)),
    "Littoral": ("Landslide", (.74, .66, .52), ("dune", "wrack")),
    "Verge": ("BroadleafForest", (.53, .74, .32), ("verge",)),
    "Hills": ("MountainForest", (.39, .55, .28), ("thicket", "scrub", "moss")),
    "Moor": ("MountainForest", (.54, .39, .31), ("heath", "bracken")),
}


def _log(message):
    u.log("VALE_BIOME " + message)


@contextmanager
def _disabled(world, variable):
    previous = u.SystemLibrary.get_console_variable_int_value(variable)
    if previous:
        u.SystemLibrary.execute_console_command(world, variable + " 0")
    try:
        yield
    finally:
        if previous:
            u.SystemLibrary.execute_console_command(world, variable + " " + str(previous))


def _require(value, name):
    if not value:
        raise RuntimeError(f"Biome bake failed at {name}")
    return value


def _load(path):
    return _require(u.load_asset(path), path)


def _seed(region, lane):
    return zlib.crc32(f"{int(region['seed'])}/{lane}".encode()) & 0x7fffffff


def _channel(layer):
    for image, names in habitat.CHANNELS.items():
        if layer in names:
            return image, (u.PCGTextureColorChannel.RED, u.PCGTextureColorChannel.GREEN,
                           u.PCGTextureColorChannel.BLUE)[names.index(layer)]
    raise KeyError(layer)


def _palette(region):
    source = region["palette"]
    validated = set()
    missing = {"conifer": "canopy", "reed": "grass", "scree": "rock", "fern": "shrub"}
    unknown = set(source).difference(LAYERS)
    if unknown:
        raise ValueError(f"Unknown palette layers {sorted(unknown)}")
    output = {}
    for key in LAYERS:
        meshes = source.get(key) or source.get(missing.get(key))
        if not meshes or region.get("density", {}).get(key, 1.) <= 0.:
            continue
        if key == "crop" and not callable(region.get("crop")):
            raise ValueError("A crop palette requires a crop(x, y) suitability mask")
        if key in ("dune", "wrack") and not callable(region.get("salinity")):
            raise ValueError("A coastal palette requires a salinity(x, y) survey")
        if key == "verge" and not callable(region.get("margins")):
            raise ValueError("A verge palette requires a track and field margin survey")
        if key in habitat.CHANNELS["Hills"] and not hasattr(region.get("hills"), "weights"):
            raise ValueError("A hillside palette requires a Biomes.hillside.Hillside survey")
        if key in habitat.CHANNELS["Moor"] and not hasattr(region.get("moor"), "weights"):
            raise ValueError("The heath and bracken palette requires a Biomes.moor.Moorland survey")
        if isinstance(meshes, (str, dict)):
            meshes = [meshes]
        output[key] = []
        for entry in meshes:
            item = {"mesh": entry} if isinstance(entry, str) else dict(entry)
            if bool(item.get("mesh")) == bool(item.get("assembly")):
                raise ValueError(f"{key} expects exactly one mesh or assembly")
            for setting in ("weight", "draw", "scale"):
                value = float(item.get(setting, 1.))
                if not math.isfinite(value) or value <= 0.:
                    raise ValueError(f"Invalid {key} {setting}")
            radius = float(item.get("clearance_radius", 0.))
            if not math.isfinite(radius) or radius < 0.:
                raise ValueError(f"Invalid {key} clearance radius")
            if item.get("assembly"):
                asset = _load(item["assembly"])
                if not isinstance(asset, u.PCGDataAsset):
                    raise TypeError(f"Expected a PCGDataAsset assembly for {key}, received {asset}")
                manifest = assembly_manifest(asset)
                points = manifest.get("Points", {})
                if not points.get("Mesh") or points.get("SkeletalMesh"):
                    raise ValueError(f"{asset.get_path_name()} requires static mesh Points")
                for path in points.get("Material", {}):
                    if path not in validated:
                        _load(path)
                        validated.add(path)
                item.update(assembly=asset, meshes=list(points["Mesh"]))
            else:
                item["mesh"] = _load(item["mesh"])
                if not isinstance(item["mesh"], u.StaticMesh):
                    raise TypeError(f"Expected StaticMesh for {key}, received {entry}")
                item["meshes"] = [item["mesh"].get_path_name()]
                validated.update(item["meshes"])
            for path in item["meshes"]:
                if path not in validated and not isinstance(_load(path), u.StaticMesh):
                    raise TypeError(f"Expected StaticMesh for {key}, received {path}")
                validated.add(path)
            output[key].append(item)
    return _require(output, "empty palette")


class Kit:
    """One reusable set of region assets for any number of biome actors."""

    def __init__(self, region, field, palette, deadwood=False):
        self.region = region
        self.field = field
        self.palette = palette
        self.deadwood = deadwood
        self.folder = ROOT + "/" + _asset_scope(region) + ("/Deadwood" if deadwood else "")
        self.files = []
        self.backup = SAVED / "Backups" / str(time.time_ns())
        self.tools = u.AssetToolsHelpers.get_asset_tools()
        self.masks = {}
        self.biomes = {}
        self.groups = {}
        self.assembly_draws = {}
        self.clearances = {}
        self.grazed = Counter()
        self.roadside = dict(track=0, headland=0, below_grass_radius=0, minimum_leaf_clearance_m=None)
        self._generate()

    def _backup(self, path):
        package = path.removeprefix("/Game/") + ".uasset"
        source = PROJECT / "Content" / package
        if source.exists():
            target = self.backup / package
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

    def _adapt(self, source, name):
        path = self.folder + "/" + name
        if LIB.does_asset_exist(path):
            self._backup(path)
            asset = _load(path)
        else:
            asset = _require(self.tools.duplicate_asset(name, self.folder, _load(SAMPLE + source)), path)
        asset.modify()
        self.files.append({"path": path, "source": SAMPLE + source})
        return asset

    @staticmethod
    def _save(asset):
        if LIB.save_loaded_asset(asset, False):
            return
        # UE reopens the just-hashed temporary package for an append. A
        # short-lived competing file handle can block this second open.
        # Retry once through the same editor API and keep the original log.
        _log(f"Retrying one failed package save for {asset.get_path_name()}")
        time.sleep(.25)
        asset.modify()
        _require(LIB.save_loaded_asset(asset, False), asset.get_path_name())

    def _mask(self, key):
        name = "T_Vale_" + key
        path = self.folder + "/" + name
        source = SAVED / "Inputs" / self.folder.removeprefix(ROOT+"/") / (name + ".tga")
        source.parent.mkdir(parents=True, exist_ok=True)
        data = self.field.tga(key)
        digest = sha256(data).hexdigest()
        self.files.append({"path": path, "sha256": digest, "rgb": habitat.CHANNELS[key]})
        if LIB.does_asset_exist(path):
            tex = _load(path)
            if LIB.get_metadata_tag(tex, "ValeHabitatSHA256") == digest:
                return tex
            self._backup(path)
        source.write_bytes(data)
        task = u.AssetImportTask()
        task.set_editor_properties(dict(filename=str(source), destination_path=self.folder,
                                        automated=True, replace_existing=True, save=False))
        self.tools.import_asset_tasks([task])
        tex = _load(path)
        tex.modify()
        # Preserve the three independent linear channels through cooked texture
        # conversion. UE 5.9 still needs an RHI texture for the editor readback.
        tex.set_editor_properties(dict(srgb=False, virtual_texture_streaming=False,
                                       mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                                       compression_settings=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP))
        LIB.set_metadata_tag(tex, "ValeHabitatSHA256", digest)
        self._save(tex)
        return tex

    def _extend_sampler(self, graph):
        # Extend only our copy. Leave Epic's landscape sampler, local bounding
        # shape, spatial noise and random transform chain intact upstream.
        t, = [n for n in graph.nodes if isinstance(n.get_settings(), u.PCGTransformPointsSettings)]
        if any(isinstance(n.get_settings(), u.PCGSampleTextureSettings) for n in graph.nodes):
            return
        end = graph.get_output_node()
        _require(graph.remove_edge(t, "Out", end, "Out"), "unexpected Epic sampler topology")
        x = 2096 if len(graph.nodes) > 10 else 720

        def node(cls, i, y):
            n, _ = graph.add_node_of_type(cls)
            n.set_node_position(x+i*336, y)
            return n

        reader = node(u.PCGTextureSamplerSettings, 0, 272)
        sampler = node(u.PCGSampleTextureSettings, 1, 32)
        dither = node(u.PCGAttributeNoiseSettings, 2, 32)
        dither.node_title = "Subtract a seeded value from site suitability"
        gate = node(u.PCGDensityFilterSettings, 3, 32)
        gate.node_title = "Keep viable sites"
        end.set_node_position(x+4*336, 32)
        for src, dst, pin in [(t, sampler, "Point"), (reader, sampler, "BaseTexture"),
                              (sampler, dither, "In"), (dither, gate, "In"), (gate, end, "Out")]:
            _require(graph.add_edge(src, "Out", dst, pin), str(dst))

    def _sampler(self, key, layer, tree):
        parent = "Trees" if tree else "Rocks"
        graph = self._adapt("/BiomeGenerators/BiomesGenerator_SG_Sampler_" + parent, "PCG_" + key.title())
        self._extend_sampler(graph)
        if self.deadwood:
            from Biomes.Dreams import terrain_filter
            enabled = self.region["windthrow"].get("screen_ground", False)
            terrain_filter.install(graph, enabled)
            if enabled:
                self.files.append(dict(path=terrain_filter.PROJECTION, source=terrain_filter.FOREST))
        settings = [n.get_settings() for n in graph.nodes]
        draw, = [s for s in settings if isinstance(s, u.PCGTransformPointsSettings)]
        surface, = [s for s in settings if isinstance(s, u.PCGSurfaceSamplerSettings)]
        read, = [s for s in settings if isinstance(s, u.PCGTextureSamplerSettings)]
        noise, = [n.get_settings() for n in graph.nodes if str(n.node_title).startswith("Subtract a seeded")]
        gate, = [n.get_settings() for n in graph.nodes if str(n.node_title) == "Keep viable sites"]
        x0, y0, x1, y1 = self.field.bounds
        transform = u.Transform(V((x0+x1)*50, (y0+y1)*50, 0.), u.Rotator(),
                                V((x1-x0)*50, (y1-y0)*50, 1.))
        mask, channel = _channel(key)
        read.set_editor_properties(dict(texture=self.masks[mask], transform=transform, color_channel=channel,
                                        use_absolute_transform=True, force_editor_only_cpu_sampling=True,
                                        synchronous_load=True, use_density_source_channel=True))
        noise.set_editor_properties(dict(mode=u.PCGAttributeNoiseMode.ADD, noise_min=-1., noise_max=0.,
                                         seed=_seed(self.region, key+"/survival")))
        gate.lower_bound = .00001
        density = layer.density*self.region.get("density", {}).get(key, 1.)
        radius = min(layer.spacing*.5, .25 / math.sqrt(density))
        extents = V(radius*100, radius*100, 100.)
        seed = _seed(self.region, key+"/candidate")
        surface.use_legacy_grid_creation_method = False
        if tree:
            PARAM.set_double_parameter(graph, "PointsPerSquaredMeter", density)
            PARAM.set_vector_parameter(graph, "PointsExtents", extents)
            PARAM.set_double_parameter(graph, "Looseness", 1.)
            PARAM.set_double_parameter(graph, "SpatialNoiseThreshold", .84)
            PARAM.set_int32_parameter(graph, "Seed", seed)
        else:
            surface.set_editor_properties(dict(points_per_squared_meter=density, point_extents=extents,
                                               looseness=1., seed=seed))
        tilt = layer.tilt
        if self.region.get("pasture_clearance") and key in ("grass", "verge"):
            # Wider root patches keep the sampled surface normal, with only
            # a small amount of additional lean at the farthest tillers.
            tilt = 1.65
        draw.set_editor_properties(dict(rotation_min=u.Rotator(-tilt, -tilt, -180.),
                                        rotation_max=u.Rotator(tilt, tilt, 180.),
                                        absolute_rotation=layer.upright,
                                        scale_min=V(*(layer.scale[0],)*3), scale_max=V(*(layer.scale[1],)*3),
                                        seed=_seed(self.region, key+"/form")))
        self._save(graph)
        return graph

    def _generator(self, key, layer):
        tree = key in ("canopy", "conifer", "sapling", "shrub")
        graph = self._sampler(key, layer, tree)
        name = "Shared_Trees" if tree else "Shared_Rocks"
        asset = self._adapt("/BiomeGenerators/" + name, "BG_" + key.title())
        record = asset.generator.copy()
        record.generator_type = "Vale_" + key
        record.generator_priority = list(LAYERS).index(key)
        record.generator_allow_overlap = not layer.collision
        record.generator_graph = graph
        asset.generator = record
        self._save(asset)
        return asset

    def _rows(self, key):
        layer = LAYERS[key]
        generator = self._generator(key, layer)
        for item in self.palette[key]:
            row = self.row_template.copy()
            row.generator = generator
            row.asset_type = key
            row.mesh = item.get("mesh")
            row.assembly = item.get("assembly")
            if row.assembly:
                self.files.append({"path": row.assembly.get_path_name(), "meshes": item["meshes"]})
            row.weight = float(item.get("weight", 1.))
            row.filter_options.height_min = float(item.get("min_height", -10000.))*100.
            row.filter_options.height_max = float(item.get("max_height", 10000.))*100.
            # Clear the sample spruce's 25 m water exclusion. The regional
            # suitability field provides its own exposure and bank thresholds.
            row.filter_options.flow_max = 1.
            row.filter_options.sun_exposure_max = 1.
            row.filter_options.water_distance_min = 0.
            row.filter_options.water_distance_max = 1.e7
            opts = row.asset_options
            opts.orient_upward = 1. if layer.upright else 0.
            if key == "scrub":
                # A woody crown turns up toward the light even on a steep face.
                opts.orient_upward = .57
            opts.translation = V(0., 0., -100.*item.get("sink", layer.sink))
            scale = item.get("scale", 1.)
            opts.scale = V(scale, scale, scale)
            # Competition uses the bole, not the full crown of a mature tree.
            if key in ("canopy", "conifer"):
                opts.extents_multiplier = V(.28, .28, .78)
                opts.self_prune = True
            props = row.mesh_options
            props.allow_collision = bool(item.get("collision", layer.collision))
            row.assembly_options.allow_collision = props.allow_collision
            props.cast_shadow = layer.shadow
            props.cast_dynamic_shadow = layer.shadow
            props.affect_distance_field_lighting = layer.shadow
            props.affect_dynamic_indirect_lighting = layer.shadow
            props.visible_in_ray_tracing = layer.shadow
            props.can_ever_affect_navigation = props.allow_collision
            props.end_cull_distance = float(item.get("draw", layer.draw))*100
            props.start_cull_distance = .84*props.end_cull_distance
            # Cereal height is seasonal WPO. Switching WPO off mid-field
            # would cause distant rows to jump to their mature height.
            props.world_position_offset_disable_distance = (
                props.end_cull_distance if key == "crop" else min(props.end_cull_distance, 6800.))
            props.component_tags = "Vale_" + key
            for path in item["meshes"]:
                self.groups.setdefault(path, set()).add(key)
                self.clearances[key, path] = max(float(item.get("clearance_radius", 0.)),
                                                 self.clearances.get((key, path), 0.))
                if row.assembly:
                    old = self.assembly_draws.get((key, path), 0)
                    self.assembly_draws[key, path] = max(old, round(props.end_cull_distance))
            yield row

    def _generate(self):
        for name, lanes in habitat.CHANNELS.items():
            if any(k in self.palette for k in lanes):
                self.masks[name] = self._mask(name)
        self.row_template = _load(SAMPLE + "/BiomeAssets/BroadleafForest").biome_assets[0].copy()
        for priority, (name, spec) in enumerate(BIOMES.items()):
            parent, color, keys = spec
            layers = [k for k in keys if k in self.palette]
            if not layers:
                continue
            rows = [r for key in layers for r in self._rows(key)]
            data = self._adapt("/BiomeAssets/BroadleafForest", "BA_" + name)
            data.biome_assets = rows
            self._save(data)
            definition = self._adapt("/BiomeDefinitions/" + parent, "BD_" + name)
            record = definition.biome_definition.copy()
            # Biome names are FNames. Keep them distinct from generator
            # identifiers, whose casing does not create a separate key.
            record.biome_name = "Vale_Headlands" if name == "Verge" else "Vale_" + name
            record.biome_priority = priority
            record.biome_color = u.LinearColor(*color, 1.)
            definition.biome_definition = record
            self._save(definition)
            self.biomes[name] = (definition, data)


def _clip_footprint(polygon, bounds):
    """Clip the sparse-layer polygon to the padded tile before building its cache."""
    for axis, edge, sign in ((0, bounds[0], 1), (1, bounds[1], 1),
                             (0, bounds[2], -1), (1, bounds[3], -1)):
        if not polygon:
            return []
        result = []
        a = polygon[-1]
        for b in polygon:
            inside_a = (a[axis]-edge)*sign >= 0
            inside_b = (b[axis]-edge)*sign >= 0
            if inside_a != inside_b:
                t = (edge-a[axis]) / (b[axis]-a[axis])
                result.append(tuple(a[i]+t*(b[i]-a[i]) for i in range(2)))
            if inside_b:
                result.append(b)
            a = b
        polygon = result
    return habitat.convex_hull(polygon)


def _component(actor):
    return actor.get_component_by_class(u.PCGComponent)


def _spawn(kind, center, size, seed, actors):
    bp = f"BP_PCGBiome{kind}"
    cls = _require(u.load_class(None, f"{CORE}/Blueprints/{bp}.{bp}_C"), bp)
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    actor = _require(editor.spawn_actor_from_class(cls, center), bp)
    actors.append(actor)
    # Component property edits can rerun construction scripts and invalidate the
    # original component pointer. Always resolve it again before scheduling.
    _component(actor).set_editor_properties(dict(seed=seed, regenerate_in_editor=False))
    if kind == "Core":
        actor.volume.set_world_scale3d(size)
        instance = _component(actor).graph_instance
        PARAM.set_bool_parameter(instance, "OutputDataForRuntimeGeneration", False)
        PARAM.set_bool_parameter(instance, "MergeDifferentDataInSameInstancedComponents", True)
    elif kind == "Volume":
        actor.set_actor_scale3d(size/5.)  # BP_PCGBiomeVolume base extent = 5 m.
    return actor


def _generate(actors):
    if not u.ValeBiome.generate_and_wait([_component(a) for a in actors], 240.):
        raise RuntimeError(f"PCG generation incomplete on {[a.get_actor_label() for a in actors]}")


def _stamp(kit, bounds, label):
    actors = []
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    region = kit.region
    x0, y0, x1, y1 = bounds
    # Deterministic world-space samplers need halo cells to preserve candidate
    # spacing and competition at the tile boundaries. Clip after the PCG stamp.
    halo = float(region.get("halo", 10.))
    padded = (x0-halo, y0-halo, x1+halo, y1+halo)
    (z0, z1), envelope = kit.field.window(padded)
    center = V(50*(x0+x1), 50*(y0+y1), 50*(z0+z1))
    size = V(.5*(x1-x0)+halo, .5*(y1-y0)+halo, .5*(z1-z0)+32.)
    marsh = _clip_footprint(envelope, padded)
    sources = {}
    try:
        core = _spawn("Core", center, size + V(8., 8., 8.), _seed(region, "core"), actors)
        for name, (definition, data) in kit.biomes.items():
            spline = name == "Fen"
            if name == "Verge":
                _, edges = kit.field.window(padded, "verge")
                # Track and field edges can form disconnected strips. A
                # tile-aligned volume keeps the sampler grid independent
                # of a rerouted path. Entirely empty tiles do no extra work.
                if not edges:
                    continue
            if spline and not marsh:
                continue
            actor = _spawn("Spline" if spline else "Volume", center, size, _seed(region, name), actors)
            props = dict(definition=definition, assets=[data], blending_range=240.,
                         blending_density=.95, blending_noise=.35)
            if spline:
                props.update(local_cache_size=240., local_cache_z_extents=size.z*100.)
            actor.set_editor_properties(props)
            if spline:
                curve = actor.biome_spline
                curve.modify()
                pts = [V(x*100, y*100, center.z) for x, y in marsh]
                curve.set_spline_points(pts, u.SplineCoordinateSpace.WORLD, False)
                for i in range(len(pts)):
                    curve.set_spline_point_type(i, u.SplinePointType.LINEAR, False)
                curve.set_closed_loop(True, True)
            sources[name] = actor
        if not sources:
            return None, {}
        _generate(list(sources.values()))
        outputs = {
            name: sum(str(d.pin) == "GeneratedPoints" for d in
                      _component(actor).get_generated_graph_output().tagged_data)
            for name, actor in sources.items()
        }
        if not any(outputs.values()):
            return None, outputs
        _generate([core])
        stamp = _component(core).clear_pcg_link()
        if not stamp:
            if kit.deadwood:
                # Sparse timber may have no surviving points on a small parcel.
                return None, outputs
            raise RuntimeError(f"BiomeCore produced no static mesh stamp for {label} from {outputs}")
        return stamp, outputs
    finally:
        for actor in reversed(actors):
            _require(editor.destroy_actor(actor), "authoring actor cleanup")


def _layer(component, kit=None):
    keys = [str(t)[5:].lower() for t in component.component_tags if str(t).startswith("Vale_")]
    if len(keys) == 1 and keys[0] in LAYERS:
        return keys[0]
    if kit and component.static_mesh:
        path = component.static_mesh.get_path_name()
        # UE 5.9's assembly branch can emit only "BiomeCore" even when
        # individual rows have their Vale tag. Match its descriptor if this
        # mesh is also used directly by another layer (e.g. beech fern).
        candidates = kit.groups.get(path, set())
        if len(candidates) == 1:
            return next(iter(candidates))
        matches = [k for k in candidates if kit.assembly_draws.get((k, path)) == component.instance_end_cull_distance]
        if len(matches) == 1:
            return matches[0]
    raise RuntimeError(f"Missing biome layer on {component.get_name()}: {component.component_tags}")


def _trim(stamp, kit, bounds):
    """Discard halo points and enforce exact exclusions after bilinear filtering."""
    region = kit.region
    x0, y0, x1, y1 = bounds
    clearance = region.get("clearance", lambda x, y: 1e6)
    grazed = region.get("grazing")
    if grazed and not grazed.touches(bounds):
        grazed = None
    for c in stamp.get_components_by_class(u.InstancedStaticMeshComponent):
        if not c.get_instance_count():
            c.destroy_component(stamp)
            continue
        key = _layer(c, kit)
        if not c.component_has_tag("Vale_" + key):
            c.set_editor_property("component_tags", [*c.component_tags, "Vale_" + key])
        # Ensure an assembly without a cull range inherits its biome row.
        draw = kit.assembly_draws.get((key, c.static_mesh.get_path_name()))
        if draw and not c.instance_end_cull_distance:
            c.modify()
            c.set_cull_distances(round(draw*.84), draw)
            c.set_editor_property("world_position_offset_disable_distance", min(draw, 6800))
        radius = kit.clearances[key, c.static_mesh.get_path_name()]
        short = region.get("pasture_clearance") if key in ("grass", "verge") else None
        fit = region.get("pasture_strip") if short and key == "verge" else None
        shape = region.get("pasture_shape") if fit else None
        mesh_name = c.static_mesh.get_path_name().split(".")[0] if shape else None
        grazing = grazed if short else None
        top = c.static_mesh.get_bounding_box().max.z*.01 if grazing else 0.
        adjusted = [] if fit or grazing else None
        changed = False
        remove = []
        for i in range(c.get_instance_count()):
            transform = c.get_instance_transform(i, True)
            if adjusted is not None:
                adjusted.append(transform)
            p = transform.translation
            x, y = p.x*.01, p.y*.01
            if not (x0 <= x < x1 and y0 <= y < y1):
                remove.append(i)
                continue
            farm_override = key == "crop" and region.get("allow_crop_in_clearance", False)
            margin = .6 if LAYERS[key].collision else 0.
            if radius:
                # Preserve the physical path shoulder even when a tuft is
                # enlarged at spawn. Wind can move tips beyond the scaled root.
                scale = transform.scale3d
                margin = max(margin, radius*max(1., abs(scale.x), abs(scale.y), abs(scale.z)))
            gap = 0. if farm_override else (short or clearance)(x, y)
            if key == "verge":
                track, headland = region["margins"](x, y)
                gap = min(gap, track, headland)
            if not farm_override and gap <= margin:
                remove.append(i)
                continue
            if key == "crop" and region["crop"](x, y) <= 0.:
                remove.append(i)
                continue
            if key != "crop" and region.get("crop") and region["crop"](x, y) >= 1.:
                remove.append(i)
                continue
            if key not in ("rock", "scree"):
                distance, stage = region["water"](x, y)
                if key == "reed":
                    if (distance > 9. or not -.62 <= region["height"](x, y)-stage <= .9
                            or (region.get("rapids") and region["rapids"].weight(x, y) <= 0.)):
                        remove.append(i)
                elif distance < 0 or (distance < 3. and region["height"](x, y) < stage):
                    remove.append(i)
                    continue
            if key == "verge":
                band = "track" if track < headland else "headland"
                free = gap-margin
                if fit:
                    size = max(abs(v) for v in transform.scale3d.to_tuple())
                    up = transform.transform_direction(V(0., 0., 1.))
                    if shape:
                        pose = shape(mesh_name, x, y, size, (up.x, up.y))
                        if pose is None:
                            remove.append(i)
                            continue
                        tx, ty, shorten, lift, free, band = pose
                    else:
                        tx, ty, shorten, gap = fit(x, y, size, (up.x, up.y))
                        if not shorten or gap <= margin:
                            remove.append(i)
                            continue
                        lift, free = shorten, gap-margin
                    if transform.rotation.z < 0.:
                        tx, ty = -tx, -ty
                    tz = -(tx*up.x+ty*up.y)/max(.2, up.z)
                    heading = u.MathLibrary.make_rot_from_zx(up, V(tx, ty, tz))
                    s = transform.scale3d
                    adjusted[i] = u.Transform(p, heading, V(s.x*shorten, s.y*shorten, s.z*lift))
                    changed = True
                survey = kit.roadside
                survey[band] = survey.get(band, 0)+1
                survey["below_grass_radius"] += int(gap < .83)
                old = survey["minimum_leaf_clearance_m"]
                survey["minimum_leaf_clearance_m"] = free if old is None else min(old, free)
            if grazing:
                pose = adjusted[i]
                scale = pose.scale3d
                span = max(radius, .82) if key == "verge" else radius
                clipped = grazing.clip(x, y, span, top, scale.to_tuple())
                if clipped < scale.z-.0001:
                    pose.scale3d = V(scale.x, scale.y, clipped)
                    changed = True
                    kit.grazed[key] += 1
        if changed and len(remove) < len(adjusted):
            c.modify()
            _require(c.batch_update_instances_transforms(0, adjusted, True, True, True), "adjusting grass")
        if remove:
            c.modify()
            _require(c.remove_instances(remove), f"trimming {key}")
        if not c.get_instance_count():
            c.destroy_component(stamp)


def _tiles(region):
    x0, y0, x1, y1 = region["bounds"]
    size = float(region.get("tile_size", 256.))
    if size < 24.:
        raise ValueError("tile_size must be at least 24 m")
    for j in range(math.ceil((y1-y0)/size)):
        for i in range(math.ceil((x1-x0)/size)):
            bounds = (x0+i*size, y0+j*size, min(x0+(i+1)*size, x1), min(y0+(j+1)*size, y1))
            yield f"{i:02}_{j:02}", bounds


def _selected(bounds, dirty):
    if not dirty:
        return True
    return (dirty[0] < bounds[2] and dirty[1] < bounds[3] and
            dirty[2] > bounds[0] and dirty[3] > bounds[1])


def _managed(world, region):
    prefix = f"ValeBiome.{_profile_region(region)}."
    out = {}
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        for tag in actor.tags:
            text = str(tag)
            if not text.startswith(prefix):
                continue
            name = text[len(prefix):]
            if name in out:
                raise RuntimeError(f"Duplicate biome stamp {text}")
            out[name] = actor
    return out


def _signature(actor, meshes=None, *, inventory=None, owner=None, group="biome"):
    """Canonical mesh and point fingerprint independent of ISM spawn ordering."""
    counts = Counter()
    digest = sha256()
    rows = []
    for c in actor.get_components_by_class(u.InstancedStaticMeshComponent):
        mesh = _require(c.static_mesh, c.get_name()).get_path_name()
        key = _layer(c)
        count = c.get_instance_count()
        counts[key] += count
        if meshes is not None:
            path = mesh.split(".")[0]
            row = meshes.setdefault(key, {}).setdefault(path, dict(
                instances=0, components=0, hierarchical=0, collision_enabled=0, cull_cm=[]))
            row["instances"] += count
            row["components"] += 1
            row["hierarchical"] += int(isinstance(c, u.HierarchicalInstancedStaticMeshComponent))
            if c.is_collision_enabled():
                row["collision_enabled"] += count
            limits = [c.instance_start_cull_distance, c.instance_end_cull_distance]
            if limits not in row["cull_cm"]:
                row["cull_cm"].append(limits)
                row["cull_cm"].sort()
        points = []
        for i in range(count):
            transform = c.get_instance_transform(i, True)
            p, q, scale = transform.translation, transform.rotation, transform.scale3d
            points.append(struct.pack("<10i", *(round(v*10.) for v in (p.x, p.y, p.z)),
                                      *(round(v*10000.) for v in (q.x, q.y, q.z, q.w, scale.x, scale.y, scale.z))))
        if len(set(points)) != count:
            raise RuntimeError(f"Repeated transforms on {mesh} at {actor.get_actor_label()}")
        if inventory is not None:
            inventory.add(owner, key, c.static_mesh, points, group)
        rows.append((key, mesh, sha256(b"".join(sorted(points))).digest()))
    for key, path, points in sorted(rows):
        digest.update((key + "|" + path).encode())
        digest.update(points)
    return dict(layers=dict(sorted(counts.items())), instances=sum(counts.values()), sha256=digest.hexdigest())


def _totals(tiles):
    # A two-pass forest still exposes a single fingerprint per geographic tile.
    # The two cooked actors keep independent ownership and removal tags.
    pieces = {}
    for key, entry in sorted(tiles.items()):
        pieces.setdefault(key.removesuffix("_Deadwood"), []).append(entry)
    counts = Counter()
    groups = {}
    for tile, entries in pieces.items():
        local = Counter()
        for entry in entries:
            local.update(entry["layers"])
        counts.update(local)
        if len(entries) == 1:
            groups[tile] = entries[0]
        else:
            digest = sha256(b"".join(bytes.fromhex(e["sha256"]) for e in entries))
            groups[tile] = dict(layers=dict(sorted(local.items())), instances=sum(local.values()),
                                sha256=digest.hexdigest())
    return dict(tiles=groups, layers=dict(sorted(counts.items())), instances=sum(counts.values()))


def inspect(world, region):
    """Fingerprint persisted transforms and inspect the actual ISM descriptors."""
    actors = _managed(world, region)
    meshes = {}
    inventory = None
    if "-ValeInventory" in u.SystemLibrary.get_command_line().split():
        try:
            from Biomes.inventory import Inventory
            inventory = Inventory()
        except Exception as error:
            u.log_warning(f"VALE_BIOME Optional support inventory unavailable: {error}")
    report = _totals({key: _signature(a, meshes, inventory=inventory, owner=key)
                      for key, a in sorted(actors.items())})
    by_layer = {layer: dict(sorted(values.items())) for layer, values in sorted(meshes.items())}
    live = sum(len(a.get_components_by_class(u.PCGComponent)) for a in actors.values())
    report.update(meshes=by_layer, live_pcg_components=live)
    if inventory is not None:
        try:
            inventory.landmarks(world, region, _signature)
            index = inventory.save(SAVED, region, report)
            _log(f"Optional support inventory saved to {index} ({len(inventory.notes)} omitted)")
        except Exception as error:
            u.log_warning(f"VALE_BIOME Optional support inventory failed: {error}")
    return report


def _trunks(actors, options):
    """Measure the real trunk frame from the stamped Electric Dreams components."""
    path = options["mesh"].split(".")[0]
    endpoints = [V(*(a*100. for a in options[key])) for key in ("tail", "head")]
    segments = []
    for name, actor in actors.items():
        if not name.endswith("_Deadwood"):
            continue
        for ism in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            if ism.static_mesh.get_path_name().split(".")[0] != path:
                continue
            for i in range(ism.get_instance_count()):
                tf = ism.get_instance_transform(i, True)
                tips = (u.MathLibrary.transform_location(tf, p) for p in endpoints)
                segments.append(tuple(round(v*.01, 2) for p in tips for v in (p.x, p.y)))
    return sorted(segments)


def _stage(kit, selected, new, sources):
    name = kit.region["id"]
    for tile, bounds in selected.items():
        key = tile + ("_Deadwood" if kit.deadwood else "")
        label = f"{name} Biomes | {key}"
        stamp, outputs = _stamp(kit, bounds, label)
        sources[key] = outputs
        if stamp:
            new[key] = stamp
            _trim(stamp, kit, bounds)
            stamp.set_actor_label(label)
            stamp.set_folder_path(f"Vale/{name}/Biomes")
            stamp.set_editor_property("tags", [f"ValeBiome.{name}.{key}"])
        _log(f"{name} {key} LocalBiomeCore output sets {outputs}")


def bake(world, region):
    """Generate and replace this region's stamps, without saving the caller's map.

    For a local update pass dirty_bounds as an (x0, y0, x1, y1) inclusive influence
    rectangle in metres covering the old and new habitat, including falloff.
    """
    if not hasattr(u, "ValeBiome"):
        raise RuntimeError("Rebuild the RuralAuthoring editor module before generating PCG")
    # PCG's result cache keys textures by asset path. A reimport can retain the
    # previous frame's pixels under that path, so bypass it during this bake.
    with _disabled(world, "pcg.Cache.Editor.Enabled"):
        return _bake(world, region)


def _bake(world, region):
    name = _profile_region(region)
    scope = _asset_scope(region)
    started = perf_counter()
    old = _managed(world, region)
    dirty = region.get("dirty_bounds")
    selected = {k: b for k, b in _tiles(region) if _selected(b, dirty)}
    _require(selected, "empty tile selection")
    reg = u.AssetRegistryHelpers.get_asset_registry()
    reg.scan_paths_synchronous([SAMPLE, CORE, ROOT], False)
    palette = _palette(region)
    field = habitat.sample(region)
    if old:
        # Reimport updates a texture in place under the same UE object path.
        # A graph cache hit here can otherwise reuse the old watercourse's
        # pixels or elevation, even after the edited layer completed its merge.
        u.SystemLibrary.execute_console_command(world, "pcg.FlushCache")
        u.SystemLibrary.execute_console_command(world, "pcg.ClearLandscapeCache")
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    new = {}
    sources = {}
    files = []
    timber = None
    kept = {k: a for k, a in old.items() if dirty and k.removesuffix("_Deadwood") not in selected}
    try:
        options = region.get("windthrow")
        if options and "fallen" in palette:
            # First stamp deadwood in its own PCG Biome volume. Its measured
            # position changes neighbouring plants, with no guess at the seed.
            with _disabled(world, "Editor.AsyncTextureCompilation"):
                kit = Kit(region, field, {"fallen": palette.pop("fallen")}, deadwood=True)
            _stage(kit, selected, new, sources)
            files.extend(kit.files)
            forest = {**kept, **new}
            segments = _trunks(forest, options)
            changed = habitat.windthrow(field, segments, float(options["radius"]))
            timber = dict(segments=segments, affected_texels=changed, mesh=options["mesh"])
            if options.get("shelves"):
                from Biomes.Dreams import decay
                timber["shelves"] = decay.check_shelves(forest, options, new)
            _log(f"{name} windthrow: {len(segments)} trunks, {changed} affected habitat texels")
        if palette:
            with _disabled(world, "Editor.AsyncTextureCompilation"):
                kit = Kit(region, field, palette)
            files.extend(kit.files)
            _log(f"{name} ready for {len(kit.biomes)} biomes and {len(palette)} samplers in "
                 f"{perf_counter()-started:.2f}s")
            _stage(kit, selected, new, sources)
        if not dirty and not new:
            raise RuntimeError("No biome stamp was produced. Check the Landscape and graph logs")
        # Validate all candidates before replacing their predecessors. Reuse
        # the validated fingerprints so a million-instance region is read once.
        signatures = {tile: _signature(stamp) for tile, stamp in new.items()}
        signatures.update({k: _signature(a) for k, a in kept.items()})
    except Exception:
        for stamp in new.values():
            editor.destroy_actor(stamp)
        raise
    for tile, actor in old.items():
        if tile not in kept:
            _require(editor.destroy_actor(actor), f"replacing old tile {tile}")
    remaining = _managed(world, region)
    if set(remaining) != set(signatures):
        raise RuntimeError(f"Unexpected {name} stamp set after replacement")
    report = _totals(dict(sorted(signatures.items())))
    report.update(region=name, seed=int(region["seed"]), bounds=list(field.bounds),
                  updated=list(selected), local_outputs=sources, assets=files, windthrow=timber,
                  seconds=round(perf_counter()-started, 3))
    if "verge" in palette:
        report["updated_verges"] = kit.roadside
    if region.get("pasture_clearance"):
        report["pasture"] = "frayed" if region.get("pasture_shape") else True
    if region.get("hills"):
        report["hills"] = True
    if region.get("moor"):
        report["moor"] = True
    if region.get("rapids"):
        report["rapids"] = dict(rivers=region["rapids"].tally)
    if region.get("grazing"):
        report["updated_grazing"] = dict(plots=region["grazing"].plots, clipped=kit.grazed)
    if scope != name:
        report["asset_scope"] = scope
    SAVED.mkdir(exist_ok=True, parents=True)
    (SAVED / f"{scope}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    _log(f"{name} stamped {report['instances']} instances in {report['seconds']}s {report['layers']}")
    return report

