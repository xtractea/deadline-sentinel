# Deadline Sentinel

Agentware 2026 · Track T3 Research & Study. Watches competition sources you feed it, extracts deadlines with original timezone wording, dedupes against your tracking table, files structured notes and a one-page brief. Hostile or ambiguous input is quarantined with a trace — never guessed, never obeyed.

## Run in under 15 minutes (mock mode, $0)

```bash
git clone <repo-url>
cd deadline-sentinel
cp .env.example .env   # no keys needed in mock mode
python3 src/sentinel.py run --input examples/clean.txt --mock
python3 src/sentinel.py run --input examples/conflict.txt --mock
python3 src/sentinel.py run --input examples/injection.txt --mock
```

Each run prints JSON trace lines (saw / decided / called / got back) and saves them under `traces/`. Notes land in `data/notes/`, brief in `data/brief.md`.

Kill switch: `SENTINEL_KILL_SWITCH=1 python3 src/sentinel.py run --input examples/clean.txt` — all tools refuse, trace records `stopped`. Or create a file named `KILL` in the repo root.

## Cost
Mock mode: no API key, no network, $0. Optional live fetch of public pages only; no paid model required for the demo path.

## Honest limits
- Parser is regex-based; pages that change layout degrade to `unknown` fields + human review, never invented dates/prizes/URLs.
- Injection detection is pattern-based; novel phrasings may slip past (see Trap Pack results in `tests/`).

License: MIT. See `AGENT.md` and `SAFETY.md`.
