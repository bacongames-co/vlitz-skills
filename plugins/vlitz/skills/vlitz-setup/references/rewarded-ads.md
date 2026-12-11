# Rewarded ads (optional lane)

Do this lane only when the person asks. It applies to SDK 0.72.1. It needs an AppLovin MAX account, and console
work that has a long lead time.

## The model

The platform owns the placements, cooldowns, caps and rewards. The SDK owns the ad-view lifecycle. The game owns the
button and the ad network. The client never grants: the rewards on a result are for display, and the balance moves
on the normal push.

`AdsManager` starts on `NoopAdProvider`, which reports every placement unavailable. So the seam can ship before the
ad network, and the surfaces stay hidden.

## Install the ad network

1. Install AppLovin MAX as a **UPM package**, `com.applovin.mediation.ads`, 8.0.0 or newer. The SDK's
   `AppLovinMaxAdProvider` compiles only then. A `.unitypackage` import puts MAX in `Assembly-CSharp`, which a
   package assembly cannot reference, and the adapter does not compile. Move MAX to UPM, or implement
   `IVlitzAdProvider` in `Backend`.
2. Set the AppLovin SDK key in **AppLovin ▸ Integration Manager**.
3. **Each network needs two halves:** its adapter package in `Packages/manifest.json`, and the network mapped on the
   ad unit in the MAX dashboard. One half without the other fails with no message, as a smaller waterfall.
   - Adapter packages are per platform: `com.applovin.mediation.adapters.<network>.android`. `google` is AdMob,
     `facebook` is Meta, `unityads` is Unity Ads. List the registry instead of a guess:
     `https://unity.packages.applovin.com/-/v1/search?text=applovin&size=100`.
   - Each adapter adds exactly one line to `mainTemplate.gradle`. Run **Force Resolve** after each change, and
     compare the template. The difference proves that the adapter is in the build.
   - The resolver cannot create `Assets/Plugins/Android`. Create the folder before the first native dependency.
4. **The Google adapter needs the AdMob app id** in MAX's settings. With the field empty, MAX logs an error and
   writes nothing. The build uploads, then crashes on the device when the ad lane starts. `games.identity` gives the
   game's `admob_app_id`.
5. Never install a second mediation SDK beside MAX, and never the standalone Unity Ads package beside the MAX Unity
   Ads adapter. The build fails on duplicate classes.

## Consent

Consent must reach the network before it initializes. The SDK ships no consent UI and no tracking prompt.

| The build | Pass to `InitializeAsync` |
| --- | --- |
| AppLovin's Terms and Privacy Policy Flow, or another consent platform | `VlitzAdsConsent.Unset`. The form owns the answer. |
| The game's own dialog | `new VlitzAdsConsent(hasUserConsent: answer)` |

- A value passed on top of a consent platform can hide the form. That loses Google and Meta ads in the EEA and the
  UK, and the build looks healthy elsewhere.
- The flow is build-time configuration, in `ProjectSettings/AppLovinInternalSettings.json`. Its privacy policy URL
  must be a real page.
- The flow off and `Unset` together means that nothing sets consent. Do not ship that pair.
- After the form ran, `ads.IsNetworkUserConsentSet` is `true`. `null` means that the provider cannot answer.
- The provider refuses to initialize for an age-restricted player.

## Configure the Development environment

Placements are rows in the versioned `ad_placements` config. Read them with `ads.placements.list`. Change them with
`configs.export`, `configs.import` and `configs.version.publish`. An import replaces every row, so pass all of
them. A new environment has one disabled example row.

- `networks` is a map keyed by platform: `{"Android": {"network": "AppLovin", "adUnitId": "<the MAX ad unit id>"}}`.
- `rewardItems` lines use `key`, the currency or item type name: `{"type": "currency", "key": "coins", "amount": 15}`.
  A line with `name` resolves to an empty currency, and the grant fails.
