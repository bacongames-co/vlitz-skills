# Vlitz skills

Skills for game studios that build on [Vlitz](https://portal.vlitz.co). They help you do three things:

1. Integrate the Vlitz Unity SDK in a game: the session, the economy, analytics, frame time and errors, and on
   request the store, rewarded ads and campaign attribution.
2. Check the project before you build it.
3. Run or read a Vlitz build readiness check on a Release build, and understand each failed row.

## You need

- A Vlitz Portal account with access to your game.
- Claude Code, or another agent that reads `SKILL.md` files and connects to an MCP server.

## Install in Claude Code

```
/plugin marketplace add bacongames-co/vlitz-skills
/plugin install vlitz@vlitz
```

The plugin connects to the Vlitz MCP server at `https://portal.vlitz.co/mcp`. The first call opens your
browser to sign in with your Portal account. The skills act with your account's permissions only.

## Use in another agent

Each skill is a folder under `plugins/vlitz/skills/` with a `SKILL.md` file. Copy the folders to where your
agent reads skills. Add the MCP server `https://portal.vlitz.co/mcp` (HTTP, OAuth) to your agent's MCP
configuration.

## How the skills work

**Every instruction is in the plugin.** The skills hold their own steps. From the Vlitz MCP they read data only:
your games, environments, builds and the rows of a check. A change to a step is a new version of the plugin.

**The setup skill writes to your Development environment only.** It creates your currencies, item types and
economy reasons there, registers your FTUE steps, and turns on the analytics, frame time and error reports. It
never writes Staging or Production. It lists each write in the plan before it starts.

**A check that build readiness makes runs in Vlitz, not here.** The preflight skill asks you first. Then it sends
your project's settings files and the C# code under `Assets` to `portal.vlitz.co`. Vlitz checks them, answers with
the rows and does not store the files. The skill lists each file it sends.

**The setup skill uses defaults.** A studio that starts with Vlitz has no basis to make most choices, so the skill
makes them: Unity 6000.3.28f1 (Unity 6.3 LTS) for a new project, the game's Development environment, the shared
analytics keys and FTUE step numbers, and a committed config. It shows the plan with each default and asks one question: can it continue? You
can change any default in your answer.

**The plugin runs nothing by itself.** It has no hooks, no scripts and no programs. The setup skill adds two
packages to your `Packages/manifest.json` when you agree, each at a fixed version: the Vlitz SDK from npm, and
NativeWebSocket from GitHub. Unity downloads them.

**The skills do not copy the SDK.** They install it from npm (`com.vlitz.sdk`).

**A worked example:** [vlitz-unity-example](https://github.com/bacongames-co/vlitz-unity-example) is a small Unity project that follows the integration guide: the backend wall, its seam test and the boot.

## Skills

| Skill | Does |
| --- | --- |
| `vlitz-setup` | Recommends the Unity editor, adds the SDK, and integrates the session, economy, analytics, frame time and errors. Store, ads and attribution on request. |
| `vlitz-preflight` | Checks your working tree against the build readiness rows, before you build. |
| `vlitz-readiness` | Runs or reads a readiness pass on a build, and explains each failed row. |

## Contributing

CI fails when a tracked file holds a private value: an id, a key, an email address. Use a placeholder such
as `<your-environment-id>`.

CI also fails when the plugin's text holds what the Claude directory refuses: a command, an install step, a
web address, a domain, a settings or credentials file name, a hook. A dotted name counts as a web address
when a later part is a top-level domain, such as `.run` or `.buy`: `scripts/tlds-alpha-by-domain.txt` is the
IANA list. Such text can stay only in `plugins/vlitz/README.md` and in the link fields of `plugin.json` and
`.mcp.json`. Describe the step without it. A line that the plugin needs goes in `ALLOWED` in
`scripts/check_directory_text.py`, and a name in `ALLOWED_NAMES`, each with its reason. The same reason goes
in an appeal. The check also parses the YAML front matter of each skill.

Run both checks before you push. The front matter check needs PyYAML.

```
python3 scripts/check_terms.py
python3 scripts/check_directory_text.py
```

## Licence

MIT. See `LICENSE`. The Vlitz Unity SDK has its own licence, on npm.
