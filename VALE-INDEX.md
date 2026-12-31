# Aster Vale quick reference

Start with `.\Vale.ps1 status`. It reads the published and staged build IDs and the latest compact proof report without starting Unreal. The last started case is a checkpoint, so an interrupted run remains incomplete. The proof may cover only one group. A missing preview after publishing is normal. Launch `Play/AsterVale.exe` to play. See [MAC.md](MAC.md) for Apple Silicon.

## One change at a time

| Goal | Start here | Evidence |
| --- | --- | --- |
| Recheck the latest proof without launching Unreal | `.\Vale.ps1 status -VerifyLogs` | Each recorded launch, map and game log must agree with the completed report. The first fault includes its session label. |
| Lay out buildings | `.\Vale.ps1 plan` | Metres, facing and resolved kit variants |
| Build twice and render the layout in one temporary world | `.\Vale.ps1 study` | Actor counts and two PNGs under `AsterVale/Saved/Vale/Studies/Alderwick` |
| Test a resident across a restart | `.\Vale.ps1 miller` | Accepted actions, flour change and remembered delivery in a disposable database |
| Watch the miller work | `.\Vale.ps1 proof -Group Miller,MillServer -StopOnFailure` | Two game launches per mode, the delivery, pickup, elevator and pour, and a replay of the following day. Use `-Editor` before packaging. |
| Check the mill roof | `.\Vale.ps1 proof -Group Market` | Measure visible rain on both sides of the doorway and record the miller's work. |
| Walk to the spring at both river levels | `.\Vale.ps1 proof -Group Spring,Spate -StopOnFailure` | Generate both itineraries with `walks.py`. With the ford closed, the camera must cross Bell Bridge before reaching the same spring. |
| Check a reply in the game | `.\Vale.ps1 proof -Group Reply` | One fixed local answer for Nell, compared with what the player saw. No model request. |
| Watch the four neighbours | `.\Vale.ps1 proof -Group Neighbours` | Routes, work, a followed visitor, shelter from rain, lit homes and sleep. On a Mac run the game with `-ValeVillage=1 -ValeHour=8 -ValeRain=0`. |
| Let Claude and Codex speak | `bash Play-Mac.sh --check` or `.\Play-Minds.ps1 -Check` | Reports both logins without a model call. `-ValeServer -ValeAI -ValeMinds=1` with a private `-UserDir` makes six or seven live calls. |
| Check one preview feature | `.\Vale.ps1 proof -Group Terrain` | Compact pass count and full log under `AsterVale/Saved/Vale` |
| Check a release | `.\Vale.ps1 proof -VerifyDefaults -StopOnFailure` | Core suite including 8 stops, movement, people, water, walk and 4K profile. Omit `-VerifyDefaults` for custom player settings. Add affected groups from [Proof.ps1](AsterVale/Tools/Vale/Proof.ps1). |
| Change the player map | [VALE.md](VALE.md) and [basin.py](AsterVale/Tools/Vale/basin.py) | Back up, capture live water, run the smallest fitting pass, reopen and check the package |
| Find existing content | [CATALOG.md](CATALOG.md) | Search the local catalogue by name and follow dependencies |
| Package and publish | [AGENTS.md](AGENTS.md) and [Build.ps1](Build.ps1) | Verify the staged build, publish that ID and check the player files and package hashes |

### A settlement from a recipe

Copy [alderwick.json](AsterVale/Tools/Vale/alderwick.json) and pass its path as the second argument to `plan` or `study`. Pick one to eight plots per side. Choose `farm`, `barn`, `cottage`, `cabin`, `keeper`, `upland`, `shed`, `market` or `well`. Lane widths range from 3 to 12 metres. The [kit](AsterVale/Tools/Vale/Hamlet/README.md) supplies the buildings. Lane and plot clearances use its footprint sizes. Plot identity follows the settlement name, side and slot.

The study proves a layout on level ground using existing assets. Only the captures persist. To integrate it into the valley, survey a real location, adapt site grades and paths in the basin, then test both the surrounding habitat and gameplay. A mill needs a surveyed bank. The recipe creates no new population or simulation records.

### Local resident decisions

The [miller demonstration](AsterVale/Tools/Vale/Life/miller.py) uses the same native state model as the game. It simulates an overnight absence while the database is closed. In standalone play, give Tom the sack with **E**, open **T** and press **Enter** to ask about his plans. The optional [authority](AsterVale/Tools/Vale/Life/README.md) accepts `--provider miller` with no model or key. Default play stays offline.

### Keep the next session small

Use `.\Vale.ps1 status` while a proof is running. Add `-VerifyLogs` after it finishes. To check an older report, pass its JSON path to `AsterVale/Tools/Vale/Check-Review.ps1 -Report`. The check reads existing logs. It cannot certify unrecorded cases. Archived reports predate the completion flag.

After `package_audit.py --play` verifies the installed game and player files, add `-RecordRelease` to `Check-Review.ps1 -Report` to save a small receipt next to the audit. For a stopped run with one failed final case, pass the finished retry to `-Report` and the stopped report to `-ResumeFrom`. Use the same build and repeat the remaining groups starting at the failure. Both reports are retained. The receipt gives `status` the installed count and lets `-VerifyLogs` check both while that retry remains the latest run.

Use one player-visible goal and name its acceptance test. Read the relevant code and latest report first. Run numeric checks locally, inspect matching views and open full logs on failure. Record the verified build ID, unresolved issues and next action in [PROGRESS.md](PROGRESS.md). Leave unrelated improvements for another milestone.
