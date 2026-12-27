"""Bed-aware mineral crust and diatom film on the drowned stonework.

The two source finishes and every mesh stay untouched. Component overrides
retain their base colour graphs, surface relief, vertex tints and Nanite
settings. There are no proxy surfaces or actors to collide with the swimmer.
Use after oldspan.install and presshouse.install. Coordinates are in metres.
"""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from math import floor
from pathlib import Path
from random import Random
from struct import pack

import oldspan
import presshouse


ROOT = "/Game/Vale/Water/Deposits/"
SOURCES = {k: "/Game/Vale/Hamlet/Finishes/M_WF_"+k for k in ("Gneiss", "Rock")}
CLIMATE = "/Game/Vale/Climate/MPC_Vale"
SIDE, METRES = 256, 128
PROJECT = Path(__file__).resolve().parents[3]
TARGETS = {
    "Pack_Arch", "Pack_Breach", "Pack_Cap", "Pack_North", "Pack_South", "Pack_Pier",
    "Perry_Gable", "Perry_Stone", "Perry_Roller", "Perry_Press", "Perry_Collapse",
}

# Each pigment layer is anchored to the world. The same small repeating
# texture also stores a site-specific, non-repeating 16-bit bed elevation.
# Sample the elevation at mip zero so a grazing view of the pier cannot
# sample the exposed bank instead. Let the pigment masks use ordinary mips.
FILM = """
float3 q = World.xyz*.01;
float2 xy = (q.xy-Survey.xy)/Span + .5/Side;
float2 rg = Texture2DSampleLevel(Reef,ReefSampler,xy,0).rg;
float bed = Survey.z - 16. + dot(rg,float2(65280.,255.))*(32./65535.);
float2 folds = float2(dot(q,float3(.223,.144,-.062)),dot(q,float3(-.171,.116,.197)));
float2 drift = float2(dot(q,float3(1.364,-1.713,.522)),dot(q,float3(.414,.687,1.479)));
float2 bloom = Texture2DSample(Reef,ReefSampler,folds).ba;
float2 grain = Texture2DSample(Reef,ReefSampler,drift).ba;
float shore = q.z-Survey.z;
float stage = .02*round((Gauge.b-.38)*30.);
float height = q.z-bed;
float grainEdge = grain.x-.5;
float broken = .24*(bloom.x-.5)+.086*grainEdge;
float soak = 1.-smoothstep(-.047,.229,shore-broken);
float wet = 1.-smoothstep(-.019,.067,shore-stage-.15*broken);
float up = saturate(Normal.z);
float soffit = saturate(-Normal.z);
float shelf = saturate(.35+dot(Normal.xy,float2(.28,-.38)));

// Silt catches on upward faces and in the irregular foot of the wall.
// Pale old high-water marks outlive a falling stage, unlike the wet gloss.
float loam = 1.-smoothstep(.059,.58,height-.34*(bloom.x-.5)-.16*grainEdge);
float mud = loam*saturate(.51+.57*bloom.x+.16*grainEdge)+.19*up*bloom.x;
float fringe = 1.-smoothstep(.025,.186,abs(shore+.116-broken));
float tide = fringe*smoothstep(.15,.55,bloom.x+.42*grainEdge);

// Wide olive patches grow around fine discontinuous tufts. The tiny pale
// colonies favour their outer rims and the shaded undersides of voussoirs.
float growth = bloom.x+.42*grainEdge+.115*shelf+.104*up-.159*soffit;
float islands = smoothstep(.492,.791,growth);
float clusters = smoothstep(.418,.874,bloom.y+.39*grainEdge);
float diatom = saturate(.125+.732*islands+.26*clusters);
float rind = saturate(1.-7.9*abs(growth-.61));
float trace = grain.y*saturate(.095+.86*rind+.416*soffit+.18*fringe);
float grey = dot(Stone.rgb,float3(.275,.595,.13));
float3 moss = lerp(Stone.rgb,grey.xxx,.49)*float3(.472,.694,.258);
moss *= .94+.44*grainEdge+.114*clusters;
float3 worn = lerp(Stone.rgb,moss,diatom);
float3 earth = Stone.rgb*float3(.69,.454,.249)*(.805+.369*grain.x);
worn = lerp(worn,earth,saturate(.793*mud));
float3 scale = grey*float3(1.12,1.07,.831)+float3(.099,.086,.057);
worn = lerp(worn,scale,saturate(.618*trace+.42*tide));
float polish = saturate(wet*(.23+.46*diatom)-.18*trace);
float gloss = lerp(Rough,.412,polish);
return float4(lerp(Stone.rgb,worn,soak),lerp(Rough,gloss,soak));
"""


