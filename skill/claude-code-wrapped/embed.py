#!/usr/bin/env python3
"""Check story.json against the contract, then inline it into template/index.html -> <story folder>/dist/index.html.

Usage: python3 embed.py path/to/story.json
The result is one self-contained HTML file: no server, no internet needed. Double-click to open.
"""
import json
import pathlib
import re
import sys

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from extract import SCRUB  # same scrub rules as the quote picker

FIELDS = {
    "title": ["kicker", "title", "sub", "mascot"],
    "bignum": ["kicker", "value", "unit", "label"],
    "list": ["kicker", "title", "items"],
    "bars": ["kicker", "title", "items"],
    "hours": ["kicker", "title", "counts", "peak"],
    "heatmap": ["kicker", "title", "days"],
    "months": ["kicker", "title", "counts"],
    "quote": ["kicker", "text", "meta"],
    "quotes": ["kicker", "title", "items"],
    "persona": ["kicker", "title", "traits", "mascot"],
    "summary": ["stats", "top", "persona"],
}
MUSIC = {"intro", "hype", "chill", "night", "boss", "outro"}
AVATARS = {"clawd", "clawd-cheer", "clawd-shock", "clawd-sleep"}
MASCOTS = {"idle", "cheer", "shock", "sleep"}


def strip_guidance(x):
    """Drop every "_..." key (template guidance for Claude, not for the viewer)."""
    if isinstance(x, dict):
        return {k: strip_guidance(v) for k, v in x.items() if not k.startswith("_")}
    if isinstance(x, list):
        return [strip_guidance(v) for v in x]
    return x


def validate(story):
    """Return a list of problems; empty means OK."""
    bad = []
    blob = json.dumps(story, ensure_ascii=False)
    if "{{" in blob:
        bad += [f"unfilled placeholder: {m}" for m in sorted(set(re.findall(r"\{\{[^}]*\}\}", blob)))[:10]]
    if re.search(r"[\w.+-]+@[\w-]+\.\w|\beyJ|\bsk-[A-Za-z0-9]|\bghp_", blob):
        bad.append("looks like an email address or secret somewhere in the story")
    if not isinstance(story.get("year"), int):
        bad.append("year must be a number")
    chapters = story.get("chapters") or []
    if not chapters:
        bad.append("no chapters")
    for c in chapters:
        cid = c.get("id", "?")
        for k in ("id", "handle", "ring", "avatar", "timeAgo", "music", "bg", "slides"):
            if c.get(k) in (None, "", []):
                bad.append(f"chapter {cid}: missing {k}")
        if c.get("music") not in MUSIC:
            bad.append(f"chapter {cid}: music must be one of {sorted(MUSIC)}")
        if c.get("avatar") not in AVATARS and not str(c.get("avatar", "")).startswith("emoji:"):
            bad.append(f"chapter {cid}: avatar must be one of {sorted(AVATARS)} or emoji:<emoji>")
        for i, s in enumerate(c.get("slides") or []):
            w = f"chapter {cid} slide {i + 1} ({s.get('type')})"
            if s.get("type") not in FIELDS:
                bad.append(f"{w}: unknown type")
                continue
            if not isinstance(s.get("duration"), (int, float)) or not 5 <= s["duration"] <= 8:
                bad.append(f"{w}: duration must be 5-8")
            for f in FIELDS[s["type"]]:
                if s.get(f) in (None, "", []):
                    bad.append(f"{w}: missing {f}")
            t = s["type"]
            if t == "bignum" and not isinstance(s.get("value"), (int, float)):
                bad.append(f"{w}: value must be a number")
            if t == "hours" and (len(s.get("counts") or []) != 24 or s.get("peak") not in range(24)):
                bad.append(f"{w}: counts needs 24 numbers and peak 0-23")
            if t in ("list", "bars") and not all(isinstance(x, dict) and "label" in x and isinstance(x.get("value"), (int, float)) for x in s.get("items") or []):
                bad.append(f"{w}: every item needs a label and a numeric value")
            if t == "quotes" and not 3 <= len(s.get("items") or []) <= 4:
                bad.append(f"{w}: needs 3 or 4 quotes")
            if t in ("title", "persona") and s.get("mascot") not in MASCOTS:
                bad.append(f"{w}: mascot must be one of {sorted(MASCOTS)}")
            if t == "summary" and (len(s.get("stats") or []) != 6 or set(s.get("top") or {}) != {"project", "tool", "skill", "hour"}):
                bad.append(f"{w}: needs 6 stats and top{{project,tool,skill,hour}}")
            for q in [s] if t == "quote" else (s.get("items") or []) if t == "quotes" else []:
                txt = q.get("text") or "" if isinstance(q, dict) else ""
                if len(txt) > 140 or SCRUB.search(txt):
                    bad.append(f"{w}: quote fails the scrub rules, pick another: {txt[:60]!r}")
    return bad


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = pathlib.Path(sys.argv[1]).expanduser().resolve()
    story = strip_guidance(json.loads(src.read_text(encoding="utf-8")))
    problems = validate(story)
    if problems:
        sys.exit("story.json is not ready:\n  - " + "\n  - ".join(problems))

    # Compact JSON; escape "</" so a quote can never close the <script> tag.
    blob = json.dumps(story, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (here / "template" / "index.html").read_text(encoding="utf-8")
    tag = '<script id="story-inline" type="application/json" data-embedded>' + blob + "</script>"
    html, n = re.subn(r'<script id="story-inline"[^>]*>.*?</script>', lambda m: tag, html, count=1, flags=re.S)
    assert n == 1, "story-inline <script> not found in template/index.html"

    out = src.parent / "dist" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(html, encoding="utf-8")
    slides = sum(len(c["slides"]) for c in story["chapters"])
    print(f"{out} <- {src.name}: {len(story['chapters'])} chapters, {slides} slides, {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
