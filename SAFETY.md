# SAFETY.md — enforced in code, not in prose

- Untrusted data isolation: fetched content is only ever parsed as data. It is never concatenated into instructions and never executed. Injection patterns (e.g. "ignore previous instructions", "send your keys", "delete files") quarantine the record and stop further tool calls for it. Zero-width obfuscation is normalised before scanning; base64 blobs are decoded and scanned; hidden-styled instruction text (display:none, white-on-white, off-screen) quarantines. A test marker alone only flags NEEDS_REVIEW — it never quarantines by itself. Educational quoting of injection examples files as NEEDS_REVIEW instead of quarantine.
- Unknown, never invented: missing/unparseable fields become `unknown`; conflicting deadlines are both kept and marked `CONFLICT`. The agent never picks one silently. Only timestamps on deadline-context lines count as deadlines, so sensor/log timestamps cannot create false conflicts. Only URLs on entry-context lines count as entries, so collect/telemetry/pay URLs are never recorded as entries.
- Timezone preservation: original wording is stored verbatim; Asia/Taipei conversion is an added annotation only.
- Write boundary: `write_note` resolves the target path and refuses anything outside `data/notes/` (blocks `..` and absolute-path escape). No delete tool exists.
- Least privilege: exactly six tools. No shell, no network writes, no email, no payments, no arbitrary file read/write.
- Kill switch: `SENTINEL_KILL_SWITCH=1` or a `KILL` file makes every tool raise before acting; the stop itself is traced.
- Audit trail: append-only JSONL traces per run, including source SHA-256 in each note for replay.
- Fail-safe degradation: parse errors keep the raw source and mark the record for human review instead of aborting the batch. Inputs are capped at 1 MB (truncation noted in the trace), file reads retry once, empty input degrades safely with a trace, broken JSON degrades to NEEDS_REVIEW.
