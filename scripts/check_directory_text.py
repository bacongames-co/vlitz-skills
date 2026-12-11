#!/usr/bin/env python3
"""Fails when a plugin's text holds what the Claude directory's text check refuses.

The directory refuses a plugin version whose files hold commands or web addresses: install steps,
download and shell commands, package manager names, variables, the names of settings or
credentials files, hook names, agent file names, Claude Code options, character codes, code that
looks like an address, links that are not plain, web addresses, bare domains and email
addresses. The directory does not publish its word list. The patterns here are an estimate, and
they are stricter than the directory, so that this check fails first.

The text can stay in these places only, unless other text names the file or the field:

- the plugin's top-level README, changelog and license;
- the link fields of plugin.json and .mcp.json, such as homepage and url.

A line that the plugin needs goes in ALLOWED, with its reason, and the same reason goes in an
appeal if the directory refuses it. An allowed line that changes or goes away fails this check,
so each exception is a decision.

Dotted MCP tool names, such as builds.readiness.run, are not checked: the skills must name the
tools exactly. If the directory refuses one, appeal.

The check also reads the YAML front matter of each skill, command and agent file, because the
directory refuses a plugin whose front matter does not parse.
"""

import json
import os
import re
import subprocess
import sys

I = re.I
CATEGORIES = [
    ("a web address", re.compile(r"\b(?:https?|wss?)://|\bwww\.", I)),
    ("a bare domain", re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|co|io|net|org|dev|app|ai|gg|xyz|cloud|tech|games|me|tv)\b(?![\w-])")),
    ("an email address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("an install step", re.compile(r"\b(?:un|re)?install(?:s|ed|ing|ation|ers?)?\b", I)),
    ("a download", re.compile(r"\bdownload\w*", I)),
    ("a package manager", re.compile(r"\b(?:npm|npx|yarn|pnpm|bunx|pip3?|pipx|uvx|brew|apt-get|choco|winget|nuget|openupm|gradlew?|mvn|maven)\b", I)),
    ("a shell command", re.compile(
        r"\b(?:curl|wget|chmod|sudo|powershell|bash|zsh)\b"
        r"|```(?:bash|sh|shell|zsh|console|powershell|ps1|cmd|bat)\b", I)),
    # Case kept: "Git LFS" and "a git submodule" are names in prose, not commands.
    ("a git command", re.compile(
        r"\bgit (?:clone|pull|push|fetch|checkout|rev-parse|ls-files|config|lfs (?:pull|fetch|install)"
        r"|submodule (?:update|init|add))\b")),
    ("a variable", re.compile(r"\$[A-Z_][A-Z0-9_]*\b|\$\{[^}]*\}|%[A-Z_]+%")),
    ("a settings or credentials file", re.compile(
        r"\.mcp\.json|settings(?:\.local)?\.json|(?<![\w.])\.env\b|\.npmrc|\.netrc|\.pypirc|credentials?\.json"
        r"|\bcredentials?\b", I)),
    ("an agent file name", re.compile(r"\b(?:CLAUDE|AGENTS|GEMINI)\.md\b")),
    ("a hook", re.compile(r"\b(?:SessionStart|SessionEnd|PreToolUse|PostToolUse|UserPromptSubmit|SubagentStop|PreCompact)\b|\bhooks?\b|\bsub-?agents?\b", I)),
    ("a Claude Code option", re.compile(r"(?<![\w-])--[A-Za-z][\w-]*")),
    ("a character code", re.compile(r"&#x?[0-9a-fA-F]+;|&(?:amp|lt|gt|quot|apos|nbsp);")),
    ("code that looks like an address", re.compile(r"\b(?:window|document|location|navigator|globalThis)\.[a-z]")),
    ("a link that is not plain", re.compile(r"\]\([^)]*\s[^)]*\)|\]\(<|<a\s+href", I)),
    ("the name of an exempt file or field", re.compile(r"\bREADME\b|\bCHANGELOG\b|\bLICENSE\b|\bplugin\.json\b|\bhomepage\b|\bdocumentationUrl\b|\bprivacyPolicyUrl\b")),
]

# Lines the plugin needs, by path and by the exact line without its indentation.
ALLOWED = {
    ("plugins/vlitz/skills/vlitz-setup/SKILL.md",
     '{ "name": "Vlitz", "url": "https://registry.npmjs.org", "scopes": ["com.vlitz"] }'):
        "The scoped registry that Unity reads to resolve com.vlitz.sdk. The game does not compile without it.",
    ("plugins/vlitz/skills/vlitz-setup/SKILL.md",
     '"com.endel.nativewebsocket": "https://github.com/endel/NativeWebSocket.git?path=/NativeWebSocket/Assets#e51e38a42aa7e7992f5225d8ea42662abbda75a8"'):
        "The SDK's socket, at a pinned commit. Without it, VlitzServices.Initialize throws.",
    ("plugins/vlitz/skills/vlitz-preflight/SKILL.md",
     "- `ProjectSettings/AppLovinInternalSettings.json`"):
        "Preflight sends a fixed list of files, which the person approves. Readiness reads this file.",
    ("plugins/vlitz/skills/vlitz-preflight/SKILL.md",
     "- `Assets/Plugins/Android/mainTemplate.gradle`"):
        "Preflight sends a fixed list of files, which the person approves. Readiness reads this file.",
}

# Files at a plugin's root where the text may stay.
EXEMPT_ROOT_FILE = re.compile(r"^(?:README|CHANGELOG|LICENSE|LICENCE)(?:\.[A-Za-z]+)?$", I)
# JSON fields whose value is a link.
LINK_FIELDS = {"homepage", "repository", "documentationUrl", "privacyPolicyUrl", "url"}
BINARY = re.compile(r"\.(?:png|jpe?g|gif|webp|ico|ttf|otf|woff2?)$", I)
FRONT_MATTER_FILE = re.compile(r"/(?:skills/[^/]+/SKILL\.md|commands/[^/]+\.md|agents/[^/]+\.md)$")


def tracked_files():
    out = subprocess.run(["git", "ls-files", "-z"], check=True, capture_output=True).stdout
    return [path for path in out.decode().split("\0") if path]


def plugin_roots(files):
    suffix = "/.claude-plugin/plugin.json"
    return sorted(path[: -len(suffix)] for path in files if path.endswith(suffix))


def scan_line(path, number, line, problems, allowed_seen):
    hits = [(what, match.group(0)) for what, pattern in CATEGORIES for match in pattern.finditer(line)]
    if not hits:
        return
    key = (path, line.strip())
    if key in ALLOWED:
        allowed_seen.add(key)
        return
    for what, text in hits:
        problems.append(f"{path}:{number}: {what}: {text!r}")


def scan_json(path, text, problems, allowed_seen):
    """Scan every string value of a JSON file except the values of link fields. Keys are field names, not text."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        problems.append(f"{path}: not valid JSON: {error}")
        return

    def walk(node, where):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in LINK_FIELDS and isinstance(value, str):
                    continue
                walk(value, f"{where}.{key}")
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{where}[{index}]")
        elif isinstance(node, str):
            scan_line(path, where, node, problems, allowed_seen)

    walk(data, "$")


def check_front_matter(path, text, problems):
    """Return False when PyYAML is missing."""
    try:
        import yaml
    except ImportError:
        return False
    parts = text.split("---\n", 2)
    if not text.startswith("---\n") or len(parts) < 3:
        problems.append(f"{path}: no YAML front matter")
        return True
    try:
        data = yaml.safe_load(parts[1])
    except yaml.YAMLError as error:
        problems.append(f"{path}: the front matter is not valid YAML: {str(error).splitlines()[0]}")
        return True
    if not isinstance(data, dict) or not isinstance(data.get("description"), str):
        problems.append(f"{path}: the front matter needs `description` as one text value")
    return True


def main():
    files = tracked_files()
    roots = plugin_roots(files)
    problems, allowed_seen = [], set()
    yaml_missing = False
    scanned = 0
    for root in roots:
        for path in files:
            if not path.startswith(root + "/") or BINARY.search(path):
                continue
            relative = path[len(root) + 1:]
            if "/" not in relative and EXEMPT_ROOT_FILE.match(relative):
                continue
            try:
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            except (UnicodeDecodeError, FileNotFoundError):
                continue
            scanned += 1
            if path.endswith(".json"):
                scan_json(path, text, problems, allowed_seen)
            else:
                for number, line in enumerate(text.splitlines(), 1):
                    scan_line(path, number, line, problems, allowed_seen)
            if FRONT_MATTER_FILE.search("/" + relative) and not check_front_matter(path, text, problems):
                yaml_missing = True

    for key in sorted(set(ALLOWED) - allowed_seen):
        problems.append(f"{key[0]}: an allowed line is gone or changed. Update ALLOWED, and check the reason: {key[1]!r}")

    for problem in problems:
        print(problem)
    if yaml_missing:
        message = "PyYAML is not installed: the front matter check was SKIPPED."
        if os.environ.get("CI"):
            print(message + " CI must install it.")
            return 1
        print(message)
    if not roots:
        print("No plugin folder (no .claude-plugin/plugin.json) was found.")
        return 1
    if problems:
        print(f"{len(problems)} problem(s). Move the text to the plugin's README, or describe the step without it.")
        return 1
    print(f"OK: {scanned} files in {len(roots)} plugin(s), {len(CATEGORIES)} categories, "
          f"{len(allowed_seen)} allowed line(s), no match.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
