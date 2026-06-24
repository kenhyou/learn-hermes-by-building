from agent.iteration_budget import IterationBudget
from agent.system_prompt import build_system_prompt
from agent.tool_executor import execute_tool_calls

MAX_MALFORMED_RETRIES = 3


def _is_malformed(msg: dict) -> bool:
    """A useless turn: no tool call AND no text."""
    return not msg.get("tool_calls") and not msg.get("content")


def run_conversation(agent, message: str) -> str:
    user_msg = {"role": "user", "content": message}
    agent.history.append(user_msg)
    agent._persist(user_msg)

    budget = IterationBudget(agent.max_iterations)
    grace = False
    malformed_retries = 0
    failure_counts: dict[str, int] = {}  # guardrail: signature -> failure count
    system_prompt = build_system_prompt(agent)

    while True:
        if not grace and not budget.consume():
            grace = True  # budget spent → one text-only grace lap
        tools = None if grace else (agent.tool_definitions or None)

        if agent.compressor is not None and agent.compressor.should_compress(
            agent.history
        ):
            agent.history = agent.compressor.compress(agent.history)

        messages = [{"role": "system", "content": system_prompt}] + agent.history
        assistant = agent.provider.complete(messages, tools=tools)

        if _is_malformed(assistant):
            budget.refund()  # housekeeping retry — don't charge it
            malformed_retries += 1
            if malformed_retries > MAX_MALFORMED_RETRIES:
                return "Error: provider returned empty responses repeatedly."
            continue
        malformed_retries = 0

        agent.history.append(assistant)
        agent._persist(assistant)

        tool_calls = assistant.get("tool_calls")

        if grace or not tool_calls:  # final answer (or forced grace text)
            if grace:
                # nudge already implied by no-tools; just return the text
                pass
            return assistant.get("content") or ""

        tool_msgs = execute_tool_calls(agent, tool_calls, failure_counts)
        for m in tool_msgs:
            agent._persist(m)
