"""Adapt Epic's actual directional caustic light function, leaving Water read-only.

Run via -run=pythonscript. -ValeWaterRead verifies all stored links and values
in a fresh editor. The material contains no instance-specific position or sun.
The runtime catchment supplies the submerged viewer's true water level, river
grade and refracted incident direction. The dry view detaches the function.
"""

from pathlib import Path
import sys
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import assets, water_shaders as shader
from Water.spill_materials import _link

SOURCE = "/Water/Caustics/Materials/LightFunctions/M_Caustics_LightFunction_SubUV"
ATLAS = "/Water/Textures/Caustics/Caustics_Animated_01_HDR"
NAME = "Swim/M_CurrentLight"
PARAMS = {"Incident": (0., 0., -1.), "Anchor": (0., 0., 0.), "Grade": (0., 0., 0.)}
DEFAULTS = {"Caustics Scale": 880., "Caustics Playback FPS": 17., "Fade Length": 58.}
M = u.MaterialEditingLibrary


def _expressions(material, kind):
    cls = getattr(u, "MaterialExpression" + kind)
    return [n for n in M.get_material_expressions(material) if isinstance(n, cls)]


def _only(items, name):
    if len(items) != 1:
        raise RuntimeError(f"Expected one {name} in the Water light function, found {len(items)}")
    return items[0]


def _inputs(mat, node):
    return M.get_inputs_for_material_expression(mat, node)


class CurrentLight(assets.Material):
    def __init__(self, refresh=False):
        self.mat, self.edit = assets.prepare(NAME, refresh, source=SOURCE)
        if self.edit:
            self.author()

    def author(self):
        mat = self.mat
        if mat.get_editor_property("material_domain") != u.MaterialDomain.MD_LIGHT_FUNCTION:
            raise RuntimeError(f"Unexpected material domain on {mat}")
        texture = assets.load(ATLAS)
        if (texture.blueprint_get_size_x(), texture.blueprint_get_size_y()) != (4096, 2048):
            raise RuntimeError("The Water animated caustic atlas layout changed")
        # Remove only our additions. Retain the source graph including its
        # projection, SubUV lookup, TimeWithSpeedVariable and depth fade.
        for node in list(M.get_material_expressions(mat)):
            if (isinstance(node, (u.MaterialExpressionCustom, u.MaterialExpressionTextureObject))
                    or isinstance(node, u.MaterialExpressionVectorParameter)
                    and str(node.get_editor_property("parameter_name")) in PARAMS):
                M.delete_material_expression(mat, node)
        scalars = {str(n.get_editor_property("parameter_name")): n
                   for n in _expressions(mat, "ScalarParameter")}
        for name, value in DEFAULTS.items():
            scalars[name].set_editor_property("default_value", value)
        frames = [n for n in _expressions(mat, "VectorParameter")
                  if str(n.get_editor_property("parameter_name")) == "SubUVFrames"]
        if len(frames) != 2:
            raise RuntimeError("Unexpected SubUVFrames graph")
        # The stock light function defaults to black and 8 x 8. Its sibling
        # WaterCaustics_SubUVAnimation uses these 32 tiles of 512 x 512.
        for n in frames:
            n.set_editor_property("default_value", u.LinearColor(8., 4., 0., 0.))

        sun, anchor, grade = (self.node("VectorParameter", parameter_name=k,
                              default_value=u.LinearColor(*v, 1.)) for k, v in PARAMS.items())
        norm = _only(_expressions(mat, "Normalize"), "sun direction")
        _link(sun, norm, "VectorInput")
        world = _expressions(mat, "WorldPosition")[0]
        depth = _only([n for n in _expressions(mat, "Subtract")
                       if isinstance(_inputs(mat, n)[1], u.MaterialExpressionComponentMask)], "depth")
        level = self.code("River tangent plane", shader.LEVEL, Anchor=anchor, Grade=grade,
                          Pos=world, Bias=scalars["Water Level"])
        _link(level, depth, "A")

        sample = _only(_expressions(mat, "TextureSampleParameter2D"), "current frame")
        sampler = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        sample.set_editor_properties({"texture": texture, "sampler_type": sampler, "const_mip_value": 0,
                                     "mip_value_mode": u.TextureMipValueMode.TMVM_MIP_LEVEL})
        next_tile = self.node("TextureObject", texture=texture, sampler_type=sampler)
        index = _only(_expressions(mat, "Fmod"), "atlas clock")
        atlas_uv = _inputs(mat, sample)[0]
        projection = self.code("Animated refracted sunlight", shader.CAUSTICS, Anchor=anchor,
                               Grade=grade, Pos=world, Depth=depth, Current=sample, UV=atlas_uv,
                               Atlas=next_tile, Frame=index, Layout=frames[0])
        entry = _only(_expressions(mat, "LinearInterpolate"), "subsurface fade")
        _link(projection, entry, "B")


def verify(mat):
    if mat.get_editor_property("material_domain") != u.MaterialDomain.MD_LIGHT_FUNCTION:
        raise RuntimeError("Expected a directional light function")
    if _only(_expressions(mat, "TextureSampleParameter2D"), "texture").get_editor_property("texture") != assets.load(ATLAS):
        raise RuntimeError("The animated atlas is no longer bound")
    for n in _expressions(mat, "VectorParameter"):
        name = str(n.get_editor_property("parameter_name"))
        value = n.get_editor_property("default_value")
        if name == "SubUVFrames" and (value.r, value.g) != (8., 4.):
            raise RuntimeError("SubUVFrames is inconsistent with the Water atlas")
    start = _only(_expressions(mat, "LinearInterpolate"), "fade")
    visited = set()
    queue = [start]
    while queue:
        node = queue.pop()
        if not node or node in visited:
            continue
        visited.add(node)
        queue.extend(_inputs(mat, node))
    vectors = {str(n.get_editor_property("parameter_name")) for n in visited
               if isinstance(n, u.MaterialExpressionVectorParameter)}
    blocks = {n.get_editor_property("code").strip() for n in visited
              if isinstance(n, u.MaterialExpressionCustom)}
    if vectors != set(PARAMS) | {"SubUVFrames"} or blocks != {shader.LEVEL.strip(), shader.CAUSTICS.strip()}:
        raise RuntimeError("Stale or disconnected light function controls")
    if sum(isinstance(n, u.MaterialExpressionMaterialFunctionCall) for n in visited) != 2:
        raise RuntimeError("Expected both native atlas and animation functions")
    u.log(f"VALE_WATER {mat.get_path_name()} verified {len(visited)} linked nodes and 32 animated HDR frames")


def main():
    read = "-valewaterread" in u.SystemLibrary.get_command_line().lower().split()
    if read:
        mat = assets.load(assets.ROOT + NAME)
    else:
        graph = CurrentLight(refresh=True)
        verify(graph.mat)
        mat = graph.save()
    verify(mat)


if __name__ == "__main__":
    main()
