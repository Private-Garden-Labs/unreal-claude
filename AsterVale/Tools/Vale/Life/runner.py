"""One short-lived run of a command line tool. Shared by the Claude and Codex clients.

The authority hands over a prompt on stdin and reads one bounded answer. The
tool gets no shell, an empty folder and a short list of environment variables,
so it signs in as its owner does and learns nothing about the game. What it
prints stays with the client that reads it. Everybody else sees a category.
"""
from collections import namedtuple
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
from threading import Lock, Thread, Timer

LIMIT = 65536
DEADLINE = 38
# Enough to find the owner's own login and a place for scratch files. API keys,
# CODEX_HOME and every CLAUDE_* variable stay behind on purpose.
ALLOWED = ("HOME", "USER", "LOGNAME", "TMPDIR", "LANG", "LC_ALL",
           "SYSTEMROOT", "WINDIR", "USERPROFILE", "USERNAME", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP")
CATEGORIES = ("signin", "budget", "slow", "failed")
# A usage limit often mentions the account page, so it is recognised first.
SIGNS = (
    ("budget", r"usage[ _]limit|hit your [\w -]{0,20}limit|limit reached|rate[ _]limit|too many requests|quota"
               r"|credit balance|out of [\w ]{0,20}(?:usage|credits)|(?:status|error)\D{0,12}(?:402|429)\b"),
    ("signin", r"not logged in|/login\b|log ?in again|sign(?:ed)? ?in|unauthori[sz]ed|authenticat|invalid api key"
               r"|(?:oauth|access|refresh) token|(?:status|error)\D{0,12}401\b"),
    ("slow", r"timed? ?out|deadline"),
)
Finished = namedtuple("Finished", "code out err")


class CliFailure(ValueError):
    """Carries a fixed word. Never attach a tool's own message to it."""
    def __init__(self, category, message=""):
        super().__init__(message or category)
        self.category = category


def categorise(text):
    """Match fixed patterns and return a fixed word. The text goes no further."""
    if type(text) is bytes:
        text = text.decode("utf-8", "replace")
    return next((word for word, sign in SIGNS if re.search(sign, text, re.I)), "failed")


def environment():
    env = {key: os.environ[key] for key in ALLOWED if key in os.environ}
    env["PATH"] = str(Path(env["SYSTEMROOT"]) / "System32") if os.name == "nt" else os.defpath
    return env


def native(path):
    """An absolute path to a program. Installers use links, so judge the target."""
    try:
        path = Path(path)
        target = path.resolve(strict=True)
        if not path.is_absolute() or not target.is_file() or not os.access(target, os.X_OK):
            return False
    except (OSError, RuntimeError, ValueError):
        return False
    # Wrappers would go through cmd.exe or PowerShell, and a share is not local.
    return os.name != "nt" or (path.suffix.lower() == target.suffix.lower() == ".exe" and
                               not str(target).startswith("\\\\"))


def folders(name):
    home = Path.home()
    if os.name != "nt":
        return [home / ".local/bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
    places = [home / ".local/bin"]
    if os.environ.get("LOCALAPPDATA"):
        local = Path(os.environ["LOCALAPPDATA"])
        places += [local / "Programs" / name, local / "Programs/OpenAI/Codex/bin", local / "Microsoft/WinGet/Links"]
    return places


def scripted(path):
    """A script's interpreter is rarely on the short PATH, so look for the real program."""
    try:
        with open(path, "rb") as file:
            return file.read(2) == b"#!"
    except OSError:
        return True


def locate(name, variable):
    """The operator's choice first, then the usual install folders, then PATH."""
    chosen = os.environ.get(variable, "").strip()
    if chosen:
        return Path(chosen) if native(chosen) else None
    file = name + (".exe" if os.name == "nt" else "")
    places = [folder / file for folder in folders(name)]
    listed = shutil.which(file)
    if listed:
        places.append(Path(listed))
    return next((path for path in places if native(path) and not scripted(path)), None)


def end(worker):
    # A helper started by the tool can hold the same pipes open, so end them all.
    if os.name != "nt":
        try:
            os.killpg(worker.pid, signal.SIGKILL)
        except OSError:
            pass
    worker.kill()


class Runner:
    """Any number of threads may call this. stop() ends every run and refuses more."""
    def __init__(self):
        self.lock = Lock()
        self.active = set()
        self.stopped = False

    def stop(self):
        with self.lock:
            self.stopped = True
            for worker in self.active:
                end(worker)

    def __call__(self, command, prompt="", deadline=DEADLINE, files=None):
        """command receives the scratch folder that holds files and returns the arguments."""
        with tempfile.TemporaryDirectory(prefix="weirfold-") as scratch:
            work = Path(scratch) / "empty"
            work.mkdir()
            for name, text in (files or {}).items():
                (Path(scratch) / name).write_text(text, encoding="utf-8")
            argv = [str(part) for part in command(Path(scratch))]
            if not native(argv[0]):
                raise CliFailure("failed", "The program has moved")
            try:
                return self.launch(argv, prompt.encode("utf-8"), deadline, work)
            except OSError:
                raise CliFailure("failed", "The program did not start") from None

    def launch(self, argv, prompt, deadline, work):
        with subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              env=environment(), cwd=work, shell=False, start_new_session=os.name != "nt",
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as worker:
            late, notes = [], [b""]

            def expire():
                late.append(True)
                end(worker)

            def listen():
                # Keep the tail for a category and never let a full pipe stall the run.
                while len(chunk := worker.stderr.read(4096)):
                    notes[0] = (notes[0] + chunk)[-8192:]

            with self.lock:
                self.active.add(worker)
                stopped = self.stopped
            timer, listener = Timer(deadline, expire), Thread(target=listen, daemon=True)
            timer.start()
            listener.start()
            try:
                if stopped:
                    raise CliFailure("failed", "Closing")
                try:
                    worker.stdin.write(prompt)
                    worker.stdin.close()
                except OSError:
                    pass  # It left without reading. Its answer says why.
                out = worker.stdout.read(LIMIT + 1)
                if len(out) > LIMIT:
                    raise CliFailure("failed", "Excessive output")
                code = worker.wait()
                listener.join(1)
                if listener.is_alive():
                    end(worker)  # Something it started still holds the pipe.
                if late:
                    raise CliFailure("slow")
                return Finished(code, out, notes[0])
            finally:
                timer.cancel()
                with self.lock:
                    self.active.discard(worker)
                if worker.poll() is None:
                    end(worker)
                timer.join()


def ask(runner, binary, *arguments):
    """A local question about the tool itself, such as its version. Never a model call."""
    try:
        return runner(lambda scratch: [binary, *arguments], deadline=20)
    except CliFailure:
        return None


def version(runner, binary):
    answer = ask(runner, binary, "--version")
    found = re.search(rb"\d+\.\d+\.\d+", answer.out) if answer and answer.code == 0 else None
    return found.group().decode() if found else None
