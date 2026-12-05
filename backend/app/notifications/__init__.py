"""Phase 7 notification module.

Personalised tracking + notifications built on the existing profile identity
and the Phase 3 Recommendation Engine. Phase 7 never re-implements eligibility
or scoring: it consumes ``generate_recommendations`` output and only wraps it
with preference checks, delivery policies and an idempotency ledger.
"""