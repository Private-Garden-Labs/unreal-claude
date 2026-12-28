# Local Codex conversations

Use this optional mode on a private development workstation. Opening the game normally starts the local village. No hosted provider runs by default. A server with no provider, zero budget, a missing CLI or a game without `-ValeAI` continues the local routines. Use the direct API providers in [the authority guide](README.md) for typed questions.

## Opt in on one machine

Install the native Codex CLI on the machine that runs the authority. Use the CLI's own login. Check it with `codex login status`. Choose a trusted installation of the native executable. On Windows the npm package has wrappers and a versioned platform package containing `codex.exe`. Supply the absolute path to the executable itself. Do not copy a login or place the binary in the checkout.

From the workspace root use a separate PowerShell session for the server. Replace the example executable path. The Python location below is from the installed engine. Running this starts a separate local world which can also be reopened without a provider.

```powershell
$python = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
$env:VALE_CODEX_BIN = 'C:\path\to\codex.exe'
& $python -B RuralAustralia\Tools\Vale\Life\build_kernel.py
& $python -B RuralAustralia\Tools\Vale\Life\serve.py --saved Play\RuralAustralia\Saved --provider codex --model default --budget 1
```

After the server prints its ready message, start the game in another terminal.

```powershell
& .\Play\RuralAustralia.exe -ValeServer -ValeAI
```

Greet a resident. Each hosted greeting can use Codex account capacity. The example allows one invocation per rolling day, shared across the village and retained across server restarts. Stop the server with Ctrl+C. The short-lived bearer link belongs only in that instance's Saved folder. Close the game and server before changing builds.

## Request boundary

* The adapter launches [non-interactive Codex](https://learn.chatgpt.com/docs/non-interactive-mode) in an empty temporary folder, with the installed default model. It uses JSON events, an output schema, a read-only sandbox and ephemeral sessions. It disables shell, browser, user plugins, app connectors, hooks, image generation and web search. The CLI continues to own authentication. No API key, game path, save file or request text is supplied on its command line.
* The only prompts are a greeting and one preset planning question. The adapter rebuilds the scene from the server's fictional identities, a fixed list of places and stories, bounded numbers, current weather, local stocks and permitted actions. Typed dialogue, previous answers, other players' data and bearer tokens are excluded. This limits the game's own request payload. The CLI and host may attach their normal service and system context. Use the direct API adapter for unattended service accounts.
* The worker reserves the attempt in SQLite before the call. A 38-second watchdog, a 65,536-byte response limit and strict event validation reject failed, incomplete, duplicate, tool-bearing or out-of-policy responses. The time limit governs the CLI process. The CLI can handle its own network retries internally. A cached result lasts five minutes. Codex has no application-level retry.
* The simulation rechecks identity, meeting freshness, role, time, route and inventory after the response. A proposal may be refused even if the text is well formed. There is no model-driven movement loop. The UI can keep the local greeting during the wait. Ordinary authority databases keep the event, budget and choice. They do not store the words.
* The experimental adapter uses the feature switches of the local CLI. If an upgrade drops a switch or changes its event format, review `codex_client.py` and rerun `test_codex.py`. Incompatible invocations fall back to ordinary play. Leave the binary path unset to disable this adapter. On a shared machine keep the authority directory and settings private.

## Verification

Run `test_codex.py` for local fixtures covering tool rejection, typed input, prompt filtering, cache, schema, budget, reopening and transcript privacy. No model is called. The [single-encounter check](README.md) uses a separate SQLite file and a dedicated probe link. In explicit live mode it can spend one attempt asking Nell what she plans to do. Only this test stores her validated answer so the UTF-8 bytes at the Slate panel can be compared on a cold reopen. All probe data stays in ignored Saved folders. No provider is invoked by normal build, package, audit or publication scripts.

For a failed live check the probe prints the last validation stage. If the CLI emitted events, the message can show up to twelve category names and a numeric exit code. The adapter reports unknown or malformed records by category. It excludes message content, login details, arguments and raw error text. A failure still consumes the reserved attempt and leaves the local greeting available. Use `python -B -m unittest test_codex` from this directory to test the parser with synthetic messages before another authorized live test.
