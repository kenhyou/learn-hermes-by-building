"""Skill storage + on-demand discovery.

Skills live under $HERMES_HOME/skills/<name>/SKILL.md with frontmatter
(name, description) + a markdown body. Trimmed mirror of references' skills_tool.

list_skills() returns only METADATA (cheap, surfaced in the prompt); view_skill()
loads a full body on demand — progressive disclosure keeps prompts small.
"""

import os
from pathlib import Path


def _skills_dir() -> Path:
    home = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
    return home / "skills"


def parse_frontmatter(content: str) -> tuple[dict, str]:
    """Split a SKILL.md into (frontmatter dict, body). Minimal key: value parser
    (we avoid a PyYAML dependency for the thin slice)."""
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) == 3:
            _, fm_block, body = parts
            fm = {}
            for line in fm_block.strip().splitlines():
                if ":" in line:
                    key, _, val = line.partition(":")
                    fm[key.strip()] = val.strip()
            return fm, body.strip()
    return {}, content.strip()


def list_skills() -> list[dict]:
    """Metadata (name, description) for each skill — NO bodies loaded."""
    base = _skills_dir()
    skills = []
    if not base.exists():
        return skills
    for skill_dir in sorted(base.iterdir()):
        md = skill_dir / "SKILL.md"
        if md.exists():
            fm, _ = parse_frontmatter(md.read_text(encoding="utf-8"))
            skills.append(
                {
                    "name": fm.get("name", skill_dir.name),
                    "description": fm.get("description", ""),
                }
            )
    return skills


def view_skill(name: str) -> str | None:
    """Load a single skill's full body on demand, or None if not found."""
    md = _skills_dir() / name / "SKILL.md"
    if md.exists():
        _, body = parse_frontmatter(md.read_text(encoding="utf-8"))
        return body
    return None
