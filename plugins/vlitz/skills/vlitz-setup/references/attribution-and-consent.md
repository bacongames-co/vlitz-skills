# Campaign attribution and consent (optional lane)

Do this lane only when the person asks. It applies to SDK 0.72.1.

## What it does, and what it does not do

- **The attribution claim** tells Vlitz which campaign brought a new player. Without it, every new player is
  organic in Vlitz, while the count of new players still looks right.
- **It does not change Meta, Google or TikTok numbers.** Those networks attribute their own conversions, and their
  counts and spend reach the platform on the server side. Meta optimizes; Vlitz measures. These are two lanes, not
  a choice.
- **Conversion consent** tells the platform whether it may send the player's in-game conversions to ad networks.

## The attribution claim

The SDK has no native dependency. On Android, the game adds the Google Play referrer library, calls it, and
gives the SDK the result. In `Backend`, before the first `StartSession`:

```csharp
VlitzServices.Client.Attribution = VlitzAttributionClaim.FromInstallReferrer(
    details.InstallReferrer,
    hasDeviceConsent: deviceConsent,
    referrerClickTimestampSeconds: details.ReferrerClickTimestampSeconds,
    installBeginTimestampSeconds: details.InstallBeginTimestampSeconds);
```

- **Send it on every launch. Never detect a first launch yourself.** The server reads the claim only when it creates the
  player. A late claim is harmless.
- **Build it fresh each launch,** and store nothing.
- **Pass both timestamps.** A Play referrer stays on the device after the game is removed. Without the click time,
  the same game on that device months later is credited to the old campaign again. A `0` counts as missing.
- **`hasDeviceConsent` defaults to `false`, and `false` is safe.** Without it, the platform makes no hashed device id.
  The click id and the referrer still work.
- iOS or web: `VlitzAttributionClaim.FromDeepLink(url, hasDeviceConsent: deviceConsent)`. A web game passes the
  landing page's query string to `FromInstallReferrer` instead, because `FromDeepLink` drops every `utm_*` value.

The referrer lookup is asynchronous. Give it a timeout of a few seconds, so that it never holds the session back. On a
timeout, start the session without a claim.

## Conversion consent

The platform can send in-game conversions to Meta, Reddit and Google from its own records. It follows the player's
latest answer:

```csharp
VlitzServices.Client.ConversionConsent = storedAnswer;   // null when the player never answered
await VlitzServices.Client.StartSession();

// When the player chooses again, in the privacy settings:
await VlitzServices.Client.SetConversionConsent(VlitzConversionConsent.Refused);
```

| Value | Effect |
| --- | --- |
| `Granted` | Conversions are sent. |
| `Refused` | Nothing is ever sent, in any country. |
| `Unknown` | Nothing is sent in the EEA, the UK or Switzerland. Elsewhere, conversions are sent unless the player refuses. |

- Map a refusal and a withdrawal to `Refused`, never to `Unknown`.
- The game saves the answer itself, and sets `ConversionConsent` again on each launch.
- Device consent and conversion consent are separate. A player can allow one and refuse the other.
- The sends also need, per environment: `conversions.enabled` and `conversions.eventSourceUrl` in Parameters, rows
  in the `ad_conversions` config, and the network's conversions integration. That is a decision for the person and
  their counsel. This lane does not turn it on.

## The game's own attribution SDK

If the game ships an attribution SDK (the Meta SDK, for example), report its final state once per launch, through
the telemetry seam:

```csharp
analytics.RecordAttributionSdkStatus("active", "meta");                    // the init callback arrived, and the launch call ran
analytics.RecordAttributionSdkStatus("skipped", "meta", "no_client_token"); // a gate refused the start
analytics.RecordAttributionSdkStatus("failed", "meta", "init_timeout");    // no callback in time
```

- The reason is a fixed key: `not_android`, `no_app_id`, `no_client_token`, `disabled`, `init_timeout`,
  `callback_lost`, `init_error` or `activate_error`. Map the game's states to it in one function. Never send an
  exception message or an id.
- Give the SDK's init a timeout. An init that never calls back is the failure that this event exists for.
- Initialize the Meta SDK after the first scene loads. `FB.Init` before any scene exists loses its loader object, and
  the launch is never logged.
- Do not report purchases or economy events from the client to an ad network. The server records both from
  validated receipts. Check the vendor's automatic logging defaults.

## Check

1. On a clean device, get the game from its Google Play listing, through a listing link with the `referrer`
   parameter `utm_source=setup_check&utm_campaign=setup_check`, encoded.
2. Call `ua.metrics.client_events` with `gameSlug`, the `environmentSlug` that the build names, `eventName`
   `client.ftue.step`, `dimension` `campaign`, and `from` and `to` around the day of the check. The campaign `setup_check` has a row.
3. If the game ships an attribution SDK: call `ua.metrics.client_events` with `eventName`
   `client.attribution.sdk_status` and `slice` `source`. Each launch has one `active` row.
