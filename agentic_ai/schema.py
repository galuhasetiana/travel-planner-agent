"""
agentic_ai/schema.py — the JSON shape every LLM step must follow (Version C).
Owner: package 3.
"""

import os
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()
ENABLE_P1 = os.getenv("ENABLE_P1", "false").lower() == "true"

CORE_ACTIONS = ("search_destinations", "get_routes", "search_transport",
                "search_accommodations", "ask_user", "book_transport",
                "book_accommodation", "generate_report", "final_answer")
P1_ACTIONS = ("get_weather",)   # the calendar (.ics) and the email file are written by generate_report
ACTIONS = CORE_ACTIONS + (P1_ACTIONS if ENABLE_P1 else ())


class AgentStep(BaseModel):
    thought: str
    action: Literal[ACTIONS]  # Literal accepts a tuple; P1 actions only when enabled
    args: dict
