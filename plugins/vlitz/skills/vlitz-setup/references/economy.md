# Economy: currencies, items and reasons

Read this file at step 9 of the setup skill. It applies to SDK 0.72.1.

## The model

The game's save stays the authority for play. Vlitz mirrors each change:

- Each earn goes to the economy queue as a **grant**, under a **faucet** key (a reason that pays).
- Each spend goes to the queue as a **spend**, under a **sink** key (a reason that charges).
- Each item that the player gets to keep goes to the queue as a grant of one item, with its identity.

The game reads no balance from Vlitz, so a dead network changes nothing in play. The platform holds a real balance
and a transaction log per player, which the Portal and the economy reports read.

A game can later move to the server-authority model: reads are cached, spends go online through the store or
`Grants.SpendAsync`, and earns are queued. That is a gameplay change, not a part of this setup.

Do not send `RecordCurrencyGain` or `RecordItemSink` analytics events. They are for a game whose balances never
reach the platform. When the platform holds the balance, it records these events itself and refuses the client's.

## Live players

If a released build already has players with balances on their devices, stop and ask. The platform starts each
player at the currency's `startingAmount`. A mirrored spend above that balance fails with `InsufficientFunds`, and the
queue keeps it. An opening balance needs a decision. A game in development resets its test saves instead.

## Configure the Development environment

Pass `gameSlug` and `environmentSlug` on each call. A write on an unprotected environment needs no approval.

1. **Currencies.** Call `rewards.types.create` with `kind` `currency`, `name`, `displayName`, `category` and
   `startingAmount` (the balance that a new player starts with in the game).
   - `name` is the client key: the game's own name for the balance, in lowercase snake_case, such as `coins`.
   - `category` is `Soft` for an earned currency. `Hard` is for a currency that real money buys, and needs
     `usdValue`: the price of one unit in US dollars. A game that sells nothing yet uses `Soft`.
   - A new environment has template types: `gems`, `credits`, `energy`, `cores`, `fragments`, `characters` and
     `modules`. Use a template that has the game's name. Disable the others with `rewards.types.disable` (the
     `typeId` comes from `rewards.types.list`).
2. **Item types.** Call `inventory.type.create`. Leave out `backingTypeKey`: a codeless type is what a game wants.
   - **An ownership set** (skins, characters, unlocks): `storageType` `Stackable`, with one identity field:
     `{"name": "itemId", "fieldType": "String", "isStackKey": true, "required": true}`.
   - **A consumable** (potions, boosters): `storageType` `Stackable`, with a quantity field:
     `{"name": "quantity", "fieldType": "Int", "isQuantity": true}`. When several kinds share the type, also add the
     identity field above.
   - The identity field is essential. Without it, every grant of the type makes the same anonymous row.
   - Fields are append-only. `inventory.field.obsolete` retires a field, but its tag stays reserved. Get the fields
     right on the first call.
3. **Reasons.** Call `economy.faucets.add` for each earn reason, and `economy.sinks.add` for each spend reason.
   - A key is `<area>.<what>` in lowercase: `round.reward`, `daily.bonus`, `ad.reward`, `shop.purchase`, `upgrade.cost`.
   - Give each place in code that you will read apart its own key. Keep ad rewards apart from round payouts, and a
     starter grant apart from everything.
   - A faucet key never authorizes a spend. A reason used in both directions goes in both lists.
4. **Ceilings.** The platform refuses one grant over `economy.clientGrantMaxAmountPerCall` (1000 by default), and
   one spend over `economy.clientSpendMaxAmountPerCall` (1000 by default). The queue drops such an entry. If the
   largest amount from step 3 of the setup skill is above 1000, call `parameters.set` with the namespace `economy`
   and a round value above it. The daily total per player and currency is `economy.clientGrantDailyAmountCap`
   (100000 by default). Raise it the same way if a tester can earn more in one day.
5. **The client grants switch.** `ClientGrantsEnabled` from `games.list` must be `true`. While it is off, the queue
   drops every entry as `Disabled`. No MCP tool sets it. A person turns it on in the Portal: **Admin ▸ Games ▸ Edit ▸
   Allow the client to grant currencies and items**. It is per game. Production stays closed because its reason
   lists stay empty. Put this step in the plan, and do the client check only after it is on.

Read each write back: `rewards.types.list`, `inventory.type.list` with `inventory.field.list`, `economy.faucets.list`,
`economy.sinks.list`, and `parameters.get` with the namespace `economy`.

## The economy seam

In the gameplay assembly:

```csharp
public interface IEconomyMirror
{
    void Earned(string reason, string currency, long amount, string key);
    void Spent(string reason, string currency, long amount, string key);
    void ItemOwned(string reason, string itemType, string itemId, string key);
}
```

`NullEconomyMirror` does nothing. Keep the names in one static class, `EconomyKeys`: each currency name, each item
type, each faucet key and each sink key. The EditMode test checks that each value matches `^[a-z0-9_.]{1,64}$`.

### The calls

Add one line beside each place that changes a saved balance or gives a kept item, after the game applied the change:

