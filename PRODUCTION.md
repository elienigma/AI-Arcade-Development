# Production plan

Measure p50 and p95 response time, cost and retries by model and game. Dashboard inputs should include gateway status codes, per-step latency, Redis limiter hits, and job queue depth. Start with alerts for model error rate above 5% over 10 minutes and p95 wait above 8 seconds. Reassess thresholds using real benchmarks.

Use the offline eval gate in CI. Block a release on failed rule or isolation checks. Review a small sample of live sessions with consent and turn unexpected failures into new eval cases.

Gateway requests carry an ID. Real model-call events include game, step, elapsed time, tokens, outcome and cost when reported. No ordinary log should contain passwords, API keys, full prompts, correct answers, or session cookies. Production would ship structured events to limited-access storage with rotating files and short retention. Redact trace inputs before enabling any full-prompt trace collection.

Set separate budgets per game and player, and an account-level provider cap before inviting real players. The current preview limits actions and completion sizes, reserves a daily per-player token allowance, and sets bounded model timeouts. Exact monthly spend alerting, live dashboards, and a production trace collector are deployment work.
