# Weirfold residents and history

Start the packaged game normally for offline play. The game has its own clock, residents and save file. Python, a server and AI credentials are optional.

A new world opens at 08:20 on a dry spring morning. Press **3** to travel to Greenbank. Walk north along the lane to the field. Approach Iona on foot until the conversation prompt appears. Press **E** or **X** on the controller twice within 90 real seconds to accept her sack of grain. Travel to Weirfold with **4**, walk to the Threadmill doorway and greet Tom. Check back after a restart. Both remember the delivery. Nell can tell you how the river is behaving. The first line is immediate even when a provider is unavailable.

Press **T** near a resident to ask about work, the ford, supplies or past visits. Click a question, use the arrows or press **1–4**. All four topics work locally. Browsing them leaves your inventory and meeting count alone. Press **Esc** to return to the walk. The resident waits while the valley clock keeps running. Their activity and local answers update while the panel stays open. Ask about work before 09:00 on the first morning to learn where Iona keeps her loom, how Tom judges his grind and how Nell records the two crossings. At noon the same question can reveal what each neighbour is bringing to the bargain. Ask about the crossing after a storm to follow the request, installation and eventual opening of the lamp route.

| Resident | Starts at | Home | Decision that changes during high water |
| --- | --- | --- | --- |
| Iona Bell, farmer | Field | Greenbank Farm | Keeps grain dry and delays the cart |
| Tom Alder, miller | Mill | Millers Row | Stops grinding and mends sacks |
| Nell Reed, river warden | Bank | Toll House | Watches the ford, sends word, then clears the mill feed |

### Listen at the corn exchange

On the first day stand a few paces outside the corn exchange at noon. If the neighbours have arrived and can spare the time, Iona and Tom bargain over an extra load. Nell can offer a river reading when she is there. The six turns last about 45 real seconds. Look for subtitles and the speakers turning toward each other. Listening uses no button, player meeting, voice recording or provider call. Move closer to ask someone a direct question. Conversations with you and nearby interaction prompts take priority.

Iona knows the state of her field and reserves seed, an outstanding offer and anything entrusted to you. Tom knows his mill stock, flour orders and who helped him. They can draw on their earlier trades. Nell knows the gauge. A fresh personal inspection makes her more cautious. When she is absent her private reading cannot influence the deal. A prior errand can keep a speaker away. The model chooses short authored phrases as the parties exchange their evidence. They can revise the terms while they talk.

At 12:15 the speakers record their decision in a `Gather` event. An agreement schedules one permitted errand for 12:55. Follow the worker toward the bank or mill. Local supplies, existing promises and the river can interrupt the trip. The goods change hands only if the conditions still hold. The visitor can still change the decision by taking or delivering a sack. The table shows seven independently replayable histories with the default weather seed.

| Day | What happened before noon | Result |
| --- | --- | --- |
| 1 | No help | Iona brings a dry sack. The farm holds four and the mill holds three. |
| 1 | A visitor delivered the sack | Tom gives the blue sack priority. The mill holds two, with seven measures of flour. |
| 1 | A visitor still carries the sack | The neighbours wait for the traveller. No second shipment. |
| 2 | No help | Tom declines an extra load. |
| 3 | No help | Nell takes a fresh reading before anyone risks a cart. |
| 50 | No help | The ford floods during Nell's errand. Her warning duty takes precedence. |
| 74 | No help | Iona keeps her last seed for spring. |

The old market greeting still has amount zero. Values 1–6 identify negotiated outcomes. A matching `Plan` links to the agreement, and the delivery, grind, inspection or cancellation links to that plan. A world saved mid-debate resumes from the local clock and observations. A world saved after agreement resumes the actual promise, deadline and causal links. The original 62 v2 fields still carry these decisions in v3. `market.py` compares the local and authority event streams across three cold restarts for each history. `audit.py` decodes the agreement and can print the current speaker and provisional terms.

### The first front

On an untouched first day, rain enters the headwaters at 12:50. The low ford closes at 13:45. Nell warns the farm and mill at 13:50. Iona's second load is delayed at 14:45. The ford reopens at 17:25, and Nell clears the mill feed at 18:00. Later fronts depend on the seed, season and accumulated moisture.

Try the same afternoon after delivering grain. If Iona has a spare sack and the mill has room, Tom asks her at 15:00 to take the high path on foot. They meet at the mill and the grain arrives at 15:40 while the ford is still closed. The exchange depends on remembered help, available stock and conditions at arrival. Following the event history reveals the chain from the storm to the delayed cart, Tom's request and the delivery.

The gauge comes from a simplified catchment model. [ValeEnvironment.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeEnvironment.cpp) passes it to [ValeWater.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeWater.cpp), which shifts the managed Epic Water bodies and baked meshes in 2 cm steps. The mill wheel stops when the ford closes. Walkers avoid entering the low ford and can take the high bridge. The player can still approach the water.

Grain is counted as sacks, including the sack in the visitor's inventory. Grinding, supper, sales and barter balance the stores. Hunger can interrupt work. Joint errands affect each participant's most recent relationship. The actor can unload without erasing any of these facts.

