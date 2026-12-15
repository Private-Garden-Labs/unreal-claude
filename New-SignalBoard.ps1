# Recreate the isolated sample in a new checkout. Never replace a player's project.
$ErrorActionPreference = 'Stop'
$root = Join-Path $PSScriptRoot 'Projects/SignalBoard'
if (Test-Path -LiteralPath $root) { throw "SignalBoard already exists at $root" }
New-Item -ItemType Directory -Path $root | Out-Null
@'
# Signal Board

Small standalone project for testing coding agents. Each provider owns a JavaScript module that exports a status string. Run `node check.cjs` after the agents finish.
'@ | Set-Content -LiteralPath "$root/README.md" -Encoding ASCII
@'
const assert = require("node:assert/strict");
for (const provider of ["claude", "codex", "opencode"]) {
  assert.equal(require("./" + provider + ".cjs"), provider + " online");
  console.log(provider + " online");
}
'@ | Set-Content -LiteralPath "$root/check.cjs" -Encoding ASCII
git -C $root init -b main
if ($LASTEXITCODE) { throw 'Could not initialize SignalBoard' }
git -C $root add README.md check.cjs
if ($LASTEXITCODE) { throw 'Could not stage SignalBoard' }
git -C $root -c user.name=Codex -c user.email=codex@localhost commit -m "Start a minimal offline status board"
if ($LASTEXITCODE) { throw 'Could not commit SignalBoard' }
