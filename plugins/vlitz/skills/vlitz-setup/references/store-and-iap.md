# Store and in-app purchases (optional lane)

Do this lane only when the person asks. It applies to SDK 0.72.1. The economy lane comes first: a purchase grants a
currency or an item, and the item type needs its identity field.

## The model

The store is the one place where the server is the authority in this setup:

- The **catalog** owns commerce: price, stock, per-player limits.
- The game's **ScriptableObjects** own presentation: art, names, words. Keep art and words out of the catalog.
- The client names **what** it wants, never what it costs. The server prices the item, checks the balance, debits and
  grants in one transaction under a per-player lock.

A virtual purchase through the store moves the balance on the server. In the mirror model of the economy lane, the
game must then read that balance for that currency, or keep store purchases to items and real money. Decide this with
the person before the lane starts. It is a gameplay decision.

## Configure the Development environment

Pass `gameSlug` and `environmentSlug` on each call.

### The catalog

Call `store.manage` with `action` `versions.publish`. A version is published whole (sections, rows, items), and
`activate: true` makes it the live front.

```jsonc
{
  "action": "versions.publish", "version": "<game>-v1", "activate": true,
  "sections": [{
    "code": "skins", "title": "SKINS", "ordering": 0,
    "rows": [{ "ordering": 0, "items": [{
      "code": "skin_retro",               // the game's own id: how the client finds the item
      "title": "THE RETRO", "description": "Cosmetic only",
      "costType": "Virtual", "costCode": "gems", "cost": 250,
      "totalStock": -1,                   // -1 is unlimited
      "purchaseLimitType": "Lifetime", "purchaseLimit": 1, "ordering": 0,
      "rewards": [{ "type": "inventory", "key": "skins", "amount": 1,
                    "attributes": [{ "key": "itemId", "value": "skin_retro" }] }]
    }]}]
  }]
}
```

- The item shape is untyped in the tool schema. Publish a throwaway version first, and read it back with
  `versions.get`, to confirm the casing and the enum names.
- Codes are the game's and stay stable. A server `ItemId` changes across versions: never save one.
- Reward attributes must match the item type's fields exactly. An unknown field returns `AttributeRejected`.
- `Lifetime` limits count by code. A republish keeps them.
- `versions.clone` does not activate by default. `versions.publish` does.
- Check through the store front, not only the tool that wrote the version.

### Real money

The store dictates the order. The Play Console makes no in-app product until an uploaded build declares
the Play billing permission (`BILLING`), and a Play product id is permanent: it cannot be renamed or deleted.

1. Add `com.unity.purchasing` 5.4.3 or newer to the project. Ship the client lane below. Upload a build to a Play track.
2. Agree the product ids with the person, and pin them in a test. Create the products in the Play Console.
3. Call `store.skus.manage` with `action` `save`, one row per product and platform: `code` (what an IAP offer names
   in its `costCode`), `platform` `Android`, `productId` (the Play id), `productType` (`Consumable`,
   `NonConsumable` or `Subscription`), `referencePriceMinor` and `referenceCurrency`.
4. Publish the catalog offers: `costType` `Iap`, `costCode` the SKU code, `cost` the reference price in minor units.
5. Call `store.iap.settings` with `iapEnabled` `true`, `googlePackageName` (the game's package), and
   `googleValidationMode` `Both`. On the Development environment, set `allowSandboxReceipts` `true`. Keep it off
   where real players are.
6. A person enters the store's validation keys in the Portal: **LiveOps ▸ Store ▸ Settings**. They are
   write-only, and no MCP tool sets them.

- `productType` decides consume or acknowledge on Google. A consumable saved as non-consumable cannot be bought
  twice.
- An IAP offer whose SKU is missing for the session's platform removes the whole IAP section, with no error.
- `store.skus.list` reads the SKUs with a coverage report.

## The client

The store seam, in the gameplay assembly:

```csharp
public interface IStorePurchase
{
    bool Online { get; }
    void RefreshCatalog(Action<bool, IReadOnlyList<StoreOffer>> onResult);   // StoreOffer is a gameplay type
    void Buy(string code, Action<StorePurchaseOutcome> onResult);            // so is StorePurchaseOutcome
    bool IsPurchasable(string code);
    string LocalizedPrice(string code);
    event Action<string> Granted;   // the code; fires for a purchase that lands on a later launch too
}
```

The adapter uses `VlitzServices.Store`. The SDK's own scripting define symbols (`VLITZ_UNITY_IAP`) exist only inside
the SDK's assemblies. Guard the adapter's IAP code with a `versionDefines` entry on `<Game>.Backend` for
`com.unity.purchasing`, so that the backend still compiles without the package.

- **At boot, before the store opens,** call `Store.SetIapProvider(new Vlitz.Store.Providers.UnityIapStoreProvider())`,
  and subscribe to `Store.PurchaseGranted`. Keep it subscribed for the whole run.
- **One call buys both kinds:** `Store.BuyAsync(code)`. Handle each `StoreBuyStatus`: `Granted`, `Refused` (read
  `PurchaseResult`), `Offline`, `Cancelled`, `Pending` (never "failed") and `NotPurchasableHere`.
- **Let the SDK own Unity IAP.** It fetches the SKU set, connects, calls `FetchPurchases()` after the products
  arrive and on each return to the foreground, and confirms a native order only when the player owns it. Do not
  create a second `StoreController`.
- **Grant in `PurchaseGranted`.** A purchase that the app did not finish before it was killed lands on a later launch,
  and only the event reports it. For a grant that `BuyAsync` also returns, `record.HasWaitingBuyer` is set: skip the
  second popup.
- **Hide what the build cannot sell.** `Store.IsPurchasable(code)` is `false` for an IAP item with no provider, no SKU
  or no store price. `Store.GetLocalizedPrice(code)` is the price that the payment sheet charges. Repaint on
  `IapAvailabilityChanged`.
- **No offer, no card.** A missing offer means that the server does not sell that item to that player now.
- **A failed catalog read keeps the previous offers.**
- **Items arrive by push,** not in the purchase answer. Code that must run "on purchase" (an auto-equip) waits for the
  inventory update.
- **Do not mirror a store grant.** The server already holds it. The game adds it to its save, and does not call the
  economy seam for it. A mirrored copy pays the player twice on the server.
- **One stable idempotency key per player action.** A timeout is not a failure to buy: the purchase can be complete,
  and the same key makes a second tap safe. The SDK keeps the key of an IAP purchase on disk until it has an answer.
- The SDK sends `client.purchase.started` and `client.purchase.failed`. The game sends `RecordStoreOpened` only,
  through the telemetry seam.

### What the player reads

- Never remove the way out, not even during a wait.
- A pending answer starts with the fact that the player paid. It is not an error.
- A refusal says "nothing was added", never "nothing was charged".

## Test without real money

Google Play has no sandbox store. It has licence testers, who buy with a test card that is never charged.

1. In the Play Console, open **Setup ▸ License testing**, and add each tester's Google account.
2. Add the same accounts as testers on a track. Internal testing is the fastest.
3. Get the app from its Play track. A build that is copied to the device by hand gets no test purchases.
4. Checkout must show "Test card, always approves".
5. `allowSandboxReceipts` is `true` on the Development environment.

The editor has no native store. An editor-only fake of the store seam (a placeholder price, an immediate success)
helps with layout. The real adapter takes priority when a session exists.

## Check

1. `store.skus.list` covers each product on `Android`.
2. A licence tester buys each product from a Play build. `PurchaseGranted` fires once, and the balance or the item
   arrives.
3. `players.lookup` shows the grant for the tester's public id.