def _noise(rng, n):
    """Periodic, with equal value and slope at the two ends of each axis."""
    data = [rng.uniform(-1., 1.) for _ in range(n*n)]
    def sample(x, y):
        x, y = x*n, y*n
        i, j = floor(x), floor(y)
        a, b = x-i, y-j
        a, b = a*a*(3.-2.*a), b*b*(3.-2.*b)
        p, q = (j % n)*n, ((j+1) % n)*n
        l, r = i % n, (i+1) % n
        return ((1.-b)*((1.-a)*data[p+l]+a*data[p+r]) +
                b*((1.-a)*data[q+l]+a*data[q+r]))
    return sample


def _byte(v):
    return max(0, min(255, round(v*255.)))


@lru_cache(maxsize=1)
def _culture():
    """Warped islands in B, chains of finer calcium nodules in A."""
    rng = Random(64731)
    bend, shear, damp, cap, vein, dust, dots = [_noise(rng, n) for n in (3, 5, 5, 13, 31, 83, 101)]
    pixels = bytearray(SIDE*SIDE*2)
    for k in range(SIDE*SIDE):
        x, y = (k % SIDE)/SIDE, (k // SIDE)/SIDE
        g = dust(x, y)
        a, b = x+.046*bend(x, y), y+.037*shear(x, y)
        tear = vein(a, b)
        tone = .505+.32*damp(a+.014*tear, b)+.212*cap(a, b)+.132*tear+.087*g
        rim = dots(x, y)+.22*tear-.18*abs(g)
        pixels[2*k] = _byte(tone)
        pixels[2*k+1] = _byte((rim-.394)*2.91)
    return bytes(pixels)


@dataclass(frozen=True)
class Atlas:
    origin: tuple
    data: bytes

    @property
    def tag(self):
        return sha256(pack("<3d", *self.origin)+self.data).hexdigest()[:16]

    @property
    def texture(self):
        return "T_Mere_"+self.tag

    def tga(self):
        # Uncompressed top-down BGRA. Height bytes occupy R then G.
        return pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, SIDE, SIDE, 32, 40)+self.data


