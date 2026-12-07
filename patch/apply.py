#!/usr/bin/env python3
"""Reapply this fork's NSIS and Windows resource overlay (Python 3.8+)."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

PACKAGE = Path(__file__).resolve().parent
NSIS_HEADER = "CPP/7zip/Archive/Nsis/NsisIn.h"
NSIS_DEFINE = re.compile(
    rb"(?m)^[ \t]*(?://[ \t]*)?#define[ \t]+NSIS_SCRIPT[ \t]*(?=\r?$)"
)


def contained(root, relative):
    """Reject absolute paths, traversal and symlinks escaping a source tree."""
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or root not in path.parents:
        raise ValueError("Path escapes source tree: " + relative)
    return path


def plan(target, package=PACKAGE):
    """Validate the entire overlay before writing anything; return changed files."""
    target = Path(target).resolve()
    package = Path(package).resolve()
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    header = contained(target, NSIS_HEADER)
    original = header.read_bytes()
    matches = list(NSIS_DEFINE.finditer(original))
    if len(matches) != 1:
        raise ValueError(
            "Expected exactly one NSIS_SCRIPT definition in " + str(header)
            + "; upstream changed, review the NSIS patch manually."
        )
    updated = NSIS_DEFINE.sub(b"#define NSIS_SCRIPT", original)
    changes = []
    if original != updated:
        changes.append((header, updated))
    seen = set()
    for resource in manifest["resources"]:
        relative = resource["path"]
        if relative == NSIS_HEADER or relative in seen:
            raise ValueError("Duplicate/invalid resource path: " + relative)
        seen.add(relative)
        source = contained(package / "resources", relative)
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != resource["sha256"]:
            raise ValueError("Resource checksum mismatch: " + str(source))
        destination = contained(target, relative)
        # apm.ico and sfs.ico are fork additions. Other removed/renamed upstream
        # resources must be reviewed, not recreated silently.
        if not destination.is_file():
            if (not resource.get("create", False) or destination.exists()
                    or not destination.parent.is_dir()):
                raise ValueError("Missing target resource; review upstream layout: " + relative)
            changes.append((destination, data))
        elif destination.read_bytes() != data:
            changes.append((destination, data))
    return changes, len(manifest["resources"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "target", nargs="?", type=Path, default=PACKAGE.parent,
        help="7-Zip-zstd source tree (default: parent of this patch folder)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="validate and list changes only")
    mode.add_argument("--check", action="store_true", help="fail if any customization is missing")
    args = parser.parse_args(argv)
    try:
        changes, count = plan(args.target)
        for path, data in changes:
            print(("MISSING " if args.check else "UPDATE  ") + str(path))
        if args.check:
            if changes:
                print("Customizations are not fully applied.", file=sys.stderr)
                return 1
            print("Verified NSIS script extraction and {} resources.".format(count))
        elif args.dry_run:
            print("Dry run: {} file(s) would change; nothing written.".format(len(changes)))
        else:
            for path, data in changes:
                path.write_bytes(data)
            print("Applied: {} file(s) changed; {} resources verified.".format(len(changes), count))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("Cannot apply overlay: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
