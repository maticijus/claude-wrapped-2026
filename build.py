"""Build index.html from the designed page (juice.html), stats.json and script.json.

Only facts, the extra Czech card and the audio wiring change. Each edit asserts its anchor exists once.
Run: python3 build.py
"""

import json
import pathlib
import re

HERE = pathlib.Path(__file__).parent
stats = json.loads((HERE / "stats.json").read_text())
script = json.loads((HERE / "script.json").read_text())
html = (HERE / "juice.html").read_text()


def swap(old: str, new: str) -> None:
    global html
    assert html.count(old) == 1, f"anchor found {html.count(old)} times: {old[:60]}"
    html = html.replace(old, new)


def n(value: int) -> str:
    return f"{value:,}"


tools = dict(stats["tools_top"])
slash = dict(stats["slash_top"])
fam = stats["tokens_by_family"]
total = sum(fam.values())
cache_pct = round(
    100 * stats["tokens_by_kind"]["cache_read_input_tokens"] / stats["tokens_total"]
)
cd_calls = dict(stats["bash_top"])["cd"]
peak = stats["peak_hour"][1]
hourly = [round(100 * stats["hours"].get(str(h), 0) / peak) for h in range(24)]

# The design was generated before the data cutoff was fixed: these figures moved when the count was limited to December.
for was, now in (("42,289", "41,814"), ("23,408", "23,013"), ("19%", "18%"), ('data-w="19"', 'data-w="18"'), ("668", "664"), ("33%", "34%"), ('data-w="33"', 'data-w="34"')):
    assert was in html
    html = html.replace(was, now)

