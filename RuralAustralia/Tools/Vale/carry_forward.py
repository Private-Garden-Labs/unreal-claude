"""One-off adoption of already built, independent gameplay components.
Run before retiring the legacy map. Re-running verifies the adopted assets.
"""
import unreal as u


def adopt():
    lib = u.EditorAssetLibrary
    clips = ("Courier_Echo", "Courier_TwinBlast_Loop", "PO_Idle", "Session_Idle_TwinBlast")
    parts = ("Frame_flat", "Fork_flat", "Fork_lit", "Saddle_flat", "Saddle_lit", "Stand_flat",
             "Wheel_flat", "Cranks_flat", "Pedal_flat")
    pairs = [("People", name) for name in clips] + [("Travel", "SM_Trail"+name) for name in parts]
    for folder, name in pairs:
        src = "/Game/PostOffice/"+name
        dst = f"/Game/Vale/{folder}/{name}"
        if not lib.does_asset_exist(dst):
            asset = lib.duplicate_asset(src, dst)
            if not asset or not lib.save_loaded_asset(asset, False):
                raise RuntimeError(f"Unable to preserve {name}")
        assert u.load_asset(dst)
    u.log(f"VALE_TRAVEL {len(pairs)} motion and bicycle assets verified")


def check_input():
    keyset = u.load_asset("/Game/Input/IMC_Sandbox")
    mappings = keyset.default_key_mappings.get_editor_property("mappings")
    u.log("VALE_INPUT " + str([(m.action.get_name(), m.key.export_text()) for m in mappings]))


if __name__ == "__main__":
    adopt()
    check_input()
