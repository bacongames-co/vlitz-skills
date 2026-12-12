# Telemetry: FTUE steps, rounds, progression, screens and load times

Read this file at step 10 of the setup skill. It applies to SDK 0.72.1. FTUE means first-time user experience: the
player's first session.

## How it works

`VlitzServices.Analytics` records events in a queue in memory. It sends batches of 50, every 30 seconds and when the
app goes to the background. It retries a failed batch, and drops the oldest event past 500. Each call is
synchronous, returns nothing and cannot throw.

- The platform accepts a closed list of event names. The SDK has a typed method for each, so a wrong name does not
  compile. A new name needs a platform change.
- Reports group events by event name, by `source` (the key) and by `stepIndex` (the number). Every other value is
  a property, which no report can group by.
- The platform records a new player, each session start and each session end itself. They need no code.

## Turn reporting on

Call `parameters.set` on the Development environment with the namespace `analytics`, the key
`analytics.clientReportEnabled` and the value `true`. Read it back with `parameters.get`. The switch is a latch:
the SDK learns of the change at the next handshake, so enter Play mode again after the write.

## Keys

1. Lowercase snake_case: `[a-z0-9_]`, 1 to 64 characters. The SDK refuses a bad key with a warning, and records
   nothing.
2. Name the thing, not the instance: `daily_chest`, not `daily_chest_sep25`. A number that grows (a level, a step)
   goes in `stepIndex`, never in the key.
3. Derive each key from an asset id or a constant, in one function. Never from display text, which translation
   changes.
4. Never rename a shipped key, and never renumber a shipped FTUE step. Add a new key, and retire the old one.
5. Keep every key in one static class, `AnalyticsKeys`, in the gameplay assembly. The EditMode test checks each key
   against `^[a-z0-9_]{1,64}$`, and each FTUE number against the rules below.

### Shared vocabularies

Use these keys wherever the concept applies. Add a game key only for what they do not cover.

| Screens | Meaning |
| --- | --- |
| `home` | The main menu or hub |
| `shop` | The store |
| `match` | Core gameplay |
| `results` | The end-of-round screen |
| `inventory` | Items, gear or cards that the player owns |
| `roster` | Characters or team |
| `season` | Season, league or progression map |
| `leaderboard` | Rankings |
| `battle_pass` | Battle pass or reward track |
| `settings` | Settings |
| `loading` | Any loading screen |

- **Round modes:** `campaign` (the main progression), `daily`, `event`, `tutorial`, `pvp`. The default is `campaign`.
- **Progression tracks:** `player` (account level), `world` (chapter or world), `season_pass`.
- **Store entry points:** the screen key that the store opened from, or `launch`, `ad_offer`, `notification`,
  `out_of_currency`.

### FTUE steps

A step key says where the player is and what just happened: `<stage>_<what>_<past tense verb>`. Send a step when it
has happened, not when its screen opens. The shared numbers keep their keys in every game.

| `stepIndex` | Key | Sent when |
| --- | --- | --- |
| 10 | `boot_first_launch` | The app starts for the first time |
| 20 | `boot_loading_completed` | The first loading screen ends |
| 30 | `consent_completed` | The player answers a terms, privacy or tracking dialog. Skip the number if the game asks nothing. |
| 40 | `tutorial_started` | The first tutorial screen shows |
| 41 to 84 | `tutorial_<what>_<verb>` | Each tutorial action, in tens (50, 60, 70, 80), such as 50 `tutorial_move_learned` |
| 85 | `tutorial_skipped` | The player skips the tutorial. Then send 90. |
| 90 | `tutorial_completed` | The tutorial ends, completed or skipped |
| 100 | `first_match_started` | The first real round starts |
| 110 | `first_match_completed` | The first real round ends, won or lost |
| 120 | `first_reward_claimed` | The player takes the first reward |
| 130 | `home_reached` | The main menu shows for the first time |
| 140 to 190 | `first_<what>_<verb>` | The game's own firsts, in tens, such as 150 `first_upgrade_bought` |

- A step added later takes a free number between two tens: 55 between 50 and 60. No shipped step moves.
- The SDK sends each step number once, and keeps a record of it on the device. A call on every pass is safe.
- Steps can arrive out of order. The funnel counts players per step.

## The telemetry seam

In the gameplay assembly:

```csharp
public interface IAnalyticsRound { }

public interface IGameTelemetry
{
    IAnalyticsRound BeginRound(string mode, int? level);  // null is a valid answer
    void WinRound(IAnalyticsRound round, long score);
    void LoseRound(IAnalyticsRound round, long score);
    void QuitRound(IAnalyticsRound round);
    void FtueStep(string key, int index);
    void LevelReached(string track, int level);
    void FeatureUnlocked(string key);
    void ScreenShown(string key);
    void SceneLoadStarting(string scene);
}
```

`NullGameTelemetry` returns `null` from `BeginRound` and does nothing else. Every method accepts a `null` round. The
outcome is the method, never a parameter.

### The calls

| Seam call | Where | Do not |
| --- | --- | --- |
| `BeginRound(mode, level)` | Where the play unit starts: a match, a level, a wave. `level` is the position in the progression, 1 to 10000, or `null` when the game has no levels. | Pass a run seed or a total-wins count as a level. They have no bound. |
| `WinRound`, `LoseRound` | Where the result is known | Report a loss as a win. |
| `QuitRound` | On the pause-to-menu path and on a quit to the menu | Leave a round open. An open round makes every rate wrong. |
| `FtueStep(key, index)` | At each tutorial step, from `AnalyticsKeys` | Number a step outside the table. |
| `LevelReached(track, level)` | Where the player levels up on a track | Call it every frame or on a save load. The SDK sends every call. |
| `FeatureUnlocked(key)` | Where a mode, the shop or a mechanic unlocks | |
| `ScreenShown(key)` | At each screen change, with a shared screen key | Count a small dialog as a screen. A full-screen menu is a screen. |
| `SceneLoadStarting(scene)` | On the line before each `LoadScene` or `LoadSceneAsync` after the launch | Call it after a fade or a wait. The load time then leaves that part out. |

