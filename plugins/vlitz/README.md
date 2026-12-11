# Vlitz

Skills for game studios that build on Vlitz, a backend and live operations platform for games. They help you
integrate the Vlitz Unity SDK in a game, check the project before you build it, and run or read a Vlitz build
readiness pass on a Release build.

## You need

- A Vlitz Portal account with access to your game.
- A Unity project, for `vlitz-setup` and `vlitz-preflight`.

## Connection

The plugin connects to one MCP server: the Vlitz MCP at `https://portal.vlitz.co/mcp`, over HTTP. The first call
opens your browser, where you sign in with your Portal account. The skills act with your account's permissions
only.

## Skills

| Skill | Does |
| --- | --- |
| `vlitz-setup` | Recommends the Unity editor, adds the SDK, and integrates the session, economy, analytics, frame time and errors. The store, rewarded ads and campaign attribution on request. |
| `vlitz-preflight` | Checks your working tree against the build readiness rows, before you build. |
| `vlitz-readiness` | Runs or reads a readiness pass on a build, and explains each failed row. |

Each skill is a folder under `skills/` with a `SKILL.md` file. **Every instruction that Claude follows is in the
skill.** A skill reads data from the Vlitz MCP: the game's records, its builds and the rows of a check. A skill
never tells Claude to read a guide and follow it, because such text can change after a review. A change to a step
is a new version of the plugin.

## What the plugin runs, sends and fetches

The plugin has no hooks, no scripts and no programs. It starts nothing by itself. A skill acts only when you use
it.

### vlitz-setup

- Reads your game's records from the Vlitz MCP.
- Shows a plan, and asks one question before it changes anything.
- Writes configuration to your game's **Development environment only**, through the Vlitz MCP: currencies, item
  types, economy reasons and ceilings, FTUE steps, and the switches of the analytics, frame time and error
  reports. It never writes Staging or Production.
- Changes files in your Unity project: folders, assembly definitions, C# interfaces and adapters, EditMode tests,
  a Vlitz config asset, a boot object in the first scene, and an Android library that declares the advertising ID
  permission (`com.google.android.gms.permission.AD_ID`).
- Adds two packages to `Packages/manifest.json`, each at an exact version. Unity downloads them when it resolves
  the packages:
  - `com.vlitz.sdk` 0.72.1, from the npm registry `https://registry.npmjs.org`, as a scoped registry for
    `com.vlitz`.
  - NativeWebSocket, from `https://github.com/endel/NativeWebSocket` at a pinned commit.
- The optional lanes use Unity IAP, AppLovin MAX and the Google Play Install Referrer library. The skill adds none
  of them on its own. You add them from their vendors when you ask for the lane.

### vlitz-preflight

- Asks before it sends anything, and lists what leaves your machine.
- Uses git on your machine to find the repository root, the current commit, and the files under `Assets` that git
  tracks or does not ignore. When a file is a Git LFS pointer, it gets the LFS content (`git lfs pull`).
- Sends one gzip-compressed HTTPS POST to a short-lived upload link that the Vlitz MCP gives, on
  `https://portal.vlitz.co`. The request holds the project settings files that the skill lists, and the C# code
  under `Assets`. Vlitz checks them, answers with the rows, and does not store them.
- Proposes a fix for each row that your repository owns, and shows each change before it writes it.

### vlitz-readiness

- Reads and starts readiness passes through the Vlitz MCP, and records a row that a person checked by hand. It
  sends nothing else.

## Links

- A worked example: [vlitz-unity-example](https://github.com/bacongames-co/vlitz-unity-example), a small Unity
  project with the backend wall, its seam test and the boot.
- The source: [vlitz-skills](https://github.com/bacongames-co/vlitz-skills).
- The privacy policy: [vlitz.co/privacy-policy](https://vlitz.co/privacy-policy).

## Licence

MIT. The Vlitz Unity SDK has its own licence.
