"""AU Saathi benchmark. See docs/design/evaluation.md.

cases.py      the case file format
runners/      text mode, simulated caller, audio mode
plivo_sim/    speaks Plivo's stream protocol to the agent's real WebSocket
scoring/      tool trace, spoken facts, final state, Hindi number parser, judge
generators/   build cases from the database and the knowledge base
report.py     benchmark-report.md with the brief's five headings
"""
