#!/usr/bin/env python3
"""Fails when a tracked file holds a value that must never be public.

Two kinds of check:

1. Patterns, kept here: values whose shape alone shows that they are private, such as an
   environment id or an AdMob app id. A skill uses a placeholder instead, for example
   <your-environment-id>.
2. Terms, kept out of this repository: the names of internal games, repositories, people and
   trackers. A public list would publish the names it guards, so CI reads them from the
   FORBIDDEN_TERMS secret, one term per line, case ignored. Without the secret, this check
   says that it was skipped. It never passes in silence.
"""

import os
import re
import subprocess
import sys

PATTERNS = {
    "a UUID (environment, game or account id)": re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
    "an AdMob app or ad unit id": re.compile(r"\bca-app-pub-\d{6,}"),
    "a Vlitz MCP key": re.compile(r"\bvlz_mcp_[A-Za-z0-9]{8,}"),
    "a long hex secret": re.compile(r"\b[0-9a-f]{64,}\b", re.I),
    "a GitHub token": re.compile(r"\b(ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}"),
    "a GitHub Packages feed": re.compile(r"nuget\.pkg\.github\.com|npm\.pkg\.github\.com"),
    "an email address": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}

# This file names the patterns; it holds no value.
SKIP = {"scripts/check_terms.py"}


def real(what, value):
    """A hex string of few distinct digits is a bit mask, such as Unity's layer matrix (ffff...), not a secret."""
    return what != "a long hex secret" or len(set(value.lower())) > 4


def tracked_files():
    out = subprocess.run(["git", "ls-files", "-z"], check=True, capture_output=True).stdout
    return [path for path in out.decode().split("\0") if path and path not in SKIP]


def main():
    terms = [line.strip().lower() for line in os.environ.get("FORBIDDEN_TERMS", "").splitlines() if line.strip()]
    problems = []
    for path in tracked_files():
        try:
            with open(path, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        for number, line in enumerate(lines, 1):
            for what, pattern in PATTERNS.items():
                if any(real(what, match.group(0)) for match in pattern.finditer(line)):
                    problems.append(f"{path}:{number}: {what}")
            lowered = line.lower()
            for index, term in enumerate(terms):
                if term in lowered:
                    # Never print the term: the log of a public repository is public too.
                    problems.append(f"{path}:{number}: forbidden term #{index + 1}")

    for problem in problems:
        print(problem)
    if not terms:
        print("FORBIDDEN_TERMS is not set: the term check was SKIPPED. Only the patterns were checked.")
    if problems:
        print(f"{len(problems)} problem(s). Use a placeholder instead of the value.")
        return 1
    print(f"OK: {len(PATTERNS)} patterns" + (f" and {len(terms)} terms" if terms else "") + ", no match.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
