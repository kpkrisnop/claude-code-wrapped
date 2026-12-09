#!/usr/bin/env python3
"""Claude Code Wrapped: read ~/.claude and write stats.json (numbers + scrubbed candidate quotes).

Python 3 stdlib only. Reads nothing outside ~/.claude.

    python3 extract.py                    # this year, writes ~/Claude-Code-Wrapped-<year>/stats.json
    python3 extract.py --year 2026 --out /some/folder
"""
import argparse
import collections
import glob
import json
import os
import re
import sys
from datetime import date, datetime, timedelta

C = collections.Counter
HOME = os.path.expanduser("~")
CL = os.path.join(HOME, ".claude")

# ---------------------------------------------------------------- scrub rules
# A quote is dropped if any of these match: secrets, IDs, contact details, paths,
# grades/school, health, family/people words. The skill does a second, human-judgement pass.
SCRUB = re.compile(
    r"[\w.+-]+@[\w-]+\.\w|https?://|www\.|\b\d{6,}\b|\b\d{3}[-\s.]\d{3}[-\s.]\d{3,4}\b|\+\d{2}|"
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b|[A-Za-z0-9_\-+/=]{28,}|\beyJ|\bsk-|\bghp_|"
    r"pass\s?word|passwd|passphrase|\bpin\b|\btoken\s*[:=]|access token|api[\s_-]?key|bearer|secret|credential|"
    r"\bssh\b|\botp\b|/Users/|/home/|C:\\|~/|"
    r"grade|gpa|exam|midterm|\bfinal\b|quiz|homework|assignment|score|course|lecture|scholarship|"
    r"\bsick|\bill\b|health|hospital|doctor|medic|pain|injur|cried|\bcry|scam|diagnos|pregnan|"
    r"police|depress|anxi|therap|\bmom\b|\bmum\b|\bdad\b|mother|father|brother|sister|husband|wife|"
    r"\bsons?\b|daughter|friend|girlfriend|boyfriend|teacher|professor|boss|\bmr\.|\bms\.|\bmrs\.|"
    r"graduat|diploma|certificate|universit|school|college|"
    r"\[pasted text|\[image #|address|\bbank|salary|account|\bid\b|passport|birthday|\bborn\b",
    re.I,
)


# Lines in history.jsonl that a person didn't type: command echoes ("<...>") and agent-team relay messages.
AUTO = re.compile(r"<|(Lead|Update from|Task|TASK|Teammate)\b\s*:?")


def safe(s):
    return bool(s) and len(s) <= 140 and not SCRUB.search(s)


def clean(s):
    s = re.sub(r"^(\s*\[Image #\d+\]\s*)+", "", s)  # leading image placeholders aren't typed text
    return re.sub(r"\s+", " ", s).strip()


def local(ms=None, iso=None):
    """Timestamp -> this machine's local time."""
    if iso:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone()
    return datetime.fromtimestamp(ms / 1000).astimezone()


def day_str(d):
    return f"{d:%b} {d.day}"


def project_name(path):
    """cwd -> short display name (folder basename). Never the home folder's name (that's the username)."""
    if not path:
        return None
    p = path.rstrip("/\\")
    if p in (HOME, "") or p == os.path.dirname(HOME):
        return "home folder"
    name = re.split(r"[/\\]", p)[-1]
    if p.startswith(CL) or name.startswith(".") or re.fullmatch(r"tmp|temp|T|private", name, re.I):
        return None
    if "claude-code-wrapped" in p.lower().replace(" ", "-").replace("_", "-"):
        return None  # don't count making the Wrapped itself
    return name.replace("_", " ")


# ---------------------------------------------------------------- history.jsonl (every prompt typed)
def load_history(year):
    rows = []
    path = os.path.join(CL, "history.jsonl")
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            text = (r.get("display") or "").strip()
            if not text or "timestamp" not in r or AUTO.match(text):
                continue  # empty, a tool/command echo, or a message sent by an agent rather than typed
            dt = local(r["timestamp"])
            if dt.year != year:
                continue
            rows.append(dict(text=text, dt=dt, project=project_name(r.get("project")), session=r.get("sessionId")))
    rows.sort(key=lambda r: r["dt"])
    return rows


