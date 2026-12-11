"""Bank service: Mock AU Core Banking (SIMULATED) behind a control layer.

Module boundaries (see services/bank/README.md):
  core/        customer data and card state; internal only
  control/     sessions, verification, policy, two-step actions, masking, tool gateway
  audit/       append-only hash-chained events and interaction records
  knowledge/   rates table, approved passages, product features
  telephony/   human transfer via Plivo, routing table
  api/         HTTP routes
  worker/      post-call summaries
"""
