#!/bin/bash
# Play Aster Vale with residents who think through your own Claude and Codex
# command line tools. Add --offline for the ordinary game without them.
set -euo pipefail

root="$(cd "$(dirname "$0")" && pwd -P)"
life="$root/AsterVale/Tools/Vale/Life"
app="" offline=0 check=0 server=0 link="" game=()
serve=()

die() { printf '%s\n' "$*" >&2; exit 1; }
usage() {
    cat <<'TEXT'
Use bash Play-Mac.sh [options] [/path/to/AsterVale.app]

  --offline            Play without the command line tools
  --check              Show which tools are ready, then stop. No model is called
  --budget N           Replies allowed in 24 hours, 0 to 300 (default 160)
  --claude-model NAME  Model for the Claude voices (default haiku)
  --codex-model NAME   Model for the Codex voices (default is the tool's own)
  --forget             Clear what the residents remember of past conversations
  -- ARGS              Pass anything after this to the game
TEXT
}
while (($#)); do
    case "$1" in
        --offline) offline=1 ;;
        --check) check=1 ;;
        --forget) serve+=(--forget) ;;
        --budget|--claude-model|--codex-model)
            [[ -n "${2:-}" ]] || die "$1 needs a value."
            serve+=("$1" "$2"); shift ;;
        -h|--help) usage; exit 0 ;;
        --) shift; game=("$@"); break ;;
        -*) usage >&2; exit 2 ;;
        *) app="$1" ;;
    esac
    shift
done
[[ "$(uname -s)" == Darwin ]] || die "This script is for macOS. Use Play-Minds.ps1 on Windows."
python="$(command -v python3)" || die "Install the Xcode command line tools for python3."

if ((check)); then
    exec "$python" -B "$life/serve.py" --provider minds --check
fi
if [[ -z "$app" ]]; then
    # The newest finished package. An interrupted build has no Info.plist.
    while IFS= read -r plist; do app="${plist%/Contents/Info.plist}"; break
    done < <(ls -t "$root"/Builds/Mac/*/*/AsterVale.app/Contents/Info.plist \
                   "$root"/Builds/Mac/*/AsterVale.app/Contents/Info.plist 2>/dev/null)
fi
[[ -n "$app" && -x "$app/Contents/MacOS/AsterVale" ]] ||
    die "No packaged game found. Run bash Build-Mac.sh first, or pass the path to AsterVale.app."
app="$(cd "$app" && pwd -P)"
if ((offline)); then exec open -n "$app" --args ${game[@]+"${game[@]}"}; fi

# A sandboxed game reads and writes inside its own container.
saved="$HOME/Library/Application Support/Epic/AsterVale/Saved"
rights="$(codesign -d --entitlements - --xml "$app" 2>/dev/null || true)"
if [[ "$rights" == *'com.apple.security.app-sandbox</key><true/>'* ]]; then
    saved="$HOME/Library/Containers/$(plutil -extract CFBundleIdentifier raw "$app/Contents/Info.plist")/Data/Library/Application Support/Epic/AsterVale/Saved"
fi
# A test keeps its link, world and memories away from the player's.
if [[ -n "${VALE_SAVED:-}" ]]; then saved="$VALE_SAVED"; serve+=(--database "$saved/Weirfold.sqlite3"); fi
"$python" -B "$life/build_kernel.py" >/dev/null || die "Could not build the shared village model."

link="$saved/Vale.link"
if [[ -f "$link" ]]; then
    port="$("$python" -c 'import json,sys; print(int(json.load(open(sys.argv[1]))["port"]))' "$link" 2>/dev/null || true)"
    if [[ -n "$port" ]] && nc -z 127.0.0.1 "$port" 2>/dev/null; then
        die "The village is already running in another window. Close it first."
    fi
fi
# Stop only the server started here. It removes its own link on the way out.
finish() {
    trap - EXIT INT TERM
    if ((server)); then kill -TERM "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; fi
}
trap finish EXIT
trap 'exit 130' INT TERM
# Every start writes a new session token. File times are too coarse to compare.
before="$(cat "$link" 2>/dev/null || true)"
fresh() { [[ -f "$link" && "$(cat "$link" 2>/dev/null)" != "$before" ]]; }
"$python" -B "$life/serve.py" --provider minds --saved "$saved" ${serve[@]+"${serve[@]}"} &
server=$!
for ((i=0; i<150; ++i)); do
    fresh && break
    kill -0 "$server" 2>/dev/null || die "The village server stopped before the game could join it."
    sleep .2
done
fresh || die "The village server did not start in time."
open -n -W "$app" --args -ValeServer -ValeAI ${game[@]+"${game[@]}"}
