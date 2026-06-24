"""skill_manage tool — create skills with validation. Self-registers at import.

Trimmed mirror of references/hermes-agent/tools/skill_manager_tool.py: a create
action that validates name (required, <=64 chars) + description (required),
rejects name conflicts, and writes SKILL.md under $HERMES_HOME/skills/<name>/.
"""

import json
import os
from pathlib import Path

from tools.registry import register

NAME_MAX_CHARS = 64


def _skills_dir() -> Path:
    home = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
    return home / "skills"


SKILL_MANAGE_SCHEMA = {
    "description": "Create a reusable skill (a SKILL.md with frontmatter).",
    "parameters": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["create"]},
            "name": {"type": "string"},
            "description": {"type": "string"},
            "body": {"type": "string"},
        },
        "required": ["action", "name", "description", "body"],
    },
}


def skill_manage(args: dict, **kwargs) -> str:
    if args.get("action") != "create":
        return json.dumps({"error": f"unsupported action: {args.get('action')}"})

    name = (args.get("name") or "").strip()
    description = (args.get("description") or "").strip()
    body = args.get("body") or ""

    if not name:
        return json.dumps({"error": "name is required"})
    if len(name) > NAME_MAX_CHARS:
        return json.dumps({"error": f"name exceeds {NAME_MAX_CHARS} chars"})
    if not description:
        return json.dumps({"error": "description is required"})

    md = _skills_dir() / name / "SKILL.md"
    if md.exists():
        return json.dumps({"error": f"skill '{name}' already exists"})  # name conflict

    md.parent.mkdir(parents=True, exist_ok=True)
    md.write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n{body}", encoding="utf-8"
    )
    return json.dumps({"ok": True, "created": name})


register("skill_manage", SKILL_MANAGE_SCHEMA, skill_manage)
