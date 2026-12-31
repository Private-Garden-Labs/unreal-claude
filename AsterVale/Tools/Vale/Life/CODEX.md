# Claude and Codex in the village

The optional authority can start the Claude Code and Codex command line tools on your own computer, under your own logins. The game never sees a credential and still plays offline without any of this.

There are two ways to use them.

| Provider | Tools | What the player can say |
| --- | --- | --- |
| `minds` | Claude Code, Codex or both | Anything. Typed words are sent. |
| `codex` | Codex only | A greeting and one preset question. Typed words are refused. |

## Set up

1. Install [Claude Code](https://code.claude.com/docs/en/setup), the [Codex CLI](https://learn.chatgpt.com/docs/non-interactive-mode) or both. Use the native programs. An npm wrapper script is skipped because its interpreter is not on the short `PATH` the server uses.
2. Sign in once with `claude auth login` and `codex login`.
3. Check both from the repository root. This calls no model. It exits with 0 when at least one tool can be used.

```bash
python3 -B AsterVale/Tools/Vale/Life/serve.py --provider minds --check
```

The server looks in `~/.local/bin`, `/opt/homebrew/bin` and `/usr/local/bin`, then on `PATH`. On Windows it looks in `%USERPROFILE%\.local\bin`, a few folders under `%LOCALAPPDATA%` and then on `PATH`. To choose a program yourself, set `VALE_CLAUDE_BIN` or `VALE_CODEX_BIN` to its full path. A path that is set but unusable counts as not installed.

## Play

`bash Play-Mac.sh` on a Mac or `.\Play-Minds.ps1` on Windows starts the server and the game together. To run the server by hand:

```bash
python3 -B AsterVale/Tools/Vale/Life/build_kernel.py
python3 -B AsterVale/Tools/Vale/Life/serve.py --provider minds --saved /path/to/AsterVale/Saved
```

Then start the game with `-ValeServer -ValeAI`. Stop the server with Ctrl+C.

| Option | Meaning |
| --- | --- |
| `--claude-model NAME` | Model for the Claude voice. Default `haiku`. |
| `--codex-model NAME` | Model for the Codex voice. Default is the tool's own. |
| `--budget N` | Calls in a rolling 24 hours, 0 to 300. Default 160, with at most 12 a minute. |
| `--forget` | Clear what the residents remember, then serve. |

Each call uses your own subscription. Two calls are spent when one tool fails and the other answers.

## What leaves the computer

A `minds` call carries the fictional setting, one person's profile, a readable scene, their last twelve exchanges and what the player typed. Do not type anything private to a resident. The two tools may add their own service context. The last twelve exchanges of each person also stay in the authority's local database until `--forget`.

The preset `codex` provider sends only a rebuilt scene and one of its two fixed prompts. It needs `VALE_CODEX_BIN` and `--model default`, and it keeps no words.

## How a call is contained

- [runner.py](runner.py) starts the program directly, without a shell, in an empty temporary folder. The prompt goes to standard input, so typed words never appear in a process list.
- The environment is a short allowlist with the home folder, user name, language and temporary folder, plus a minimal `PATH`. API keys, `CODEX_HOME` and `CLAUDE_*` variables are left out.
- Claude runs with no tools, MCP servers, settings, slash commands or saved session. Codex runs in a read-only sandbox without your `config.toml`, with its shell, browser, plugins, hooks, apps and web search switched off.
- Codex still reads a global `~/.codex/AGENTS.md` if you have one. Its text goes with each call and can colour the replies. The tool has no switch for it.
- Claude Code would replace `@path` in a prompt with that file. The sign is escaped before a message is sent, so a typed `@` stays a plain character.
- Output is limited to 65,536 bytes. A `minds` call may take 25 seconds and a preset `codex` call 38. The tool and its helpers are then ended.
- The answer must be one structured line and one permitted action. Anything that shows a tool ran is refused. Codex notices about features are accepted but never read.
- The simulation checks a resident's errand again before it is scheduled. A neighbour's promise is checked again when the answer arrives.
- A failure becomes `signin`, `budget`, `slow` or `failed`. The tool's own message goes no further. The server prints names, categories and timings only.

## When somebody stays quiet

| Word | What to do |
| --- | --- |
| `signin` | Run `claude auth login` or `codex login`, then wait ten minutes or restart the server. |
| `budget` | Your usage limit or `--budget` is reached. The village goes on with its written lines. |
| `slow` | No answer in time. Try a smaller model. |
| `failed` | Run `--check`. After an upgrade of either tool, run the tests below. |

## Verification

```bash
cd AsterVale/Tools/Vale/Life
python3 -B -m unittest test_minds test_codex
```

The tests use fictional streams and stand-in programs, never a real tool. The formats were recorded from Claude Code 2.1.355 and codex-cli 0.177.4. If an upgrade changes a flag or an event, update [claude_client.py](claude_client.py) or [codex_client.py](codex_client.py). Until then the residents keep their local lines.

For the single preset question at the river, see `answer_probe.py` in the [authority guide](README.md). Its `--live-codex` mode can spend one real call and needs explicit authorization. No build, package, audit or publication script starts either tool.