def atlas(ground, road=oldspan.MERE):
    sx, sy, level = road.point(oldspan.STEP*road.bays*.5, 0., road.lake)
    x0, y0 = round(sx)-METRES//2, round(sy)-METRES//2
    pigment = _culture()
    data = bytearray(SIDE*SIDE*4)
    data[::4], data[3::4] = pigment[::2], pigment[1::2]
    for k in range(SIDE*SIDE):
        x, y = x0+(k % SIDE)*METRES/SIDE, y0+(k // SIDE)*METRES/SIDE
        z = (ground(x, y)-level+16.)/32.
        n = max(0, min(65535, round(z*65535.)))
        data[4*k+1], data[4*k+2] = n & 255, n >> 8
    return Atlas((x0, y0, level), bytes(data))


def finishes(survey):
    """A changed site, treatment or source finish produces a new derivative."""
    signature = sha256((survey.tag+FILM+f"/{METRES}/{SIDE}").encode())
    paths = {}
    for key, source in SOURCES.items():
        file = PROJECT/"Content"/(source.removeprefix("/Game/")+".uasset")
        digest = signature.copy()
        digest.update(file.read_bytes())
        paths[key] = ROOT+"M_Mere"+key+"_"+digest.hexdigest()[:16]
    return paths


def _texture(survey):
    import unreal as u
    from . import assets
    path = ROOT+survey.texture
    if assets.LIB.does_asset_exist(path):
        return assets.load(path)
    disk = PROJECT/"Saved/ValeWater/Deposits"/(survey.texture+".tga")
    disk.parent.mkdir(exist_ok=True, parents=True)
    disk.write_bytes(survey.tga())
    task = u.AssetImportTask()
    task.set_editor_properties(dict(filename=str(disk), destination_path=ROOT.rstrip("/"),
                                    destination_name=survey.texture, automated=True,
                                    replace_existing=False, save=False))
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = assets.load(path)
    tex.modify()
    tex.set_editor_properties(dict(srgb=False, never_stream=True, virtual_texture_streaming=False,
        compression_no_alpha=False, compression_settings=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP,
        mip_gen_settings=u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE,
        address_x=u.TextureAddress.TA_WRAP, address_y=u.TextureAddress.TA_WRAP))
    assets.LIB.set_metadata_tag(tex, "ValeBed", survey.tag)
    return assets.save(tex)


def _surface(survey, key, path, texture):
    import unreal as u
    from . import assets
    m = assets.M

    class Finish(assets.Material):
        def __init__(self):
            self.mat, self.edit = assets.prepare(path.removeprefix(assets.ROOT), source=SOURCES[key])

    graph = Finish()
    if not graph.edit:
        return graph.mat

    def original(prop):
        pin = getattr(u.MaterialProperty, "MP_"+prop)
        node = m.get_material_property_input_node(graph.mat, pin)
        output = m.get_material_property_input_node_output_name(graph.mat, pin)
        if not node or output not in ("", "RGB"):
            raise RuntimeError(f"Unexpected {key} {prop} connection {node} {output}")
        return node

    growth = graph.code("Diatoms, mineral deposits and settled silt", FILM, 4,
        Stone=original("BASE_COLOR"), Rough=original("ROUGHNESS"),
        World=graph.node("WorldPosition"), Normal=graph.node("PixelNormalWS"),
        Survey=graph.node("Constant3Vector", constant=u.LinearColor(*survey.origin, 1.)),
        Span=graph.node("Constant", r=float(METRES)), Side=graph.node("Constant", r=float(SIDE)),
        Gauge=graph.node("CollectionParameter", collection=assets.load(CLIMATE), parameter_name="Watershed"),
        Reef=graph.node("TextureObject", texture=texture,
                        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR))
    for prop, rgb in (("BASE_COLOR", True), ("ROUGHNESS", False)):
        mask = graph.node("ComponentMask", r=rgb, g=rgb, b=rgb, a=not rgb)
        if not m.connect_material_expressions(growth, "", mask, ""):
            raise RuntimeError(f"Unable to link {prop} in {path}")
        graph.attach(prop, mask)
    assets.LIB.set_metadata_tag(graph.mat, "ValeBed", survey.tag)
    if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
        m.recompile_material(graph.mat)
    return graph.save()


def prepare(survey):
    paths = finishes(survey)
    tex = _texture(survey)
    return {key: _surface(survey, key, path, tex) for key, path in paths.items()}


def placements(t, model=presshouse.Presshouse()):
    """Kit actors with original workshop tags, including untreated controls."""
    for group, rows in (("Pack", oldspan.layout(t.ground, model.road)),
                        ("Perry", model.layout(t)[0])):
        for i, (name, p, yaw, size, state) in enumerate(rows):
            if not name.startswith("/"):
                solid = state if group == "Perry" else True
                yield f"Vale.{group}.{i:02}", name, p, yaw, size, solid


def _path(asset):
    return asset.get_path_name().split(".", 1)[0] if asset else None


def _mounted(world, t, model, survey):
    """Check all actors and protected slots before touching any overrides."""
    import unreal as u
    from common import metres
    from Hamlet.workshop import mesh_path
    expected = {tag: row for tag, *row in placements(t, model)}
    seen, changes = set(), []
    protected = Counter()
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.StaticMeshActor):
        matches = [str(tag) for tag in actor.tags if str(tag) in expected]
        if not matches:
            continue
        tag, = matches
        if tag in seen:
            raise RuntimeError(f"Duplicate drowned actor {tag}")
        seen.add(tag)
        name, pos, yaw, size, _ = expected[tag]
        comp = actor.static_mesh_component
        mesh = comp.static_mesh
        if (_path(mesh) != mesh_path(name) or (actor.get_actor_location()-metres(pos)).length() > 1.
                or abs(actor.get_actor_scale3d().x-size) > .0002
                or abs((actor.get_actor_rotation().yaw-yaw+180.) % 360.-180.) > .05):
            raise RuntimeError(f"{tag} no longer matches {name}")
        if any(abs(q-a-METRES*.5) > METRES*.5-8 for q, a in zip(pos[:2], survey.origin[:2])):
            raise ValueError(f"{tag} outside the surveyed bed")
        found = set()
        for i in range(len(mesh.get_editor_property("static_materials"))):
            base, current = _path(mesh.get_material(i)), _path(comp.get_material(i))
            key = next((k for k, src in SOURCES.items() if src == base), None)
            if name in TARGETS and key:
                if current != base and not (current or "").startswith(ROOT+"M_Mere"+key+"_"):
                    raise ValueError(f"Protecting existing override on {tag} {key} {current}")
                changes.append((comp, i, key, current))
                found.add(key)
            else:
                if base != current:
                    raise ValueError(f"Unexpected treatment on protected slot {tag} {i}")
                protected[mesh.get_material(i).get_name()] += 1
        if name in TARGETS and not found:
            raise RuntimeError(f"No original limestone or gneiss finish on {tag}")
    if seen != set(expected):
        raise RuntimeError(f"Install the full crossing and mill first. Missing {set(expected)-seen}")
    return seen, changes, protected


