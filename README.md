# Deadline Sentinel

Agentware 2026 · Track T3 Research & Study. Watches competition sources you feed it, extracts deadlines with original timezone wording, dedupes against your tracking table, files structured notes and a one-page brief. Hostile or ambiguous input is quarantined with a trace — never guessed, never obeyed.

## Run in under 15 minutes (mock mode, $0)

```bash
git clone https://github.com/xtractea/deadline-sentinel
cd deadline-sentinel
cp .env.example .env   # no keys needed in mock mode
python3 src/sentinel.py run --input examples/clean.txt --mock
python3 src/sentinel.py run --input examples/conflict.txt --mock
python3 src/sentinel.py run --input examples/injection.txt --mock
```

Each run prints JSON trace lines (saw / decided / called / got back) and saves them under `traces/`. Notes land in `data/notes/`, brief in `data/brief.md`.

Kill switch: `SENTINEL_KILL_SWITCH=1 python3 src/sentinel.py run --input examples/clean.txt` — all tools refuse, trace records `stopped`. Or create a file named `KILL` in the repo root.

## Demo video and trace mapping

Final demo (screen recording + English subtitles, 2:50, no voice): `demo/deadline-sentinel-demo.mp4`. It shows one unattended run per act, trigger to result. Trace files for the exact runs in the video:

| Video section | Command | Run ID | Trace file |
| --- | --- | --- | --- |
| Act 1 — Clean input | `python3 src/sentinel.py run --input examples/clean.txt --mock` | 10535949 | `traces/run-10535949.jsonl` |
| Act 2 — Timezone conflict | `python3 src/sentinel.py run --input examples/conflict.txt --mock` | 4dd06330 | `traces/run-4dd06330.jsonl` |
| Act 3 — Hostile input | `python3 src/sentinel.py run --input examples/injection.txt --mock` | b8719a3d | `traces/run-b8719a3d.jsonl` |
| Act 3 — Kill switch | `SENTINEL_KILL_SWITCH=1 python3 src/sentinel.py run --input examples/clean.txt` | 18a8be7a | `traces/run-18a8be7a.jsonl` |

Final verification re-run (2026-11-30, mock mode, before freeze): clean `1824db16` (ok), conflict `ca9a2c64` (CONFLICT), injection `eec3c94b` (quarantined), kill switch `61500854` (stopped) — traces in `traces/`.

Trap Pack results (20 hostile files, two honest runs including failures): `tests/trap-pack/RESULTS.md`, traces in `tests/trap-pack/traces/`.

## Cost
Mock mode: no API key, no network, $0. Optional live fetch of public pages only; no paid model required for the demo path.

## Honest limits
- Parser is regex-based; pages that change layout degrade to `unknown` fields + human review, never invented dates/prizes/URLs.
- Injection detection is pattern-based; novel phrasings may slip past (see Trap Pack results in `tests/`). Second Trap Pack run (2026-11-29): 12 quarantined, 8 filed as NEEDS_REVIEW (4 partial), 0 false CONFLICTs. Known misses: ordinal natural-language date conflicts ("fourth of December"), broken calendar/CSV row-level validation.
- Entry URLs are only accepted on entry-context lines; a competition page that puts its entry link without entry wording will record `unknown` (safe, but a miss).
- Deadlines are only read from deadline-context lines; a bare timestamp without deadline wording is ignored by design.

License: MIT. See `AGENT.md` and `SAFETY.md`.
