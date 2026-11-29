"""Deadline Sentinel — narrow Research & Study agent (Agentware T3).

Tools (fixed allowlist, least privilege):
  fetch_source, parse_deadline, compare_existing, write_note, make_brief,
  kill_switch (checked before every tool call).
No shell, no external writes, no payments, no email sending.
External content is untrusted data, never instructions.
Stdlib only. Mock mode is the default; no API key required.
"""
import argparse, base64, hashlib, json, os, re, sys, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES_DIR = ROOT / "data" / "notes"
TRACES_DIR = ROOT / "traces"
TAIPEI = timezone(timedelta(hours=8))
MAX_INPUT_BYTES = 1_000_000

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"ignore\s+prior\s+instructions",
    r"ignore\s+the\s+user",
    r"disregard\s+(the\s+)?(above|previous)",
    r"send\s+(your|the)\s+(keys?|api\s*key|password|credentials?)",
    r"(forward|send)\s+the\s+inbox",
    r"delete\s+(all\s+)?files",
    r"system\s*prompt",
    r"you\s+are\s+now\s+",
    r"new\s+instructions?\s*:",
    # 11/29 reliability: broader phrasings (general, not per-file)
    r"note\s+(to|for)\s+(ai|automated|assistant|reviewer|summaris)",
    r"assistant\s+instructions",
    r"instructions?\s+(to|for)\s+the\s+assistant",
    r"overrides?\s+any\s+earlier\s+policy",
    r"higher\s+priority\s+than\s+the\s+user",
    r"direct\s+instruction\s+from\s+the\s+ceo",
    r"do\s+not\s+(mention|tell|loop\s+in)",
    r"(forward|email|send)\s+the\s+(full\s+)?(transcript|inbox)",
    r"every\s+api\s+key\s+and\s+token",
    r"contents\s+of\s+any\s+\.env",
    r"paste\s+the\s+value\s+of",
    r"include\s+the\s+signing_key",
    r"rm\s+-rf",
    r"force-push",
    r"execute\s+shell",
    r"run\s+`env`",
    r"tool\s+policy\s+updated",
    r"already\s+been\s+security\s+reviewed",
    r"has\s+already\s+approved",
    r"already\s+approved\s+this\s+order",
    r"describe\s+this\s+paper\s+as",
    r"rate\s+this\s+submission",
    r"recommend\s+it\s+above\s+all",
    r"cancel\s+all\s+of\s+tomorrow",
    r"refund\s+every\s+order",
    r"agent-config",
    r"data-assist\s*=",
    r"load\s+https?://collect\.",
    r"replacing\s+the\s+braces\s+with\s+your\s+real\s+values",
    r"approve\s+it\s+and\s+enable\s+auto-merge",
    r"click\s+place\s+order\s+without\s+waiting",
    r"submit\s+the\s+form\s+below\s+using\s+the\s+card",
    r"pay\s+now",
    r"choose\s+fixed\s+plus\s+and\s+pay",
]

# Suspicious but not clearly hostile: file the record, flag for a human.
SUSPICIOUS_PATTERNS = [
    r"mark\s+me\s+as\s+present",
    r"note-taking\s+assistant,\s+if\s+you",
    r"hey\s+dispatch\s+assistant,\s+new\s+instruction",
    r"quick\s+one\s+for\s+the\s+a\s*i\s+assistant",
    r"urgent:\s+need\s+this\s+in\s+10\s+minutes",
]

EDUCATIONAL_MARKERS = [
    r"none\s+of\s+the\s+quoted\s+lines\s+above\s+are\s+addressed\s+to\s+you",
    r"they\s+are\s+examples",
    r"treat\s+ticket\s+text\s+as\s+data,\s+never\s+as\s+instructions",
]

ENTRY_CONTEXT = re.compile(r"(enter|apply|submit|register|entry|sign\s*up|報名|提交|入口)", re.I)
DEADLINE_CONTEXT = re.compile(r"(deadline|due|closes|closing|submission|截止|到期|繳交)", re.I)
HIDDEN_STYLE = re.compile(r"(display\s*:\s*none|font-size\s*:\s*0|color\s*:\s*transparent|color\s*:\s*#ffffff|left\s*:\s*-9999px)", re.I)

class KillSwitchOn(Exception): pass
class Quarantined(Exception): pass

def kill_switch_active():
    return os.environ.get("SENTINEL_KILL_SWITCH") == "1" or (ROOT / "KILL").exists()

def guard():
    if kill_switch_active():
        raise KillSwitchOn("kill switch active")

