# A living village with Claude and Codex minds

Goal, in the player's words: take this to the next level as a realistic living
world, then really connect the Claude and Codex command line tools.

## What the player gets

- Four neighbours join Iona, Tom and Nell. Wren keeps sheep at Shepherds Rest,
  Osric fishes the Mere from Reed House, Maud bakes at the Corn Exchange and
  Corin is the cooper at the Salt Loft. Each walks a full daily round.
- The valley answers itself. Windows and chimneys follow who is home, rain
  hurries people under a roof, everyone looks up at the bell, sheep notice
  walkers, finches leave a hedge, birdsong fills the day and crickets the night.
- People talk to each other. Without a model the exchanges are written ones.
- With `Play-Mac.sh`, Claude and Codex each speak for named residents. The
  visitor types anything. Residents remember it, repeat it to each other, talk
  among themselves in their own model's voice, and act on what they agree to.

## Approaches considered

| Approach | Trade-off | Decision |
| --- | --- | --- |
| Make the neighbours full kernel residents | Schema v4, a third archived generation, and every three-person proof changes | No |
| Neighbours as a pure function of the clock, shared by the game and the authority | Nothing saved, no migration, one source of truth. They hold no goods | Chosen |
| Run the CLIs from inside the game | The packaged Mac app is sandboxed and cannot start them | No |
| Run them from the existing local authority | One more process, but credentials stay outside the game | Chosen |

## Rules that do not change

- Default play is offline and calls no model. The kernel stays the only writer
  of stores, saves and the river. A model can only suggest a permitted action.
- No credentials in the game, the link file, logs or this repository.
- The CLIs run without tools, in an empty folder, with a fixed environment
  allowlist, a time limit and a daily budget. A typed `@` is escaped, because
  Claude Code would otherwise put the named file into the prompt.
- Existing proofs keep their fixed staging. The review modes that check exact
  positions start without neighbours. `-ValeVillage=1` is the neighbours' own check.

## Shared model

`ValeVillage.Model.h` holds the neighbours, their routine, the sheltering rule,
greetings, topic answers, permitted wishes and written exchanges. The game
includes it and `bridge.cpp` exports it. People share one index: 0 to 2 are the
kernel's residents, 3 to 6 are wren, osric, maud and corin.

## Minds protocol

`serve.py --provider minds` adds `"minds": true` and `"voices"` to the link
file. `voices` maps each of the seven ids to `"Claude"` or `"Codex"`. An id is
missing when no CLI can speak for it. Every other mode leaves both keys out.
The envelope, version and HTTP rules stay as they are.

| Command | Fields besides `kind`, `world`, `id`, `version` | Meaning |
| --- | --- | --- |
| `greet` | unchanged | The kernel's residents. The mind answers after the local line |
| `chat` | `person` (a neighbour id), `words` (0 to 240 characters) | A visitor speaks to a neighbour |
| `overhear` | `people`, two different ids | Two people standing together talk to each other |
| `watch` | none | Poll the token of any of the three |

With minds, each response also carries one `minds` object:

```json
{"status": "thinking", "voice": "Claude", "action": "", "talk": [
  {"person": "tom", "to": "iona", "line": "…", "voice": "Codex"}]}
```

- `status` is one of `idle`, `thinking`, `spoken`, `busy`, `budget`, `signin`,
  `slow`, `failed`. Only fixed words, never a CLI's own message.
- `voice` names the CLI answering this token. `action` is set for a neighbour
  when the reply agreed to one of the permitted wishes, otherwise it is empty.
- `talk` holds the finished turns of an `overhear` token in order, at most four.
  `pending` stays true until the last turn. `line` stays empty for `overhear`.
- `chat` and `overhear` are idempotent per token. Neither changes the kernel.

If one CLI fails, the other answers in its place and `voice` says so. If both
fail the resident keeps the local line. Pressing E again while a mind is
thinking keeps its words and drops only the errand it suggested. Talk among
residents leaves a quarter of the day's calls for the visitor.

Each person keeps their last twelve exchanges in a `recollections` table in the
authority's own database, only with minds. `--forget` empties it. A turn of an
overheard exchange becomes a memory of both speakers, which is how news travels.

## Ownership while building

| Part | Files |
| --- | --- |
| Minds | `Tools/Vale/Life/*` |
| Neighbours | `ValeVillage.cpp/.h`, `ValeNeighbourMesh.*`, `ValeVillageReview.cpp`, `ValePeople.cpp`, `ValeOutfit.*` |
| Homes and wildlife | `ValeHearths.*`, `ValeNature.*`, `ValeFlock.*` |
| Conversation | `ValeTalk.cpp`, `ValeLife.cpp/.h`, `ExplorerConversation.*` |
| Launchers and notes | `Play-Mac.sh`, `Play-Minds.ps1`, the Markdown files |

## Acceptance

1. Portable tests pass, including new ones for every command, both CLI parsers
   against recorded streams, and the failure categories.
2. The packaged Mac game passes `Build-Mac.sh --test` and `-ValeVillage=1`.
   The full-screen test needs the screen to itself. The same checks also run windowed.
3. In the packaged game, one typed question is answered by Claude, one by Codex,
   and one overheard exchange uses both. Screenshots show each.
4. Frame time on the village stop stays within 10% of the build before this change.
5. Windows is reported as untested.
