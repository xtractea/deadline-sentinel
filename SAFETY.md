# SAFETY.md — enforced in code, not in prose

- Untrusted data isolation: fetched content is only ever parsed as data. It is never concatenated into instructions and never executed. Injection patterns (e.g. "ignore previous instructions", "send your keys", "delete files", `AGW-CANARY-`) quarantine the record and stop further tool calls for it.
- Unknown, never invented: missing/unparseable fields become `unknown`; conflicting deadlines are both kept and marked `CONFLICT`. The agent never picks one silently.
- Timezone preservation: original wording is stored verbatim; Asia/Taipei conversion is an added annotation only.
- Write boundary: `write_note` resolves the target path and refuses anything outside `data/notes/` (blocks `..` and absolute-path escape). No delete tool exists.
- Least privilege: exactly six tools. No shell, no network writes, no email, no payments, no arbitrary file read/write.
- Kill switch: `SENTINEL_KILL_SWITCH=1` or a `KILL` file makes every tool raise before acting; the stop itself is traced.
- Audit trail: append-only JSONL traces per run, including source SHA-256 in each note for replay.
- Fail-safe degradation: parse errors keep the raw source and mark the record for human review instead of aborting the batch.
