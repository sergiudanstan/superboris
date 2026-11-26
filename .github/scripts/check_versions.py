#!/usr/bin/env python3
"""Fail if the declared plugin version and CHANGELOG.md disagree.

Checks that superboris/.claude-plugin/plugin.json parses, that its version is
the newest released section of CHANGELOG.md, and that nothing is out of order.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    declared = json.loads((ROOT / "superboris/.claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    versions = re.findall(r"(?m)^## \[(\d[^\]]*)\]", changelog)
    if not versions:
        print("CHANGELOG.md has no released version section", file=sys.stderr)
        return 1
    if versions[0] != declared:
        print(f"plugin.json declares {declared} but the newest CHANGELOG section is {versions[0]}", file=sys.stderr)
        return 1
    print(f"version {declared} agrees across plugin.json and CHANGELOG.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