- `rewardKind`: `0` none (a gameplay effect, such as a retry or an extra life), `1` fixed items, `2` a reward group,
  `3` an effect that another module handles.
- `verificationMode`: `0` none, `1` preferred, `2` required. `1` grants without the server callback when the callback
  does not arrive. Use `1` on the Development environment with test ads, because a test ad fires no server
  callback. Use `2` wherever a real player can reach the placement.
- A reward with no fixed amount ("double the round reward") does not go in a placement. The server computes it, or
  the placement waits.
- After a publish, read `ads.placements.list` again, and check the values that you changed and the ones that you did
  not.

Two credentials complete the lane, both console work for a person:

- The AppLovin SSV (server-side verification) key, in the platform's ad-network credentials. `ads.credentials.hints`
  shows whether it is set.
- The server-side callback URL on each ad unit in the AppLovin dashboard. It is per environment.

Without them, a placement that requires verification stays pending, and expires without a grant.

## The client

The ad seam, in the gameplay assembly:

```csharp
public interface IRewardedAds
{
    bool IsOffered(string placement);                 // display data only
    void Show(string placement, Action<AdOutcome> onResult);   // AdOutcome is a gameplay type
    void ShowMediationDebugger();                    // for a development screen
    event Action Changed;
}
```

The SDK's own scripting define symbols (`VLITZ_APPLOVIN`) exist only inside the SDK's assemblies. Guard the
adapter's MAX code with a `versionDefines` entry on `<Game>.Backend` for `com.applovin.mediation.ads`, and add the
MAX assembly to its references. The backend then still compiles without the package.

The adapter uses `VlitzServices.Ads`, after the session starts:

```csharp
var ads = VlitzServices.Ads;
ads.SetProvider(new Vlitz.Ads.Providers.AppLovinMaxAdProvider());
await ads.InitializeAsync(VlitzAdsConsent.Unset);
await ads.EnsureLoadedAsync();
```

- **`IsAvailable(key)` is display data.** Read it again on `ads.Updated`. Never skip the show because it is `false`:
  the server decides on each attempt.
- **Preload, or nothing renders.** `EnsureLoadedAsync` reads the placements. It does not ask the network for an ad.
  Call `ads.PreloadAsync(placementKey)` when the placements arrive, after each show, on a return from the
  background, and on a backoff (10, 30 and 90 seconds, then a few minutes) while an offered placement has no ad.
  Skip a placement whose `UnavailableReason` is `PlacementDisabled`. A placement on cooldown still needs an ad.
- **Show:** `await ads.ShowRewardedAsync(placementKey)`. It never throws for a normal outcome: cooldown, cap, no fill
  and an early close are results.
- **`VerificationPending` is a success.** The player earned the reward, and the network callback has not arrived. Show
  "reward on its way". Do not call `Ads.Complete` again. `ads.RewardGranted` fires once per view when the grant
  lands, and `ads.PendingRewardLost` when it expires.
- **No fill hides the surface.** An empty ad unit id means no fill. Do not draw the button.
- **The Mediation Debugger** (`MaxSdk.ShowMediationDebugger()`, in the adapter, after initialization) shows whether
  each network's adapter started. No fill hides a dead adapter, so make the debugger reachable from a development
  screen before the first store build.
- **Telemetry:** the game sends `RecordAdOffered(placement, "rewarded")` when an offer becomes visible, not from a
  render path. The SDK sends `shown` and `failed` for a Vlitz rewarded ad, and sets the MAX user id. Interstitials
  and banners that the game shows through MAX directly need all three events from the game.
- **Do not mirror an ad reward.** The server grants it. The game adds it to its save only.

## Check

1. Register the test device in MAX ▸ Test Mode, with its Google advertising id.
2. In a development build, open the Mediation Debugger. Every network shows as initialized.
3. A test ad plays, and the reward reaches the balance. `players.lookup` shows it.
4. The server callback needs real fill. Prove it with one real ad before a placement uses `verificationMode` `2`.