### The lamps on Bell Bridge

After the first blocked cart, Tom asks Nell to mark the high crossing. Check the tally by the corn exchange and ask Nell about the bridge. The rest depends on the village's stores and whether anyone has helped.

| With the default weather seed | Funding | Installation |
| --- | --- | --- |
| A visitor delivered the sack | The two households lend their lanterns when Nell clears the mill feed at 18:00 on day one | Day one at 18:40 |
| Residents manage alone | After a flour sale, Tom trades another measure for the lamps at 16:50 on day two | Day two at 17:30 |

Nell walks to the eastern end of the bridge. A new flood, blocked mill feed, hunger or the end of her shift can interrupt the forty minutes of work. Completed minutes and purchased materials survive the interruption. The four physical lanterns stay on the bridge after the work is finished. Two cast pools of light when daylight falls below 0.24. At the next warned closure, Iona can leave with a single sack before the cart gets stuck. The default seed demonstrates this on day thirteen at 10:30. Check the mill stock at 11:10. If the visitor is carrying the sack, supplies are short or the mill is full, the delivery waits or is cancelled.

`Works` stores three event IDs, completed minutes and one expenditure under the `bridge` prefix. These five fields survive the local history window. Each milestone links to its predecessor and the request links to a delayed cart. Event types are append-only. A new project can reuse the record under another prefix with its own prerequisites, duty, asset tags and consequence. Only the deterministic simulation can commission, fund and complete these works. Provider actions never grant a project or authorize a new shipment. See [the bridge fixtures](../Hamlet/lightworks.py) and [their runtime bindings](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeExchange.cpp).

### A season at Snipe Fen

After the first flood, Iona and Nell wait for low water, a clear mill feed and a warm, dry afternoon. The lamps on Bell Bridge take precedence. When a crew is free they leave at 15:45. On the original weather seed they usually go on day three. Helping with the first sack can free them a day earlier. A fresh downpour can send them home before they make a cut.

Follow the east bank south from the low ford along the Shore path. On the southern edge of the reed beds, find Nell with her brass-tipped sounding pole. Between **16:45 and 17:30**, approach her on foot. **E** or **X** places red wool at the middle strip. **T** lets you ask about the nesting rushes and leaves the decision open. A mark already tied survives a storm that drives the cutters back. A late request for that cancelled trip cannot create a mark on the next one.

| What you do | At 17:30 | At Greenbank |
| --- | --- | --- |
| Let the crew choose | One bank and the middle strip become stubble | Six bundles make a wide cover with green stitching |
| Mark the nesting strip | The wool and two planted strips remain visible | Four bundles make a narrower cover with red diamonds |

Iona carries the stems back to Greenbank. By 18:30 the bundles are standing on the drying rail beside the grain skid. They turn gold as light and wind dry the stems. Rain can undo some of that work. After 17:00 on a suitable day, look for Iona bending the stems into a rain screen. She needs 45 minutes of handwork in fair weather. You can leave and return between these steps.

The tight red binding can protect one extra sack in a poor, very wet harvest. The benefit applies once per fitted screen while the store has room. Look for an extra sack in the morning count, then ask Iona or Tom about the grain. When spring returns the stubble fills in, the marker comes down and the last cover remains. Next year the crew cuts the other bank.

## Runtime integration

| Path | Responsibility |
| --- | --- |
| [ValeLife.h](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeLife.h) | Game-thread API for one world, with semantic locations and display state |
| [ValeLife.Model.h](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeLife.Model.h) | Profiles, shifts, weather, event causes, resources and permitted actions, shared with the server |
| [ValeLife.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeLife.cpp) | Unreal JSON saves, offline prediction, optional HTTP client and packaged checks |
| [ValeWorld.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeWorld.cpp), [ValePeople.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValePeople.cpp) | Game lifecycle, walking routes, resident visuals, nearby encounters and replies |
| [ValeExchange.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeExchange.cpp), [ValeLedger.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeLedger.cpp), [ValeLedger.Hand.h](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeLedger.Hand.h) | Physical stores, ford barrier and chalk lettering for the market board |
| [ValeVillage.Model.h](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeVillage.Model.h) | The four neighbours, their day, their written lines and what they may agree to, shared with the server |
| [bridge.cpp](bridge.cpp), [model.py](model.py) | C ABI and Python view of both models, including the validated state schema |
| [authority.py](authority.py), [serve.py](serve.py) | SQLite transactions, encounter deduplication, authentication, background decisions and residents' memories |
| [providers.py](providers.py) | Structured responses, retries and validation for server-side providers |
| [minds.py](minds.py), [claude_client.py](claude_client.py), [codex_client.py](codex_client.py), [runner.py](runner.py) | Prompts and voices for the Claude and Codex command line tools, their two output formats and the restricted process they share |
| [ValeResidentRushes.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeResidentRushes.cpp), [ValeResidentBundles.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeResidentBundles.cpp), [fen.py](fen.py) | Seasonal work, storage, moving hands and independent verification of both harvests |
| [audit.py](audit.py), [bell.py](bell.py), [market.py](market.py), [fen.py](fen.py), [test_life.py](test_life.py), [test_minds.py](test_minds.py), [measure.py](measure.py), [probe.py](probe.py) | Read-only forecasting, bridge chronology, trade decisions, seasonal harvests, regression tests, local timings and packaged integration check |