```csharp
coins += reward;
GameServices.Economy.Earned(EconomyKeys.RoundReward, EconomyKeys.Coins, reward, $"round-{roundId}");
```

- **Derive the key from what the player did:** a round id, a level and its attempt, a shop item and its purchase
  count. If the act has no id, keep a counter in the save file. Increase it in the same save write as the balance,
  and use `<reason>-<counter>`.
- Send a positive amount only. Skip an amount of zero. The method gives the direction, never the sign.
- Do not call the seam for a value that the game computes again on load, such as a balance that it reads back.

### The adapter

In `Backend`:

```csharp
public void Earned(string reason, string currency, long amount, string key)
    => Queue(ClientEconomyEntry.Currency(ClientEconomyEntryKind.Grant, reason, currency, amount, key));

public void Spent(string reason, string currency, long amount, string key)
    => Queue(ClientEconomyEntry.Currency(ClientEconomyEntryKind.Spend, reason, currency, amount, key));

public void ItemOwned(string reason, string itemType, string itemId, string key)
    => Queue(ClientEconomyEntry.Item(ClientEconomyEntryKind.Grant, reason, itemType, 1,
        new Dictionary<string, object> { ["itemId"] = itemId }, key));

private static void Queue(ClientEconomyEntry entry)
{
    try { VlitzServices.EconomyQueue?.Enqueue(entry); }
    catch (Exception e) { Debug.LogWarning($"[Vlitz] economy entry not queued: {e.Message}"); }
}
```

- The queue keeps entries in a file under `Application.persistentDataPath`, so they survive a relaunch. It flushes
  on reconnect and on a timer, and keeps the order. The game calls no flush.
- The boot subscribes to `VlitzServices.EconomyQueue.EntryApplied` and `EntryDropped`, and logs each one in a
  development build.
- If the game has accounts, set `VlitzServices.EconomyQueue.Owner` on sign-in.

| Result | What the queue does |
| --- | --- |
| `Granted`, `Replayed` | Retires the entry. `Replayed` means the key was already served, and the player was paid once. |
| `AmountRejected`, `UnknownReason`, `UnknownItem`, `AttributeRejected`, `ItemNotSpendable`, `EntryKeyConflict`, `Disabled` | Drops the entry, logs an error and raises `EntryDropped`. A retry never changes these. Fix the configuration or the build. |
| `InsufficientFunds`, `CapReached`, a transport failure | Keeps the entry. |
| `RateLimited` | Waits, and never retries in a loop. |

## Traps

- An undeclared reason is refused. Each reason in `EconomyKeys` must be in the matching list on the environment.
- Only a stackable item type can be spent. A spend of a unique type is `ItemNotSpendable`.
- Items are never removed. The platform has no delete, and the SDK has no remove.
- A grant line with no identity attribute makes an anonymous row that nobody can name.
- `InsufficientFunds` keeps the entry. If the mirror and the save disagree, spends wait in the queue. Find the earn
  that the game did not mirror.
- The reason lists and the ceilings are per environment. Staging and Production need their own, later, through the
  promote tools. This setup does not write them.

## Later: a game that reads its balances from Vlitz

This is the server-authority model. It is a gameplay change, and this setup does not make it. When the person asks
for it, these rules apply:

- **Subscribe to both pushes:** `VlitzServices.Currencies.Updated` and `VlitzServices.Inventory.Updated`. Each one
  fires after any change to its set, from a refresh or a push. `BalanceChanged` and `ItemChanged` name the one
  currency or item that changed. Without the inventory push, a store purchase grants on the server, and the player
  sees nothing until a later read.
- **Guard your own echo.** A refresh and a grant of the game's own also raise the events. A re-sync on those loops.
  Keep a counter around each call.
- **Read through the manager** (`RefreshAsync`, `EnsureLoadedAsync`), not the raw client. The manager writes the
  cache.
- **A failed read is not an empty read.** On a failure, pass `null` to the caller, and the caller keeps its mirror.
  Otherwise one bad socket clears the player's inventory.
- **No outbox for a discretionary spend.** A failed spend is refused, and the player can press again. Only earns
  queue.
- Subscribe and unsubscribe. A push can arrive during a sync, so guard re-entry. Throttle the pulls on focus and
  resume, never the pulls at boot, on a push or at a settle.
- To find which half is broken when the server sent a change that the client never showed:
  `VlitzServices.Transport.OnAnyUnsolicitedMessage((data, response, type) => ...)` records every push. A silent socket
  during a known server change proves that the server sent nothing.

## Check

1. In Play mode, earn, spend, and get an item.
2. Read the console: each entry reports `EntryApplied`. No entry reports `EntryDropped`.
3. Call `players.lookup` with the player's `publicId`, `gameSlug` and `environmentSlug`. For a save made after the
   integration, each balance in `Currencies` equals the game's balance. Each kept item is in `InventoryItems`, with
   its `itemId` in `InventoryAttributes`. `PlayerTransactionLog` shows each reason.
4. Turn the network off, earn, and turn it on again. The entry lands after the reconnect.
