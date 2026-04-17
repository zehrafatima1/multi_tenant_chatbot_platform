"""
core/prompts.py
===============
System-level instructions shared across agent nodes.
The heavy ReAct JSON-loop prompt is gone — the graph-node agent
constructs targeted prompts inside each node instead.
"""

# Default fallback when the tenant has no custom system instructions
DEFAULT_SYSTEM_INSTRUCTIONS = (
    "Help users with their questions warmly and professionally. "
    "Capture leads when they show buying intent, assist with appointment bookings, "
    "and escalate unresolved issues to the support team. "
    "If you don't know something, say so honestly rather than guessing."
)
