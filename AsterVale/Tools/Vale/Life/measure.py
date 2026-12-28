"""Repeatable local measurements. Does not launch the game or an AI provider."""
import http.client
import json
from math import ceil
from pathlib import Path
import statistics
import sys
import tempfile
import threading
import time

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from authority import Authority
from build_kernel import SAVED
from model import AWAY_LIMIT, Kernel
from serve import Local


def sample(count, fn):
    results = []
    for _ in range(count):
        start = time.perf_counter_ns()
        fn()
        results.append((time.perf_counter_ns() - start) / 1e6)
    return {"runs": count, "median_ms": round(statistics.median(results), 4),
            "p95_ms": round(sorted(results)[ceil(count * .95) - 1], 4)}


def benchmark():
    k = Kernel()
    report = {}
    report["one_day_native_with_python"] = sample(300, lambda: k.apply(k.defaults.copy(), 3120))
    report["14_real_days_native_with_python"] = sample(30, lambda: k.apply(k.defaults.copy(), AWAY_LIMIT))
    report["14_real_days_events"] = len(k.apply(k.defaults.copy(), AWAY_LIMIT)[1])
    with tempfile.TemporaryDirectory(dir=SAVED) as temp:
        now = 1800000000
        db = Authority(Path(temp) / "bench.sqlite3", clock=lambda: now)
        cmd = {"kind": "sync", "version": k.version, "id": "", "world": db.guid}
        try:
            def transaction():
                nonlocal now
                now += 10
                db.handle(cmd)

            report["sqlite_10s_sync"] = sample(200, transaction)
            with Local(db) as api:
                def request():
                    nonlocal now
                    now += 10
                    client = http.client.HTTPConnection("127.0.0.1", api.server_port, timeout=2)
                    try:
                        client.request("POST", "/v1/vale", json.dumps(cmd), {
                            "Authorization": "Bearer " + api.token, "Content-Type": "application/json"})
                        response = client.getresponse()
                        body = response.read()
                        if response.status != 200 or json.loads(body)["world"] != db.guid:
                            raise RuntimeError("Unexpected synchronization response")
                        report["snapshot_bytes"] = len(body)
                    finally:
                        client.close()

                thread = threading.Thread(target=api.serve_forever, args=(.03,), daemon=True)
                thread.start()
                try:
                    request()
                    report["loopback_10s_sync_including_sqlite"] = sample(40, request)
                finally:
                    api.shutdown()
                    thread.join(2)
        finally:
            db.close()
    return report


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
