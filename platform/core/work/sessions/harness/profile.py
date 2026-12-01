"""The Session profile: the Skills and extensions a Step names, and AGENTS.md."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


class ProfileError(Exception):
    """Something the Session's profile names is missing."""


class SkillNotFound(ProfileError):  # noqa: N818
    """A named Skill has no `SKILL.md` in the Skills directory."""


class ExtensionNotFound(ProfileError):  # noqa: N818
    """A named pi extension is not at its path."""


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


def check_extensions(extensions: list[Path]) -> list[Path]:
    """Return `extensions` after checking each path exists."""
    for path in extensions:
        if not path.exists():
            msg = f"extension {path.name!r} not found at {path}"
            raise ExtensionNotFound(msg)
    return extensions


def agents_file(workdir: Path) -> Path:
    """Return `<workdir>/AGENTS.md`, or raise `ProfileError` if it is missing."""
    path = workdir / "AGENTS.md"
    if not path.is_file():
        msg = f"{workdir} has no AGENTS.md"
        raise ProfileError(msg)
    return path
