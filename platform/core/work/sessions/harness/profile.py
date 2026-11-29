"""The Session profile: the Skills a Step names and the repository's AGENTS.md."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


class ProfileError(Exception):
    """A Skill or AGENTS.md the Session needs is missing."""


class SkillNotFound(ProfileError):  # noqa: N818
    """A named Skill has no `SKILL.md` in the Skills directory."""


def skill_paths(skills_dir: Path, names: list[str]) -> list[Path]:
    """Resolve each Skill name to `<skills_dir>/<name>`; each must hold `SKILL.md`."""
    paths = [skills_dir / name for name in names]
    for name, path in zip(names, paths, strict=True):
        if not (path / "SKILL.md").is_file():
            msg = f"Skill {name!r} not found in {skills_dir}"
            raise SkillNotFound(msg)
    return paths


def check_skills(skills: list[Path]) -> list[Path]:
    """Return `skills` after checking each directory holds a `SKILL.md`."""
    for path in skills:
        if not (path / "SKILL.md").is_file():
            msg = f"Skill {path.name!r} not found in {path.parent}"
            raise SkillNotFound(msg)
    return skills


def agents_file(workdir: Path) -> Path:
    """Return `<workdir>/AGENTS.md`, or raise `ProfileError` if it is missing."""
    path = workdir / "AGENTS.md"
    if not path.is_file():
        msg = f"{workdir} has no AGENTS.md"
        raise ProfileError(msg)
    return path
