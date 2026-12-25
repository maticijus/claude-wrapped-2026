"""Dollar value, efficiency and effectiveness. Reads cost_tokens.json (from cost.py), merges key "value" into stats.json.

Prices: API list prices in USD per million tokens, read from platform.claude.com/docs/en/about-claude/pricing
on 2026-12-25 (input, 5m cache write, 1h cache write, cache read, output). This is what the same tokens would
cost on the API, not what was paid: the work ran on a subscription.
Pull requests: GitHub search counts for `is:pr author:@me`, read with gh on 2026-12-25.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent
PRICE = {  # input, write 5m, write 1h, cache read, output
    "claude-fable-5-2": (8, 10, 16, 0.20, 40),
    "claude-fable-5": (10, 12.5, 20, 1, 50),
    "claude-opus-5-6": (4, 5, 8, 0.20, 20),
    "claude-opus-5-5": (4, 5, 8, 0.20, 20),
    "claude-opus-5": (5, 6.25, 10, 0.50, 25),
    "claude-opus-4-8": (5, 6.25, 10, 0.50, 25),
    "claude-opus-4-7": (5, 6.25, 10, 0.50, 25),
    "claude-sonnet-5-6": (2, 2.5, 4, 0.10, 10),
    "claude-sonnet-5-5": (2, 2.5, 4, 0.10, 10),
    "claude-sonnet-5": (2, 2.5, 4, 0.20, 10),
    "claude-sonnet-4-6": (3, 3.75, 6, 0.30, 15),
    "claude-haiku-5-5": (0.10, 0.125, 0.20, 0.01, 0.50),  # lower tier; prompts over 100k cost more
    "claude-haiku-4-5-20251001": (1, 1.25, 2, 0.10, 5),
}
PRS = {  # merged per month, `is:merged merged:<month>`
    "merged_by_month": {"2026-04": 20, "2026-05": 0, "2026-06": 48, "2026-07": 16, "2026-08": 9, "2026-09": 138,
                        "2026-10": 350, "2026-11": 572, "2026-12": 269},
    "merged_2026": 1441, "opened_2026": 1535, "closed_unmerged_2026": 19, "merged_dec_window": 217,
}


def dollars(window: dict) -> float:
    total = 0.0
    for model, t in window.items():
        i, w5, w1, r, o = PRICE[model]
        total += (t["input"] * i + t["cache_write_5m"] * w5 + t["cache_write_1h"] * w1
                  + t["cache_read"] * r + t["output"] * o) / 1e6
    return round(total)


def main() -> None:
    tok = json.loads((HERE / "cost_tokens.json").read_text())
    stats = json.loads((HERE / "stats.json").read_text())
    evo = stats["evolution"]["by_month"]
    dec, summer = dollars(tok["december"]), dollars(tok["summer"])
    per_pr = {m: round(evo[m]["prompts"] / n, 1) for m, n in PRS["merged_by_month"].items() if n}
    value = {
        "usd_december_window": dec, "usd_summer_window": summer, "usd_counted": dec + summer,
        "usd_per_day_december": round(dec / 23),
        "prs": PRS,
        "merge_rate_pct": round(100 * PRS["merged_2026"] / PRS["opened_2026"]),
        "prompts_per_merged_pr": per_pr,
        "usd_per_merged_pr_december": round(dec / PRS["merged_dec_window"], 2),
        "definitions": {
            "effectiveness": "work that landed: pull requests merged, and the share of opened pull requests that merged",
            "efficiency": "effort per landed piece of work: typed prompts per merged pull request, "
                          "and API list dollars per merged pull request",
        },
    }
    for name in ("stats.json", "stats.snapshot-2026-12-25.json"):
        data = json.loads((HERE / name).read_text())
        data["value"] = value
        (HERE / name).write_text(json.dumps(data, indent=1))
    print(json.dumps(value, indent=1))


if __name__ == "__main__":
    main()
