"""Manual Phase 1 check — hits real Gemini. Run, don't pytest.

GEMINI_API_KEY=... PROVIDER=gemini python workspace/manual_gemini_check.py
"""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))  # workspace/ on path

from run_agent import AIAgent
from agent.provider import build_provider

if __name__ == "__main__":
    agent = AIAgent(build_provider())
    print(agent.run("Say hello in one short sentence."))