A round lasts one sitting. If a unit can be suspended for days, report the match or the level inside it. A resume
opens a new round.

### The adapter

In `Backend`. Wrap every call in `try`/`catch`, and log a warning on a failure. `VlitzServices.Analytics` is `null`
before `Initialize`: check it.

| Seam call | SDK calls |
| --- | --- |
| The boot | `RecordFtueStep("boot_first_launch", 10)` |
| `BeginRound` | `BeginRound(mode, level)`, kept in an `IAnalyticsRound` wrapper. Then `RecordFtueStep("first_match_started", 100)`. |
| `WinRound` | `CompleteRound(handle, "win", score, flush: true)`, then `RecordFtueStep("first_match_completed", 110)` |
| `LoseRound` | `FailRound(handle, score, flush: true)`, then `RecordFtueStep("first_match_completed", 110)` |
| `QuitRound` | `AbandonRound(handle, flush: true)` |
| `FtueStep` | `RecordFtueStep(key, index)` |
| `LevelReached` | `RecordLevelReached(track, level)` |
| `FeatureUnlocked` | `RecordFeatureUnlocked(key)` |
| `ScreenShown` | On a change of key only: `RecordSystemViewed(key)`. For `shop`: `RecordStoreOpened(previous key, or "launch")`. For the first key that is not `loading`: `RecordInitialLoad(key)` and `RecordFtueStep("boot_loading_completed", 20)`. For the first `home`: `RecordFtueStep("home_reached", 130)`. In a one-scene game, also the frame time label (`performance-and-errors.md`). |
| `SceneLoadStarting` | `BeginSceneLoad(scene)` |

- **`CompleteRound` means a win, whatever string it gets.** A loss goes to `FailRound`.
- **`flush: true` on each round end.** Queued events do not survive the process, and a missing end lowers the
  abandon rate on the hardest levels. If a round lasts only a few seconds, leave `flush` off: the platform allows 60
  reports per player per minute.
- **`RecordInitialLoad` once per launch**, on the first screen where the player can act, never on a splash screen.
  The SDK sets `new_install` or `cold`, and sends `warm` itself on each return from the background.
- Keep the round handle's `RoundId`. A leaderboard submit needs an idempotency key and does not make one.

## Register the FTUE steps

Call `ua.ftue.steps.set` with `gameSlug` and `steps`: one `{stepIndex, stepKey, sentWhen}` for each step that the build
sends. `sentWhen` is a short phrase, such as "the first level is won". The registered steps are per game, not per environment.

- The tool refuses a shared number with another key, a key in 41 to 84 without `tutorial_`, and a key in 140 to 190
  without `first_`. It refuses one key at two numbers.
- A registered number keeps its key. `rekey: true` changes it, only for a step that no build sent.
- The tool needs the capability `ua.ftue.manage`, which the Developer and Operator roles have. If it is refused,
  give the person the list of steps for an operator.

Read the registered steps back with `ua.ftue.steps.list`.

## Do not implement these

The server or the SDK sends them. A copy from the game counts each one twice, and nothing removes the extra rows.

- The platform's own events for a new player, a session start and a session end.
- `purchase.iap.completed`, `purchase.iap.failed`, `ad.rewarded`, ad revenue, IAP orders.
- The SDK's own events for a Vlitz rewarded ad that showed or failed, and the MAX user id.
- `client.purchase.started` and `client.purchase.failed` when the game buys through `Store.BuyAsync`.
- The SDK's own device events: a memory warning, a hang, a move to the background, an unclean exit, the exit
  reason, a failed connection and a recovered connection.

## Later, when the game needs them

- **Stalls:** `RecordFirstInput`, `RecordActionRejected`, `RecordStuck` and `RecordHintShown` explain where a first
  session drops. Each takes the current FTUE step.
- **Round detail:** `BeginRound(mode, level, reason, previous)` for a retry, `FailRound(round, cause, ...)` for the
  cause of a loss, and `RecordLoadout`.
- **A round that died with the process:** save `RoundId`, `Mode`, `StartedAt` and a last-seen server time in the save
  file. On the next launch, call `ResumeRound`, then `AbandonRound` with `endedAt`.

## Check

1. In Play mode, play from the boot to the main menu, through one round.
2. Call `await VlitzServices.Analytics.FlushAsync()` from a temporary development script. The answer says
   `accepted N, dropped 0`. `reporting disabled` means that the switch is off, or that the SDK did not see it yet.
3. Call `ua.metrics.client_events` with `gameSlug`, `environmentSlug`, `from` (the start of the day when the tester first opened the game,
   in Unix seconds) and `to` (now), and these `reads`:
   - `client.ftue.step` with `slice` `stepIndex`: each step that the build sent.
   - `client.round.started`, `client.round.completed`, `client.round.failed` with `slice` `stepIndex`.
   - `client.report.rejected` with `slice` `source`: no rows. A row names the reason for each dropped event.
4. Call `ua.metrics.ftue_funnel` with the same arguments. No step has `keyMismatch`.
5. Remove the temporary script.
