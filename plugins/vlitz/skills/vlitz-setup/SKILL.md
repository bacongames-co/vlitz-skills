---
name: vlitz-setup
description: Add the Vlitz Unity SDK to a Unity game - install it from npm, connect the game to its Vlitz environment, wall the backend code off in its own assembly with a test that holds the wall, and add a boot that never blocks the game. Use when a game starts its Vlitz integration, or to check an existing integration against the current guide.
---

# Vlitz setup

The rules are in `vlitz.docs.getting-started`. Read it first, every time: sections 0 to 3 for this
skill, and the troubleshooting section at the end. This skill gives the order of work and the checks.
When the guide and this skill disagree, the guide is correct.

Show each change before you write it. Do not change gameplay code beyond the seams in step 3.

## 1. Know the game

1. Call `games.identity` with the game. It gives the package name and the game's records.
2. Call `environments.list`. A game has an environment per stage (for example develop, staging and
   production). Each build uses one of them.
3. Ask the person which environment this build reports to. Do not choose for them.

The client never gets the game id. It gets the environment id only.

## 2. Install

Follow the guide's Install section exactly. In short:

- Add the npm scoped registry and the `com.vlitz.sdk` dependency to `Packages/manifest.json`, with an
  **exact** version. Readiness reads `Packages/manifest.json` and `Packages/packages-lock.json`, and a
  range or a branch fails it.
- Add NativeWebSocket at the commit the guide names.
- Add an optional assembly's package (IAP, ads, notifications) only when the game uses that system. The
  matching Vlitz assembly compiles only when its package is present.
- Never copy the SDK into `Assets/`.

Let Unity resolve the packages, and read the console. Fix every compile error before step 3.

## 3. The backend wall

Before any backend code, follow the guide's section 2:

1. A `Backend` folder with its own asmdef. It is the only assembly that references `Vlitz.Sdk`. Set
   `autoReferenced: false`.
2. For each capability (session, wallet, store, ads): an interface in the gameplay assembly, an adapter
   in `Backend`, and a `Null*` implementation that behaves like the game before the integration.
3. On the gameplay asmdef: `overrideReferences: true`, with an allowlist of the precompiled DLLs that
   gameplay may use. A loose vendor DLL is otherwise visible to every assembly.
4. An EditMode test that reflects over the gameplay assembly's references and fails on any vendor name
   (`Vlitz`, the ad network, the attribution SDK). The compiler holds the wall today; the test holds it
   when the next vendor DLL arrives.

Run the EditMode tests. They must pass with no network.

## 4. The config

1. Create the `VlitzConfig` asset (Assets ▸ Create ▸ Vlitz ▸ Config).
2. Set `environmentId` to the environment from step 1. In the editor: sign in with **Vlitz ▸ Account**,
   select the game and the environment in the **Vlitz** toolbar dropdown, and click **Save to
   VlitzConfig**. It writes only the id.
3. Leave `serverUrl` at its default, the hosted gateway, unless the team runs a local gateway.
4. Leave `clientPlatform` and `clientVersion` empty. The SDK detects both. A value there is an override,
   and a wrong platform empties the store.
5. Decide with the person whether the asset is committed (the guide's "Committed or gitignored?").

## 5. The boot

Follow the guide's section 3. Check each point:

- One `MonoBehaviour` in `Backend`. Nothing in the game waits for it.
- A runtime copy of the config asset, so the editor does not dirty the asset.
- A timeout on every call.
- Every failure is a warning and a no-op. A dead gateway must look like the game before the integration.
- One `StartSession` at a time. Retry on a bounded ladder, and retry at once when the transport reports
  that it connected again.
- Keep `PublicId` from the session, and show it on a settings or support screen.
- `backgroundSessionMinutes` equals the environment's session idle timeout.

## 6. Check

1. Enter Play mode with the network on. A session starts. Read the console for warnings.
2. Enter Play mode with the network off. The game plays as before, and the console shows warnings only.
3. Run the EditMode tests.
4. Run `vlitz-preflight`. Fix the rows that the repository owns.

Report what was installed (with versions), which environment the config names, and the results of the
four checks.
