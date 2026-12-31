"""Loopback-only authority for an opted-in, single-player Weirfold session."""
import argparse
from collections import deque
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets
import signal
import sqlite3
import sys
import tempfile
import time

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from authority import Authority
from build_kernel import SAVED
from minds import casting, check
from providers import PROVIDERS, configured, strict_object


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # no raw request, headers or personal text in logs

    def send_json(self, status, data=None):
        body = json.dumps(data or {}, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def reject(self, status):
        # http.client may send a small body in a second TCP packet. On Windows,
        # closing over the unread packet can reset the socket before our error
        # reaches the game. Discard at most one bounded read, never parsing it.
        if self.headers.get("Content-Length", "0") != "0":
            self.connection.settimeout(.05)
            try:
                self.rfile.read1(8192)
            except OSError:
                pass
            finally:
                self.connection.settimeout(2)
        return self.send_json(status)

    def do_POST(self):
        srv = self.server
        headers = self.headers
        if self.path != "/v1/vale":
            return self.reject(404)
        if (headers.get_all("Host") != [f"127.0.0.1:{srv.server_port}"] or "Origin" in headers or
                len(headers.get_all("Authorization", [])) != 1 or not secrets.compare_digest(
                    headers["Authorization"].encode("latin1"), b"Bearer " + srv.token.encode())):
            return self.reject(403)
        if not srv.allow():
            return self.reject(429)
        if (headers.get_content_type() != "application/json" or "Transfer-Encoding" in headers or
                len(headers.get_all("Content-Length", [])) != 1 or
                not headers["Content-Length"].isascii() or not headers["Content-Length"].isdigit()):
            return self.reject(400)
        size = headers["Content-Length"]
        if len(size) > 4 or int(size) > 4096:
            return self.reject(413)
        try:
            raw = self.rfile.read(int(size))
            if len(raw) != int(size):
                raise ValueError("Incomplete request")
            result = srv.authority.handle(strict_object(raw.decode("utf-8")))
        except (ValueError, RecursionError):
            return self.send_json(400)
        except (OSError, sqlite3.Error):
            return self.send_json(503)
        self.send_json(200, result)


class Local(HTTPServer):
    allow_reuse_address = False

    def __init__(self, authority):
        self.authority = authority
        self.token = secrets.token_hex(32)
        self.recent = deque()
        super().__init__(("127.0.0.1", 0), Handler)

    def get_request(self):
        conn, address = super().get_request()
        conn.settimeout(2)
        return conn, address

    def allow(self):
        now = time.monotonic()
        while self.recent and now - self.recent[0] > 5:
            self.recent.popleft()
        if len(self.recent) >= 48:
            return False
        self.recent.append(now)
        return True

    def capabilities(self):
        """A preset link never authorizes typed words, even with -ValeAI."""
        enabled = bool(self.authority.reasoner and self.authority.budget > 0)
        flags = {"reasoning": enabled, "intent": True}
        if enabled:
            provider = self.authority.reasoner.provider
            if getattr(provider, "preset", False):
                flags["preset"] = True
                if provider.name == "miller":
                    flags["miller"] = True
            if provider.name == "minds":
                flags.update(minds=True, voices=provider.voices())
        return flags

    @contextmanager
    def link(self, saved, probe=False):
        """One short-lived local permission. Never distribute a live Saved directory."""
        saved.mkdir(parents=True, exist_ok=True)
        target = saved / ("ValeProbe.link" if probe else "Vale.link")
        if target.exists():
            previous = strict_object(target.read_text(encoding="utf-8"))
            if previous.get("world") != self.authority.guid:
                raise ValueError("A different world is using this Saved directory.")
        # Tell the local UI when it may offer a typed question. The game must
        # also opt in. This grants no extra HTTP permissions or budget.
        flags = {"reasoning": False, "intent": True} if probe else self.capabilities()
        session = json.dumps({"version": self.authority.kernel.version, "world": self.authority.guid,
                              "port": self.server_port, "token": self.token, "probe": probe,
                              **flags})
        with tempfile.NamedTemporaryFile(dir=saved, mode="w", delete=False, encoding="utf-8") as file:
            file.write(session)
        Path(file.name).replace(target)
        try:
            yield
        finally:
            if target.is_file() and target.read_text(encoding="utf-8") == session:
                target.unlink()


# A launcher ends the server with one of these.
SIGNALS = [getattr(signal, name) for name in ("SIGTERM", "SIGHUP") if hasattr(signal, name)]


def say(text):
    """Fixed words, names and timings only. Never what anybody said."""
    try:
        print(text, flush=True)
    except (OSError, ValueError):
        pass  # The launcher's window is gone. The village carries on.


def leave(*_):
    for name in SIGNALS:
        signal.signal(name, signal.SIG_IGN)  # Once is enough. Let the cleanup finish.
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saved", type=Path, help="Game's project Saved directory. Required to serve")
    parser.add_argument("--database", type=Path, default=SAVED / "Weirfold.sqlite3")
    parser.add_argument("--seed", type=int, help="New-world seed, must match on reuse")
    parser.add_argument("--provider", choices=PROVIDERS)
    parser.add_argument("--model", default="", help="Model ID for the selected provider")
    parser.add_argument("--claude-model", default="", help="With minds, the Claude voice's model. Default haiku")
    parser.add_argument("--codex-model", default="", help="With minds, the Codex voice's model. Default is its own")
    parser.add_argument("--budget", type=int, help="Decisions per rolling 24 hours. Default 160 for minds, else 12")
    parser.add_argument("--forget", action="store_true", help="Clear what the residents remember being told, then serve")
    parser.add_argument("--check", action="store_true", help="Report on the Claude and Codex tools, then stop")
    args = parser.parse_args()
    if args.check:
        # No model call. Versions and login status come from the tools themselves.
        sys.exit(0 if check(say) else 1)
    if not args.saved:
        parser.error("Choose the game's Saved directory with --saved.")
    minded = args.provider == "minds"
    if args.budget is None:
        args.budget = 160 if minded else 12
    if args.provider == "miller" and args.model:
        parser.error("The local miller does not use a model.")
    if minded and args.model:
        parser.error("Use --claude-model and --codex-model with the minds provider.")
    if not minded and (args.claude_model or args.codex_model):
        parser.error("--claude-model and --codex-model need --provider minds.")
    if args.provider not in ("miller", "minds") and bool(args.provider) != bool(args.model):
        parser.error("Choose --provider and --model together.")
    if args.provider == "codex" and args.model != "default":
        parser.error("Use --model default with your local Codex CLI.")
    if not 0 <= args.budget <= 300:
        parser.error("--budget must be in [0, 300].")
    options = dict(claude_model=args.claude_model, codex_model=args.codex_model, notice=say) if minded else {}
    try:
        provider = configured(args.provider, args.model, **options)
    except ValueError as problem:
        parser.error(str(problem))
    args.database.parent.mkdir(parents=True, exist_ok=True)
    # Leave by the same door as Ctrl+C, so the link goes with the server and
    # no command line tool is left running.
    for name in SIGNALS:
        if signal.getsignal(name) != signal.SIG_IGN:  # nohup means it
            signal.signal(name, leave)
    authority = Authority(args.database, provider, args.budget, seed=args.seed)
    try:
        if args.forget:
            authority.forget()
            say("The residents have forgotten their conversations.")
        with Local(authority) as server, server.link(args.saved):
            say("Weirfold authority is ready. Start the game with -ValeServer.")
            if provider and minded:
                for line in casting(provider):
                    say(line)
                say(f"Add -ValeAI to hear them. Up to {args.budget} replies in 24 hours and {authority.pace} a minute.")
                say(f"What you type to a resident is sent to {' and '.join(provider.clients)} under your own login.")
                say("Residents remember it in this computer's village database. Clear that with --forget.")
            elif provider:
                say(f"{provider.name} is enabled for greetings with -ValeAI. Budget {args.budget} attempts per day.")
            say("Press Ctrl+C to stop.")
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        authority.close()


if __name__ == "__main__":
    main()
