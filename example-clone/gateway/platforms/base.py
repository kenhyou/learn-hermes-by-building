"""Platform adapter contract — one interface every messenger implements."""

from abc import ABC, abstractmethod


class BasePlatformAdapter(ABC):
    name: str

    @abstractmethod
    def poll(self) -> list[dict]:
        """Fetch inbound messages, normalized: [{'user', 'chat_id', 'text'}, ...]."""
        ...

    @abstractmethod
    def send(self, chat_id: str, text: str) -> None:
        """Deliver one outbound message (or chunk) to a chat."""
        ...
