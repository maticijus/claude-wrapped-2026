"""Claude Wrapped 2026: one pass over ~/.claude transcripts and prompt history -> stats.json.

Every number on a card comes from a key in stats.json. Run: python3 stats.py

stats.json is a snapshot. Claude Code prunes old transcripts, so a later run gives lower December counts
and build.py will then refuse to build until script.json and the voice clips are brought in line.
"""

import collections
import datetime as dt
import glob
import json
import os
import re
import subprocess
from multiprocessing import Pool
from zoneinfo import ZoneInfo

H = os.path.expanduser("~/.claude")
TZ = ZoneInfo("Europe/Prague")
C = collections.Counter
CUTOFF = "2026-12-25T16:50"  # UTC. Freezes the count so the session that built the page does not move it.
WINDOW = "2026-12"  # Older transcripts are pruned to scraps; count the kept window only.
USAGE = (
    "input_tokens",
    "output_tokens",
    "cache_read_input_tokens",
    "cache_creation_input_tokens",
)


def scan(path):
    """Return per-file aggregates. Assistant records repeat per content block, so usage is keyed by message id."""
    msgs = {}  # id -> (month, model, usage tuple)
    tools, skills, agents, bash = C(), C(), C(), C()
    sess = {}  # sessionId -> [first, last]
    side = "/subagents/" in path
    try:
        fh = open(path, errors="replace")
    except OSError:
        return None
    for line in fh:
        if '"type":"assistant"' not in line:
            continue
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if o.get("type") != "assistant":
            continue
        ts = o.get("timestamp") or ""
        if ts < WINDOW or ts >= CUTOFF:
            continue
        m = o.get("message") or {}
        mid, u = m.get("id"), m.get("usage") or {}
        if mid and m.get("model") and not m["model"].startswith("<"):
            msgs[mid] = (ts, m["model"], tuple(u.get(k) or 0 for k in USAGE))
        sid = o.get("sessionId")
        if sid and not side:
            s = sess.setdefault(sid, [ts, ts])
            s[0], s[1] = min(s[0], ts), max(s[1], ts)
        for c in m.get("content") or []:
            if c.get("type") != "tool_use":
                continue
            n = c.get("name", "?")
            tools[
                (c.get("id"), "mcp:" + n.split("__")[1] if n.startswith("mcp__") else n)
            ] = 1
            inp = c.get("input") or {}
            if n == "Skill":
                skills[(c.get("id"), str(inp.get("skill")))] = 1
            elif n in ("Agent", "Task"):
                agents[
                    (c.get("id"), str(inp.get("subagent_type") or "general-purpose"))
                ] = 1
            elif n == "Bash":
                w = (str(inp.get("command") or "").strip().split() or ["?"])[0]
                bash[(c.get("id"), os.path.basename(w))] = 1
    return msgs, tools, skills, agents, bash, sess, side


def local(ts):
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(TZ)


