"""Phase 10 acceptance test — Gateway + Streaming + Slack.

With a fake transport (no network): the adapter receives messages, an allowlisted
user gets a streamed reply (thinking scrubbed), a non-allowlisted user is refused.
"""

from gateway.gateway import Gateway
from gateway.platforms.slack import SlackAdapter
from gateway.stream_consumer import StreamConsumer


class FakeTransport:
    def __init__(self, events):
        self.events = events
        self.posted = []

    def fetch(self):
        return self.events

    def post(self, chat, text):
        self.posted.append((chat, text))


class FakeAgent:
    def run(self, text):
        return "<think>internal reasoning</think>" + "A" * 250  # long reply + thinking


def _gateway(events, allowlist):
    t = FakeTransport(events)
    gw = Gateway(
        SlackAdapter(t, bot_token="xoxb-test"),
        agent_factory=lambda: FakeAgent(),
        allowlist=allowlist,
        consumer=StreamConsumer(chunk_size=200),
    )
    return gw, t


def test_adapter_receives_messages():
    t = FakeTransport([{"user": "U1", "channel": "C1", "text": "hi"}])
    adapter = SlackAdapter(t, bot_token="xoxb-test")
    assert adapter.poll() == [{"user": "U1", "chat_id": "C1", "text": "hi"}]


def test_allowlisted_user_gets_a_streamed_reply():
    gw, t = _gateway([{"user": "U1", "channel": "C1", "text": "hi"}], allowlist={"U1"})
    gw.poll_once()
    assert len(t.posted) == 2  # 250 chars / 200 = 2 chunks
    assert all(chat == "C1" for chat, _ in t.posted)  # all to the right chat
    assert not any(
        "internal reasoning" in text for _, text in t.posted
    )  # thinking scrubbed


def test_non_allowlisted_user_is_rejected():
    gw, t = _gateway([], allowlist={"U1"})
    served = gw.handle({"user": "BAD", "chat_id": "C2", "text": "hi"})
    assert served is False
    assert t.posted == [("C2", "Unauthorized.")]  # refused, no agent run
