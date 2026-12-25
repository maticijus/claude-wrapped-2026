"""Token counts by exact model and token kind, for pricing. Writes cost_tokens.json.

December window comes from transcripts (deduped by message id, same WINDOW and CUTOFF as stats.py).
Summer window comes from Claude Code's own stats cache, which has no 5-minute / 1-hour cache write split.
"""
import collections
import glob
import json
import os
import pathlib
from multiprocessing import Pool

H = os.path.expanduser("~/.claude")
WINDOW, CUTOFF = "2026-12", "2026-12-25T16:50"


def scan(path: str) -> dict:
    msgs = {}
    try:
        fh = open(path, errors="replace")
    except OSError:
        return msgs
    for line in fh:
        if '"type":"assistant"' not in line:
            continue
        try:
            o = json.loads(line)
        except ValueError:
            continue
        ts = o.get("timestamp") or ""
        m = o.get("message") or {}
        u = m.get("usage") or {}
        if o.get("type") != "assistant" or ts < WINDOW or ts >= CUTOFF or not m.get("id"):
            continue
        if not m.get("model") or m["model"].startswith("<"):
            continue
        cc = u.get("cache_creation") or {}
        w1h = cc.get("ephemeral_1h_input_tokens") or 0
        msgs[m["id"]] = (m["model"], u.get("input_tokens") or 0, u.get("output_tokens") or 0,
                         u.get("cache_read_input_tokens") or 0,
                         (u.get("cache_creation_input_tokens") or 0) - w1h, w1h)
    return msgs


def main() -> None:
    msgs = {}
    with Pool(8) as p:
        for r in p.imap_unordered(scan, glob.glob(H + "/projects/**/*.jsonl", recursive=True), chunksize=8):
            msgs.update(r)
    dec = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for model, *u in msgs.values():
        for i, v in enumerate(u):
            dec[model][i] += v
    keys = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")
    cache = json.load(open(H + "/stats-cache.json"))
    summer = {m: {"input": v["inputTokens"], "output": v["outputTokens"], "cache_read": v["cacheReadInputTokens"],
                  "cache_write_5m": v["cacheCreationInputTokens"], "cache_write_1h": 0}
              for m, v in cache["modelUsage"].items()}
    out = {"december": {m: dict(zip(keys, v)) for m, v in dec.items()}, "summer": summer,
           "december_messages": len(msgs)}
    (pathlib.Path(__file__).parent / "cost_tokens.json").write_text(json.dumps(out, indent=1))
    for w in ("december", "summer"):
        for m, v in out[w].items():
            print(w, m, {k: round(x / 1e6, 1) for k, x in v.items()})


if __name__ == "__main__":
    main()
