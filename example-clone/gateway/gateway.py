"""Gateway — authorize at the door, route to the agent, stream the reply.

Authorization (allowlist) is enforced HERE, before any agent work, so the core
loop stays auth-free and one policy covers every platform adapter.
"""


class Gateway:
    def __init__(self, adapter, agent_factory, allowlist, consumer):
        self.adapter = adapter
        self.agent_factory = agent_factory  # callable -> a fresh AIAgent / session
        self.allowlist = set(allowlist)
        self.consumer = consumer

    def handle(self, msg: dict) -> bool:
        """Process one inbound message. True if served, False if refused."""
        if msg["user"] not in self.allowlist:  # trust boundary — before any work
            self.adapter.send(msg["chat_id"], "Unauthorized.")
            return False
        reply = self.agent_factory().run(msg["text"])
        for chunk in self.consumer.consume(reply):
            self.adapter.send(msg["chat_id"], chunk)  # streamed delivery
        return True

    def poll_once(self) -> None:
        for msg in self.adapter.poll():
            self.handle(msg)