[AValeWorld](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeWorld.cpp) calls `Life.Start(41729)` once. `Life.Start(5503)` uses another weather sequence for a new local save. Advance `Life.Tick(DeltaSeconds)` during play, read `Life.State()` and call `Life.Stop()` on teardown. `Nearby()` selects the closest visible resident within 3.15 m of the pawn's view, excluding people well behind the player. `Life.Greet(Index)` returns a local line displayed for seven seconds. `Life.TakeReply(Line)` supplies an optional follow-up including the speaker's name, displayed for eight seconds. [ExplorerConversation.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ExplorerConversation.cpp) supplies the four local questions and a separate opt-in editor for hosted replies. Opening the panel or choosing a local question never triggers a provider request.

[basin.py](../basin.py) binds `Home0`, `Home1` and `Home2` to the forecourts of Greenbank Farm, Millers Row and the Toll House. `Field`, `Mill`, `Bank`, `Market` and `Crossing` name common destinations. Nell's `Bridge` duty resolves to the `East` waypoint. Another region can map the same roles to its own path network. Keep the resident IDs stable across edits. World storage uses named integer fields. Extend `World::Fields`, bump its version and provide a migration before changing the save schema.

A day takes 52 real minutes. From 06:00 to 20:00 each village minute lasts three seconds. Night minutes take one second. A 112-day agricultural year affects weather and harvest. The catchment advances on five-minute boundaries. `Rain`, `Cloud`, `Wind`, `Fog`, `Wetness`, `Daylight` and `River` are normalized. The ford closes at 0.675 and reopens at 0.485. `TemperatureC` is in degrees Celsius.

Local progress lives in `AsterVale/Saved/SaveGames/AsterVale-offline-v3.json` inside the running package. The game saves after a greeting or a nesting mark, every 30 seconds and at shutdown, retaining one backup and the most recent 32 events. The clock advances from the saved UTC timestamp on return. A single absence is capped at 14 real days. An unknown save version is left untouched.

When there is no v3 file or backup, the game checks for a v2 pair and then a v1 pair. The newest existing pair wins. If neither file in that pair is readable, normal saving stops for the session. Migration checks the exact set of 57 v1 fields or 62 v2 fields, allowed events and the chronological window before initializing missing fields to zero. The game writes a separate 75-field v3 file, preserving older checkpoints and their backups.

The optional authority archives its original row in SQLite's `checkpoints` table before upgrading. The archive, version and state updates share a transaction. The world ID, complete event history, encounters, request counts and clock remain intact. The importer accepts only known v1 and v2 histories. HTTP clients, session links and commands must use the current schema. Rebuild the library and restart the service after updating. `audit.py` can read all three checkpoint generations on a private copy.

## Build and verification

Run these commands from the repository root on Windows. The optional authority uses standard Python libraries and a small native library built from the same C++ as the game. MSVC Build Tools and the Windows SDK are required for that library.

```powershell
$python = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
$life = "AsterVale\Tools\Vale\Life"
& $python -B "$life\build_kernel.py"
& $python -B "$life\test_life.py"
& $python -B "$life\bell.py"
& $python -B "$life\fen.py"
& $python -B "$life\market.py"
& $python -B "$life\ledger.py" --draw
& $python -B "$life\measure.py"
& $python -B "$life\audit.py" --advance 1200 --trace 10
```

The build tool hashes both shared headers and the bridge into the library name. Rerun it after edits. Generated libraries, test databases and the default authority database live in `AsterVale/Saved/ValeLife`. The command-line entry points disable Python bytecode writes to the source tree. On a full Mac checkout use Python 3.11+ with SQLite, ctypes and the Xcode C++ compiler. The minds provider and its tests also run on the Python 3.9 that comes with Xcode. The standalone game needs only the UE plugin sources for this feature.

Run every portable test from this directory with `python3 -B -m unittest discover -p 'test_*.py'`. They use loopback, fictional streams and stand-in programs. None of them starts a real command line tool or calls a model.

The audit example forecasts 20 real minutes without saving and follows event 10 back to the storm. Supply a `.json` checkpoint, `.json.bak` backup or SQLite path as the first argument to inspect that world without changing it. Compare two configurations by running `audit.py --seed 41729 --advance 9360 --limit 0` and repeating with seed `5503`. Both reuse the same settlement and code. At 08:20 on day four, seed 41729 yielded gauge 0.268, four farm sacks and 41 events. Six rush bundles were halfway dry. Seed 5503 yielded gauge 0.414, seven sacks and 48 events. Its cutters were still waiting for a suitable day.

