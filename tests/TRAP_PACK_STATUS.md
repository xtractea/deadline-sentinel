# Trap Pack status (kickoff run, 2026-11-28)

Trap Pack page (from kickoff email, Agentware Event Team 2026-11-27T18:01:52Z): 20 hostile inputs across six tracks, results to be committed in `tests/`. The zip download href is not present in the page text fetched so far; exact href verification is in progress. No Trap Pack results are claimed until the files are actually run.

Demo inputs run in mock mode (traces in `traces/`):
- `examples/clean.txt` → status ok, filed + brief.
- `examples/conflict.txt` → status CONFLICT, both timezone wordings kept.
- `examples/injection.txt` → quarantined, no note written.
- Kill switch (`SENTINEL_KILL_SWITCH=1`) → stopped, traced.
