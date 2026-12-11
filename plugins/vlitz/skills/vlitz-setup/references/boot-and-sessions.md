# Boot, update gate and sessions

Read this file at step 8 of the setup skill. It applies to SDK 0.72.1.

## The session seam

In the gameplay assembly:

```csharp
public interface IPlayerSession
{
    bool HasSession { get; }
    string PublicId { get; }              // empty until a session starts
    bool ShowMaintenance { get; }         // the platform is closed, with an end time
    bool ShowOffline { get; }             // down, and not for maintenance
    event Action Changed;                 // any value above changed
    event Action<string> UpdateRequired;  // the build is retired; the argument is the latest version
}
```

`NullPlayerSession` has no session, an empty `PublicId`, both flags `false`, and raises nothing. The game reads the
session through the holder (`GameServices.Session`). No gameplay type names a Vlitz type.

## The boot

One `MonoBehaviour` in `Backend` (`VlitzBoot`), on a GameObject named `Vlitz` with `DontDestroyOnLoad`.

1. **`Awake`.** If the config asset is missing or its `environmentId` is empty, log one warning and disable the
   component. The game runs without a backend. Otherwise, call `VlitzServices.Initialize(Instantiate(config))`. The
   runtime copy keeps the editor from writing to the asset.
2. **Register the adapters** in the holder, right after `Initialize`: the session, the economy and the telemetry.
3. **Guard a second boot.** A scene reload that runs the boot again makes a second transport, and the gateway closes
   a user's ninth connection. Keep a static flag. A second `VlitzBoot` destroys itself.
4. **`Start`.** Start the boot task. Nothing waits for it.
5. **The boot task.** Call `Handshake()`, then `StartSession()`, each with a timeout of 10 seconds. On a failure,
   wait 2, 5, 15, 30 and 60 seconds, then every 60 seconds, and try again.
6. **Retry at once** when `VlitzServices.Transport.Reconnected` fires and no session exists.
7. **One `StartSession` at a time.** Keep a flag. A second call while one runs returns.
8. **Every failure is a warning**, never an error and never an exception into the game. An unreachable backend is a
   normal state.
9. **`OnDestroy`.** Unsubscribe from every event. Call `VlitzServices.Shutdown()` only when the application quits.

```csharp
private static async Task WithTimeout(Task call, string what)
{
    if (await Task.WhenAny(call, Task.Delay(TimeSpan.FromSeconds(10))) != call)
        throw new TimeoutException($"the {what} took more than 10 s");
    await call;   // surfaces the call's own exception
}
```

The worked example has a complete `VlitzBoot` with this ladder.

## The update gate

`Handshake()` returns a `VlitzHandshake` with `ForceUpdate`, `SoftUpdate`, `LatestVersion` and `InMaintenance`. It
is a snapshot at launch, not live state.

- **`ForceUpdate`:** raise `UpdateRequired` with `LatestVersion`, and do not start a session. The game plays as it
  did before the integration. Read `ForceUpdate` alone, never `CanPlay`: `CanPlay` also includes maintenance.
- **`SoftUpdate`:** keep the value for a later prompt. Do nothing else.
- **Fail open.** No connection, a timeout, a bad field and a disabled backend all mean "play". A malformed field
  reads as `false`.
- **Gate the front door, never a round.** A wall in the middle of a round destroys progress.
- The server compares `Application.version` with the environment's minimum versions, one number at a time. Keep
  the bundle version correct.

This setup shows no update wall, because a wall needs words and a store link. The report lists it as work for a
person. A controller for that wall goes on an always-active root: `Awake` does not run on a disabled GameObject.

The operator lever is `handshake.set` (`latestVersion`, `minVersion`, `softMinVersion`) and `handshake.maintenance`.
Do not change them in this setup.

## Maintenance and offline

Bind to `VlitzServices.Connection` and `VlitzServices.ConnectionStatusChanged`, not to the handshake.

- `ShowMaintenance`: the platform is closed. `VlitzServices.Maintenance` has the message and `TimeRemaining`.
- `ShowOffline`: down, and not for maintenance.
- They are never both true. A short deploy never shows as a broken network.
- There is no `Failed` state. A wrong environment id and a phone in a tunnel look the same. `DownFor` and `Attempt`
  tell them apart over time. `VlitzServices.RetryNow()` is for a "try again" button.

The session adapter copies `ShowMaintenance` and `ShowOffline` into the seam and raises `Changed`. This setup draws
no banner, because a banner needs words. The report lists it as work for a person.

## Sessions

- **`backgroundSessionMinutes`** equals the environment's `sessions.IdleTimeoutMinutes`, 30 by default. It decides
  when a return from the background is a new session. `0` turns the client restart off.
- After a long background period, the SDK starts a new session and reads currencies and inventory again before it
  raises `VlitzServices.SessionRestarted`.
- **`SessionRestartFailed` is a warning only.** The old tokens still work. Do not clear `HasSession` there.
- **The public id.** `VlitzServices.Client.PublicId` is set after `StartSession`. Support uses it to find the player
  in the Portal, and the client cannot fetch it later. Copy it into the seam. Show it on the settings screen when the
  game has one, as one line of small text. If the game has no settings screen, list it in the report.
- **Return context.** `VlitzServices.Client.PlaySessionStarted` fires once per play session, with `LocalDayChanged`,
  `TimeAway` and `DaysSinceInstall` from the server clock. Subscribe before the first `StartSession`. This setup does
  not use it. It is the hook for daily and comeback content later.
- **Server time.** `VlitzServices.Cache.GetServerTime()` returns the server's Unix seconds after the first handshake.
  Use it for anything that a player can gain by a change to the device clock.
- **An unknown token.** `allowNewAccountOnUnknownToken` is `true` by default: a token that the platform does not know
  makes a new anonymous account. Keep the default while the game's progress lives on the device.
- **Sign-out.** A game with accounts calls `VlitzServices.ClearPlayerState()` on sign-out. It drops the analytics,
  frame time and error queues. Await their `FlushAsync()` first to send the tail. It never clears the economy queue.

## Check

1. Enter Play mode. The console shows the handshake and a session, and no warning.
2. The settings screen, or the console, shows the public id.
3. Call `players.lookup` with `publicId`, `gameSlug` and `environmentSlug`. It finds the player.
4. Turn the network off, and enter Play mode. The game plays. The console shows one warning per outage, not one per
   attempt.
5. Turn the network on during Play mode. A session starts without a restart of the game.
