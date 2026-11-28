# AGENT.md

- Track: T3 Research & Study (Agentware 2026, Hackathon Raptors)
- Model: none required in mock mode (deterministic stdlib parser). Optional LLM extraction is out of the demo path; judge test cost $0.
- Stack: Python 3.11+ standard library only. No third-party packages.
- Tools (fixed allowlist of six): `fetch_source` (read-only local file/text), `parse_deadline`, `compare_existing`, `write_note` (only `data/notes/`), `make_brief`, `kill_switch` (env var or `KILL` file, checked before every tool call).
- Trace: one JSON line per step — ts, run_id, step, saw, decided, called, got_back, status — saved to `traces/run-<id>.jsonl`.
- Trigger: CLI invocation or cron; one source per run.
