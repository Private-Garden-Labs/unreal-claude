"""Temporary packaged-game check. No real saves, provider calls or external network."""
import argparse
from pathlib import Path
import sys
import tempfile
import time

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from authority import Authority
from build_kernel import SAVED
from serve import Local


def check(saved, timeout):
    with tempfile.TemporaryDirectory(dir=SAVED) as temp:
        path = Path(temp) / "probe.sqlite3"
        # Pin the authority clock throughout game and shader startup.
        authority = Authority(path, clock=lambda: 1800000000)
        try:
            with Local(authority) as server, server.link(saved, probe=True):
                server.timeout = .25
                deadline = time.monotonic() + timeout
                print("Ready for -ValeLifeCheck -ValeServerCheck", flush=True)
                while time.monotonic() < deadline:
                    server.handle_request()
                    count = authority.db.execute("SELECT COUNT(*) FROM encounters").fetchone()[0]
                    if count >= 3:
                        break
                else:
                    raise SystemExit("No complete delivery arrived before the probe timeout.")
        finally:
            authority.close()

        # Reopen the real database and exercise the same sync path used by the game.
        restored = Authority(path, clock=lambda: 1800000000)
        try:
            result = restored.handle({"version": restored.kernel.version, "id": "",
                                      "world": restored.guid, "kind": "sync"})
            state = result["state"]
            if ((state["iona.met"], state["tom.met"], state["stock"], state["cargo"]) != (2, 1, 3, 0)
                    or state["iona.help"] != 1 or state["tom.help"] != 1
                    or [e[2] for e in result["events"]] != [12, 12, 13, 12, 14]):
                raise SystemExit("Reopened world has an unexpected delivery history.")
            print("Probe PASS. Reopened three meetings and the grain handover from SQLite.")
        finally:
            restored.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saved", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    check(args.saved, args.timeout)
