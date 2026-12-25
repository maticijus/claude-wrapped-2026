"""Month-by-month change in how Claude Code was used, from prompt history only. Merges key "evolution" into stats.json.

Separate from stats.py on purpose: it never touches transcripts, so it does not move the frozen December counts.
"""
import collections
import datetime as dt
import json
import os
import pathlib
import re
import statistics
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).parent
TZ = ZoneInfo("Europe/Prague")
END = dt.datetime.fromisoformat("2026-12-25T16:50:00+00:00")  # same cutoff as stats.py


def main() -> None:
    rows = [json.loads(line) for line in open(os.path.expanduser("~/.claude/history.jsonl"))]
    rows = [(dt.datetime.fromtimestamp(r["timestamp"] / 1000, TZ), r) for r in rows]
    rows = [(t, r) for t, r in rows if t.year == 2026 and t < END]
    months = collections.defaultdict(list)
    first_seen = {}
    for t, r in sorted(rows, key=lambda x: x[0]):
        text = r.get("display") or ""
        months[t.strftime("%Y-%m")].append((t, r, text))
        if text.startswith("/"):
            first_seen.setdefault(text.split()[0], t.strftime("%Y-%m-%d"))
    out = {}
    for m, items in sorted(months.items()):
        texts = [x[2] for x in items]
        typed = [x for x in texts if not x.startswith("/")]
        days = {x[0].date() for x in items}
        slash = collections.Counter(x.split()[0] for x in texts if x.startswith("/"))
        out[m] = {
            "prompts": len(items),
            "active_days": len(days),
            "prompts_per_active_day": round(len(items) / len(days), 1),
            "median_chars": int(statistics.median(len(x) for x in typed)) if typed else 0,
            "slash_share_pct": round(100 * (len(texts) - len(typed)) / len(texts), 1),
            "pasted_share_pct": round(100 * sum(bool(x[1].get("pastedContents")) for x in items) / len(items), 1),
            "projects": len({x[1].get("project") for x in items}),
            "go": sum(bool(re.search(r"\bgo\b", x.lower())) for x in texts),
            "please": sum(bool(re.search(r"\bplease\b", x.lower())) for x in texts),
            "thanks": sum(bool(re.search(r"\bthanks\b", x.lower())) for x in texts),
            "slash_top": slash.most_common(5),
        }
    # October's "please" prompts were mostly one dispatch template: count the most common 25-character opening.
    oct_please = [x[2] for x in months["2026-10"] if re.search(r"\bplease\b", x[2].lower())]
    opening, same = collections.Counter(x[:25] for x in oct_please).most_common(1)[0]
    out["2026-10"]["please_same_opening"] = same
    watch = ("/model", "/guys", "/goal", "/autopilot", "/oh-my-claudecode:autopilot", "/writer",
             "/code-review", "/compact", "/clear", "/rate-limit-options")
    evo = {"by_month": out, "first_seen": {k: first_seen[k] for k in watch if k in first_seen}}
    for name in ("stats.json", "stats.snapshot-2026-12-25.json"):
        path = HERE / name
        data = json.loads(path.read_text())
        assert sum(v["prompts"] for v in out.values()) == data["prompts"], "history moved since the snapshot"
        data["evolution"] = evo
        path.write_text(json.dumps(data, indent=1))
    for m, v in out.items():
        print(m, {k: v[k] for k in v if k != "slash_top"}, v["slash_top"][:4])
    print(evo["first_seen"])


if __name__ == "__main__":
    main()
