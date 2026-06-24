"""Slack adapter — inbound poll + outbound send via an injected transport.

The transport abstracts the real Slack client (slack_sdk in production, a fake
in tests), so the adapter is testable without network. Mirrors how references'
slack.py wraps the Slack API behind the BasePlatformAdapter contract.
"""

from gateway.platforms.base import BasePlatformAdapter


class SlackAdapter(BasePlatformAdapter):
    name = "slack"

    def __init__(self, transport, bot_token: str = "") -> None:
        self._transport = transport  # has .fetch() and .post(chat, text)
        self._bot_token = bot_token

    def poll(self) -> list[dict]:
        """Normalize raw Slack events into the gateway's message shape."""
        return [
            {"user": e["user"], "chat_id": e["channel"], "text": e["text"]}
            for e in self._transport.fetch()
        ]

    def send(self, chat_id: str, text: str) -> None:
        self._transport.post(chat_id, text)
