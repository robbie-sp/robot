#!/usr/bin/env python3
"""
Package robot skills into .skill files (zip archives containing SKILL.md).

Finds all skill directories (containing a SKILL.md) anywhere under the project
root and zips each one into dist/<skill-name>.skill.

Usage:
    python scripts/package_skills.py            # package all skills
    python scripts/package_skills.py scheduler  # package skills matching "scheduler"

Output: dist/*.skill (created next to this script's parent directory)
"""

import argparse
import sys
import zipfile
from pathlib import Path


def find_skills(root: Path) -> list[Path]:
    """Return all directories containing a SKILL.md, excluding node_modules etc."""
    skip = {".git", "node_modules", "__pycache__", "dist"}
    skills = []
    for skill_md in root.rglob("SKILL.md"):
        if any(part in skip for part in skill_md.parts):
            continue
        skills.append(skill_md.parent)
    return sorted(skills)


def package_skill(skill_dir: Path, dist_dir: Path) -> Path:
    """Zip a skill directory into dist/<skill-name>.skill and return the output path."""
    out_path = dist_dir / f"{skill_dir.name}.skill"
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in sorted(skill_dir.rglob("*")):
            if file.is_file():
                zf.write(file, file.relative_to(skill_dir.parent))
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Package robot skills into .skill files")
    parser.add_argument(
        "filter",
        nargs="?",
        help="Only package skills whose directory name contains this string",
    )
    args = parser.parse_args()

    root = Path(__file__).parent.parent.parent  # robot/scripts/../../ = project root
    dist = root / "dist"
    dist.mkdir(exist_ok=True)

    skills = find_skills(root)
    if not skills:
        print("No skills found (no SKILL.md anywhere under project root).")
        sys.exit(0)

    if args.filter:
        skills = [s for s in skills if args.filter in s.name]
        if not skills:
            print(f"No skills matching '{args.filter}'.")
            sys.exit(0)

    print(f"Found {len(skills)} skill(s):\n")
    built = []
    for skill_dir in skills:
        rel = skill_dir.relative_to(root)
        out = package_skill(skill_dir, dist)
        print(f"  {rel}  →  dist/{out.name}")
        built.append(out)

    print(f"\n{len(built)} skill(s) packaged into dist/")


if __name__ == "__main__":
    main()
