"""Check the self-contained motion and bicycle assets in Aster Vale."""
import unreal as u


def verify():
    clips = ("Courier_Echo", "Courier_TwinBlast_Loop", "PO_Idle", "Session_Idle_TwinBlast")
    parts = ("Frame_flat", "Fork_flat", "Fork_lit", "Saddle_flat", "Saddle_lit", "Stand_flat",
             "Wheel_flat", "Cranks_flat", "Pedal_flat")
    pairs = [("People", name) for name in clips] + [("Travel", "SM_Trail"+name) for name in parts]
    for folder, name in pairs:
        dst = f"/Game/Vale/{folder}/{name}"
        assert u.load_asset(dst), dst
    u.log(f"VALE_TRAVEL {len(pairs)} motion and bicycle assets verified")


def check_input():
    keyset = u.load_asset("/Game/Input/IMC_Sandbox")
    mappings = keyset.default_key_mappings.get_editor_property("mappings")
    u.log("VALE_INPUT " + str([(m.action.get_name(), m.key.export_text()) for m in mappings]))


if __name__ == "__main__":
    verify()
    check_input()
