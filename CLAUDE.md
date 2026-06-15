# CLAUDE.md — working in the Idea Machine

This repo is an **idea machine**: a place to catch ideas and give each one a
folder where it can be picked back up later. When the user drops an idea,
returns to one, or wants to add findings/conclusions/sources, use the **`idea`
skill** (`.claude/skills/idea/SKILL.md`).

## The non-negotiable rule

**The raw idea is sacred.** It lives in `raw-idea.md`, captured verbatim, and is
never edited, summarized, refined, or "improved." All expansion happens in the
other files. If you're tempted to reword the user's idea — don't. Preserve it.

## How ideas are stored

```
ideas/<YYYY-MM-DD-slug>/
  README.md        # summary, status, "where I left off"
  raw-idea.md      # verbatim spark — never touched
  findings.md      # research/observations, newest first
  conclusions.md   # the user's decisions, with a reasoning trail
  sources.md       # labeled links & references
ideas/INDEX.md     # registry of all ideas
```

## Creating a new idea

Prefer the scaffolder so structure stays consistent and the index stays in sync:

```bash
scripts/new-idea.sh "Short title" "the user's exact words, verbatim"
```

It creates the dated folder from `ideas/_TEMPLATE/`, writes the raw idea
untouched, and registers it in `ideas/INDEX.md`.

## The front end (Idea CRM)

There's an optional web app — a Kanban-style CRM over the idea folders. Launch
it with `scripts/serve.sh` (pure Python stdlib, served at `http://127.0.0.1:8000`).
It reads/writes the same markdown files: drag cards to change status, capture new
ideas (via `new-idea.sh`), and append findings/conclusions/sources. It has **no**
route that writes `raw-idea.md` — the raw idea is read-only there by design. Code
lives in `web/app.py` (server + JSON API) and `web/static/index.html` (the UI).

## Principles

- **Capture beats polish.** Make it frictionless to get an idea in.
- **Expand, don't refine.** Add context, research, and connections; never
  collapse the idea into a "cleaner" version.
- **Separate spark from work.** Raw idea in one file; everything learned about it
  in the others.
- **Attribute honestly.** Your research = findings. The user's calls =
  conclusions. Don't put words in their mouth.
- **Every idea gets a spot.** Nothing is too small or too strange to file.

## Don't

- Don't edit `raw-idea.md` ever.
- Don't treat `ideas/_TEMPLATE/` as a real idea.
- Don't judge ideas as good/bad — the machine stores, it doesn't gatekeep.
