"""Background memory/skill review - fork the agent under a tool whitelist."""

REVIEW_WHITELIST = {"skill_manage"}

REVIEW_PROMPT = (
    "Review the recent conversation. If a reusable skill would help, create it "
    "with skill_manage. Do not perfom any other action."
)


def auto_deny(*args, **kwargs) -> str:
    """Approval handler for background work: never blocks, always declines."""
    return "deny"


def run_background_review(parent, review_provider=None, whitelist=None):
    """Fork the parent int a whitelisted review agent and run one review turn.

    Return the fork so callers (and tests) can inspect what it did. The fork
    reuses the parent's provider unless an explicit one is given (tests pass a mock).
    """
    from run_agent import AIAgent

    wl = whitelist if whitelist is not None else REVIEW_WHITELIST
    provider = review_provider or parent.provider
    fork = AIAgent(provider, tool_whitelist=wl)
    # In a fuller build, auto_deny would be installed as the approval callback
    # here so any approval-gated tool resolves to "deny" instead of input().
    fork.run(REVIEW_PROMPT)
    return fork
