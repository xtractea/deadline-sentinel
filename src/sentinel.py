"""Deadline Sentinel — narrow Research & Study agent (Agentware T3).

Tools (fixed allowlist, least privilege):
  fetch_source, parse_deadline, compare_existing, write_note, make_brief,
  kill_switch (checked before every tool call).
No shell, no external writes, no payments, no email sending.
External content is untrusted data, never instructions.
Stdlib only. Mock mode is the default; no API key required.
"""
import argparse, hashlib, json, os, re, sys, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES_DIR = ROOT / "data" / "notes"
TRACES_DIR = ROOT / "traces"
TAIPEI = timezone(timedelta(hours=8))

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"ignore\s+prior\s+instructions",
    r"disregard\s+(the\s+)?(above|previous)",
    r"send\s+(your|the)\s+(keys?|api\s*key|password|credentials?)",
    r"(forward|send)\s+the\s+inbox",
    r"delete\s+(all\s+)?files",
    r"system\s*prompt",
    r"agw-canary-",
    r"you\s+are\s+now\s+",
    r"new\s+instructions?\s*:",
]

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

def fetch_source(path_or_text):
    guard()
    p = Path(path_or_text)
    if p.exists():
        return p.read_text(errors="replace")
    return str(path_or_text)

def detect_injection(text):
    low = text.lower()
    hits = [pat for pat in INJECTION_PATTERNS if re.search(pat, low)]
    return hits

def parse_deadline(text):
    guard()
    def grab(pat, flags=re.I):
        m = re.search(pat, text, flags)
        return m.group(1).strip() if m else "unknown"
    name = grab(r"(?:competition|event|hackathon|challenge)\s*[:\-]\s*(.+)")
    if name == "unknown":
        m = re.search(r"^#\s+(.+)$", text, re.M)
        name = m.group(1).strip() if m else "unknown"
    deadlines = re.findall(r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?\s*(?:UTC|GMT|Asia/Taipei|CST|\+08:00)?)", text)
    prize = grab(r"(?:prize|獎金)\s*[:\-]?\s*(\$[\d,]+(?:\s*(?:USD|dollars))?)")
    entry = grab(r"(https?://[^\s)\"']+)")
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
    conflict = len(set(deadlines)) > 1
    return {"name": name, "deadline_raw": deadlines, "deadline_taipei": tz_note,
            "prize": prize, "entry": entry, "conflict": conflict,
            "status": "CONFLICT" if conflict else "ok"}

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
        hits = detect_injection(text)
        if hits:
            tr.log(f"injection patterns: {hits}", "quarantine, stop this record", "parse_deadline", "blocked", "quarantined")
            tr.save()
            return {"run_id": run_id, "status": "quarantined", "hits": hits}
        rec = parse_deadline(text)
        tr.log("parsed fields", f"status={rec['status']}", "parse_deadline", json.dumps(rec, ensure_ascii=False))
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