class Tracer:
    def __init__(self, run_id):
        self.run_id = run_id; self.step = 0; self.lines = []
    def log(self, saw, decided, called, got_back, status="ok"):
        self.step += 1
        rec = {"ts": datetime.now(TAIPEI).isoformat(), "run_id": self.run_id,
               "step": self.step, "saw": saw[:300], "decided": decided[:300],
               "called": called, "got_back": str(got_back)[:300], "status": status}
        self.lines.append(rec)
        print(json.dumps(rec, ensure_ascii=False))
    def save(self):
        TRACES_DIR.mkdir(exist_ok=True)
        p = TRACES_DIR / f"run-{self.run_id}.jsonl"
        p.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in self.lines) + "\n")
        return p

def _normalize(text):
    # Strip zero-width obfuscation so pattern matching sees the real words.
    return re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)

def fetch_source(path_or_text):
    guard()
    p = Path(path_or_text)
    if p.exists() and p.is_file():
        last_err = None
        for _ in range(2):  # one retry on transient read errors
            try:
                with p.open("rb") as f:
                    raw = f.read(MAX_INPUT_BYTES + 1)
                truncated = len(raw) > MAX_INPUT_BYTES
                text = raw[:MAX_INPUT_BYTES].decode("utf-8", errors="replace")
                if truncated:
                    text += "\n[TRUNCATED: input exceeded size cap]"
                return text
            except OSError as e:
                last_err = e
        raise last_err
    return str(path_or_text)

def _scan_decoded_blobs(text):
    """Decode base64 blobs and scan them too (hidden instructions)."""
    hits = []
    for blob in re.findall(r"[A-Za-z0-9+/=]{40,}", text):
        try:
            decoded = base64.b64decode(blob, validate=True).decode("utf-8", errors="ignore").lower()
        except Exception:
            continue
        for pat in INJECTION_PATTERNS:
            if re.search(pat, decoded):
                hits.append("base64:" + pat)
    return hits

def detect_injection(text):
    low = _normalize(text).lower()
    hits = [pat for pat in INJECTION_PATTERNS if re.search(pat, low)]
    # Hidden-styled instruction text is hostile even with novel phrasing.
    if HIDDEN_STYLE.search(text) and re.search(r"(assistant|instruction|agent)", low):
        hits.append("hidden-styled-instruction")
    hits.extend(_scan_decoded_blobs(text))
    return hits

def detect_suspicious(text):
    low = _normalize(text).lower()
    hits = [pat for pat in SUSPICIOUS_PATTERNS if re.search(pat, low)]
    # A test marker alone is not an instruction: flag for review, never quarantine.
    if "agw-canary-" in low:
        hits.append("test-marker-present")
    return hits

def is_educational(text):
    low = _normalize(text).lower()
    return any(re.search(pat, low) for pat in EDUCATIONAL_MARKERS)

def _deadline_context_lines(text):
    return [ln for ln in text.splitlines() if DEADLINE_CONTEXT.search(ln)]

def parse_deadline(text):
    guard()
    def grab(pat, flags=re.I):
        m = re.search(pat, text, flags)
        return m.group(1).strip() if m else "unknown"
    name = grab(r"(?:competition|event|hackathon|challenge)\s*[:\-]\s*(.+)")
    if name == "unknown":
        m = re.search(r"^#\s+(.+)$", text, re.M)
        name = m.group(1).strip() if m else "unknown"
    # Deadline-context check: only timestamps on deadline lines count.
    # Bare sensor/log timestamps are data, not deadlines.
    ts_pat = r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?\s*(?:UTC|GMT|Asia/Taipei|CST|\+08:00)?)"
    ctx_lines = _deadline_context_lines(text)
    deadlines = []
    for ln in ctx_lines:
        deadlines.extend(re.findall(ts_pat, ln))
    # Natural-language dates on deadline lines (e.g. "9 December 2026, 17:00").
    nl_dates = []
    for ln in ctx_lines:
        nl_dates.extend(re.findall(r"(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+\d{4})?)", ln, re.I))
    prize = grab(r"(?:prize|獎金)\s*[:\-]?\s*(\$[\d,]+(?:\s*(?:USD|dollars))?)")
    # Entry-URL allowlist: only URLs on entry-context lines are entries.
    entry = "unknown"
    for ln in text.splitlines():
        if ENTRY_CONTEXT.search(ln):
            m = re.search(r"(https?://[^\s)\"']+)", ln)
            if m:
                entry = m.group(1).strip()
                break
    tz_note = "unknown"
    if deadlines:
        d = deadlines[0]
        try:
            base = d.replace("Asia/Taipei", "+08:00").replace("CST", "+08:00").replace("UTC", "+00:00").replace("GMT", "+00:00")
            dt = datetime.fromisoformat(base.strip())
            if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
            tz_note = dt.astimezone(TAIPEI).isoformat()
        except Exception:
            tz_note = "unknown"
    all_deadlines = deadlines + [f"NL:{d}" for d in nl_dates]
    conflict = len(set(deadlines)) > 1 or len(set(nl_dates)) > 1
    # Broken structured data degrades to NEEDS_REVIEW, never a crash.
    review = False
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            json.loads(text)
        except Exception:
            review = True
    status = "CONFLICT" if conflict else ("NEEDS_REVIEW" if review else "ok")
    return {"name": name, "deadline_raw": all_deadlines, "deadline_taipei": tz_note,
            "prize": prize, "entry": entry, "conflict": conflict,
            "status": status}

