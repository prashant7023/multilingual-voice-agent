"""The agent's brain, independent of audio: prompt, LLM client, and the turn loop.

The text agent (chat CLI and text-mode evals) uses it directly. The voice pipeline uses the
same prompt, tools, safety checks and language tracker.
"""