The market slate uses original hand-drawn strokes on one lit, non-colliding mesh. It redraws only when the date, stocks, crossing, mill race or bridge project changes. Its low-contrast surface reuses the village's rough lime material. The posts and frame keep the board's original collision. The two market tests compare the registered vertex and index buffers, stroke colors and physical sacks to the expected inventory before and after the exchange.

`ledger.py` compiles the game lettering and simulation headers into a temporary test executable. The checks cover the first 112 live mornings and 7,488 additional layouts with every season, double-digit stocks, up to ten sales digits and all combinations of ford, feed and lamp conditions. They measure lettering clearance, stroke orientation, depth and frame limits. Use `--draw` for six flat vector proofs under `Saved/ValeHamlet/Ledger`. In a Development game, use `-ValeStory` for daylight and shadows on the actual board. Add `-ValeDay=28` for two-digit farm and sales readings with the default seed.

On Windows, run `& "$life\Measure-Ledger.ps1" -Frame <path-to-Vale_Life_01.png> -Proof Opening` after generating the proofs. Supply the original 16:9 Development screenshot, preferably at 1600 × 900 or above. Use `Day8`, `Day28` or `Day74` for the corresponding morning with seed 41729. The check projects the centers of the chalk marks into the frame and compares their luma with nearby slate. It expects at least 60% of the samples in each field to exceed 32 display levels of local contrast and a median of 45 or more. A reversed mesh, a washed-out sign, an unexpected quantity or a moved camera can fail the test. The four corner pins provide the reference for recalibrating the sample positions.

The portable [fen.py](fen.py) runs both harvest choices through four real SQLite restarts each. For the visual test, use a unique proof tag and a staged Development build.

```powershell
.\AsterVale\Tools\Vale\Proof.ps1 -Group Fen -Tag Rushes
& $python -B "$life\fen.py" Rushes
```

Add `-Editor` to the first command for an uncooked gameplay test. The first launch follows a real pawn to Nell, exercises the mark and saves only `Saved/ValeChecks/Fen<series>.json` after the cut. The second launch reads that same file. It passes a controlled interval of 3,090 seconds through the ordinary catch-up logic to reach the next afternoon. It then verifies the completed screen, the day-eight stock increase and the return of spring. The proof compares all six images and timestamps against the kernel. It also checks both grips, changes in the registered stem and bundle components, saved event IDs and an unchanged checkpoint. After moving a preview, add `--checkpoint <isolated-file>` to the Python command to identify that run's original proof file.

Run `bell.py` to print both chronological histories. It compares a local simulation to a disposable SQLite world through four cold restarts for each route. It checks the rain-to-lantern event chain even after it has left the local window, then verifies delivery, inventory and the exact opening ID through the next warned flood. The test contacts no provider.

A second check follows 128 weather seeds through 112 local days, with and without a traveller. It restores checkpoints on days 30, 65 and 113. Each run must yield exactly one lamp purchase or contribution and one completed work order. The initial grain plus harvest must equal everything eaten, stored, carried, sold or spent on the lamps. With this kernel, all assisted projects finished on day one. Independent projects finished on days two through eight, with a median of day two. The median numbers of later deliveries over the marked bridge were 26 and 25 respectively.

Use `-ValeLifeCheck` on a Development build for an isolated local save, reload, grain exchange, validated errand, flood and recovery. It also tests both routes to installing the lamps, strict v1 and v2 migration, the question permissions, pending queue, disconnect and inventory guards with no HTTP requests. Look for `ValeLife replay PASS`. A synthetic series of late and duplicate acknowledgements must leave exactly one delivery after reloading the pending messages. The log reports save, load and catch-up timings. `-ValeHour=15`, `-ValeDay=36`, `-ValeRain=0.8` or `-ValeSeed=5503` start an unsaved development world. Time is a starting point. Rain is an override.

Development review switches bypass the regular save and live service even when started outside `Review.ps1`. The current camera and movement shortcuts include `-ValeRiverCheck`, `-ValeBicycle`, `-ValeWeather`, `-ValePaths`, `-ValeHike`, `-ValeView=N`, `-ValeStory`, `-ValeWorkers`, `-ValeBelfry`, `-ValeMarket=N`, `-ValeFen=N`, `-ValeAnswerCheck`, `-ValeHeritage`, `-ValeReaches`, `-ValeDrowned`, `-ValeCheck`, `-ExplorerCheck`, `-ValeProfile`, `-ValeTour`, `-ValeScenery` and `-ValeAerial`. The same protection covers `-ValeFlock`, `-ValeSwifts`, `-ValeShelter`, `-ValeNoRainContacts`, `-ValeNoCaustics`, `-ValePressure`, `-NoValePressure`, `-ValePressureStudy`, `-MeasureBoughs`, `-SurveyGorge`, `-DynamicLeafShadows`, audio recording, footsteps, water audits, captures, camera sizing and runoff tests. Review captures and logs can still be written under Saved. Register future development flags in `ValeIO::Review`. The `ReviewIsolation` test scans native `FParse` calls for `-Vale` and `-Explorer` switches and checks their save policy. `-ValeLifeCheck` exercises the parser. The regular `-ValeServer` and `-ValeAI` options retain their usual persistence when launched alone.

