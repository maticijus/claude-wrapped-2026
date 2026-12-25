"""Whole-year figures, 2026-04-04 to 2026-12-25. Merges key "year" into stats.json and the snapshot.

Three kinds of number, kept apart:
  counted   read from logs that still exist (stats cache 06-12 to 08-27, transcripts 12-03 to 12-25)
  recorded  written down by the two usage reviews while their transcripts still existed
            (08-23 to 09-22 and 10-20 to 11-04); those reviews used their own price tables
  estimated periods with no token record at all, filled from the nearest known daily rate
            or from an activity proxy (typed prompts, observer tool calls)
"""

from __future__ import annotations

import collections
import datetime as dt
import glob
import json
import os
import pathlib

HERE = pathlib.Path(__file__).parent
H = os.path.expanduser("~/.claude")
END = "2026-12-25"


def days(a: str, b: str) -> int:
    """Inclusive day count."""
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days + 1


def prompts_between(a: str, b: str) -> int:
    n = 0
    for line in open(H + "/history.jsonl"):
        d = dt.datetime.fromtimestamp(json.loads(line)["timestamp"] / 1000).strftime(
            "%Y-%m-%d"
        )
        n += a <= d <= b
    return n


def observer() -> dict:
    """Tool calls per day and tool from the observer hook logs (2026-05-23 to 2026-09-22), duplicates dropped."""
    seen, out = set(), collections.defaultdict(collections.Counter)
    for f in set(glob.glob(H + "/homunculus/**/*.jsonl", recursive=True)):
        for line in open(f, errors="replace"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if o.get("event") != "tool_complete":
                continue
            key = (
                o.get("timestamp"),
                o.get("tool"),
                o.get("session"),
                o.get("session_id"),
            )
            if key in seen:
                continue
            seen.add(key)
            out[(o.get("timestamp") or "")[:10]][o.get("tool", "?")] += 1
    return out


def main() -> None:
    stats = json.loads((HERE / "stats.json").read_text())
    tok = json.loads((HERE / "cost_tokens.json").read_text())
    val = stats["value"]
    cache = json.load(open(H + "/stats-cache.json"))
    obs = observer()

    def obs_sum(a: str, b: str, tool: str | None = None) -> int:
        return sum(
            (c[tool] if tool else sum(c.values()))
            for d, c in obs.items()
            if a <= d <= b
        )

    # ---- dollars -------------------------------------------------------------------------------
    usd = {}
    usd["counted_summer_0612_0827"] = val["usd_summer_window"]
    usd["counted_december_1203_1225"] = val["usd_december_window"]
    # 09-22 review: about 6,700 dollars for 08-23 to 09-22 (31 days). Days to 08-27 are already counted above.
    sep_rate = 6700 / days("2026-08-23", "2026-09-22")
    # The busy days 08-23 to 08-27 sit in both sources, so take out their real share of the review's tokens.
    sep_tok_total = (20.7 + 319 + 10768 + 0.5) * 1e6
    overlap_tok = sum(sum(r["tokensByModel"].values()) for r in cache["dailyModelTokens"] if "2026-08-23" <= r["date"] <= "2026-08-27")
    sep_keep = 1 - overlap_tok / sep_tok_total
    usd["recorded_0828_0922"] = round(6700 * sep_keep)
    # 11-04 review: 3,381 dollars for 10-20 to 11-04.
    usd["recorded_1020_1104"] = 3381
    nov_rate = 3381 / days("2026-10-20", "2026-11-04")
    dec_rate = val["usd_december_window"] / days("2026-12-03", END)
    usd["estimated_0923_1019"] = round(
        (sep_rate + nov_rate) / 2 * days("2026-09-23", "2026-10-19")
    )
    usd["estimated_1105_1202"] = round(
        (nov_rate + dec_rate) / 2 * days("2026-11-05", "2026-12-02")
    )
    # Spring has no token record. Calibrate on 06-12 to 06-30, the nearest counted days (same model, Opus 4.8).
    # The stats cache has one cost for the whole summer window, so June's part is split by message count.
    msgs = collections.Counter()
    for r in cache["dailyActivity"]:
        msgs[r["date"][:7]] += r["messageCount"]
    june_usd = val["usd_summer_window"] * msgs["2026-06"] / sum(msgs.values())
    per_prompt = june_usd / prompts_between("2026-06-12", "2026-06-30")
    per_obs_call = june_usd / obs_sum("2026-06-12", "2026-06-30")
    # 05-23 to 06-11: observer tool calls exist, use them. 04-04 to 05-22: only typed prompts exist.
    usd["estimated_0523_0611_by_tool_calls"] = round(
        per_obs_call * obs_sum("2026-05-23", "2026-06-11")
    )
    usd["estimated_0404_0522_by_prompts"] = round(
        per_prompt * prompts_between("2026-04-04", "2026-05-22")
    )
    total = sum(usd.values())
    counted = sum(v for k, v in usd.items() if k.startswith("counted"))
    recorded = sum(v for k, v in usd.items() if k.startswith("recorded"))

    # ---- tokens --------------------------------------------------------------------------------
    t = {}
    t["counted"] = stats["tokens_counted_lower_bound"]
    # 09-22 review: output 20.7M, cache write 319M, cache read 10,768M, input 0.5M over 31 days.
    sep_tok_rate = sep_tok_total / days("2026-08-23", "2026-09-22")
    t["recorded_0828_0922"] = round(sep_tok_total * sep_keep)
    # 11-04 review: output 31.0M, cache write 220M, cache read 6,780M, input 0.3M over 16 days.
    t["recorded_1020_1104"] = round((31.0 + 220 + 6780 + 0.3) * 1e6)
    nov_tok_rate = t["recorded_1020_1104"] / 16
    dec_tok_rate = stats["transcript_window_tokens"] / days("2026-12-03", END)
    t["estimated_0923_1019"] = round(
        (sep_tok_rate + nov_tok_rate) / 2 * days("2026-09-23", "2026-10-19")
    )
    t["estimated_1105_1202"] = round(
        (nov_tok_rate + dec_tok_rate) / 2 * days("2026-11-05", "2026-12-02")
    )
    # Spring: tokens per list dollar of Opus 4.8 in the stats cache, times the spring dollar estimate.
    o48 = tok["summer"]["claude-opus-4-8"]
    o48_usd = (
        o48["input"] * 5
        + o48["cache_write_5m"] * 6.25
        + o48["cache_read"] * 0.5
        + o48["output"] * 25
    ) / 1e6
    spring_usd = (
        usd["estimated_0523_0611_by_tool_calls"] + usd["estimated_0404_0522_by_prompts"]
    )
    t["estimated_0404_0611"] = round(sum(o48.values()) / o48_usd * spring_usd)
    tokens_total = sum(t.values())

    # ---- model mix and cache share over every token that still carries a model label -------------
    fam = collections.Counter()
    kinds = collections.Counter()
    for window in ("summer", "december"):
        for model, v in tok[window].items():
            f = next(x for x in ("opus", "sonnet", "fable", "haiku") if x in model)
            fam[f] += sum(v.values())
            kinds.update(v)
    labelled = sum(fam.values())

    # ---- tools and agents: logged lower bounds, one source per period ---------------------------
    dec_tools = (
        dict(stats["tools_top"])
        if isinstance(stats["tools_top"], list)
        else stats["tools_top"]
    )
    bash = {
        "observer_0523_0822": obs_sum("2026-05-23", "2026-08-22", "Bash"),
        "review_0823_0922": 9762 + 27884,  # 09-22 review: main sessions plus lanes
        "transcripts_1203_1225": stats["bash_calls"],
    }
    agents = {
        "observer_0523_0822": obs_sum("2026-05-23", "2026-08-22", "Agent"),
        "review_0823_0922": 512,  # 09-22 review: Agent calls from main sessions
        "transcripts_1203_1225": stats["agents_spawned"],
    }
    obs_all = collections.Counter()
    for c in obs.values():
        obs_all.update(c)

    year = {
        "range": ["2026-04-04", END],
        "days": days("2026-04-04", END),
        "usd": usd,
        "usd_total": total,
        "usd_headline": round(total, -3),
        "usd_counted": counted,
        "usd_recorded": recorded,
        "usd_estimated": total - counted - recorded,
        "usd_per_day": round(total / days("2026-04-04", END)),
        "usd_per_merged_pr": round(total / sum(val["prs"]["merged_by_month"].values())),  # merged April to December
        "calibration": {
            "june_usd": round(june_usd),
            "usd_per_prompt": round(per_prompt, 2),
            "usd_per_observer_tool_call": round(per_obs_call, 3),
        },
        "tokens": t,
        "tokens_total": tokens_total,
        "tokens_headline_billion": round(tokens_total / 1e9),
        "family_share_pct": {
            f: round(100 * v / labelled) for f, v in fam.most_common()
        },
        "haiku_share_pct_1dp": round(100 * fam["haiku"] / labelled, 1),
        "cache_read_share_pct": round(100 * kinds["cache_read"] / sum(kinds.values())),
        "labelled_tokens": labelled,
        "bash_logged": bash,
        "bash_logged_total": sum(bash.values()),
        "agents_logged": agents,
        "agents_logged_total": sum(agents.values()),
        "observer_top_tools_0523_0922": obs_all.most_common(6),
        "december_tools_top": list(dec_tools.items())[:6]
        if isinstance(dec_tools, dict)
        else dec_tools[:6],
    }
    assert year["days"] == stats["days_since_first"], (
        year["days"],
        stats["days_since_first"],
    )
    assert abs(sum(usd.values()) - (counted + recorded + year["usd_estimated"])) < 1
    for name in ("stats.json", "stats.snapshot-2026-12-25.json"):
        data = json.loads((HERE / name).read_text())
        data["year"] = year
        (HERE / name).write_text(json.dumps(data, indent=1))
    print(json.dumps(year, indent=1))


if __name__ == "__main__":
    main()
