---
name: claude-code-wrapped
description: Make the user's personal "Claude Code Wrapped", a Spotify-Wrapped-style year in review of how they used Claude Code. It plays as tap-through stories narrated by a pixel crab, with stats, charts, their own funniest prompts and roast captions. Use when the user says "make my Claude Code Wrapped", "my Claude Wrapped", "year in review of my Claude Code use", "/claude-code-wrapped", or asks how much they used Claude Code this year.
---

# Claude Code Wrapped

You turn the user's local Claude Code history into one self-contained HTML page that plays like a story reel.
The user may not be technical. Run every command yourself, speak in plain words, and never ask them to edit a file.

`SKILL_DIR` below is this skill's folder (the "Base directory" Claude Code shows when it loads this skill,
normally `~/.claude/skills/claude-code-wrapped`).

## Workflow

1. **Extract.** Run:
   ```
   python3 "SKILL_DIR/extract.py" --year <YEAR>
   ```
   `<YEAR>` is the current year unless the user named another one. The script reads only `~/.claude`,
   takes up to a minute on a big history, and writes `~/Claude-Code-Wrapped-<YEAR>/stats.json`.
   Call that folder `WORK`. If the script says there are no prompts for that year, tell the user and stop.
   If `python3` is missing, tell them it is needed and that on a Mac running `xcode-select --install` provides it.

2. **Read** `WORK/stats.json`: the numbers, the `windows` block (the date range each source covers) and the
   candidate quotes under `quotes`.

3. **Ask once.** Ask both of these in a single message, then don't ask anything else:
   - What name should it use? (Suggest a sensible default; never guess one from the system username or path.)
   - Which tone: **gentle** (warm, cheering, no teasing), **playful** (light teasing, the default), or **savage** (a full roast)?

   If they just say "go" or don't care, use "You" and playful.

4. **Write the story.** Copy `SKILL_DIR/template/story.template.json` to `WORK/story.json` and fill it in:
   - Replace every `{{path}}` with the value from `stats.json`, and every `{{write: ...}}` with a caption you write
     in the chosen tone. The `_read_me` and `_fill` fields explain each slide; you can leave them in.
   - Numbers stay JSON numbers. Every quote is copied **verbatim** from `stats.json` (no spelling fixes, no edits)
     and must pass the scrub rules below.
   - Delete slides whose data is missing, zero or dull (no skills used, a single model, fewer than 3 clean quotes...).
     Delete a chapter that ends up empty. Aim for 25-35 slides.
   - `template/story.example.json` is a complete, fictional, filled-in example of the playful tone. Use it as a guide to length and voice.

5. **Build.** Run:
   ```
   python3 "SKILL_DIR/embed.py" "WORK/story.json"
   ```
   It checks the story against the contract and the scrub rules. If it lists problems, fix `story.json` and run it again.
   It writes `WORK/dist/index.html`.

6. **Open it** for the user: `open` on macOS, `xdg-open` on Linux, `start ""` on Windows, with the path to
   `WORK/dist/index.html`. Tell them in plain words:
   click the big button to start, it plays with sound, Space pauses, arrow keys skip, Esc exits.
   The file is theirs: it works offline and they can send it to someone like any other file.
   Tell them to have a look before sending it to anyone, since it quotes their own prompts.

## Tone guide

The crab (Clawd) narrates in the first person to the user ("you"). Captions are short: one punchline per `roast`.

| Tone | Voice | Example for 0 prompts after midnight |
|---|---|---|
| gentle | proud friend, celebrates effort, no jokes at their expense | "You kept healthy hours. I'm proud of you." |
| playful | affectionate teasing, the joke lands on the habit, never the person | "You sleep like a responsible adult. Suspicious." |
| savage | full roast, dramatic, exaggerated | "Night shift? You clock out like a bank." |

In every tone: no slurs, nothing about the person's body, intelligence, age, family or money, and nothing mean
about anything they care about. Roast the habit ("'yes' is not a spec"), not the human.

## Scrub rules (hard limits)

Before putting any quote, project name or caption in the story, check it. If any rule is in doubt, leave it out.

- **No secrets:** passwords, tokens, API keys, PINs, one-time codes, anything that looks like a key or a long random string.
- **No IDs or contact details:** emails, phone numbers, street addresses, account, card, ID or passport numbers, IP addresses, URLs, file paths.
- **No grades or school/work performance:** marks, exams, coursework, scores, reviews.
- **No health:** physical or mental, theirs or anyone's.
- **No named people:** no names of family, friends, colleagues, clients or anyone else, and no "my mom/boss/teacher" stories.
- **No private places or employers:** rename or drop a project whose folder name reveals a person, a company, a client or a school.
  Never show the home folder's name (it is the username); `extract.py` already labels it "home folder".

`extract.py` pre-filters quotes with a regex and `embed.py` re-checks them, but a regex can't see names or context.
Read each quote as a stranger would, and drop it if it reveals anything private.

## Data-honesty rules

- **Never extrapolate or invent.** Every number comes from `stats.json`. No "on track for", no estimates, no "about" on exact counts.
- **Label partial windows.** Each source covers its own date range (see `windows`):
  - `history` (prompts, days, hours, streaks, quotes) usually covers the whole year.
  - `transcripts` (tools, skills, MCP servers, terminal commands, errors, interrupts) only go back as far as Claude Code
    kept them, often about 30 days. Put the range in that slide's `note`, e.g. "since Sep 24".
  - `stats_cache` (messages, tokens, models) stops at its `computed_through` date and may start late. Note it, e.g. "through Nov 26".
  - `stats_cache.all_time` is all-time, not this year: label it "all time" if you use it at all.
- If a window is so short a stat would mislead (a few days), delete the slide.
- Summary and persona traits follow the same rules: only real numbers, labelled when partial.

## Files

| File | What |
|---|---|
| `extract.py` | Reads `~/.claude` (history.jsonl, stats-cache.json, projects/**/*.jsonl) → `stats.json`. `--selftest` checks itself. |
| `template/story.template.json` | The story contract with placeholders and guidance. |
| `template/story.example.json` | A fully filled, fictional example. |
| `template/index.html` | The story viewer. Opened on its own it plays the fictional example. |
| `embed.py` | Validates `story.json`, inlines it into the viewer → `dist/index.html`. |