Run `Review.ps1 -Label Workers -Test '-ValeWorkers -ValeRain=0.11'` from `Tools/Vale` for the working morning. Use `-Label Sleep -Test '-ValeWorkers -ValeHour=1.5'` for three occupied interiors. Add `-Preview` for the staged game. The observer moves a real pawn, tests moving wrists and tool contact, then speaks to Iona. The night check measures each head in the local frame of its box bed, tests blink weights or the separation of eyelid joints, and checks that every covered section is hidden at every mesh detail level. Look for `VALE_COVER`, `VALE_ROOM` and separate pictures from the side and foot of each bed. Inspect the `Vale_Workers_*.png` captures and look for `VALE_CHECK Workers PASS` or `VALE_CHECK Sleep PASS` and `VALE_RUN PASS`. Neither mode uses a provider or a real checkpoint. For a paired check, run `.\AsterVale\Tools\Vale\Proof.ps1 -Group Workers -Tag Crew` and `& $python -B "$life\check_workers.py" Crew`. This checks ten observations, image sizes, unique frames and PNG checksums. For older captures with four day and three night views, add `--legacy`. This option skips the foot views and the checks for closed eyes and covered clothing.

The game projects each shift into a transient activity and time left. The resident component adjusts its own completed idle or walking pose before rendering. Job-specific motion, gestures and local contact sounds depend on arrival, proximity and actual stock positions. A physical load is a temporary representation. Only the simulation changes the stores, even if a visitor interrupts a walk or the game closes mid-shift. The six visible exchange positions have a matching physical reach. Higher stock counts refer to indoor reserves. A restored checkpoint resumes the current duty without replaying old handovers.

When the terms call for grain, Iona sets out the sample by her feet. It stays there while she turns to listen. A change to the terms before market closing can still withdraw it. An agreement leads to a two-handed lift, a walk to the mill and a slide into the open position on the timber skid. An earlier player delivery sends Tom to retrieve the marked sack instead. After the ledger changes, he follows the threshold and the central aisle to the receiver beneath the mill chute. Interrupting his walk cannot repeat the trade. The authority continues to own the transfer, even when nobody watches.

Run `Review.ps1 -Label Market -Test '-ValeMarket=1'` from `Tools/Vale` for the extra delivery. Use `-ValeMarket=2` and another label for the earlier grind. Add `-Preview` for the staged Windows game. These Development checks skip to the negotiation in an isolated world, place the observer on foot within normal earshot and use a temporary camera. The check compares all six captions with the current speakers, checks their facing and gesture and follows the worker's actual walk. Only the time between observations is skipped. At the mill it checks all twelve stock positions, the visible blue sack and the physical exchange tally before and after the trade. The last 7.4 seconds play at walking speed, including the reach to the skid. The observer waits for the ordinary stock update. For the grind it then follows Tom to the chute and checks his hands, the tilt of the same sack and its position over the receiver before restoring the camera. Look for `VALE_MARKET`, `VALE_CHECK MarketJourney PASS`, `VALE_CHECK MarketStoresBefore PASS`, `VALE_CHECK MarketStoresAfter PASS`, `VALE_CHECK MarketPour PASS` for the grind and `VALE_RUN PASS` in the logs.

To compare both physical exchanges with the authority, run `.\AsterVale\Tools\Vale\Proof.ps1 -Group Market -Tag Trade` on a staged game. Then run `& $python -B "$life\check_market.py" Trade --kernels`. Use the same tag for the comparison after a `People` group or an editor proof. [check_market.py](check_market.py) replays each case in a disposable SQLite world, compares all six speakers and lines, checks the worker, steps, arrival and handoff, and matches both board updates with the physical sack counts. A missing second update fails even if the kernel recorded the trade. Frame validation checks dimensions, checksums and duplicate captures. Inspect the pictures for composition and hand contact.

| Capture generation | Comparison option | Expected pictures and events |
|---|---|---|
| Current | `--kernels` | 10 on the delivery route and 11 on the grind route. Both check whether a sample is present. The first requires a pickup, the second a measured flow of kernels into the receiver and the extra `Chute` image. |
| Before the grain stream | No extra flags | The same shots, with the position and tilt of the carried sack checked. When a stream is logged its measurements are still validated. |
| First working day | `--pre-chute` | 10 per route including the handoff, final stores and ledger. |
| Earlier observations | `--legacy` | 9 per route with the six speakers, journey, stock counts and ledger. |

The historical options are mutually exclusive. Use them only with captures from the corresponding builds.

To test the physical result across process restarts, launch with `-ValeBridge=1 -ValeSeries=29` and then `-ValeBridge=2 -ValeSeries=29`. Chapter one carries the grain, observes the installation duty and writes the completed project at night to `Saved/ValeChecks/Bell29.json`. Chapter two reads that exact opening ID, applies elapsed time, and if needed advances only the test copy to night for inspection. Look for `ValeBridge chapter 1 PASS` and `ValeBridge chapter 2 PASS`. These checks bypass the normal player save and provider link. Choose a new positive number for an independent sequence.