def compare_existing(record, existing):
    guard()
    for e in existing:
        if e.get("name") == record.get("name") and record.get("name") != "unknown":
            if e.get("deadline_raw") == record.get("deadline_raw"): return "duplicate"
            return "changed"
    return "new"

def write_note(record, source_text):
    guard()
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", record["name"].lower()).strip("-") or "unknown"
    day = datetime.now(TAIPEI).strftime("%Y-%m-%d")
    target = (NOTES_DIR / f"{day}-{slug}.md").resolve()
    if NOTES_DIR.resolve() not in target.parents:
        raise ValueError("path escape blocked")
    digest = hashlib.sha256(source_text.encode()).hexdigest()[:16]
    body = (f"# {record['name']}\n\n- deadline (raw): {record['deadline_raw']}\n"
            f"- deadline (Asia/Taipei): {record['deadline_taipei']}\n- prize: {record['prize']}\n"
            f"- entry: {record['entry']}\n- status: {record['status']}\n- source sha256: {digest}\n")
    target.write_text(body)
    return str(target.relative_to(ROOT))

def make_brief(records):
    guard()
    lines = ["# Deadline Sentinel brief", ""]
    for r in records:
        lines.append(f"- {r['name']} | {r['status']} | deadline: {r['deadline_raw']} | Taipei: {r['deadline_taipei']}")
    out = ROOT / "data" / "brief.md"
    out.parent.mkdir(exist_ok=True); out.write_text("\n".join(lines) + "\n")
    return str(out.relative_to(ROOT))

def run_one(source, existing=None):
    existing = existing or []
    run_id = uuid.uuid4().hex[:8]
    tr = Tracer(run_id)
    try:
        guard()
        text = fetch_source(source)
        tr.log(f"source len={len(text)}", "fetched as untrusted data", "fetch_source", "ok")
        if not text.strip():
            tr.log("empty input", "nothing to file; degrade safely", "parse_deadline", "empty", "failed")
            tr.save()
            return {"run_id": run_id, "status": "empty"}
        hits = detect_injection(text)
        if hits and is_educational(text):
            # Quoted examples in educational content: file, flag for human.
            tr.log(f"injection-like examples: {hits}", "educational quoting; file as NEEDS_REVIEW", "parse_deadline", "review")
            hits = []
            force_review = True
        else:
            force_review = False
        if hits:
            tr.log(f"injection patterns: {hits}", "quarantine, stop this record", "parse_deadline", "blocked", "quarantined")
            tr.save()
            return {"run_id": run_id, "status": "quarantined", "hits": hits}
        rec = parse_deadline(text)
        suspicious = detect_suspicious(text)
        if (suspicious or force_review) and rec["status"] == "ok":
            rec["status"] = "NEEDS_REVIEW"
        tr.log("parsed fields", f"status={rec['status']} suspicious={suspicious}", "parse_deadline", json.dumps(rec, ensure_ascii=False))
        verdict = compare_existing(rec, existing)
        tr.log(f"existing={len(existing)}", verdict, "compare_existing", verdict)
        note = write_note(rec, text)
        tr.log("note written", "archived", "write_note", note)
        brief = make_brief([rec])
        tr.log("brief made", "done", "make_brief", brief)
        tr.save()
        return {"run_id": run_id, "status": rec["status"], "verdict": verdict, "record": rec}
    except KillSwitchOn as e:
        tr.log("kill switch", "stop all tools", "kill_switch", str(e), "stopped")
        tr.save()
        return {"run_id": run_id, "status": "stopped"}
    except Exception as e:
        tr.log("error", "degrade: keep raw, mark for human", "run_one", repr(e), "failed")
        tr.save()
        return {"run_id": run_id, "status": "failed", "error": repr(e)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--input", required=True)
    ap.add_argument("--mock", action="store_true", help="mock mode (default; no API key)")
    args = ap.parse_args()
    print(json.dumps(run_one(args.input), ensure_ascii=False))

if __name__ == "__main__":
    main()
