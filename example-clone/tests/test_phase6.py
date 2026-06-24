"""Phase 6 acceptance test — System Prompt Assembly + Identity + Context Files.

Asserts: the prompt is built once per session (cache-once), exactly one project
context source is injected by priority, and SOUL.md is sourced from HERMES_HOME
(global identity) rather than cwd.
"""

import types

from agent.system_prompt import (
    build_system_prompt,
    discover_context_file,
    load_soul_md,
)


def _write(path, text):
    path.write_text(text, encoding="utf-8")


def test_prompt_built_once_per_session(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))

    agent = types.SimpleNamespace()
    p1 = build_system_prompt(agent, cwd=str(tmp_path))
    p2 = build_system_prompt(agent, cwd=str(tmp_path))

    assert p1 is p2  # same cached object, not rebuilt
    assert agent._cached_system_prompt is p1


def test_one_context_source_chosen_by_priority(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))
    _write(tmp_path / "AGENTS.md", "# agents rules")
    _write(tmp_path / "CLAUDE.md", "# claude rules")  # lower priority

    context_file = discover_context_file(cwd=str(tmp_path))
    assert context_file is not None
    name, _ = context_file
    assert name == "AGENTS.md"  # higher priority wins

    prompt = build_system_prompt(types.SimpleNamespace(), cwd=str(tmp_path))
    assert "AGENTS.md" in prompt
    assert "CLAUDE.md" not in prompt  # exactly one source injected


def test_soul_sourced_from_hermes_home_not_cwd(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    proj = tmp_path / "proj"
    proj.mkdir()
    _write(home / "SOUL.md", "I am the global identity.")
    _write(proj / "SOUL.md", "I am a cwd impostor.")  # must be ignored
    monkeypatch.setenv("HERMES_HOME", str(home))

    assert load_soul_md() == "I am the global identity."

    prompt = build_system_prompt(types.SimpleNamespace(), cwd=str(proj))
    assert "global identity" in prompt
    assert "impostor" not in prompt  # cwd SOUL.md never loaded