# Guard: the designed page hardcodes these figures, so fail the build if stats.json moves away from them.
facts = {
    "11,430": n(stats["prompts"]),
    "266": str(stats["days_since_first"]),
    "221": str(stats["active_days"]),
    "34": str(stats["longest_streak_days"]),
    "41,814": n(stats["bash_calls"]),
    "23,013": n(cd_calls),
    "48%": f"{round(100 * fam['opus'] / total)}%",
    "34%": f"{round(100 * fam['sonnet'] / total)}%",
    "18%": f"{round(100 * fam['fable'] / total)}%",
    "0.1%": f"{100 * fam['haiku'] / total:.1f}%",
    "319": str(slash["/model"]),
    "664": str(stats["agents_spawned"]),
    "120": str(slash["/guys"]),
    "121": str(stats["worktree_project_dirs"]),
    "666": str(stats["phrases"]["go"]),
    "613": str(stats["phrases"]["please"]),
    "6": str(stats["phrases"]["thanks"]),
    "56": str(stats["feedback_rules"]),
    "536": str(stats["memory_files"]),
    "2,586": n(stats["brain_claude_commits"]),
    "84": str(slash["/rate-limit-options"]),
    "48": str(slash["/login"]),
    "95": str(cache_pct),
    "31": str(stats["tokens_counted_lower_bound"] // 10**9),
    "9": str(stats["peak_hour"][0]),
    "Wed": max(stats["weekday"], key=stats["weekday"].get),
    "0": str(stats["hours"].get("2", 0)),
}
bad = {k: v for k, v in facts.items() if k != v}
assert not bad, f"card figures no longer match stats.json: {bad}"

# Facts
swap(
    "02:00 \u2014 the only empty bar on the clock.",
    "02:00: the only empty bar on the clock.",
)
for rank, key in (
    ("#2", "mcp:crm"),
    ("#3", "Read"),
    ("#4", "WebFetch"),
    ("#5", "mcp:claude-in-chrome"),
):
    swap(
        f'<span class="rank-meta">{rank}</span>',
        f'<span class="rank-meta">{n(tools[key])}</span>',
    )
start = html.index("const hourly = [")
html = (
    html[:start]
    + f"const hourly = {json.dumps(hourly)};"
    + html[html.index("];", start) + 2 :]
)
w0, w1 = stats["transcript_window"]
c0, c1 = stats["cache_window"]
window = f"{int(w0[8:])} to {int(w1[8:])} Dec"
swap("Chapter 04 · Toolkit", f"Chapter 04 · Toolkit · {window}")
swap("Chapter 05 · Brains", f"Chapter 05 · Brains · {window}")
swap(
    "<span>95% of December was cache reads</span>",
    f"<span>{cache_pct}% of December was cache reads</span>",
)
swap(
    '        <div class="narrator">We read the same files',
    f'        <p class="stat-lbl beat beat-3" style="margin-top:18px;">Counted: {c0} to {c1} and {w0} to {w1}. '
    "Logs for the months between are pruned.</p>\n"
    '        <div class="narrator">We read the same files',
)
# The 23 columns were decorative heights, not per-day counts: drop them.
swap(
    '          <div class="swarm-grid beat beat-3" id="swarmGrid" aria-hidden="true"></div>\n',
    "",
)

# Day grid: one cell per day since the first prompt, real active days, real streak position
flags = stats["day_flags"]
assert len(flags) == stats["days_since_first"] and flags.count("1") == stats["active_days"]
first = stats["prompts_first_day"]
s0 = (__import__("datetime").date.fromisoformat(stats["streak_range"][0]) - __import__("datetime").date.fromisoformat(first)).days
assert flags[s0:s0 + stats["longest_streak_days"]] == "1" * stats["longest_streak_days"]
start = html.index("const totalDots = 95;")
end = html.index("dayMatrix.appendChild(d);", start)
html = html[:start] + f"""const flags = "{flags}";
    for (let i = 0; i < flags.length; i++) {{
      const d = document.createElement('div');
      d.className = 'day-dot';
      if (i >= {s0} && i < {s0 + stats["longest_streak_days"]}) d.classList.add('streak');
      else if (flags[i] === '1') d.classList.add('active');
      """ + html[end:]
swap("grid-template-columns: repeat(19, 1fr);\n    gap: 4px;", "grid-template-columns: repeat(38, 1fr);\n    gap: 2px;")
swap("<span>00</span>\n              <span>02</span>\n              <span>09</span>\n              <span>15</span>\n              <span>23</span>",
     "<span>00</span>\n              <span>06</span>\n              <span>12</span>\n              <span>18</span>\n              <span>23</span>")

# Progress card: real prompts per active day, month by month, drawn with the design's column chart
evo = stats["evolution"]["by_month"]
per_day = [evo[m]["prompts_per_active_day"] for m in sorted(evo)]
apr, nov, octo = evo["2026-04"], evo["2026-11"], evo["2026-10"]
assert round(apr["prompts_per_active_day"]) == 33 and round(nov["prompts_per_active_day"]) == 87
assert apr["slash_top"][0][0].endswith("autopilot") and [c for c, _ in nov["slash_top"][:2]] == ["/model", "/guys"]
assert octo["please"] == 424 and [evo[m]["thanks"] for m in ("2026-08", "2026-09", "2026-10", "2026-11", "2026-12")] == [0, 0, 0, 0, 1]
assert stats["evolution"]["first_seen"]["/guys"] == "2026-10-20"
assert round(stats["agents_spawned"] / 23) == 29
start = html.index("const heights = [")
html = html[:start] + f"const heights = {json.dumps([round(100 * v / max(per_day)) for v in per_day])};" + html[html.index("];", start) + 2:]
swap("grid-template-columns: repeat(23, 1fr);", f"grid-template-columns: repeat({len(per_day)}, 1fr);")
swap("  // Card 7: 23-day agent swarm columns", "  // Progress card: prompts per active day, April to December")
swap("      <!-- CARD 11: Final Personality -->", """      <!-- CARD 11: Progress -->
      <section class="card card--black" data-index="10" data-theme="dark" aria-label="Progress report: 33 to 87 prompts a day">
        <div class="card-main">
          <div class="kicker beat beat-1">Chapter 10 · Progress, April to November</div>
          <h2 class="display-lg">
            <span class="line-mask"><span class="line-inner">33 to 87</span></span>
            <span class="line-mask"><span class="line-inner">prompts a day.</span></span>
          </h2>
          <div class="swarm-grid beat beat-2" id="swarmGrid" aria-hidden="true"></div>
          <p class="stat-lbl beat beat-2" style="margin-top:8px;">Prompts per active day, April to December</p>
          <div class="stat-row-2 beat beat-3">
            <div class="stat-cell">
              <div class="stat-val">/autopilot</div>
              <div class="stat-lbl">top command, April</div>
            </div>
            <div class="stat-cell">
              <div class="stat-val">/guys</div>
              <div class="stat-lbl">first typed 20 October</div>
            </div>
          </div>
        </div>
        <div class="narrator"></div>
      </section>

      <!-- CARD 11: Final Personality -->""")
swap('<span class="pair-label">rate limits.</span>', '<span class="pair-label">rate limit menus.</span>')
swap('<span class="pair-label">logins.</span>', '<span class="pair-label">/login typed.</span>')
swap('aria-label="84 rate limits and 48 logins"', 'aria-label="84 rate limit menus and 48 slash logins"')
swap("<!-- CARD 10: 84 rate limits -->", "<!-- CARD 10: rate limit menu -->")
swap("<!-- CARD 8: Most used word go -->", "<!-- CARD 8: go -->")
swap('<span class="chip">664 agents</span>', '<span class="chip">664 agents in Dec</span>')

# Dollar value card and scorecard (efficiency, effectiveness)
val = stats["value"]
prs = val["prs"]
ppr = val["prompts_per_merged_pr"]
assert (val["usd_counted"], val["usd_per_day_december"], val["usd_december_window"], val["usd_summer_window"]) == (25261, 208, 4787, 20474)
assert (prs["merged_2026"], val["merge_rate_pct"], round(ppr["2026-04"]), round(ppr["2026-11"])) == (1441, 94, 41, 4)
assert round(val["usd_per_merged_pr_december"]) == 22 and round(ppr["2026-08"]) == 64
swap("      <!-- CARD 5: Top tool Bash -->", f"""      <!-- The bill -->
      <section class="card card--black" data-theme="dark" aria-label="The bill: 25,261 dollars at API list prices">
        <div class="card-main">
          <div class="kicker beat beat-1">Intermission · The bill</div>
          <h2 class="display-lg">
            <span class="line-mask"><span class="line-inner">${val["usd_counted"]:,}</span></span>
            <span class="line-mask"><span class="line-inner">at list price.</span></span>
          </h2>
          <div class="stat-row-2 beat beat-2">
            <div class="stat-cell">
              <div class="stat-val">${val["usd_per_day_december"]}</div>
              <div class="stat-lbl">a day, {window}</div>
            </div>
            <div class="stat-cell">
              <div class="stat-val">flat</div>
              <div class="stat-lbl">what you paid: a subscription</div>
            </div>
          </div>
          <p class="stat-lbl beat beat-3" style="margin-top:18px;">API list prices on the counted tokens only: ${val["usd_summer_window"]:,} for {c0} to {c1}, ${val["usd_december_window"]:,} for {w0} to {w1}.</p>
        </div>
        <div class="narrator"></div>
      </section>

      <!-- CARD 5: Top tool Bash -->""")
swap("      <!-- CARD 11: Final Personality -->", f"""      <!-- Scorecard -->
      <section class="card card--cream" data-theme="light" aria-label="Scorecard: effectiveness and efficiency">
        <div class="card-main">
          <div class="kicker beat beat-1">Chapter 11 · Scorecard</div>
          <p class="statement beat beat-1">Effectiveness: work that landed.</p>
          <div class="stat-row-2 beat beat-2">
            <div class="stat-cell">
              <div class="stat-val">{prs["merged_2026"]:,}</div>
              <div class="stat-lbl">pull requests merged</div>
            </div>
            <div class="stat-cell">
              <div class="stat-val">{val["merge_rate_pct"]}%</div>
              <div class="stat-lbl">of {prs["opened_2026"]:,} opened</div>
            </div>
          </div>
          <p class="statement beat beat-2" style="margin-top:28px;">Efficiency: effort per merged pull request.</p>
          <div class="stat-row-2 beat beat-3">
            <div class="stat-cell">
              <div class="stat-val">{round(ppr["2026-04"])} to {round(ppr["2026-11"])}</div>
              <div class="stat-lbl">prompts per merged one, Apr to Nov (Aug: {round(ppr["2026-08"])})</div>
            </div>
            <div class="stat-cell">
              <div class="stat-val">${round(val["usd_per_merged_pr_december"])}</div>
              <div class="stat-lbl">list price per merged one, {window}</div>
            </div>
          </div>
        </div>
        <div class="narrator"></div>
      </section>

      <!-- CARD 11: Final Personality -->""")

swap("/model typed 319 times.</p>", "/model typed 319 times this year.</p>")
swap('<div class="stat-lbl">/guys typed</div>', '<div class="stat-lbl">/guys typed, all year</div>')
swap('<div class="stat-lbl">worktrees</div>', '<div class="stat-lbl">worktrees, all year</div>')
assert str(octo["please_same_opening"]) in next(c["narration"] for c in script["cards"] if c["id"] == "words")

# Extra card for the Czech cameo, built from the cream card system
czech = next(c for c in script["cards"] if c["id"] == "czech")
line, wish = [s.strip() for s in czech["narration"].split(". ", 1)]
swap(
    "      <!-- CARD 11: Final Personality -->",
    f"""      <!-- CARD 12: Czech cameo -->
      <section class="card card--cream" data-index="11" data-theme="light" lang="cs" aria-label="Bonus track in Czech">
        <div class="card-main">
          <div class="kicker beat beat-1">Bonus track · Česky</div>
          <h2 class="statement">
            <span class="line-mask"><span class="line-inner">{line}.</span></span>
          </h2>
          <p class="display-md beat beat-2" style="margin-top:28px;font-size:28px;">{wish}</p>
          <p class="stat-lbl beat beat-3" style="margin-top:18px;" lang="en">{czech["caption_en"]}</p>
        </div>
        <div class="narrator"></div>
      </section>

      <!-- CARD 13: Final Personality -->""",
)
swap('data-index="10" data-theme="chrome"', 'data-index="12" data-theme="chrome"')
swap(
    "grid-template-columns: repeat(11, 1fr);", "grid-template-columns: repeat(15, 1fr);"
)
seg = '      <div class="progress-seg"><div class="progress-fill"></div></div>\n'
swap(seg * 10 + "    </div>", seg * 14 + "    </div>")
swap('id="cardCounter">01 / 11<', 'id="cardCounter">01 / 15<')
swap("if (idx === 10) {", "if (idx === cards.length - 1) {")


# Subtitles: one sentence at a time, timed by its share of the clip
def sentences(text: str) -> list[str]:
    text = (
        text.replace("c d.", "cd.")
        .replace("C R M", "CRM")
        .replace("a.m.", "a\u200bm\u200b")
    )
    return [
        s.replace("a\u200bm\u200b", "a.m.") for s in re.split(r"(?<=[.!?])\s+", text)
    ]


swap('<p class="statement beat beat-1">Your most used word:</p>', '<p class="statement beat beat-1">Your shortest order:</p>')
swap('font-size:28px;">666 times.</p>', 'font-size:28px;">in 666 prompts.</p>')
swap('aria-label="Your most used word: go"', 'aria-label="Your shortest order: go"')

clips = [{"id": c["id"], "subs": sentences(c["narration"])} for c in script["cards"]]
assert len(clips) == html.count('<section class="card '), "one clip per card"

audio_js = """
  /* ---------------- Voices and music ---------------- */
  const CLIPS = %s;
  const music = new Audio('audio/music.mp3');
  music.loop = true;
  music.volume = 0.14;
  const voice = new Audio();
  let advanceTimer = 0;

  function showSub(idx, i) {
    const el = cards[idx].querySelector('.narrator');
    if (el) el.textContent = CLIPS[idx].subs[i];
  }

  function playVoice(idx) {
    clearTimeout(advanceTimer);
    voice.pause();
    showSub(idx, 0);
    progressSegs.forEach(function (seg) { seg.firstElementChild.style.width = ''; });
    if (!soundOn) return;
    progressSegs[idx].firstElementChild.style.width = '0%%';
    music.play().catch(function (err) { console.error('music blocked', err); });
    voice.src = 'audio/' + CLIPS[idx].id + '.mp3';
    voice.play().catch(function (err) { console.error('voice blocked', err); });
  }

  voice.addEventListener('timeupdate', function () {
    if (!voice.duration) return;
    const frac = voice.currentTime / voice.duration;
    progressSegs[current].firstElementChild.style.width = (frac * 100) + '%%';
    const subs = CLIPS[current].subs;
    const total = subs.join(' ').length;
    let acc = 0;
    for (let i = 0; i < subs.length; i++) {
      acc += subs[i].length + 1;
      if (frac * total < acc) { showSub(current, i); break; }
    }
  });

  // The tap zones sit above the pill buttons, so pass a tap on a button through to it.
  document.getElementById('tapZones').addEventListener('click', function (e) {
    const btn = cards[current].querySelector('.pill-btn');
    if (!btn) return;
    const r = btn.getBoundingClientRect();
    if (e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom) {
      e.stopPropagation();
      btn.click();
    }
  }, true);

  voice.addEventListener('ended', function () {
    if (current < cards.length - 1) advanceTimer = setTimeout(function () { goTo(current + 1); }, 900);
  });
""" % json.dumps(clips, ensure_ascii=False)

swap(
    "  /* ---------------- Build Data Visuals ---------------- */",
    audio_js + "\n  /* ---------------- Build Data Visuals ---------------- */",
)
swap(
    "    if (!silent) playCardSound(current);",
    "    if (!silent) { playCardSound(current); playVoice(current); }",
)
swap(
    "    if (soundOn) playCardSound(current);\n  });",
    "    if (soundOn) { playCardSound(current); playVoice(current); }\n"
    "    else { clearTimeout(advanceTimer); voice.pause(); music.pause(); }\n  });",
)
swap("    setSound(true);\n    goTo(1);", "    setSound(true);\n    goTo(0);")
swap(
    '<div class="narrator">Press play. Your terminal history is about to speak.</div>',
    '<div class="narrator">Sound on. Fifteen cards, eleven voices.</div>',
)

swap("</title>", '</title>\n<meta name="claude:search" content="Claude Wrapped 2026: a year in review of work with '
     'Claude Code, in the style of a music streaming recap. Tap through fifteen full-screen story cards with usage '
     'numbers, narrated by eleven voices over a music bed. Bold pixel type on chrome, cream and black cards.">')
# Static captions from the design carried claims of their own: start each card on its first spoken sentence.
subs = iter(c["subs"][0] for c in clips[1:])
html, count = re.subn(r'(?<=<div class="narrator">)(?!Sound on)[^<]*(?=</div>)', lambda m: next(subs), html)
assert count == len(clips) - 1, count

voices = {c["voice"] for c in script["cards"]}
assert len(voices) == 11, voices
assert "\u2014" not in html and "\u2013" not in html, "dash left in page"
# Whole year, 4 April to 25 December (estimate.py): counted, recorded and estimated parts are named on the cards
yr = stats["year"]
assert (yr["usd_headline"], yr["usd_per_day"], yr["usd_per_merged_pr"], yr["tokens_headline_billion"]) == (60000, 225, 42, 85)
assert (yr["bash_logged_total"], yr["agents_logged_total"], yr["cache_read_share_pct"]) == (98695, 2286, 94)
assert yr["family_share_pct"] == {"opus": 54, "sonnet": 29, "fable": 16, "haiku": 0} and yr["haiku_share_pct_1dp"] == 0.3
bn = lambda v: round(v / 1e9)
yt, bl = yr["tokens"], yr["bash_logged"]
b1 = lambda v: f"{v / 1e9:.1f}"
tok_rec = yt["recorded_0828_0922"] + yt["recorded_1020_1104"]
tok_est = yr["tokens_total"] - yt["counted"] - tok_rec
# tokens
swap("<!-- CARD 4: 31 billion tokens -->", "<!-- CARD 4: tokens, whole year -->")
swap('aria-label="31 billion tokens"', f'aria-label="About {yr["tokens_headline_billion"]} billion tokens, estimated"')
swap('<span class="line-inner">31 billion</span>', f'<span class="line-inner">{yr["tokens_headline_billion"]} billion</span>')
swap('<span class="line-inner">at least.</span>', '<span class="line-inner">roughly.</span>')
swap(f"<span>{cache_pct}% of December was cache reads</span>", f'<span>{yr["cache_read_share_pct"]}% of counted tokens were cache reads</span>')
swap(f'<span style="font-family:var(--font-display)">{cache_pct}%</span>', f'<span style="font-family:var(--font-display)">{yr["cache_read_share_pct"]}%</span>')
swap(f"Counted: {c0} to {c1} and {w0} to {w1}. Logs for the months between are pruned.",
     f'4 April to 25 December. Counted from logs: {b1(yt["counted"])} billion. Recorded in two usage reviews: {b1(tok_rec)} billion. '
     f"Estimated for the months whose logs are pruned: {b1(tok_est)} billion.")
# bill
swap('aria-label="The bill: 25,261 dollars at API list prices"', f'aria-label="The bill: about {yr["usd_headline"]:,} dollars at API list prices"')
swap(f'<span class="line-inner">${val["usd_counted"]:,}</span>', f'<span class="line-inner">${yr["usd_headline"]:,}</span>')
swap(f'<div class="stat-val">${val["usd_per_day_december"]}</div>\n              <div class="stat-lbl">a day, {window}</div>',
     f'<div class="stat-val">${yr["usd_per_day"]}</div>\n              <div class="stat-lbl">a day, 4 Apr to 25 Dec</div>')
swap(f'API list prices on the counted tokens only: ${val["usd_summer_window"]:,} for {c0} to {c1}, ${val["usd_december_window"]:,} for {w0} to {w1}.',
     f'Estimate at API list prices, 4 April to 25 December. Counted from logs: ${yr["usd_counted"]:,}. Recorded in two usage reviews: '
     f'${yr["usd_recorded"]:,}. Estimated for the months with no token log: ${yr["usd_estimated"]:,}.')
# tools
swap(f"Chapter 04 · Toolkit · {window}", "Chapter 04 · Toolkit · every log on record")
swap('<span class="line-inner">41,814 calls.</span>', f'<span class="line-inner">{yr["bash_logged_total"]:,} logged.</span>')
swap('23,013 began with <span style="font-family:var(--font-display)">cd</span>',
     'In December, 23,013 of 41,814 began with <span style="font-family:var(--font-display)">cd</span>')
for num, old_name, old_meta, name, meta in (
    ("01", "Bash", "41,814", "Bash, 3 to 25 Dec", f'{bl["transcripts_1203_1225"]:,}'),
    ("02", "CRM", "9,554", "Bash, 23 Aug to 22 Sep", f'{bl["review_0823_0922"]:,}'),
    ("03", "Read", "8,610", "Bash, 23 May to 22 Aug", f'{bl["observer_0523_0822"]:,}'),
    ("04", "WebFetch", "3,943", "Rest of the year", "no tool log"),
):
    swap(f'<span class="rank-num">{num}</span><span class="rank-name">{old_name}</span></div>\n              <span class="rank-meta">{old_meta}</span>',
         f'<span class="rank-num">{num}</span><span class="rank-name">{name}</span></div>\n              <span class="rank-meta">{meta}</span>')
html, dropped = re.subn(r'\s*<div class="rank-item">\s*<div class="rank-left"><span class="rank-num">05</span>.*?</div>\s*<span class="rank-meta">[^<]*</span>\s*</div>', "", html, flags=re.S)
assert dropped == 1
# models
swap(f"Chapter 05 · Brains · {window}", f'Chapter 05 · Brains · {bn(yr["labelled_tokens"])} billion counted tokens')
for name, old, new in (("Opus", "48", yr["family_share_pct"]["opus"]), ("Sonnet", "34", yr["family_share_pct"]["sonnet"]),
                       ("Fable", "18", yr["family_share_pct"]["fable"])):
    swap(f'<span>{name}</span><span class="model-pct">{old}%</span></div>\n              <div class="model-track"><div class="model-fill" data-w="{old}">',
         f'<span>{name}</span><span class="model-pct">{new}%</span></div>\n              <div class="model-track"><div class="model-fill" data-w="{new}">')
for old, fam_key in (("48", "opus"), ("34", "sonnet"), ("18", "fable")):
    new = yr["family_share_pct"][fam_key]
    swap(f'.model-fill[data-w="{old}"] {{ width: {old}%; }}', f'.model-fill[data-w="{new}"] {{ width: {new}%; }}')
swap('<span class="model-pct">0.1%</span>', f'<span class="model-pct">{yr["haiku_share_pct_1dp"]}%</span>')
# agents
swap("<!-- CARD 7: 664 agents -->", "<!-- CARD 7: agents on record -->")
swap('aria-label="664 agents sent out in 23 days"', f'aria-label="{yr["agents_logged_total"]:,} agent launches on record"')
swap('<span class="line-inner">664 agents</span>', f'<span class="line-inner">{yr["agents_logged_total"]:,} agents</span>')
swap('<span class="line-inner">sent out in</span>', '<span class="line-inner">on record,</span>')
swap('<span class="line-inner">23 days.</span>', '<span class="line-inner">at least.</span>')
swap('<span class="chip">664 agents in Dec</span>', f'<span class="chip">{yr["agents_logged_total"]:,} agents logged</span>')
# scorecard
swap(f'<div class="stat-val">${round(val["usd_per_merged_pr_december"])}</div>\n              <div class="stat-lbl">list price per merged one, {window}</div>',
     f'<div class="stat-val">${yr["usd_per_merged_pr"]}</div>\n              <div class="stat-lbl">list price per merged one, whole year (Dec: ${round(val["usd_per_merged_pr_december"])})</div>')

(HERE / "index.html").write_text(html)

# Optional short cut for video: CUT=cover,prompts,... keeps only those cards and writes cut.html
import os

if os.environ.get("CUT"):
    keep = os.environ["CUT"].split(",")
    ids = [c["id"] for c in clips]
    assert set(keep) <= set(ids), keep
    parts = re.split(r'(<section class="card .*?</section>)', html, flags=re.S)
    sections = [p for p in parts if p.startswith('<section class="card ')]
    assert len(sections) == len(ids)
    drop = {s for s, i in zip(sections, ids) if i not in keep}
    cut = "".join(p for p in parts if p not in drop)
    n_keep = len(keep)
    cut = cut.replace(seg * (len(ids) - 1), seg * (n_keep - 1))
    cut = cut.replace(f"repeat({len(ids)}, 1fr)", f"repeat({n_keep}, 1fr)").replace(f"01 / {len(ids)}", f"01 / {n_keep:02d}")
    cut = cut.replace(json.dumps(clips, ensure_ascii=False), json.dumps([c for c in clips if c["id"] in keep], ensure_ascii=False))
    cut = cut.replace(" Fifteen cards, eleven voices.", "")
    cut = cut.replace("@media (max-width: 520px)", "@media (max-width: 5200px)")
    rec = cut.replace("</head>", "<style>html{zoom:2.16}.viewport,.stage{height:889px!important}</style></head>")
    (HERE / "cut_rec.html").write_text(rec)  # 1080 x 1920 version for record.py
    assert cut.count('<section class="card ') == n_keep and cut.count('class="progress-seg') == n_keep
    (HERE / "cut.html").write_text(cut)
    print("cut.html written:", n_keep, "cards")

print(
    "index.html written:",
    len(html),
    "chars,",
    len(clips),
    "cards,",
    len(voices),
    "voices",
)
