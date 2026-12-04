#!/usr/bin/env python3
"""Send a Unity working tree's readiness files to Vlitz, and print the rows Vlitz computes.

Usage:
    python3 preflight.py --upload upload.json [--repo PATH] [--out result.json]

upload.json is the answer of the builds.readiness.preflight MCP tool. It names the upload link and the files
to send. This script collects the files the way the readiness job on the build runner does, but from the
working tree, not from a commit: it sends the files that git tracks, and the new files that git does not
ignore. Python 3.9 or newer, standard library only.
"""

import argparse
import gzip
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path


def project_path(root: str, path: str) -> str:
    root = (root or ".").strip().strip("/")
    return path if root in ("", ".") else f"{root}/{path}"


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True)


def listed_files(repo: Path, root: str) -> list:
    """Every file under root that git tracks, or that is new and not ignored; a plain walk outside git."""
    listed = git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", root)
    if listed.returncode == 0:
        return sorted({p for p in listed.stdout.decode("utf-8", "replace").split("\0") if p and (repo / p).is_file()})
    base = repo / root
    return sorted(str(p.relative_to(repo)).replace(os.sep, "/") for p in base.rglob("*") if p.is_file()) if base.is_dir() else []


def read_text(path: Path):
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if data.startswith(b"version https://git-lfs.github.com/spec/"):
        print(f"warning: {path} is a Git LFS pointer; run git lfs pull to send its content", file=sys.stderr)
    return data.decode("utf-8", "replace")


def relative(unity_root: str, path: str) -> str:
    prefix = project_path(unity_root, "")
    return path[len(prefix):] if prefix and path.startswith(prefix) else path


def collect(repo: Path, upload: dict) -> dict:
    unity_root = upload.get("unityProjectPath") or "."
    files = {}
    for path in upload.get("files") or []:
        target = repo / project_path(unity_root, path)
        files[path] = read_text(target) if target.is_file() else None

    listed = listed_files(repo, project_path(unity_root, upload.get("codeRoot") or "Assets"))

    extension = upload.get("codeExtension") or ".cs"
    exclude = upload.get("codeExclude") or []
    limit = int(upload.get("maxCodeBytes") or 0)
    code, size, truncated = [], 0, False
    for path in (p for p in listed if p.endswith(extension) and not any(part in "/" + p for part in exclude)):
        length = (repo / path).stat().st_size
        if limit and size + length > limit:
            truncated = True
            continue
        size += length
        code.append({"path": relative(unity_root, path), "text": read_text(repo / path) or ""})

    names = set(upload.get("namedFiles") or [])
    exact = {n for n in names if not n.startswith("*")}
    endings = tuple(n[1:] for n in names if n.startswith("*") and len(n) > 1)
    named = []
    for path in listed:
        base = path.rsplit("/", 1)[-1]
        if base in exact or (endings and base.endswith(endings)):
            named.append({"path": relative(unity_root, path), "text": read_text(repo / path) or ""})

    head = git(repo, "rev-parse", "HEAD")
    return {
        "commit": {"sha": head.stdout.decode().strip() if head.returncode == 0 else ""},
        "files": files,
        "code": code,
        "namedFiles": named,
        "codeTruncated": truncated,
    }


def post(url: str, evidence: dict) -> dict:
    body = gzip.compress(json.dumps(evidence).encode("utf-8"))
    request = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Content-Encoding": "gzip",
        "User-Agent": "vlitz-preflight",
    })
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:500]
        if error.code == 404:
            raise SystemExit(f"The upload link is unknown or expired: call builds.readiness.preflight again. ({detail})")
        raise SystemExit(f"Vlitz answered HTTP {error.code}: {detail}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--upload", required=True, help="the builds.readiness.preflight answer, as a JSON file, or - for stdin")
    parser.add_argument("--repo", default=".", help="the repository root (default: the current folder's git root)")
    parser.add_argument("--out", default="vlitz-preflight-result.json", help="where to write every row")
    args = parser.parse_args()

    upload = json.load(sys.stdin if args.upload == "-" else open(args.upload, encoding="utf-8"))
    if not upload.get("uploadUrl"):
        raise SystemExit("The JSON has no uploadUrl: pass the answer of builds.readiness.preflight.")

    repo = Path(args.repo).resolve()
    top = git(repo, "rev-parse", "--show-toplevel")
    if top.returncode == 0:
        repo = Path(top.stdout.decode().strip())
    if not (repo / project_path(upload.get("unityProjectPath") or ".", "ProjectSettings")).is_dir():
        raise SystemExit(f"No Unity project at {repo / project_path(upload.get('unityProjectPath') or '.', '')}: "
                         "run from the game's repository, or pass --repo.")

    evidence = collect(repo, upload)
    print(f"Sending {sum(v is not None for v in evidence['files'].values())}/{len(evidence['files'])} files, "
          f"{len(evidence['code'])} code files{' (truncated)' if evidence['codeTruncated'] else ''}, "
          f"{len(evidence['namedFiles'])} named files.", file=sys.stderr)

    result = post(upload["uploadUrl"], evidence)
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")

    rows = result.get("rows") or []
    order = {"FAIL": 0, "WARN": 1, "MANUAL": 2}
    for row in sorted(rows, key=lambda r: (order.get(r.get("status"), 3), r.get("gate", ""))):
        if row.get("status") in order:
            print(f"{row.get('status'):6} {row.get('gate'):4} {row.get('name')}: {row.get('detail')}")
    passed = sum(1 for r in rows if r.get("status") not in order)
    print(f"\n{result.get('failedRows', 0)} FAIL, {result.get('manualRows', 0)} MANUAL, {passed} other rows. All rows: {args.out}")
    return 1 if result.get("failedRows") else 0


if __name__ == "__main__":
    sys.exit(main())
