"""
llm/prompts.py — the two prompt variations for Version B.
Owner: package 2.  Keep these identical to section 5 of the assignment document.
"""

SIMPLE = """\
{request}
Make me a travel plan."""

STRUCTURED = """\
You are a travel planner in Bandung.
{request}
Rules:
- The total cost must not exceed the user's budget.
- Choose an efficient visiting order.
- Recommend one accommodation.
Output format:
1. A schedule table (time, place, activity)
2. A cost table (item, cost) with the total
3. The recommended accommodation and why"""

PROMPTS = {1: SIMPLE, 2: STRUCTURED}
