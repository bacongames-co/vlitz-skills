---
name: vlitz-readiness
description: Run or read a Vlitz build readiness pass on a game's Release build, and explain each failed row with its gate and who fixes it. Use when a build must be checked before release, when a pass failed, or to see where the newest pass stands.
---

# Vlitz build readiness

A readiness pass checks a built Release AAB against the gates of the build readiness runbook. Vlitz
starts a pass by itself on each Release AAB that Google Play accepts on the internal track. This skill
starts one by hand, reads it, and explains it.

## 1. Read the runbook first

Call `vlitz.docs.publishing.build-readiness-runbook`, every time. The gates, the values and the owners
change there, not in this skill. Never quote a value from memory.

## 2. Find the pass

- **Read:** `builds.readiness.list` with the game gives the newest passes. `builds.readiness.get` with a
  `passId` gives every row.
- **Run:** `builds.readiness.run` with the game. Without a `buildId` it checks the newest successful
  Release AAB. A pass on another build kind is refused.

A new pass first has MANUAL placeholder rows. The readiness job on the build runner replaces them in a few
minutes. Read the pass again until no row is a placeholder, or until the job reports a failure.

## 3. Explain each row that is not PASS

For each FAIL, WARN and MANUAL row, give:

1. The gate and its rule, from the runbook.
2. What the row read: its `detail`.
3. Who fixes it, and how:
   - **The repository:** a project file or code. Run `vlitz-preflight` after the fix, before a new build.
   - **Vlitz configuration:** the Vlitz tool or Portal page that holds the value.
   - **A publisher account:** the account and the setting.
4. Whether a new build is needed. A repository fix always needs one. A configuration or account fix
   usually does not.

## 4. Record and sign off

`builds.readiness.record` records a row that a person checked by hand: on a phone, or in a browser. Give
the gate, the name, the status, and what was seen. Never record a PASS that nobody checked.

Only a person signs a pass off. An agent never does.

## What a pass needs

- A Release AAB built by Vlitz from a pushed commit.
- The game's records in Vlitz: package name, ad units, the UA environment.
- The game's integrations: the store and ad accounts.

If the job cannot run, its row says why. Report that row as it is. Do not guess the other rows.
