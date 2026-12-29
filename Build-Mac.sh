#!/bin/bash
# Run with bash on the destination Mac. No Windows staging or publication steps.
set -euo pipefail

root="$(cd "$(dirname "$0")" && pwd -P)"
project="$root/AsterVale/AsterVale.uproject"
plugin="$root/AsterVale/Plugins/RuralExplorer"
engine="${UE_ROOT:-/Users/Shared/Epic Games/UE_5.9}/Engine"
uat="$engine/Build/BatchFiles/RunUAT.sh"
action="${1:-build}"

die() { printf '%s\n' "$*" >&2; exit 1; }
case "$action" in
    build|--check|--verify|--test) ;;
    *) die "Use bash Build-Mac.sh [--check | --verify | --test /path/to/AsterVale.app]" ;;
esac
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || die "Run this script in a native Apple Silicon terminal."
cd "$root"

smoke_test() {
    local app="$1" out="$2" mode log bin saves rights
    bin="$app/Contents/MacOS/AsterVale"
    [[ -x "$bin" ]] || die "Cannot find the game executable in $app."
    mkdir -p "$out"
    # A sandboxed app can only write inside its own container. Keep the test
    # saves there, apart from the player's, and capture the log from stdout.
    saves="$out"
    rights="$(codesign -d --entitlements - --xml "$app" 2>/dev/null || true)"
    if [[ "$rights" == *'com.apple.security.app-sandbox</key><true/>'* ]]; then
        saves="$HOME/Library/Containers/$(plutil -extract CFBundleIdentifier raw "$app/Contents/Info.plist")/Data/tmp/ValeTest-$(date +%Y%m%d-%H%M%S)-$$"
    fi
    for mode in RuralTSR RuralNoMetalFX RuralMetalFX; do
        log="$out/$mode.log"
        [[ "$saves" != "$out" ]] || mkdir -p "$out/$mode"
        (cd "$(dirname "$bin")" && "$bin" "-$mode" -unattended -nosound -ValeCheck -ValeHour=8.33 -ValeRain=0 \
            -stdout -FullStdOutLogOutput "-UserDir=$saves/$mode" \
            "-ExecCmds=t.MaxFPS,r.AntiAliasingMethod,r.ScreenPercentage") > "$log" 2>&1 ||
            die "The game exited with an error. See $log"
        grep -q 'VALE_RUN PASS' "$log" && grep -q 'VALE_CHECK Animation PASS' "$log" &&
            grep -q 'VALE_CHECK PausedCamera PASS' "$log" &&
            grep -q 'VALE_CHECK QualityHigh PASS' "$log" &&
            grep -q 'VALE_CHECK Resume PASS' "$log" && grep -q 'VALE_CHECK PickStop PASS' "$log" &&
            [[ "$(grep -c 'VALE_CHECK Gait PASS' "$log")" -eq 3 ]] &&
            ! grep -Eq 'VALE_(CHECK|GROUND) .* FAIL' "$log" ||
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
        grep -E 'LogRuralMetalFX:|t.MaxFPS =|r.ScreenPercentage =|VALE_(GAIT|RUN|GROUND)' "$log"
    done
    printf 'All three checks passed. Logs are in %s\nTest saves are in %s\n' "$out" "$saves"
}

if [[ "$action" == --test ]]; then
    [[ -d "${2:-}" ]] || die "Supply the path to the packaged .app."
    mkdir -p "$root/Builds/Mac"
    smoke_test "$(cd "$2" && pwd -P)" "$(mktemp -d "$root/Builds/Mac/Test.XXXXXX")"
    exit 0
fi

content="$root/AsterVale/Content"
map="$content/Vale/Regions/L_AsterVale.umap"
[[ -s "$map" ]] || die "Missing game content. Install Git LFS and run git submodule update --init -- AsterVale/Content (see MAC.md)."
if [[ -e "$content/.git" ]]; then
    git -C "$content" lfs version >/dev/null || die "Install Git LFS first (see MAC.md)."
    # A local migration can precede its private LFS commit. Only accept
    # packages recorded in the verified, reversible retirement archive.
    archive="$root/AsterVale/Saved/Vale/Retired"
    missing="$(git -C "$content" -c core.quotepath=false ls-files --deleted)"
    while IFS= read -r name; do
        [[ -z "$name" ]] && continue
        [[ -f "$archive/Packages.txt" && -s "$archive/Content/$name" ]] &&
            grep -Fxq -- "$name" "$archive/Packages.txt" ||
            die "Missing tracked content $name. Check git -C AsterVale/Content status."
    done <<< "$missing"
fi
# A locally edited binary can also be marked '-' by lfs ls-files. Check actual pointer headers.
while IFS= read -r -d '' asset; do
    if grep -aq '^version https://git-lfs.github.com/spec/v1' "$asset"; then
        die "Unresolved LFS pointer at $asset. Run git -C AsterVale/Content lfs pull."
    fi
done < <(find "$content" -name .git -prune -o -type f -size -1025c -print0)
for file in "$uat" "$project" "$plugin/RuralExplorer.uplugin" "$plugin/Shaders/Private/PrepareMetalFX.usf" \
    "$plugin/Source/RuralMetalFX/Private/MetalFXScaler.mm" "$plugin/Source/RuralExplorer/Private/ValeLife.cpp" \
    "$content/Vale/Travel/T_AsterSurvey.uasset" "$content/Vale/Materials/MI_AsterGround.uasset" \
    "$content/Vale/Biomes/Dreams/PA_RootBank.uasset" "$content/Vale/Uplands/SM_FellSpruce.uasset"; do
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
app="$(find "$archive" -type d -name AsterVale.app -prune -print | head -n 1)"
[[ -n "$app" && -x "$app/Contents/MacOS/AsterVale" ]] || die "No playable .app found. See $archive/Build.log"
lipo -verify_arch arm64 "$app/Contents/MacOS/AsterVale"
printf 'Packaged game at %s\n' "$app"
if [[ "$action" == --verify ]]; then smoke_test "$app" "$archive/TestSaved"; fi
