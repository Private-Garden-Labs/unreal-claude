"""Aster Vale adapters for Epic's PCG Biome Core and Sample."""


def runtime_meshes(region, *, catalog=None):
    """Resolve placed mesh packages from a reopened region for IoStore checks.

    The region lists PCG components directly. Curated landmark groups record
    assembly kinds instead. Their mesh keys come from the matching generated
    Dreams catalog, never from the full list of available Epic assemblies.
    """
    meshes = {p.partition(".")[0] for layer in region["biomes"]["meshes"].values() for p in layer}
    kinds = {group["kind"] for group in region.get("assemblies", {}).values() if group["instances"]}
    if kinds:
        if catalog is None:
            import json
            from pathlib import Path
            path = Path(__file__).resolve().parents[3] / "Saved" / "ValeBiome" / "Dreams.json"
            catalog = json.loads(path.read_text(encoding="utf-8-sig"))
        for kind in kinds:
            meshes.update(p.partition(".")[0] for p in catalog[kind]["meshes"])
    if "flight" in region:
        from .Flight.insects import MESHES
        meshes.update(MESHES[k] for k, count in region["flight"]["counts"].items() if count)
    if "shallows" in region:
        from .Botany import aquatic, submerged
        choices = {k+"_"+v: aquatic.path(k, v) for k in submerged.SPECIES for v in submerged.VARIANTS}
        meshes.update(choices[k] for k, count in region["shallows"]["counts"].items() if count)
    for group in ("canopy", "regrowth", "yard"):
        if region.get(group):
            meshes.update(region[group]["meshes"])
    return meshes