def main():
    files = glob.glob(H + "/projects/**/*.jsonl", recursive=True)
    msgs, sess = {}, {}
    tools, skills, agents, bash = {}, {}, {}, {}
    sub_files = 0
    with Pool(8) as p:
        for r in p.imap_unordered(scan, files, chunksize=8):
            if not r:
                continue
            msgs.update(r[0])
            for dst, src in zip((tools, skills, agents, bash), r[1:5]):
                dst.update(src)
            for sid, (a, b) in r[5].items():
                s = sess.setdefault(sid, [a, b])
                s[0], s[1] = min(s[0], a), max(s[1], b)
            sub_files += r[6]

    out = {
        "generated": dt.datetime.now(TZ).isoformat(timespec="minutes"),
        "transcript_files": len(files),
        "subagent_files": sub_files,
    }
    tok_model, tok_month, msg_month, day_msgs = (
        C(),
        collections.defaultdict(C),
        C(),
        C(),
    )
    kinds = C()
    for ts, model, u in msgs.values():
        t = local(ts)
        fam = next(
            (f for f in ("fable", "opus", "sonnet", "haiku") if f in model), "other"
        )
        total = sum(u)
        tok_model[fam] += total
        tok_month[t.strftime("%Y-%m")][fam] += total
        msg_month[t.strftime("%Y-%m")] += 1
        day_msgs[t.strftime("%Y-%m-%d")] += 1
        for k, v in zip(USAGE, u):
            kinds[k] += v
    out["assistant_messages"] = len(msgs)
    out["tokens_total"] = sum(tok_model.values())
    out["tokens_by_kind"] = dict(kinds)
    out["tokens_by_family"] = dict(tok_model)
    out["tokens_by_month"] = {m: dict(v) for m, v in sorted(tok_month.items())}
    out["assistant_messages_by_month"] = dict(sorted(msg_month.items()))
    out["transcript_first_day"] = min(day_msgs) if day_msgs else None
    out["busiest_day"] = day_msgs.most_common(1)[0] if day_msgs else None
    out["sessions"] = len(sess)
    longest = max(
        sess.items(), key=lambda kv: local(kv[1][1]) - local(kv[1][0]), default=None
    )
    if longest:
        span = local(longest[1][1]) - local(longest[1][0])
        out["longest_session"] = {
            "start": longest[1][0][:10],
            "days": round(span.total_seconds() / 86400, 1),
        }

    def top(d, n=15):
        return C(k[1] for k in d).most_common(n)

    out["tool_calls"] = len(tools)
    out["tools_top"] = top(tools, 20)
    out["skills_top"] = top(skills)
    out["skill_calls"] = len(skills)
    out["agents_spawned"] = len(agents)
    out["agents_top"] = top(agents)
    out["bash_calls"] = len(bash)
    out["bash_top"] = top(bash, 20)

    # typed prompts
    hist = [json.loads(line) for line in open(H + "/history.jsonl")]
    hist = [(dt.datetime.fromtimestamp(x["timestamp"] / 1000, TZ), x) for x in hist]
    end = dt.datetime.fromisoformat(CUTOFF + ":00+00:00")
    hist = [(t, x) for t, x in hist if t.year == 2026 and t < end]
    days = sorted({t.date() for t, _ in hist})
    hours, wk, slash, proj, words, mon = C(), C(), C(), C(), C(), C()
    stop = set(
        "the a an to and of in is it for on that this with be i you we not are as at do if or so me my "
        "have can what all from but by one how its also then was will just now use make our no yes up "
        "there they them which when get any should would could has had more out about into than only "
        "your want need please let see check still too been does did why where who new them their here".split()
    )
    for t, x in hist:
        d = x.get("display") or ""
        hours[t.hour] += 1
        wk[t.strftime("%a")] += 1
        mon[t.strftime("%Y-%m")] += 1
        proj[os.path.basename((x.get("project") or "").rstrip("/")) or "~"] += 1
        if d.startswith("/"):
            slash[d.split()[0]] += 1
        else:
            words.update(
                w for w in re.findall(r"[a-z']{3,}", d.lower()) if w not in stop
            )
    best = run = 1
    best_end = days[0]
    for a, b in zip(days, days[1:]):
        run = run + 1 if (b - a).days == 1 else 1
        if run > best:
            best, best_end = run, b
    active = set(days)
    span = [days[0] + dt.timedelta(n) for n in range((days[-1] - days[0]).days + 1)]
    out["day_flags"] = "".join("1" if d in active else "0" for d in span)  # one char per day from the first prompt
    out["streak_range"] = [str(best_end - dt.timedelta(best - 1)), str(best_end)]
    out["prompts"] = len(hist)
    out["prompts_first_day"] = str(days[0])
    out["prompts_by_month"] = dict(sorted(mon.items()))
    out["active_days"] = len(days)
    out["days_since_first"] = (days[-1] - days[0]).days + 1
    out["longest_streak_days"] = best
    out["hours"] = dict(sorted(hours.items()))
    out["peak_hour"] = hours.most_common(1)[0]
    out["late_night_prompts"] = sum(v for h, v in hours.items() if h >= 23 or h < 5)
    out["weekday"] = dict(wk)
    out["slash_top"] = slash.most_common(15)
    out["projects_top"] = proj.most_common(15)
    out["projects_count"] = len(proj)
    out["words_top"] = words.most_common(40)
    out["phrases"] = {
        p: sum(bool(re.search(rf"\b{p}\b", (x.get("display") or "").lower())) for _, x in hist)
        for p in ("why", "again", "still", "wtf", "awesome", "wow", "thanks", "go", "fix", "slop", "please")
    }
    out["longest_prompt_chars"] = max(len(x.get("display") or "") for _, x in hist)

    # Other sessions add notes and project folders while this runs: count only what existed at CUTOFF.
    def old(path):
        return os.stat(path).st_birthtime < end.timestamp()

    mem = [f for f in glob.glob(H + "/projects/*/memory/*.md") if old(f)]
    dirs = [d for d in os.listdir(H + "/projects") if old(os.path.join(H, "projects", d))]
    out["memory_files"] = len(mem)
    out["feedback_rules"] = sum(
        os.path.basename(f).startswith("feedback_") for f in mem
    )
    out["worktree_project_dirs"] = sum(
        "workspaces" in d or "worktrees" in d for d in dirs
    )
    out["project_dirs"] = len(dirs)
    git = [
        "git",
        "-C",
        os.path.expanduser("~/notes"),  # your own notes repository
        "log",
        "--since=2026-01-01",
        "--until=" + CUTOFF + ":00+00:00",
        "--oneline",
    ]
    log = subprocess.run(git, capture_output=True, text=True).stdout.splitlines()
    out["brain_commits"] = len(log)
    out["brain_claude_commits"] = sum(
        " claude:" in " " + line.split(" ", 1)[-1][:8] for line in log
    )

    # Transcripts are pruned after about a month; the stats cache holds an older window. Both are partial.
    dec = [d for d in day_msgs if d >= "2026-11"]
    out["transcript_window"] = [min(dec), max(dec)] if dec else None
    out["transcript_window_tokens"] = sum(sum(v.values()) for m, v in tok_month.items() if m >= "2026-11")
    cache = json.load(open(H + "/stats-cache.json"))
    out["cache_window"] = [cache["firstSessionDate"][:10], cache["lastComputedDate"]]
    out["cache_window_tokens"] = sum(sum(v.get(k + "Tokens" if not k.endswith("Tokens") else k, 0) for k in
        ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")) for v in cache["modelUsage"].values())
    out["cache_window_messages"] = cache["totalMessages"]
    out["cache_window_sessions"] = cache["totalSessions"]
    out["tokens_counted_lower_bound"] = out["transcript_window_tokens"] + out["cache_window_tokens"]
    assert out["tokens_total"] == sum(out["tokens_by_kind"].values()), (
        "token sums disagree"
    )
    json.dump(
        out,
        open(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "stats.json"), "w"
        ),
        indent=1,
    )
    print(
        json.dumps(
            {k: v for k, v in out.items() if not isinstance(v, (dict, list))}, indent=1
        )
    )


if __name__ == "__main__":
    main()
