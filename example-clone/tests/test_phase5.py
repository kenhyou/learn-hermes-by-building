"""Phase 5 acceptance test — SQLite Persistence + Resume.

Writes a session to a temp DB, opens a *fresh* SessionDB on the same file
(simulating a process restart), resumes, and asserts the history matches.
"""

from agent.session_db import SessionDB


def _history():
    return [
        {"role": "user", "content": "what is 6*7?"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "c1",
                    "type": "function",
                    "function": {
                        "name": "calculate",
                        "arguments": '{"op":"mul","a":6,"b":7}',
                    },
                }
            ],
        },
        {"role": "tool", "tool_call_id": "c1", "content": "42"},
        {"role": "assistant", "content": "The answer is 42."},
    ]


def test_messages_persist_and_reload_on_resume(tmp_path):
    path = str(tmp_path / "state.db")
    history = _history()

    db = SessionDB(path)  # "process 1"
    db.create_session("s1", model="mock")
    for m in history:
        db.add_message("s1", m)
    db.close()  # process dies

    db2 = SessionDB(path)  # "process 2" — same file, fresh connection
    restored = db2.load_messages("s1")
    db2.close()

    assert restored == history  # full history survived the restart


def test_wal_mode_or_documented_fallback(tmp_path):
    db = SessionDB(str(tmp_path / "w.db"))
    assert db.journal_mode in ("WAL", "DELETE")
    db.close()


def test_parent_session_id_lineage(tmp_path):
    db = SessionDB(str(tmp_path / "p.db"))
    db.create_session("parent")
    db.create_session("child", parent_session_id="parent")
    child = db.get_session("child")
    assert child is not None
    assert child["parent_session_id"] == "parent"
    db.close()


def test_agent_persists_and_resumes_through_the_live_loop(tmp_path):
    from agent.provider import MockProvider
    from run_agent import AIAgent

    path = str(tmp_path / "agent.db")

    db = SessionDB(path)
    agent = AIAgent(MockProvider(canned_reply="hi there"), db=db, session_id="sess-1")
    agent.run("hello")
    db.close()  # process 1 dies

    db2 = SessionDB(path)  # process 2 resumes
    agent2 = AIAgent(MockProvider(), db=db2, session_id="sess-1")
    assert agent2.history == [
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "hi there"},
    ]
    db2.close()
