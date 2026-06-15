#!/usr/bin/env python3
"""
Idea CRM — a tiny, dependency-free web app for the Idea Machine.

Serves a single-page Kanban board over the ideas/ folder and exposes a small
JSON API to capture new ideas, move them between statuses, and append findings,
conclusions, and sources.

The raw idea is sacred: there is deliberately NO endpoint that writes
raw-idea.md. It is only ever read.

Run:
    python3 web/app.py            # serves http://127.0.0.1:8000
    python3 web/app.py --port 9000
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
IDEAS_DIR = ROOT / "ideas"
INDEX = IDEAS_DIR / "INDEX.md"
STATIC = Path(__file__).resolve().parent / "static"
NEW_IDEA_SCRIPT = ROOT / "scripts" / "new-idea.sh"

# Canonical status ladder — the Kanban columns, in order.
STATUSES = [
    {"key": "seed", "emoji": "🌱", "label": "🌱 seed"},
    {"key": "growing", "emoji": "🌿", "label": "🌿 growing"},
    {"key": "mature", "emoji": "🌳", "label": "🌳 mature"},
    {"key": "parked", "emoji": "🧊", "label": "🧊 parked"},
    {"key": "acted-on", "emoji": "✅", "label": "✅ acted-on"},
]
STATUS_BY_KEY = {s["key"]: s for s in STATUSES}
FOLDER_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9-]+$")

_write_lock = threading.Lock()


def today() -> str:
    return _dt.date.today().isoformat()


# --------------------------------------------------------------------------
# Markdown parsing / editing helpers
# --------------------------------------------------------------------------

def status_from_label(text: str) -> str:
    """Map a status label/line (possibly with emoji) to a canonical key."""
    t = text.strip().lower()
    for s in STATUSES:
        if s["key"] in t or s["emoji"] in text:
            return s["key"]
    return "seed"


def is_placeholder(line: str) -> bool:
    s = line.strip()
    return s.startswith("_No ") and "yet" in s


def parse_readme(folder: Path) -> dict:
    """Pull title, summary, status, tags, and the 'where I left off' note."""
    text = (folder / "README.md").read_text(encoding="utf-8")
    lines = text.splitlines()

    title = folder.name
    summary = ""
    status = "seed"
    created = ""
    tags: list[str] = []

    # Title: first H1.
    for ln in lines:
        if ln.startswith("# "):
            title = ln[2:].strip()
            break

    # Summary: the blockquote right under the title.
    quote: list[str] = []
    seen_title = False
    for ln in lines:
        if ln.startswith("# ") and not seen_title:
            seen_title = True
            continue
        if seen_title:
            if ln.startswith(">"):
                quote.append(ln.lstrip("> ").rstrip())
            elif quote:
                break
            elif ln.strip() == "":
                continue
            else:
                break
    summary = " ".join(quote).strip()
    if summary.startswith("One-line summary of the idea"):
        summary = ""

    for ln in lines:
        m = re.match(r"^- \*\*Created:\*\* (.+)$", ln)
        if m:
            created = m.group(1).strip()
        m = re.match(r"^- \*\*Status:\*\* (.+?)(?:\s*<!--.*)?$", ln)
        if m:
            status = status_from_label(m.group(1))
        m = re.match(r"^- \*\*Tags:\*\* (.+)$", ln)
        if m:
            raw = m.group(1).strip()
            if raw and raw != "_none yet_":
                tags = [t.strip() for t in raw.split(",") if t.strip()]

    # "Where I left off" note.
    leftoff = ""
    if "## Where I left off" in text:
        after = text.split("## Where I left off", 1)[1].strip()
        if after and not after.startswith("_Add a short note"):
            leftoff = after

    if not created:
        m = re.match(r"^(\d{4}-\d{2}-\d{2})-", folder.name)
        created = m.group(1) if m else ""

    return {
        "folder": folder.name,
        "title": title,
        "summary": summary,
        "status": status,
        "created": created,
        "tags": tags,
        "leftoff": leftoff,
    }


def set_status(folder: Path, status_key: str) -> None:
    """Rewrite the Status line in README.md and the row in INDEX.md."""
    label = STATUS_BY_KEY[status_key]["label"]
    readme = folder / "README.md"
    text = readme.read_text(encoding="utf-8")

    def repl(m: re.Match) -> str:
        comment = m.group("comment") or ""
        sep = "   " if comment else ""
        return f"- **Status:** {label}{sep}{comment}"

    new_text, n = re.subn(
        r"^- \*\*Status:\*\* .*?(?P<comment><!--.*?-->)?\s*$",
        repl,
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if n:
        readme.write_text(new_text, encoding="utf-8")

    _update_index_status(folder.name, label)


def _update_index_status(folder_name: str, label: str) -> None:
    if not INDEX.exists():
        return
    lines = INDEX.read_text(encoding="utf-8").splitlines()
    out = []
    for ln in lines:
        if ln.startswith("|") and folder_name in ln:
            cells = ln.split("|")
            # cells: ['', ' Created ', ' Idea ', ' Status ', ' Folder ', '']
            if len(cells) >= 5:
                cells[3] = f" {label} "
                ln = "|".join(cells)
        out.append(ln)
    INDEX.write_text("\n".join(out) + "\n", encoding="utf-8")


def set_meta(folder: Path, *, summary=None, tags=None, leftoff=None) -> None:
    """Update summary blockquote, tags line, and 'where I left off' note."""
    readme = folder / "README.md"
    text = readme.read_text(encoding="utf-8")

    if summary is not None:
        # Replace the blockquote block under the title.
        lines = text.splitlines()
        out, seen_title, replaced = [], False, False
        i = 0
        while i < len(lines):
            ln = lines[i]
            if ln.startswith("# ") and not seen_title:
                seen_title = True
                out.append(ln)
                i += 1
                continue
            if seen_title and not replaced and ln.startswith(">"):
                # consume the whole quote block
                while i < len(lines) and lines[i].startswith(">"):
                    i += 1
                body = summary.strip() or (
                    "One-line summary of the idea. Keep it short; the full "
                    "spark lives in [`raw-idea.md`](./raw-idea.md)."
                )
                out.append(f"> {body}")
                replaced = True
                continue
            out.append(ln)
            i += 1
        text = "\n".join(out)

    if tags is not None:
        value = ", ".join(t.strip() for t in tags if t.strip()) or "_none yet_"
        text = re.sub(
            r"^- \*\*Tags:\*\* .*$",
            f"- **Tags:** {value}",
            text,
            count=1,
            flags=re.MULTILINE,
        )

    if leftoff is not None and "## Where I left off" in text:
        head = text.split("## Where I left off", 1)[0]
        body = leftoff.strip() or (
            "_Add a short note here each time you step away, so future-you "
            "knows the next\nmove._"
        )
        text = head + "## Where I left off\n\n" + body + "\n"

    readme.write_text(text, encoding="utf-8")


def insert_after_heading(text: str, entry: str) -> str:
    """Insert an entry right under the H1 so newest is first."""
    lines = [ln for ln in text.splitlines() if not is_placeholder(ln)]
    out, inserted = [], False
    for ln in lines:
        out.append(ln)
        if not inserted and ln.startswith("# "):
            out.append("")
            out.append(entry.rstrip())
            inserted = True
    if not inserted:  # no heading found; just prepend
        out = [entry.rstrip(), ""] + out
    return "\n".join(out).rstrip() + "\n"


def append_to_end(text: str, entry: str) -> str:
    lines = [ln for ln in text.splitlines() if not is_placeholder(ln)]
    body = "\n".join(lines).rstrip()
    return body + "\n\n" + entry.rstrip() + "\n"


def add_finding(folder: Path, headline: str, body: str) -> None:
    f = folder / "findings.md"
    entry = f"## {today()} — {headline.strip()}\n\n{body.strip()}\n"
    f.write_text(insert_after_heading(f.read_text(encoding="utf-8"), entry),
                 encoding="utf-8")


def add_conclusion(folder: Path, headline: str, body: str) -> None:
    f = folder / "conclusions.md"
    entry = f"## {today()} — {headline.strip()}\n\n{body.strip()}\n"
    f.write_text(insert_after_heading(f.read_text(encoding="utf-8"), entry),
                 encoding="utf-8")


def add_source(folder: Path, label: str, url: str, note: str) -> None:
    f = folder / "sources.md"
    text = f.read_text(encoding="utf-8")
    # Count existing labels, ignoring the example in the template comment.
    without_comments = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    nums = [int(n) for n in re.findall(r"\[S(\d+)\]", without_comments)]
    nxt = max(nums) + 1 if nums else 1
    note_part = f"\n  {note.strip()} Added {today()}." if note.strip() else \
        f"\n  Added {today()}."
    entry = f"- **[S{nxt}] {label.strip()}** — {url.strip()}{note_part}"
    f.write_text(append_to_end(text, entry), encoding="utf-8")


def read_files(folder: Path) -> dict:
    out = {}
    for name in ("raw-idea", "findings", "conclusions", "sources"):
        p = folder / f"{name}.md"
        out[name] = p.read_text(encoding="utf-8") if p.exists() else ""
    return out


def list_ideas() -> list[dict]:
    ideas = []
    if IDEAS_DIR.exists():
        for child in sorted(IDEAS_DIR.iterdir(), reverse=True):
            if child.is_dir() and FOLDER_RE.match(child.name):
                if (child / "README.md").exists():
                    ideas.append(parse_readme(child))
    return ideas


def safe_folder(name: str) -> Path | None:
    if not FOLDER_RE.match(name or ""):
        return None
    p = (IDEAS_DIR / name).resolve()
    if p.is_dir() and IDEAS_DIR.resolve() in p.parents and \
            (p / "README.md").exists():
        return p
    return None


def create_idea(title: str, raw: str) -> str:
    """Scaffold via new-idea.sh; return the new folder name."""
    res = subprocess.run(
        ["bash", str(NEW_IDEA_SCRIPT), title, raw],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or "scaffold failed")
    m = re.search(r"Created idea folder: ideas/(\S+)", res.stdout)
    if not m:
        raise RuntimeError("could not determine new folder")
    return m.group(1)


# --------------------------------------------------------------------------
# HTTP server
# --------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "IdeaCRM/1.0"

    def _send(self, code: int, payload, content_type="application/json"):
        if content_type == "application/json":
            data = json.dumps(payload).encode("utf-8")
        else:
            data = payload if isinstance(payload, bytes) else payload.encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0) or 0)
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def log_message(self, *args):  # quieter console
        pass

    # ---- routing ----
    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._serve_static("index.html", "text/html; charset=utf-8")
        if path == "/api/meta":
            return self._send(200, {"statuses": STATUSES})
        if path == "/api/ideas":
            return self._send(200, {"ideas": list_ideas()})
        m = re.match(r"^/api/ideas/([^/]+)$", path)
        if m:
            folder = safe_folder(m.group(1))
            if not folder:
                return self._send(404, {"error": "not found"})
            detail = parse_readme(folder)
            detail["files"] = read_files(folder)
            return self._send(200, detail)
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._body()
        with _write_lock:
            if path == "/api/ideas":
                title = (body.get("title") or "").strip()
                raw = (body.get("raw") or "").strip()
                if not title or not raw:
                    return self._send(400, {"error": "title and raw required"})
                try:
                    name = create_idea(title, raw)
                except Exception as e:  # noqa: BLE001
                    return self._send(500, {"error": str(e)})
                return self._send(201, {"folder": name})

            m = re.match(r"^/api/ideas/([^/]+)/(findings|conclusions|sources)$",
                         path)
            if m:
                folder = safe_folder(m.group(1))
                if not folder:
                    return self._send(404, {"error": "not found"})
                kind = m.group(2)
                try:
                    if kind == "findings":
                        add_finding(folder, body.get("headline", ""),
                                    body.get("body", ""))
                    elif kind == "conclusions":
                        add_conclusion(folder, body.get("headline", ""),
                                       body.get("body", ""))
                    else:
                        add_source(folder, body.get("label", ""),
                                   body.get("url", ""), body.get("note", ""))
                except Exception as e:  # noqa: BLE001
                    return self._send(500, {"error": str(e)})
                return self._send(200, {"ok": True})
        return self._send(404, {"error": "not found"})

    def do_PATCH(self):
        path = urlparse(self.path).path
        body = self._body()
        with _write_lock:
            m = re.match(r"^/api/ideas/([^/]+)$", path)
            if m:
                folder = safe_folder(m.group(1))
                if not folder:
                    return self._send(404, {"error": "not found"})
                if "status" in body:
                    key = body["status"]
                    if key not in STATUS_BY_KEY:
                        return self._send(400, {"error": "bad status"})
                    set_status(folder, key)
                set_meta(
                    folder,
                    summary=body.get("summary"),
                    tags=body.get("tags"),
                    leftoff=body.get("leftoff"),
                )
                detail = parse_readme(folder)
                return self._send(200, detail)
        return self._send(404, {"error": "not found"})

    def _serve_static(self, name: str, content_type: str):
        p = STATIC / name
        if not p.exists():
            return self._send(404, {"error": "not found"})
        self._send(200, p.read_bytes(), content_type)


def main():
    ap = argparse.ArgumentParser(description="Idea CRM web app")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()

    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    url = f"http://{args.host}:{args.port}"
    print(f"\n  Idea CRM running at {url}")
    print(f"  Serving ideas from {IDEAS_DIR}")
    print("  Press Ctrl+C to stop.\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")


if __name__ == "__main__":
    main()
