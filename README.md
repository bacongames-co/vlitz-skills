# Vlitz skills

Skills for game studios that build on [Vlitz](https://portal.vlitz.co). They help you do three things:

1. Integrate the Vlitz Unity SDK in a game.
2. Add Vlitz systems to the game: analytics, economy, in-app purchases, rewarded ads, leaderboards and
   notifications.
3. Prepare the game so that its Release build passes Vlitz build readiness the first time.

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

**The skills keep no copy of a rule.** Each skill reads the current rules from the Vlitz MCP each time it
runs (the `vlitz.docs.*` tools): the integration guide, the analytics naming conventions, the build
readiness runbook. When a rule changes in Vlitz, every studio gets the change at once, with no plugin
update.

**A check that build readiness makes runs in Vlitz, not here.** The preflight skill sends your project's
readiness files to Vlitz, and Vlitz answers with the same rows that a readiness pass makes.

**The skills do not copy the SDK.** They install it from npm (`com.vlitz.sdk`).

**A worked example:** [vlitz-unity-example](https://github.com/bacongames-co/vlitz-unity-example) is a small Unity project that follows the integration guide: the backend wall, its seam test and the boot.

## Skills

| Skill | Does |
| --- | --- |
| `vlitz-setup` | Installs the SDK, creates the config, and adds the boot. |
| `vlitz-preflight` | Checks your working tree against the build readiness rows, before you build. |
| `vlitz-readiness` | Runs or reads a readiness pass on a build, and explains each failed row. |

More skills follow, one for each Vlitz system.

## Contributing

CI fails when a tracked file holds a private value: an id, a key, an email address. Use a placeholder such
as `<your-environment-id>`. Run the check before you push:

```
python3 scripts/check_terms.py
```

## Licence

MIT. See `LICENSE`. The Vlitz Unity SDK has its own licence, on npm.