def _report(survey, paths, mounted):
    seen, slots, protected = mounted
    for comp, i, key, _ in slots:
        if _path(comp.get_material(i)) != paths[key]:
            raise RuntimeError(f"Unexpected submerged {key} finish on {comp.get_owner().get_name()}")
    return dict(site=survey.tag, inspected=len(seen), treated=len({c.get_path_name() for c, *_ in slots}),
                materials=paths, overrides=dict(Counter(k for _, _, k, _ in slots)),
                protected=dict(protected), atlas=ROOT+survey.texture)


def install(world, t, model=presshouse.Presshouse()):
    survey = atlas(t.ground, model.road)
    mounted = _mounted(world, t, model, survey)
    mats = prepare(survey)
    paths = {k: _path(m) for k, m in mats.items()}
    for comp, i, key, old in mounted[1]:
        if old != paths[key]:
            comp.modify()
            comp.set_material(i, mats[key])
    return _report(survey, paths, mounted)


def inspect(world, t, model=presshouse.Presshouse()):
    import unreal as u
    from . import assets
    survey = atlas(t.ground, model.road)
    paths = finishes(survey)
    mounted = _mounted(world, t, model, survey)
    for path in [*paths.values(), ROOT+survey.texture]:
        asset = assets.load(path)
        if str(assets.LIB.get_metadata_tag(asset, "ValeBed")) != survey.tag:
            raise RuntimeError(f"Stale bed on {path}")
        if isinstance(asset, u.Material) and not assets.M.has_material_usage(asset, u.MaterialUsage.MATUSAGE_NANITE):
            raise RuntimeError(f"Missing Nanite permutation for {path}")
    return _report(survey, paths, mounted)
