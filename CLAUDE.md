@AGENTS.md
@VALE-INDEX.md

# Claude Code

`AGENTS.md` holds the shared rules for every agent. Put project rules there and
only Claude-specific notes here. Read `VALE.md`, `MAC.md`, `CATALOG.md` or
the README next to a tool when the task needs it. `PROGRESS.md` is long, so
search it or read its latest phase.

## Windows

The `.ps1` commands need PowerShell. From the Bash tool, run them as
`powershell.exe -NoProfile -Command "./Vale.ps1 status"`. Use `-Command`
so lists such as `-Group Miller,MillServer` stay arrays.

## macOS

The `.ps1` scripts, including `Vale.ps1 status`, are Windows only. Use
`bash Build-Mac.sh --check` for the project and engine, and run the portable
checks from the repository root:

```bash
python3 -B AsterVale/Tools/Vale/settlement.py AsterVale/Tools/Vale/alderwick.json
(cd AsterVale/Tools/Vale && python3 -B -m unittest discover -p 'test_*.py')
python3 -B AsterVale/Tools/Vale/Life/build_kernel.py
python3 -B AsterVale/Tools/Vale/Life/miller.py
(cd AsterVale/Tools/Vale/Life && python3 -B -m unittest discover -p 'test_*.py')
```

Run `build_kernel.py` before the miller check and the Life tests. Test
packaged gameplay with `bash Build-Mac.sh --test /path/to/AsterVale.app`. It
opens the game full screen three times. The `study` and `proof` checks need the
Windows machine. Report them as untested when working on a Mac.
