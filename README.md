# Idea Machine

A codebase for catching ideas before they evaporate.

Drop a raw idea, and Claude gives it a home: a dated folder with a spot for the
**raw idea** (kept verbatim, forever), plus places to collect **findings**,
**conclusions**, and **sources** as the idea grows. Come back any time — the
context is waiting for you.

The guiding rule: **the raw idea is sacred.** The machine expands around it; it
never overwrites or "improves" your original spark.

## How it works

```
ideas/
  INDEX.md                     # running registry of every idea
  _TEMPLATE/                   # the scaffold copied for each new idea
  2026-06-14-my-first-idea/
    README.md                  # the idea at a glance + status
    raw-idea.md                # your words, verbatim — never edited
    findings.md                # research, observations, experiments
    conclusions.md             # what you've decided / learned so far
    sources.md                 # links, references, citations
```

Each idea is a self-contained folder. Open any one and you have everything you
need to pick the thread back up.

## Capturing an idea

The easiest way is to just tell Claude:

> "New idea: a vending machine that only sells umbrellas, and only when it's raining."

Claude runs the **`idea` skill**, which:

1. Creates a dated folder under `ideas/`.
2. Drops your words into `raw-idea.md`, **unchanged**.
3. Sets up `findings.md`, `conclusions.md`, and `sources.md` as empty spots.
4. Registers the idea in `ideas/INDEX.md`.

You can also do it by hand:

```bash
scripts/new-idea.sh "A vending machine that only sells umbrellas"
```

Then paste your raw idea into the new `raw-idea.md`.

## Coming back to an idea

Tell Claude which idea you're returning to (by name or folder). Claude reads the
whole folder, reminds you where you left off, and helps you add findings, log
conclusions, or gather sources — always appending, never rewriting your raw
idea.

## The front end — Idea CRM

Prefer a visual workspace? There's a tiny, dependency-free web app that turns
your idea folders into a CRM-style Kanban board.

```bash
scripts/serve.sh          # then open http://127.0.0.1:8000
# or: scripts/serve.sh 9000   to pick a port
```

It's pure Python standard library — nothing to install. What you can do:

- **See every idea as a board**, with columns for each status
  (🌱 seed → 🌿 growing → 🌳 mature → 🧊 parked → ✅ acted-on).
- **Drag a card** between columns to restage it — the change is written straight
  back into the idea's `README.md` and `ideas/INDEX.md`.
- **Capture a new idea** from the "＋ New idea" button (or press `n`); it
  scaffolds the folder via `new-idea.sh`, so the raw idea is saved verbatim.
- **Open any card** to read its files and append findings, conclusions, or
  sources, plus edit the summary, tags, and "where I left off" note.
- **Search** across titles, summaries, and tags.

The raw idea stays sacred here too: the app shows it read-only and has no way to
overwrite it. Everything the CRM writes lands in the other files — the same
markdown you'd edit by hand, so nothing is locked into the app.

## The philosophy

- **Capture beats polish.** A half-formed idea written down beats a perfect one
  forgotten.
- **Separate the spark from the work.** Raw idea in one file; everything you
  learn about it lives in others.
- **Expand, don't refine.** The machine adds context and connections. It does not
  sand the edges off your idea or decide it's "good" or "bad."
- **Every idea gets a spot.** No idea is too small, too weird, or too unfinished
  to deserve a folder.

See `CLAUDE.md` for the exact rules Claude follows when working in this repo.
