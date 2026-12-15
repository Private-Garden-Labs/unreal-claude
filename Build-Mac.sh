#!/bin/bash
# Run with bash on the destination Mac. No Windows staging or publication steps.
set -euo pipefail

root="$(cd "$(dirname "$0")" && pwd -P)"
project="$root/RuralAustralia/RuralAustralia.uproject"
plugin="$root/RuralAustralia/Plugins/RuralExplorer"
engine="${UE_ROOT:-/Users/Shared/Epic Games/UE_5.9}/Engine"
uat="$engine/Build/BatchFiles/RunUAT.sh"
action="${1:-build}"

die() { printf '%s\n' "$*" >&2; exit 1; }
case "$action" in
    build|--check|--verify|--test) ;;
    *) die "Use bash Build-Mac.sh [--check | --verify | --test /path/to/RuralAustralia.app]" ;;
esac
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || die "Run this script in a native Apple Silicon terminal."
cd "$root"

smoke_test() {
    local app="$1" out="$2" mode log bin
    bin="$app/Contents/MacOS/RuralAustralia"
    [[ -x "$bin" ]] || die "Cannot find the game executable in $app."
    mkdir -p "$out"
    for mode in RuralTSR RuralNoMetalFX RuralMetalFX; do
        log="$out/$mode.log"
        mkdir -p "$out/$mode"
        (cd "$(dirname "$bin")" && "$bin" "-$mode" -unattended -nosound -ExplorerCheck \
            "-UserDir=$out/$mode" "-abslog=$log" "-ExecCmds=t.MaxFPS,r.AntiAliasingMethod,r.ScreenPercentage")
        grep -q 'First person 1' "$log" && grep -q 'Menu open, paused 1' "$log" &&
            grep -q 'Key one reached .*paused 0, first person 0' "$log" ||
            die "Gameplay check failed. See $log"
        grep -q 't.MaxFPS = "60' "$log" || die "Unexpected frame cap. See $log"
        grep -q 'r.AntiAliasingMethod = "4"' "$log" || die "Expected temporal super resolution. See $log"
        if [[ "$mode" == RuralMetalFX ]]; then
            grep -q 'MetalFX frame completed' "$log" || die "No confirmed MetalFX output. See $log"
            if grep -q 'Falling back to TSR' "$log"; then die "MetalFX failed. See $log"; fi
        else
            grep -q 'Selected TSR' "$log" || die "TSR was not selected. See $log"
            if grep -q 'MetalFX history ' "$log"; then die "Unexpected MetalFX pass. See $log"; fi
        fi
        grep -E 'LogRuralMetalFX:|t.MaxFPS =|r.ScreenPercentage =|Gait on |Key one reached' "$log"
    done
    printf 'All three checks passed. Logs and test saves are in %s\n' "$out"
}

if [[ "$action" == --test ]]; then
    [[ -d "${2:-}" ]] || die "Supply the path to the packaged .app."
    mkdir -p "$root/Builds/Mac"
    smoke_test "$(cd "$2" && pwd -P)" "$(mktemp -d "$root/Builds/Mac/Test.XXXXXX")"
    exit 0
fi

content="$root/RuralAustralia/Content"
map="$content/RuralAustralia/Maps/RuralAustralia_Example_01.umap"
[[ -s "$map" ]] || die "Missing game content. Install Git LFS and run git submodule update --init -- RuralAustralia/Content (see MAC.md)."
if [[ -e "$content/.git" ]]; then
    git -C "$content" lfs version >/dev/null || die "Install Git LFS first (see MAC.md)."
    missing="$(git -C "$content" ls-files --deleted)"
    [[ -z "$missing" ]] || die "Tracked game files are missing. Check git -C RuralAustralia/Content status."
fi
# A locally edited binary can also be marked '-' by lfs ls-files. Check actual pointer headers.
while IFS= read -r -d '' asset; do
    if grep -aq '^version https://git-lfs.github.com/spec/v1' "$asset"; then
        die "Unresolved LFS pointer at $asset. Run git -C RuralAustralia/Content lfs pull."
    fi
done < <(find "$content" -name .git -prune -o -type f -size -1025c -print0)
for file in "$uat" "$project" "$plugin/RuralExplorer.uplugin" "$plugin/Shaders/Private/PrepareMetalFX.usf" \
    "$plugin/Source/RuralMetalFX/Private/MetalFXScaler.mm" "$root/RuralAustralia/AgentBridge/runner.cjs"; do
    [[ -s "$file" ]] || die "Required file missing at $file. Check the extraction and UE_ROOT."
done
version="$engine/Build/Build.version"
grep -Eq '"MajorVersion"[[:space:]]*:[[:space:]]*5,' "$version" &&
    grep -Eq '"MinorVersion"[[:space:]]*:[[:space:]]*9,' "$version" || die "Use Unreal Engine 5.9."
xcodebuild -version
xcrun --sdk macosx metal --version
sdk="$(xcrun --sdk macosx --show-sdk-path)"
[[ -d "$sdk/System/Library/Frameworks/MetalFX.framework" ]] || die "MetalFX.framework is missing from the selected SDK."
printf 'Ready to build %s\n' "$project"
if [[ "$action" == --check ]]; then exit 0; fi

mkdir -p "$root/Builds/Mac"
archive="$(mktemp -d "$root/Builds/Mac/$(date +%Y%m%d-%H%M%S).XXXXXX")"
bash "$uat" BuildCookRun "-project=$project" -platform=Mac -clientarchitecture=arm64 \
    -clientconfig=Development -build -cook -stage -pak -iostore -package -archive \
    "-archivedirectory=$archive" -nodebuginfo -unattended -utf8output 2>&1 | tee "$archive/Build.log"
app="$(find "$archive" -type d -name RuralAustralia.app -prune -print | head -n 1)"
[[ -n "$app" && -x "$app/Contents/MacOS/RuralAustralia" ]] || die "No playable .app found. See $archive/Build.log"
lipo -verify_arch arm64 "$app/Contents/MacOS/RuralAustralia"
printf 'Packaged game at %s\n' "$app"
if [[ "$action" == --verify ]]; then smoke_test "$app" "$archive/TestSaved"; fi
