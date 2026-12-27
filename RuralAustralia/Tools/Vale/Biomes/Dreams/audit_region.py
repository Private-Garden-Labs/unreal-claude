"""Cross-check region readback against its bake, palette and Electric Dreams catalog.

Run under ordinary Python after the authoring commandlet has saved and reopened
the level. This reads reports and package locations, never the level binary.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys


PROJECT = Path(__file__).resolve().parents[4]
SAVED = PROJECT / "Saved" / "ValeBiome"


def audit(bake, reopened, catalog, palette):
    """Count assets and instances once, avoiding ambiguous assembly attributions."""
    actual = reopened["biomes"]
    assert bake["seed"] == reopened["seed"]
    for field in ("tiles", "layers", "instances"):
        assert actual[field] == bake[field], f"Stale {field} in the region readback"
    assert not actual["live_pcg_components"], "Expected static output components"
    assert sum(actual["layers"].values()) == actual["instances"]
    assert sum(tile["instances"] for tile in actual["tiles"].values()) == actual["instances"]
    direct = set()
    inherited = defaultdict(set)
    by_asset = {spec["asset"]: kind for kind, spec in catalog.items()}
    for layer, entries in palette.items():
        for entry in entries:
            if "mesh" in entry:
                direct.add((layer, entry["mesh"].split(".")[0]))
                continue
            name = by_asset[entry["assembly"]]
            recipe = catalog[name]
            assert recipe["layer"] == layer
            for mesh in recipe["meshes"]:
                inherited[layer, mesh.split(".")[0]].add(name)

    summary, keys = {}, set()
    signatures = Counter()
    for layer, entries in actual["meshes"].items():
        count = components = hierarchical = blockers = 0
        for mesh, row in entries.items():
            assert row["components"] > 0
            assert row["instances"] >= row["components"]
            assert all(0 <= start < end for start, end in row["cull_cm"]), mesh
            assert 0 <= row["collision_enabled"] <= row["instances"]
            assert 0 <= row["hierarchical"] <= row["components"]
            keys.add(mesh)
            components += row["components"]
            hierarchical += row["hierarchical"]
            count += row["instances"]
            blockers += row["collision_enabled"]
            if (layer, mesh) not in direct:
                recipes = inherited[layer, mesh]
                assert recipes, f"Unknown {layer} mesh {mesh}"
                if len(recipes) == 1:
                    [source] = recipes
                    signatures[source] += row["instances"]
        assert count == actual["layers"][layer]
        summary[layer] = dict(meshes=len(entries), instances=count, components=components,
                              hierarchical=hierarchical, collision_enabled=blockers)

    placed, totals = Counter(), Counter()
    for owner, instance in reopened["assemblies"].items():
        name = instance["kind"]
        source = catalog[name]
        assert not source["layer"]
        trim = int("trimmed_source" in instance)
        if trim:
            from Biomes.Dreams import ivy
            assert name == "RootBank" and owner in ivy.OBSERVED and instance["trimmed_source"] == ivy.SOURCE
        assert instance["instances"] == source["instances"]-trim == sum(instance["layers"].values())
        placed[name] += 1
        totals[name] += instance["instances"]
        keys.update(mesh.split(".")[0] for mesh in source["meshes"])
    landmarks = {name: dict(placements=placed[name], instances=totals[name]) for name in sorted(placed)}
    stems = bake.get("windthrow") or {}
    if stems.get("shelves"):
        timber = actual["meshes"].get("fallen", {})
        assert len(stems["segments"]) == timber[stems["mesh"]]["instances"]
        observed = sum(row["instances"] for path, row in timber.items() if "/SM_Vale_Bracket_" in path)
        assert observed == stems["shelves"]["attached"]
    verges = bake.get("updated_verges")
    if verges:
        selected = sum(bake["tiles"][tile]["layers"].get("verge", 0) for tile in bake["updated"]
                       if tile in bake["tiles"])
        assert verges["track"] + verges["headland"] + verges.get("bank", 0) == selected
        assert 0 <= verges["below_grass_radius"] <= selected
        assert selected == 0 or verges["minimum_leaf_clearance_m"] > 0.
    report = dict(level=reopened["level"], seed=reopened["seed"], layers=summary,
                  biome_instances=actual["instances"], manual_instances=sum(totals.values()),
                  distinct_meshes=len(keys), static_tiles=len(actual["tiles"]),
                  live_pcg_components=actual["live_pcg_components"],
                  exclusive_instances=dict(sorted(signatures.items())), landmarks=landmarks,
                  trunks=len(stems.get("segments", [])), shelves=stems.get("shelves"),
                  affected_habitat_samples=stems.get("affected_texels", 0),
                  updated_verges=verges, updated_tiles=bake["updated"])
    return report, keys


def matching_support(region, snapshots, scope):
    """Keep earlier support reports out of a newer regional readback."""
    from Biomes import support
    if snapshots.get("asset_scope") != scope or snapshots.get("tiles") != region["biomes"]["tiles"]:
        return False
    try:
        source, data, _ = support.load(SAVED / (scope+"Support.json"))
        if source["sha256"] != snapshots["sha256"] or source["tiles"] != snapshots["tiles"]:
            return False
        support.verify_tiles(source, data)
        support.verify_assemblies(source, data, region["assemblies"])
    except (ValueError, KeyError, OSError) as exc:
        print(f"Support inventory unavailable: {exc}")
        return False
    if region.get("canopy"):
        from Biomes.Seasons import foliage
        for key, value in foliage.expected(source).items():
            assert region["canopy"][key] == value, f"Seasonal canopy coverage mismatch in {key}"
    return True


def main():
    sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
    from Biomes import runtime_meshes
    from Biomes.Botany import plants, plumes, shoulders, yard
    import basin
    import outcrops

    def read(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))

    region = read(PROJECT / "Saved" / "Vale" / "Region.json")
    bake = read(SAVED / (basin.REGION+".json"))
    catalog = read(SAVED / "Dreams.json")
    palette = outcrops.ecosystem()
    reeds = region["biomes"]["meshes"].get("reed", {})
    feather = {plumes.path(v) for v in plumes.VARIANTS}.intersection(reeds)
    if feather:
        assert not {plants.path("Reed", v) for v in plumes.VARIANTS}.intersection(reeds), (
            "The main region contains two reed profiles. Rebuild all PCG tiles when changing species.")
        palette = plumes.palette(palette)
    if bake.get("hills"):
        from Biomes import hillside
        palette.update(hillside.palette())
    if bake.get("moor"):
        from Biomes import moor
        palette.update(moor.palette())
    if bake.get("pasture"):
        from Biomes.Botany import sward
        palette.update(sward.palette(bake["pasture"] == "frayed"))
    elif "verge" in bake["layers"]:
        from Biomes.Botany import plants
        palette.setdefault("verge", plants.roadside())
    report, meshes = audit(bake, region, catalog, palette)
    runtime = runtime_meshes(region, catalog=catalog)
    assert meshes <= runtime, sorted(meshes-runtime)
    report["distinct_runtime_meshes"] = len(runtime)
    if region.get("canopy"):
        report["canopy"] = region["canopy"]
    if region.get("regrowth"):
        report["regrowth"] = region["regrowth"]
    for label,margin in (("yard",yard),("shoulders",shoulders)):
        if region.get(label):
            groups = region[label]
            assert set(groups["meshes"]) == {margin.MESHES[k.rsplit(".", 1)[-1]] for k in groups["counts"]}
            assert groups["instances"] == sum(groups["counts"].values())
            report[label] = groups
    if feather:
        assert all(not reeds[k]["collision_enabled"] for k in feather)
        report["feather_reeds"] = {k: reeds[k]["instances"] for k in sorted(feather)}
    # Only game packages should have reached this region's persisted placements.
    for path in runtime:
        assert path.startswith("/Game/"), path
        package = PROJECT / "Content" / (path.removeprefix("/Game/")+".uasset")
        assert package.is_file() and package.stat().st_size, package
    screening = SAVED / (basin.REGION+"SupportAudit.json")
    if screening.exists():
        snapshots = read(screening)
        if matching_support(region, snapshots, basin.REGION):
            report["support"] = dict(file=screening.name, sha256=snapshots["sha256"],
                                     verified_assemblies=len(region["assemblies"]),
                                     groups=snapshots["groups"], notes=snapshots["notes"],
                                     registered_mounts=snapshots.get("registered_mounts"),
                                     reviews={k: snapshots[k]["count"] for k in (
                                         "floating_candidates", "possible_mesh_support", "overhangs",
                                         "protected_pivots", "underwater_roots",
                                         "similar_neighbours", "close_trunks", "orphaned_climbers",
                                         "outside_grid", "river_ledges", "overwater_trunks") if k in snapshots})
            for kind in ("Plants", "Stone", "Replay"):
                check = SAVED / (basin.REGION+"Contacts"+kind+".json")
                if check.exists():
                    hits = read(check)
                    pairs = [(PROJECT / "Content" / (k.removeprefix("/Game/")+".uasset"), v)
                             for k, v in hits["versions"].items()]
                    if hits["sha256"] == snapshots["sha256"] and all(
                            file.is_file() and file.stat().st_mtime_ns == modified for file, modified in pairs):
                        if kind == "Replay":
                            report["support"]["contact_replay"] = dict(
                                file=check.name, prior_sha256=hits["prior_sha256"], listed=hits["listed"],
                                unchanged_pairs=len(hits["links"]), supported=hits["supported"],
                                unresolved=len(hits["unresolved"]))
                            continue
                        report["support"].setdefault("contact_passes", {})[kind] = dict(
                            file=check.name, tested=hits["tested"], selected=hits["selected"], isolated=hits["isolated"])
            inventory = SAVED / (basin.REGION+"Cover.json")
            if inventory.exists():
                plants = read(inventory)
                if plants["sha256"] == snapshots["sha256"]:
                    report["ground_cover"] = dict(file=inventory.name, nearest_tip_m=plants["nearest_tip_m"],
                                                  crossings=plants["crossings"], verge=plants["verge"],
                                                  terrain_drift_m=plants["terrain_drift_m"])
            turf_check = SAVED / (basin.REGION+"TurfCheck.json")
            if "turf" in region and turf_check.exists():
                turf = read(turf_check)
                if turf.get("readback") and turf["sha256"] == snapshots["sha256"]:
                    assert turf["turf"] == region["turf"]
                    report["turf"] = turf
            ivy_file = SAVED / (basin.REGION+"IvyReadback.json")
            if ivy_file.exists():
                vines = read(ivy_file)
                if vines.get("readback") and vines["sha256"] == snapshots["sha256"]:
                    owners = {k for k, row in region["assemblies"].items() if row["kind"] == "RootBank"}
                    trimmed = {k for k in owners if "trimmed_source" in region["assemblies"][k]}
                    poses = vines["placements"]
                    assert set(poses) == owners and {k for k, row in poses.items() if row["trim"]} == trimmed
                    report["support"]["ivy"] = dict(file=ivy_file.name, assemblies=len(owners),
                                                    trimmed=len(trimmed), source_point=vines["source_point"],
                                                    maximum_error_mm=max((r["max_delta_mm"] for r in poses.values()),
                                                                         default=0.))
            for section, suffix in (("grazing", "Grazing"), ("hills", "Hills")):
                study = SAVED / (basin.REGION+suffix+".json")
                if study.exists():
                    rows = read(study)
                    if rows["sha256"] == snapshots["sha256"] and rows.get("readback"):
                        report[section] = dict(file=study.name,
                                               measured=rows.get("plots") or rows["readback"])
                        if section == "hills":
                            report[section]["focal_scale"] = rows.get("focal_scale", 1.)
            high = SAVED / (basin.REGION+"Moor.json")
            if bake.get("moor") and high.exists():
                study = read(high)
                if study["sha256"] == snapshots["sha256"] and study.get("readback"):
                    measured = {k: study["readback"]["counts"][k] for k in moor.NAMES}
                    assert all(region["biomes"]["layers"][k] == n for k, n in measured.items())
                    report["moor"] = dict(file=high.name, measured=measured,
                                           focal_scale=study.get("focal_scale", 1.),
                                          samples_in_range={key: row["slopes"]["measured_in_range"]
                                                            for key, row in study["cameras"].items()},
                                          estimated_triangles={key: row["measured_locations"]["estimated_triangles"]
                                                               for key, row in study["cameras"].items()})
            pasture = SAVED / (basin.REGION+"Regrowth.json")
            trail = SAVED / (basin.REGION+"ShoulderCheck.json")
            if "shoulders" in report and trail.exists():
                edge = read(trail)
                if (edge.get("readback") and edge["sha256"] == snapshots["sha256"]
                        and edge["replayed"] == report["shoulders"]):
                    assert edge["pose_sha256"] == report["shoulders"]["sha256"]
                    report["track_edges"] = {k:edge[k] for k in (
                        "instances", "species", "coverage", "measurements", "pose_sha256")}
                    report["track_edges"]["file"] = trail.name
            margins = SAVED / (basin.REGION+"YardCheck.json")
            if "yard" in report and margins.exists():
                turf = read(margins)
                if (turf.get("readback") and turf["sha256"] == snapshots["sha256"]
                        and turf["groups"] == report["yard"]):
                    assert turf["pose_sha256"] == report["yard"]["sha256"]
                    report["yard_edges"] = {k: turf[k] for k in (
                        "sites", "species", "clearance_m", "occupied_20cm_cells", "pose_sha256")}
                    report["yard_edges"]["file"] = margins.name
            if "regrowth" in report and pasture.exists():
                turf = read(pasture)
                if (turf.get("readback") and turf["sha256"] == snapshots["sha256"]
                        and turf["groups"] == report["regrowth"]):
                    report["short_herbs"] = dict(file=pasture.name, parents=turf["parents"],
                                                 pose_sha256=turf.get("pose_sha256"),
                                                 heights_cm=turf["heights_cm"],
                                                 occupied_10cm_cells=turf.get("occupied_10cm_cells", {}),
                                                 minimum_clearance_m=turf["minimum_clearance_m"])
            rocks = SAVED / (basin.REGION+"Footings.json")
            if rocks.exists():
                fitted = read(rocks)
                if fitted["sha256"] == snapshots["sha256"] and fitted["readback"]:
                    report["support"]["footings"] = dict(file=rocks.name, measured=fitted["readback"],
                                                         screened=fitted["screened"])
            ledges = SAVED / (basin.REGION+"Ledges.json")
            if ledges.exists():
                cliffs = read(ledges)
                if cliffs["sha256"] == snapshots["sha256"] and not cliffs["moves"] and "roots" in cliffs:
                    report["support"]["ledges"] = dict(
                        file=ledges.name, roots=Counter(row["status"] for row in cliffs["roots"]),
                        open_below_root=Counter(r["owner"] for r in cliffs["roots"]
                                                if r.get("continuous_to_bed") is False),
                        open_projections=Counter(row["owner"] for row in cliffs["records"]
                                                 if row["without_vertical_support"]))
        else:
            print(f"Skipped {screening.name} because the placement inventory no longer matches.")
    if "flight" in region:
        report["flight"] = region["flight"]
        details = SAVED / (basin.REGION+"Perches.json")
        if details.exists() and "support" in report:
            perches = read(details)
            if (perches["support_sha256"] == report["support"]["sha256"]
                    and perches["groups"] == region["flight"]):
                report["perches"] = dict(file=details.name, hosts=perches["hosts"],
                                         pose_sha256=perches.get("pose_sha256"),
                                         maximum_error_cm=perches["maximum_error_cm"])
    if "shallows" in region:
        report["shallows"] = region["shallows"]
        details = SAVED / (basin.REGION+"BedCheck.json")
        if details.exists() and "support" in report:
            bed = read(details)
            if bed.get("readback") and bed["support_sha256"] == report["support"]["sha256"] and (
                    bed["groups"] == region["shallows"]):
                report["submerged"] = dict(file=details.name, beds=bed["beds"], measured=bed["measured"],
                                           pose_sha256=bed.get("pose_sha256"),
                                           replayed=bed.get("replayed"), min_surface_m=bed["min_surface_m"],
                                           min_free_m=bed["min_free_m"])
    output = SAVED / (basin.REGION+"Inventory.json")
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(output)
    print(f"{report['static_tiles']} tiles, {report['biome_instances']} dispersed and "
          f"{report['manual_instances']} curated instances using {report['distinct_meshes']} meshes.")
    print("Instances whose mesh identifies one assembly in that layer", report["exclusive_instances"])


if __name__ == "__main__":
    main()

