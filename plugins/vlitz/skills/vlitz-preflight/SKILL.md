---
name: vlitz-preflight
description: Check a Unity game's working tree against Vlitz build readiness before you build. Sends the project's readiness files to Vlitz through the builds.readiness.preflight MCP tool, shows each FAIL, WARN and MANUAL row, and fixes the rows that the repository owns. Use before a Release build, after an SDK or ad SDK upgrade, or when a readiness pass failed on a repository row.
---

# Vlitz preflight

Vlitz computes the rows. This skill collects the files, sends them, and fixes what the rows say. It never
decides a row itself: the rules live in Vlitz, and they change there.

## 1. Get the upload link

Call the MCP tool `builds.readiness.preflight` with the game (`gameSlug`). The answer holds:

- `uploadUrl`: a link that works for 30 minutes. You can use it again in that time.
- `unityProjectPath`: where the Unity project is inside the repository.
- The files to send: `files`, `codeRoot`, `codeExtension`, `codeExclude`, `namedFiles`, `maxCodeBytes`.
- `notChecked`: what only a real readiness pass on a built AAB checks.

If the tool refuses because the game's Release profile is not a Unity project, stop. This skill reads a
Unity project only.

Save the answer as JSON in a temporary file outside the repository.

## 2. Send the files

From the game repository:

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/vlitz-preflight/scripts/preflight.py" --upload <answer.json> --out <result.json>
```

The script reads the working tree: the files git tracks, and new files that git does not ignore. So save
the editor's changes first (Unity writes `ProjectSettings` when you save the project). A file in Git LFS
must be pulled.

The script prints the FAIL, WARN and MANUAL rows, and writes every row to the result file. It exits 1
when a row failed.

## 3. Fix the rows

Read each FAIL row's `detail`. It names the file and the value. For the rule behind a gate, read
`vlitz.docs.publishing.build-readiness-runbook` and find the gate id (B1, B5, ...).

Sort each FAIL row by who fixes it:

| Fixer | Examples | What to do |
| --- | --- | --- |
| The repository | ABIs, SDK levels, defines, splash, packages, gradle lines, consent settings, code paths | Fix it in the project. Show the change before you write it. |
| Vlitz configuration | ad units, the UA environment, the FTUE step registry | Name the Vlitz tool or Portal page. Change it only when the person asks. |
| A publisher account | Play, MAX, AdMob, Meta | Name the account and the setting. This skill does not change accounts. |

After a fix, send the files again with the same link (step 2). Stop when no FAIL row is left that the
repository owns.

## 4. Report

Give one line per row that is not PASS: status, gate, name, and what was done. Then list `notChecked`:
a preflight is not a readiness pass. The pass runs on the Release AAB that Vlitz builds.

## Lessons from real integrations

- **A setting is not its library.** A consent flow switched on in the ad SDK's settings ships the flag
  only. The consent library arrives through the dependency resolver. Force Resolve after you enable it,
  and commit the gradle template and the resolver's dependency files together. The gradle file is the
  evidence, not the setting.
- **The dependency resolver cannot create `Assets/Plugins/Android`.** The first native Android
  dependency fails to copy `mainTemplate.gradle` until that folder exists. Create it, then resolve.
- **Initialize the Meta SDK after the first scene loads.** `FB.Init` before any scene exists loses its
  loader object. Java is never initialized, `ActivateApp` never runs, and a second call only warns.
- **Do not set `clientPlatform` in `VlitzConfig`.** It is an override. An editor platform on an Android
  build filters out every store product.
