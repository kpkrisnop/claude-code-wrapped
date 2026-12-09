# Claude Code Wrapped

Your year with Claude Code, played back like a story reel.
It shows how many prompts you typed, the hours and days you worked, your top projects, and the funniest things you said, with captions from a little pixel crab.

Everything happens on your own computer. Nothing is uploaded anywhere. The result is a single file that you can keep, open again, or send to someone.

## What you need

- [Claude Code](https://claude.com/claude-code), and some time spent using it this year.

## Install (once)

**The easiest way:** open Claude Code and paste this message:

> Please install the Claude Code skill from https://github.com/kpkrisnop/claude-code-wrapped: copy its `skill/claude-code-wrapped` folder into `~/.claude/skills/`.

**Or, in the Terminal app,** paste this line and press Enter:

```sh
git clone --depth 1 https://github.com/kpkrisnop/claude-code-wrapped.git /tmp/ccw && mkdir -p ~/.claude/skills && cp -R /tmp/ccw/skill/claude-code-wrapped ~/.claude/skills/ && rm -rf /tmp/ccw
```

Then quit and reopen Claude Code so it picks up the new skill.

## Make your Wrapped

In Claude Code, type:

> make my Claude Code Wrapped

Claude asks you two things: the name to show, and the tone (**gentle**, **playful** or **savage**).
After a minute or two your Wrapped opens in your web browser.

- Click the big button to start. It plays with sound.
- **Space** pauses, the **arrow keys** skip, **Esc** goes back to the start.

Your Wrapped is saved in a folder called `Claude-Code-Wrapped-<year>` in your home folder. The file to open or share is `dist/index.html`.
It quotes things you typed, so have a look through it before you send it to anyone.

## What it reads

Only Claude Code's own files in `~/.claude`: your prompt history, Claude Code's usage counters and its saved conversations.
It never reads your documents or other folders. Quotes that look like passwords, emails, phone numbers, addresses, grades, health or other people are filtered out, and Claude checks them again before using any.

Claude Code deletes old conversations after about 30 days by default, so some stats, such as tools and skills, may cover only the last few weeks. The slides say so when that happens.

## For tinkerers

```sh
python3 skill/claude-code-wrapped/extract.py --year 2026 --out /tmp/wrapped   # -> stats.json
python3 skill/claude-code-wrapped/embed.py /tmp/wrapped/story.json            # -> /tmp/wrapped/dist/index.html
```

- `extract.py`: Python 3 standard library only. `--selftest` runs its checks.
- `template/story.template.json`: the story format. `template/story.example.json`: a fictional, filled-in example.
- `template/index.html`: the viewer. Open it on its own to watch the example.
- `SKILL.md`: the steps Claude follows, plus the privacy and honesty rules.

## License

MIT. See [LICENSE](LICENSE).
