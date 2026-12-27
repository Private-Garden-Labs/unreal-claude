"""Separate stamp identity from the location of mutable authoring outputs."""
import re


def profile_region(region):
    name = str(region["id"])
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,40}", name):
        raise ValueError(f"Invalid region identifier {name!r}")
    return name


def asset_scope(region):
    name = profile_region(region)
    if "asset_scope" not in region:
        return name
    requested = region["asset_scope"]
    if not isinstance(requested, str):
        raise ValueError("An asset scope must be a single identifier")
    key = profile_region(dict(id=requested))
    if re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", key, re.I):
        raise ValueError(f"Invalid output directory {key!r}")
    if name != key and name.casefold() == key.casefold():
        raise ValueError("Scope must differ by more than case from its source")
    return key