# ---------------------------------------------------------------- transcripts (projects/**/*.jsonl)
def bash_cmds(cmd):
    cmd = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\s*\1\b", "", cmd, flags=re.S)  # drop heredoc bodies
    out = set()
    for seg in re.split(r"&&|\|\||[;|\n]|\$\(", cmd):
        toks = seg.strip().split()
        while toks and (re.match(r"^\w+=", toks[0]) or toks[0] in ("sudo", "time", "env", "(", "{", "then", "do", "else", "!", "nohup")):
            toks.pop(0)
        if not toks:
            continue
        c = os.path.basename(toks[0].strip("(){}\"'`"))
        if re.match(r"^[a-z][\w.+-]*$", c) and c not in (
                "fi", "done", "then", "do", "echo", "set", "export", "true", "false", "if", "for", "while", "cd",
                "else", "esac", "in", "case", "local", "return", "exit", "printf", "test", "elif", "wait"):
            out.add(c)
    return out


def scan_transcripts(year):
    T = dict(tools=C(), mcp=C(), skills=C(), bash=C(), errors=0, interrupts=0, tool_calls=0,
             proj_days=collections.defaultdict(set), files=0, first=None, last=None)
    seen = set()
    for f in glob.glob(os.path.join(CL, "projects", "**", "*.jsonl"), recursive=True):
        T["files"] += 1
        try:
            fh = open(f, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                # ponytail: substring prefilter skips huge attachment lines without json-parsing them
                if '"assistant"' not in line and '"user"' not in line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                ty = d.get("type")
                if ty not in ("assistant", "user") or d.get("entrypoint") == "sdk-cli" or not d.get("timestamp"):
                    continue
                try:
                    day = local(iso=d["timestamp"]).date()
                except (ValueError, TypeError):
                    continue
                if day.year != year:
                    continue
                T["first"] = min(T["first"] or day, day)
                T["last"] = max(T["last"] or day, day)
                p = project_name(d.get("cwd"))
                if p:
                    T["proj_days"][p].add(day)
                content = (d.get("message") or {}).get("content")
                if ty == "assistant":
                    for b in content if isinstance(content, list) else []:
                        if not isinstance(b, dict) or b.get("type") != "tool_use" or b.get("id") in seen:
                            continue
                        seen.add(b.get("id"))
                        name = b.get("name") or "?"
                        inp = b.get("input") or {}
                        T["tool_calls"] += 1
                        if name.startswith("mcp__"):
                            T["mcp"][name.split("__")[1].replace("plugin_", "").replace("claude_ai_", "")] += 1
                            name = "MCP tools"
                        T["tools"][name] += 1
                        if name == "Skill" and inp.get("skill"):
                            T["skills"][inp["skill"].split(":")[-1]] += 1
                        if name == "Bash" and isinstance(inp.get("command"), str):
                            for c in bash_cmds(inp["command"]):
                                T["bash"][c] += 1
                else:
                    for b in [content] if isinstance(content, str) else (content or []):
                        txt = b if isinstance(b, str) else ""
                        if isinstance(b, dict):
                            if b.get("type") == "tool_result" and b.get("is_error"):
                                T["errors"] += 1
                            txt = b.get("text") if b.get("type") == "text" else ""
                        if isinstance(txt, str) and txt.startswith("[Request interrupted"):
                            T["interrupts"] += 1
    return T


# ---------------------------------------------------------------- stats-cache.json (Claude Code's own counters)
def load_stats_cache(year):
    try:
        s = json.load(open(os.path.join(CL, "stats-cache.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    y = str(year)
    act = [a for a in s.get("dailyActivity") or [] if str(a.get("date", "")).startswith(y)]
    dmt = [x for x in s.get("dailyModelTokens") or [] if str(x.get("date", "")).startswith(y)]
    by_model = C()
    for x in dmt:
        for m, n in (x.get("tokensByModel") or {}).items():
            by_model[model_name(m)] += n
    big = max(dmt, key=lambda x: sum(x["tokensByModel"].values())) if dmt else None
    all_time_out = C()
    for m, v in (s.get("modelUsage") or {}).items():
        all_time_out[model_name(m)] += v.get("outputTokens") or 0
    all_time_out = dict(all_time_out.most_common())
    ls = s.get("longestSession") or {}
    ls_start = ls.get("timestamp")
    out = {
        "computed_through": s.get("lastComputedDate"),
        "daily_activity": {
            "window": [act[0]["date"], act[-1]["date"]] if act else None,
            "messages": sum(a.get("messageCount", 0) for a in act),
            "sessions": sum(a.get("sessionCount", 0) for a in act),
            "tool_calls": sum(a.get("toolCallCount", 0) for a in act),
        },
        "tokens": {
            "window": [dmt[0]["date"], dmt[-1]["date"]] if dmt else None,
            "total": sum(by_model.values()),
            "by_model": dict(by_model.most_common()),
            "biggest_day": {"date": big["date"], "tokens": sum(big["tokensByModel"].values()),
                            "models": [model_name(m) for m, _ in sorted(big["tokensByModel"].items(), key=lambda kv: -kv[1])]} if big else None,
        },
        "all_time": {
            "first_session": s.get("firstSessionDate"),
            "sessions": s.get("totalSessions"),
            "messages": s.get("totalMessages"),
            "output_tokens_by_model": all_time_out,
        },
        "longest_session": {
            "messages": ls.get("messageCount"),
            "days_open": round((ls.get("duration") or 0) / 86400000, 1),
            "started": local(iso=ls_start).date().isoformat() if ls_start else None,
            "in_year": bool(ls_start) and local(iso=ls_start).year == year,
        } if ls else None,
    }
    return out


def model_name(m):
    """claude-opus-5-5-20260101 -> Opus 5.5"""
    m = re.sub(r"^claude-|-\d{8}$", "", m)
    parts = m.split("-")
    fam = next((p for p in parts if p in ("opus", "sonnet", "haiku", "fable")), parts[0])
    nums = [p for p in parts if p.isdigit()]
    return (fam.capitalize() + (" " + ".".join(nums) if nums else "")).strip()


# ---------------------------------------------------------------- quotes
def meta(r):
    p = r["project"]
    return f"{day_str(r['dt'])}, {r['dt']:%H:%M}" + (f" · {p}" if p and p != "home folder" and safe(p) else "")


def pick(rows, k, key=None):
    """Up to k distinct, safe quotes from rows (already in preferred order)."""
    out, seen = [], set()
    for r in rows:
        t = clean(r["text"])
        if not safe(t) or t.lower() in seen:
            continue
        seen.add(t.lower())
        out.append({"text": t, "meta": meta(r)})
        if len(out) == k:
            break
    return out


def build(year, out_dir):
    H = load_history(year)
    if not H:
        sys.exit(f"No prompts from {year} in {os.path.join(CL, 'history.jsonl')}. Try another --year.")
    typed = [r for r in H if not r["text"].startswith("/")]  # prose prompts, no slash commands
    now = datetime.now().astimezone()
    today = min(now.date(), date(year, 12, 31))

    days = C(r["dt"].date() for r in H)
    active = sorted(days)
    first_day, last_day = active[0], active[-1]
    span = (today - first_day).days + 1
    gap = max((((b - a).days - 1, a, b) for a, b in zip(active, active[1:])), default=(0, first_day, first_day))
    best, cur, bstart, cstart, bend = 1, 1, active[0], active[0], active[0]
    for a, b in zip(active, active[1:]):
        cur, cstart = (cur + 1, cstart) if (b - a).days == 1 else (1, b)
        if cur >= best:
            best, bstart, bend = cur, cstart, b
    busiest = days.most_common(1)[0]
    months = {f"{year}-{m:02d}": 0 for m in range(first_day.month, today.month + 1)}
    for r in H:
        months[r["dt"].strftime("%Y-%m")] = months.get(r["dt"].strftime("%Y-%m"), 0) + 1
    heat, d = [], first_day
    while d <= today:
        heat.append({"date": d.isoformat(), "n": days.get(d, 0)})
        d += timedelta(days=1)

    hours = [0] * 24
    for r in H:
        hours[r["dt"].hour] += 1
    wd = C(r["dt"].weekday() for r in H)
    tod = lambda r: ((r["dt"].hour - 5) % 24) * 60 + r["dt"].minute  # minutes since 05:00, so 2 AM counts as "late"

    proj = collections.defaultdict(lambda: {"prompts": 0, "days": set()})
    for r in H:
        if r["project"]:
            proj[r["project"]]["prompts"] += 1
            proj[r["project"]]["days"].add(r["dt"].date())
    T = scan_transcripts(year)
    for p, ds in T["proj_days"].items():
        proj[p]["days"] |= ds
    projects = sorted(({"name": p, "prompts": v["prompts"], "days": len(v["days"]),
                        "first": min(v["days"]).isoformat(), "last": max(v["days"]).isoformat()}
                       for p, v in proj.items() if v["days"]), key=lambda x: (-x["days"], -x["prompts"], x["name"]))

    slash = C(r["text"].split()[0].lower() for r in H if r["text"].startswith("/"))
    words = lambda r: re.findall(r"[^\W\d_]+", r["text"])
    oneword = [r for r in typed if re.fullmatch(r"[^\W\d_']+[.!?]*", r["text"])]
    ow = C(r["text"].lower().rstrip(".!?") for r in oneword)
    frustr = re.compile(r"(does ?n'?t|did ?n'?t|not|is ?n'?t|still) (work|working)|still (broken|not|wrong|doesn)|"
                        r"\bwhy (is|does|did|are|won'?t|can'?t)\b|\bwtf\b|\bugh+\b|again\?|!!+|\?\?+|\bbroken\b", re.I)
    polite = re.compile(r"\b(please|pls|plz|thanks?|thank you|thx|ty)\b", re.I)
    caps = [r for r in typed if len(words(r)) >= 2 and re.search(r"[A-Z]{3}", r["text"]) and r["text"] == r["text"].upper()]
    lens = [len(r["text"]) for r in typed] or [0]
    sc = load_stats_cache(year)

    first_q = pick(typed, 1)
    late = sorted((r for r in typed if len(clean(r["text"])) >= 12), key=tod, reverse=True)
    quotes = {
        "first_prompt": first_q,
        "late_night": pick(late, 5),
        "frustrated": pick([r for r in typed if frustr.search(r["text"])], 12),
        "polite": pick([r for r in typed if polite.search(r["text"])], 8),
        "all_caps": pick(caps, 6),
        "one_word": pick(oneword, 8),
        "questions": pick([r for r in typed if r["text"].rstrip().endswith("?") and len(r["text"]) > 15], 8),
        "short_and_bossy": pick([r for r in typed if 2 <= len(words(r)) <= 4 and not r["text"].endswith("?")], 8),
        "sample": pick(typed[:: max(1, len(typed) // 40)], 20),
    }

    stats = {
        "year": year,
        "generated": now.replace(microsecond=0).isoformat(),
        "timezone": now.strftime("%Z (UTC%z)"),
        "windows": {
            "history": [first_day.isoformat(), last_day.isoformat()],
            "transcripts": [T["first"].isoformat(), T["last"].isoformat()] if T["first"] else None,
            "stats_cache_activity": sc and sc["daily_activity"]["window"],
            "stats_cache_tokens": sc and sc["tokens"]["window"],
            "_note": "Each source covers a different stretch of the year. Label any stat whose window is not the whole year, e.g. 'since Sep 24'.",
        },
        "history": {
            "prompts": len(H), "typed_prompts": len(typed), "slash_commands": len(H) - len(typed),
            "active_days": len(active), "days_in_window": span, "first_day": first_day.isoformat(),
            "sessions": len({r["session"] for r in H if r["session"]}),
            "longest_gap": {"days": gap[0], "from": gap[1].isoformat(), "to": gap[2].isoformat()},
            "longest_streak": {"days": best, "from": bstart.isoformat(), "to": bend.isoformat(),
                               "still_going": bend >= now.date() - timedelta(days=1)},
            "busiest_day": {"date": busiest[0].isoformat(), "prompts": busiest[1]},
            "months": months,
            "heatmap": heat,
            "hours": hours,
            "peak_hour": max(range(24), key=lambda h: hours[h]),
            "midnight_to_6am": sum(hours[0:6]),
            "latest_time": max(H, key=tod)["dt"].strftime("%H:%M"),
            "earliest_time": min(H, key=tod)["dt"].strftime("%H:%M"),
            "weekdays": {n: wd[i] for i, n in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])},
            "top_slash_commands": dict(slash.most_common(8)),
            "clears": slash["/clear"],
            "one_word_prompts": len(oneword),
            "top_one_words": dict(ow.most_common(5)),
            "frustrated_prompts": sum(1 for r in typed if frustr.search(r["text"])),
            "polite_prompts": sum(1 for r in typed if polite.search(r["text"])),
            "all_caps_prompts": len(caps),
            "question_prompts": sum(1 for r in typed if r["text"].rstrip().endswith("?")),
            "avg_prompt_chars": round(sum(lens) / len(lens)),
            "longest_prompt_chars": max(lens),
        },
        "projects": {"count": len(projects), "top": projects[:8]},
        "transcripts": {
            "files_scanned": T["files"], "tool_calls": T["tool_calls"], "tool_errors": T["errors"], "interrupts": T["interrupts"],
            "top_tools": dict(T["tools"].most_common(8)), "top_skills": dict(T["skills"].most_common(6)),
            "top_mcp_servers": dict(T["mcp"].most_common(6)), "top_bash": dict(T["bash"].most_common(6)),
        },
        "stats_cache": sc,
        "quotes": quotes,
        "_quotes_note": "Pre-scrubbed by regex only. Re-check every quote you use against the scrub rules in SKILL.md.",
    }
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "stats.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=1)
    nq = sum(len(v) for v in quotes.values())
    print(f"wrote {path}: {len(H)} prompts over {len(active)} days, {T['files']} transcript files, {nq} candidate quotes")


def selftest():
    assert not safe("my password is hunter2") and not safe("email me at a@b.co") and not safe("call 081-234-5678")
    assert not safe("x" * 141) and safe("why is the button still blue??")
    assert model_name("claude-opus-5-5-20260101") == "Opus 5.5" and model_name("claude-sonnet-4-6") == "Sonnet 4.6"
    assert project_name(HOME) == "home folder" and project_name(os.path.join(HOME, "My_App")) == "My App"
    assert project_name(os.path.join(HOME, "claude-code-wrapped-2026")) is None
    assert AUTO.match("Lead: round 8 done") and AUTO.match("<command-name>") and not AUTO.match("Leading zeros?")
    assert not safe("fix the font [Image #3] again") and not safe("my university essay")
    assert bash_cmds("cd x && git status | grep foo") == {"git", "grep"}
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--year", type=int, default=datetime.now().year)
    ap.add_argument("--out", help="folder for stats.json (default ~/Claude-Code-Wrapped-<year>)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    else:
        build(a.year, os.path.expanduser(a.out or f"~/Claude-Code-Wrapped-{a.year}"))