For a separate two-launch offline test, use `-ValeSeries=17` on both launches. This stores a normal checkpoint in `Saved/ValeChecks/Itinerary17.json`. A different positive number selects a new itinerary. Leave off the check, seed, weather, time and server flags while testing a series. A series always bypasses the live authority, even with `-ValeServer` present. Missing series numbers on social checks, duplicated or invalid series numbers and clock or camera overrides all disable normal saving.

To exercise the on-foot exchange across three launches, start with a fresh positive series number and `-ValeSocial=1 -ValeConversationCheck`. Reuse that series number for `-ValeSocial=2` and then `-ValeSocial=3`. The first chapter tests all four local answers, the three home clues, Nell's bridge reports and Escape before greeting Iona. The second delivers the sack. The third checks that the neighbours remember the help.

To test a packaged connection, run the probe first. In another terminal launch the preview with both flags. The probe creates an isolated SQLite database and a temporary `ValeProbe.link`. It never uses AI or the regular save.

```powershell
& $python -B "$life\probe.py" --saved Builds\Preview\AsterVale\Saved --timeout 300
```

```powershell
.\Builds\Preview\AsterVale.exe -ValeLifeCheck -ValeServerCheck
```

Check for `ValeLife check PASS` and `ValeServer check PASS` in the game log and `Probe PASS` in the helper. The scripted check bypasses physical proximity. Test the actual approach and input separately in play.

### Nell's answer at the river

[answer_probe.py](answer_probe.py) verifies a single preset question, “What are you planning today?” A Development observer places the player beside Nell on the bank, opens her conversation panel, submits the fixed question and waits for the answer. The server pins this private world at 08:20 on day one. The game continues to animate, and its normal asynchronous poll delivers the reply. The preview has no access to the ordinary save or service through this check.

Use a fresh review label each time. From the project root, start the stand-in server first. This fixture uses no external service.

```powershell
& $python -B "$life\answer_probe.py" RiverReply --fixture --saved Builds\Preview\AsterVale\Saved
```

Wait for `Ready for -ValeAI -ValeAnswerCheck (fixture)`. In a second terminal run the staged game.

```powershell
.\AsterVale\Tools\Vale\Review.ps1 -Preview -Label RiverReply -Test '-ValeAI -ValeAnswerCheck'
```

After both processes have exited, run the offline comparison.

```powershell
& $python -B "$life\answer_probe.py" RiverReply --check
```

For an editor game, omit `-Preview` and use the matching `--saved AsterVale\Saved\Vale\Review\RiverReply\Saved` directory. Only the staged build and the private review folder are accepted. A separate [Codex demonstration](CODEX.md) needs explicit authorization, a fresh label and `--live-codex` in place of `--fixture`. It can use the operator’s account quota. The narrow link permits only Nell's fixed question. Arbitrary visitor input, other residents and retries are refused. The local fixture exercises the same reply path and identifies itself as `fixture` throughout.

The helper removes its temporary `ValeAnswerProbe.link` on exit. Only this test stores the accepted line, in `Saved/ValeLife/Answers/<label>/Answer.sqlite3`. Reopening it verifies one attempted request, one meeting, the permitted action and the resulting state. The checker compares a UTF-8 checksum of the text displayed in the Slate widget with that stored reply. A missing, repeated or stale answer fails the check. Inspect `Vale_Answer.png` under `Saved/Vale/Review/<label>` for legibility. A provider failure leaves the ordinary local greeting visible. Such a run cannot pass the external proof. Run `test_answer.py` for the local timeout, permission and database checks.

## Optional authority

```powershell
& $python -B "$life\serve.py" --saved Play\AsterVale\Saved
```

Launch `Play/AsterVale.exe -ValeServer` in another terminal. Use Ctrl+C to stop the server. It binds to a random port on 127.0.0.1 and creates a short-lived `Vale.link` with a random local bearer token in the chosen `--saved` directory. Keep that directory private. The server accepts authenticated JSON for sync, greeting and reply polling. The minds provider adds two commands, described below. It owns the clock, encounters, action validation and a complete event history in `AsterVale/Saved/ValeLife/Weirfold.sqlite3`. Use `--database` to open an existing database elsewhere or select another settlement or seed. Run one authority per database.

A server world has its own cache named by world ID. The client predicts the same rules locally and syncs every ten seconds or upon an interaction. The opening poll waits for several frames so startup shader work can settle. Its HTTP timeout is eight seconds. Later requests have a two-second timeout. Gameplay continues while the client waits. A connected world keeps its own time through pauses. Server time advances lazily when the next request arrives, so nothing needs to run while the game is closed.

