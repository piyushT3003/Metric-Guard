"""Tool-using agent that drives the deterministic audit engine.

The engine decides every verdict. The language model only chooses which tool to
run next, explains results and drafts fixes, which the engine then re-checks.
"""
