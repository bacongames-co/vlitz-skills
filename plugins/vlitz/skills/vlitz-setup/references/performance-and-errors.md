# Frame time and error reporting

Read this file at step 10 of the setup skill, after `telemetry.md`. It applies to SDK 0.72.1.

## Frame time

`VlitzServices.Performance` samples frame times and sends one row per **span**: one screen label, in the foreground.
A span ends on a label change, on background, on quit, or at 300 seconds. The platform uses the rows to find the
device models and screens that play badly.

### Turn it on

Call `parameters.set` on the Development environment with the namespace `performance`, the key
`performance.clientReportEnabled` and the value `true`. Read it back with `parameters.get`. The switch is a latch:
the SDK learns of the change at the next handshake.

`performanceTelemetryEnabled` in `VlitzConfig` is `true` by default. Keep it. When it is `false`,
`VlitzServices.Performance` is `null`.

### Screens

- **A game whose screens are Unity scenes writes no code.** The sampler uses the scene name.
- **A game with several screens in one scene labels them** with `Performance.MarkScene(label)`, from the shared
  screen keys in `telemetry.md`. Use a screen, not an instance: `inventory`, not `inventory-run-8134`.

The SDK opens a span again under the Unity scene name when the switch re-arms, after a return from the background,
and on a real scene change. So the label must be checked every frame, not only on a change. In the boot's `Update`,
with the last key from `ScreenShown`:

```csharp
private void MarkSpan(string label)
{
    PerformanceManager perf = VlitzServices.Performance;   // null when turned off in VlitzConfig
    if (label == null || perf == null || !perf.IsReporting || !perf.IsSampling) return;
    if (perf.CurrentScene == label) return;                // the span already carries it
    try { perf.MarkScene(label); }
    catch (Exception e) { Debug.LogWarning($"[Vlitz] frame time label: {e.Message}"); }
}
```

### What the numbers mean

- Frame time in milliseconds, never frames per second. Each span sends a histogram of eleven buckets.
- The first frame of each span is discarded, so load time is not in this data. `RecordInitialLoad` and
  `BeginSceneLoad` measure it (`telemetry.md`).
- `Time.timeScale` changes nothing. The sampler reads unscaled time.
- Each span carries `Application.targetFrameRate`. Mobile Unity runs at 30 frames per second when the game sets no
  target. Do not change it in this setup, because it changes how the game plays. Report the value.
- `ClearPlayerState()` drops the queued spans. Await `Performance.FlushAsync()` first on a sign-out.

### Check

1. In Play mode, move through three screens.
2. Read `IsReporting`, `CurrentScene` and `QueuedCount` on `VlitzServices.Performance` from a temporary development
   script. `CurrentScene` follows each screen.
3. Call `await VlitzServices.Performance.FlushAsync()`. The answer has `Enabled` `true`.
4. Call `ua.metrics.performance` with `gameSlug`, `environmentSlug`, `from`, `to` and `slice` `scene`. Each screen
   has a row.
5. Remove the temporary script.

## Error reporting

`VlitzServices.Initialize` adds a log handler. After that, the SDK captures each uncaught exception on any thread,
groups it, counts it, and files it as an incident in the Portal. The common case needs no code.

### Turn it on

Call `parameters.set` on the Development environment with the namespace `diagnostics`, the key
`diagnostics.clientReportEnabled` and the value `true`. Read it back with `parameters.get`.

### Defaults to keep

- `errorReportingEnabled` `true`, and `capturedLogTypes` `Exception` only. Most code uses `Debug.LogError` for
  expected conditions. A capture of those sends a flood that hides the real defects.
- `captureInEditor` is `true` by default. Set it to `false` in the config asset after the check below. A developer
  throws exceptions all day, and none of them comes from a player.

### Limits

- **Managed faults only.** An iOS signal, an Android NDK abort or a native IL2CPP fault produces nothing. If the game
  has Crashlytics or Sentry, keep it. They do not conflict.
- A fault that kills the process goes to a spool file, and is sent on the next launch, under the player signed in
  then.
- The SDK keeps at most 25 distinct faults per session. A loop that throws 4000 times sends one report.
- The SDK filters out its own errors. A fault in the SDK is a bug report, not an incident.

### Optional

- `VlitzServices.Errors.Leave("opened store")` adds a breadcrumb. The last 20 travel with the next new fault. Never
  put private data in a breadcrumb: the SDK sends it as it is.
- `VlitzServices.Errors.SetScrubber(text => ...)` cleans each fault before it is sent. Use it if the game writes a
  player name into a message. The SDK already removes email addresses and absolute build paths.
- `VlitzServices.Errors.Report(e, context)` files an exception that the game caught.

### Check

1. In Play mode, from a temporary development script, call
   `VlitzServices.Errors.Report(new System.Exception("vlitz setup check"), "setup")`, then
   `await VlitzServices.Errors.FlushAsync()`.
2. Call `incidents.list` with `gameSlug`, `environmentSlug` and `source` `Client`. The incident is there, with the
   Editor platform.
3. Remove the temporary script. Set `captureInEditor` to `false` in the config asset.