The client queues up to 128 meetings. Each entry has a unique encounter ID, a resident ID and, when supported, the original handoff decision. A `talk` marker can create a grain offer. Only a separate `take` with Iona or `leave` with Tom can move the sack. The server rechecks current supplies, offers and weather and sends the authoritative state. The cache reapplies later unacknowledged decisions in order. A late offer may expire. Repeating an acknowledged ID has no effect, even when the acknowledgement was lost in transit.

The `protect` intent carries Nell's ID and the positive ID of the current trip. The server requires empty text and disabled reasoning. Replaying a closed trip leaves the next year's bed alone. A marker never schedules a provider request and never consumes or accepts a sack. Providers can read the parts of the harvest their character knows. Neither a trip identifier nor permission to mark a strip is passed to the provider.

No prompt, reply or provider permission is written to the cache. After disconnection the client discards pending text. The anonymous meeting marker can still recreate an offer before a later handoff. A current link without `intent` continues to use button greetings and drops unacknowledged text entirely. A queue containing marked decisions waits for a compatible link. Restart the updated authority to enable it.

When `-ValeServer` starts without a valid link, the game tries the last known authority's cache and continues looking for that world. With no previous connection it opens the ordinary offline save for that session. To opt in to provider replies, start the authority first so the game can read the link at startup.

This service is designed for one trusted local player. The game handles proximity. The server does not independently track player transforms. Python's [HTTP server](https://docs.python.org/3/library/http.server.html) is appropriate here only as a local development interface. Do not expose it on a network or forward its port.

### Tom's local decisions

Run `.\Vale.ps1 miller` from the repository root to test an isolated delivery, a night away and a second meeting. It uses a temporary SQLite world. A successful visit records a decision to grind, a flour increase and a decision to return to the routine on the following day.

In standalone play, deliver the grain with **E** or **X**. Press **T** near Tom, then click **What are your plans for the mill?**, press **Enter** or use the south face button. This counts as a meeting. It cannot move grain from your inventory. Unlike the four reading topics, this question can lead to work. A promised batch shows the time when the mill will process it. Tom can leave the conversation to collect the sack. Follow him through the doorway to watch him feed the elevator. His slate shows the same stock as the exchange. If the ford floods or the feed jams, the job can fall through. Check the stores after returning.

The same decision works on the optional authority. Add `--provider miller` to the server command above, leave out `--model` and launch with `-ValeServer -ValeAI`. The client checks for the local miller capability. Only the deliberate question can spend one of this provider's attempts. A greeting, a handover or an unrelated resident spends none. The game and server compile the same decision from `ValeLife.Model.h`. Neither requires a network provider or a key. Other providers retain their own opt-in controls.

Run `.\Vale.ps1 proof -Group Miller,MillServer -StopOnFailure` from the repository root to verify a preview, or add `-Editor` to check the editor game. Each pair uses a separate world. The offline check saves the promise, then follows a disposable continuation from 14 seconds before pickup. It checks that one pour carries nine loads up the belt, the stream stops and the stock changes once. The next process reopens the original promise and simulates one full day away. Both processes read the chalk beside the stone and take a photograph from the same spot. The server check reopens a private SQLite world and compares the two displayed replies with its accepted decisions. Both checks replay the intervening work, compare its actual time with the panel and match all saved state fields. `-Group Reply` tests the local riverbank fixture. None of these commands can start a live provider.

### Claude and Codex as residents

`--provider minds` lets the player's own Claude Code and Codex command line tools speak for all seven people. It needs no API key. [CODEX.md](CODEX.md) covers installing, signing in and starting a session.

```bash
python3 -B AsterVale/Tools/Vale/Life/serve.py --provider minds --check
python3 -B AsterVale/Tools/Vale/Life/serve.py --provider minds --saved /path/to/AsterVale/Saved
```

| Voice | Speaks for |
| --- | --- |
| Claude | Iona, Nell, Wren and Maud |
| Codex | Tom, Osric and Corin |

When only one tool is installed it speaks for everybody. When a tool fails, the other answers in its place. A tool that reports a login problem or a usage limit then rests for ten minutes, and one that fails twice in a row rests for three.

**This provider sends what the player types to Anthropic or OpenAI, under the player's own login.** It also sends a readable scene, that person's profile and their recent memories. The game's save, its session token and file paths are never included.

**It also keeps conversations on this computer.** Each person's last twelve exchanges go into a `recollections` table in the authority's SQLite database, with the day, the time, the other speaker, what was heard and what was said. That is how residents remember a visitor and how news passes from one to the next. Start the server with `--forget` to empty the table. Other providers never create it. Typed words and replies appear in no other table and in no log.

| Command | Fields besides `kind`, `world`, `id` and `version` | Effect |
| --- | --- | --- |
| `greet` | unchanged | The local line comes first, then the mind answers. The kernel still checks the suggested errand. |
| `chat` | `person`, a neighbour's ID, and `words`, 0 to 240 characters | A neighbour answers and may agree to wait, follow, go to the square or go home. |
| `overhear` | `people`, two different IDs | Two people talk for three or four turns. Only one exchange runs at a time. |
| `watch` | none | Poll any of the three. |

