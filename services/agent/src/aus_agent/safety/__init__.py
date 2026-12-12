"""Checks that run on text, shared by the text agent and the voice pipeline.

redaction.py  caller input: secrets and long numbers removed before the LLM or logs see them
numbers.py    finding amounts, rates and dates in text
grounding.py  agent output: every figure grounded, no unearned success claim, no secrets
"""
