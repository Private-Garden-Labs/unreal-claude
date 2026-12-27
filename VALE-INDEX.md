# Aster Vale quick reference

Start with `.\Vale.ps1 status`. It reads the published and staged build IDs without starting Unreal. A missing preview after publishing is normal. Launch `Play/RuralAustralia.exe` to play. See [MAC.md](MAC.md) for Apple Silicon.

## One change at a time

| Goal | Start here | Evidence |
| --- | --- | --- |
| Lay out buildings | `.\Vale.ps1 plan` | Metres, facing and resolved kit variants |
| Build twice and render the layout in one temporary world | `.\Vale.ps1 study` | Actor counts and two PNGs under `RuralAustralia/Saved/Vale/Studies/Alderwick` |
| Test a resident across a restart | `.\Vale.ps1 miller` | Accepted actions, flour change and remembered delivery in a disposable database |
| Check one preview feature | `.\Vale.ps1 proof -Group Terrain` | Compact pass count and full log under `RuralAustralia/Saved/Vale` |
| Check a release | `.\Vale.ps1 proof -VerifyDefaults -StopOnFailure` | Core suite including 8 stops, movement, people, water, walk and 4K profile. Omit `-VerifyDefaults` for custom player settings. Add affected groups from [Proof.ps1](RuralAustralia/Tools/Vale/Proof.ps1). |
| Change the player map | [VALE.md](VALE.md) and [basin.py](RuralAustralia/Tools/Vale/basin.py) | Back up, capture live water, run the smallest fitting pass, reopen and check the package |
| Find existing content | [CATALOG.md](CATALOG.md) | Search the local catalogue by name and follow dependencies |
| Package and publish | [AGENTS.md](AGENTS.md) and [Build.ps1](Build.ps1) | Verify the staged build, publish that ID and check the player files and package hashes |

### A settlement from a recipe

Copy [alderwick.json](RuralAustralia/Tools/Vale/alderwick.json) and pass its path as the second argument to `plan` or `study`. Pick one to eight plots per side. Choose `farm`, `barn`, `cottage`, `cabin`, `keeper`, `upland`, `shed`, `market` or `well`. Lane widths range from 3 to 12 metres. The [kit](RuralAustralia/Tools/Vale/Hamlet/README.md) supplies the buildings. Lane and plot clearances use its footprint sizes. Plot identity follows the settlement name, side and slot.

The study proves a layout on level ground using existing assets. Only the captures persist. To integrate it into the valley, survey a real location, adapt site grades and paths in the basin, then test both the surrounding habitat and gameplay. A mill needs a surveyed bank. The recipe creates no new population or simulation records.

### Local resident decisions

The [miller demonstration](RuralAustralia/Tools/Vale/Life/miller.py) uses the same native state model as the game. It simulates an overnight absence while the database is closed. The optional [authority](RuralAustralia/Tools/Vale/Life/README.md) accepts `--provider miller` with no model or key. Default play stays offline.

### Keep the next session small

Use one player-visible goal and name its acceptance test. Read the relevant code and latest report first. Run numeric checks locally, inspect matching views and open full logs on failure. Record the verified build ID, unresolved issues and next action in [PROGRESS.md](PROGRESS.md). Leave unrelated improvements for another milestone.