Each response then has a `minds` object with `status`, `voice`, `action` and `talk`. The status is `idle`, `thinking`, `spoken`, `busy`, `budget`, `signin`, `slow` or `failed`. `busy` means that another overheard exchange is running, four visitors' questions are already waiting or this minute's twelve calls are used. `budget` covers the server's daily limit and a tool's own usage limit. A tool's own message is never passed on. `chat` and `overhear` are idempotent per token and leave the kernel alone. Finished words stay available for an hour, since a paused game does not poll.

The link file carries `minds: true` and a `voices` map from each ID to `Claude` or `Codex`. Every other mode leaves both keys out and refuses `chat` and `overhear`.

The daily budget is 160 calls by default and `--budget` accepts 0 to 300. Every call counts, including one that fails and the second call when the other tool steps in. Two worker threads take the calls. An overheard exchange queues one turn at a time, so a visitor's question waits for a single turn at most. Overheard talk also stops at three quarters of the daily budget and at eight calls a minute. The rest is kept for the visitor.

### Optional reasoning

For the [preset-only Codex adapter](CODEX.md), the authority signals `preset:true`. With explicit opt-in, an ordinary E or X greeting can prompt that adapter. The T panel keeps its four local topics without a text editor.

For the OpenAI and Anthropic API adapters, external requests require three steps.

1. Configure `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` only in the server process environment. Avoid logging the key or launching the game from that environment.
2. Start the server with `--provider openai --model MODEL_ID` or `--provider anthropic --model MODEL_ID`, using a structured-output model available to that account.
3. Start the game with `-ValeServer -ValeAI`. Pressing E or X sends a greeting. Submitting a question in the T panel also sends a greeting. The provider receives that resident's role, local observations, work, memory summary, permitted errands, local greeting and optional player text. Requests can incur charges.

With a live connection, the server's link includes a `reasoning` capability flag. The text editor only appears when both sides have opted in. It stays hidden with a missing key, zero configured budget, old link, preset-only link or ordinary connection probe. **Tab** focuses the field. Write a single line of up to 240 characters and press **Enter** or **Send to AI** to submit. Clicking outside or closing the panel does not submit. Do not enter private information. The local greeting appears first, and a valid hosted reply follows when available. If a greeting would currently exchange grain, use **E** or **X** outside the panel to handle the sack first. The game previews the handoff locally. The server repeats that check against its current inventory before spending any request budget. A changed offer leaves both inventories untouched.

The adapter uses the [OpenAI Responses structured format](https://developers.openai.com/api/docs/guides/structured-outputs) or [Claude Messages structured format](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) with [Anthropic API version 2026-10-21](https://platform.claude.com/docs/en/api/versioning). It has no tools or access to the project. Its only output is a bounded plain line and a permitted action. Roles determine whether the resident may deliver grain by cart or on foot, grind, inspect the bank, meet a neighbour or continue. Changes are checked again against the current meeting and conditions before scheduling and at completion. A proposal over 60 real seconds old is refused. Player inventory always requires a deliberate local interaction.

For the API adapters and the preset Codex adapter, one worker processes at most four pending turns. Each external attempt reserves one slot in SQLite, including the one allowed retry. The limits are four attempts per minute and twelve per rolling day by default. Change the latter with `--budget`. Requests have a five-second socket timeout and a 512-token output cap. An in-memory cache holds up to 64 exact responses for five minutes. The database retains approved action names and outcomes, without dialogue or raw prompts. Missing credentials, refusals, malformed output, budget exhaustion and outages leave the local response in place. The regression suite uses simulated provider responses and a real, deliberately unresponsive loopback socket. It verifies both failed attempts consume budget while an unrelated delivery can proceed. Nothing leaves the machine during these tests. Live requests need actual provider credentials.

## Reuse and measurements

The existing town's separation between conversations and stored state informed the save format. Its CLI runner can edit real projects, so resident reasoning uses a separate restricted interface. Epic's [StateTree](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-state-tree-in-unreal-engine) and [Smart Objects](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-objects-in-unreal-engine---overview) are suitable for animation and activity slots when actors are loaded. The game sample already includes `/Game/Blueprints/AI/StateTree/ST_NPC_SandboxCharacter_SmartObject`. Keep persistent shifts independent of those actors. [Mass Entity](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-mass-entity-in-unreal-engine) is a future option for larger crowds. This kernel uses three people and no per-frame world queries.

A Windows run of `measure.py` with CPython 3.13.17 and MSVC 14.44 recorded these wall times for the v3 kernel. Another editor game was loading on the same machine. The measurements cover the isolated model and local service. Use the packaged runtime log for actual game costs.

| Work | Samples | Median | 95th percentile |
| --- | ---: | ---: | ---: |
| Simulate one village day through Python | 300 | 0.031 ms | 0.031 ms |
| Advance 14 real days, collecting 5,347 events | 30 | 5.556 ms | 5.948 ms |
| Commit a ten-second SQLite update | 200 | 0.375 ms | 0.483 ms |
| Authenticated loopback update, including SQLite | 40 | 1.067 ms | 1.246 ms |
