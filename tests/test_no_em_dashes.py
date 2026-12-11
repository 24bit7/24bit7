"""
No em dashes anywhere in 24bit7: code, comments, manuals, release notes, the German.

CLAUDE.md asks for it, and on 10 Dec 2026 the repo had none, so this keeps it that way.
An em dash written as an escape (backslash u2014) is fine: name matching may need one for a song title.
"""

import os
import subprocess

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH = "\u2014"   # as an escape, so this file doesn't find itself
TEXT = {".py", ".pyw", ".md", ".json", ".txt", ".ps1", ".bat", ".yml", ".yaml", ".html", ".css", ".js",
        ".kt", ".kts", ".xml", ".properties", ".spec", ".gitignore", ".cfg", ".ini", ".toml"}
SKIP_DIRS = {".git", "dist", "build", "__pycache__", "node_modules", ".claude"}


def tracked(repo):
    """The files git tracks, or every file under the folder when git isn't to hand."""
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=repo, capture_output=True, check=True).stdout
        return [p for p in out.decode("utf-8").split("\0") if p]
    except (OSError, subprocess.CalledProcessError):
        found = []
        for root, dirs, files in os.walk(repo):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            found += [os.path.relpath(os.path.join(root, f), repo) for f in files]
        return found


def em_dashes(repo):
    """Every line holding an em dash, as 'file:line: text'."""
    hits = []
    for path in tracked(repo):
        name = os.path.basename(path)
        if os.path.splitext(name)[1].lower() not in TEXT and name not in TEXT:
            continue
        full = os.path.join(repo, path)
        if not os.path.isfile(full):
            continue
        with open(full, encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f, 1):
                at = line.find(DASH)
                if at >= 0:
                    hits.append(f"{path}:{n}: ...{line[max(0, at - 40):at + 40].strip()}...")
    return hits


def test_no_em_dashes_in_the_repo():
    hits = em_dashes(REPO)
    assert not hits, "Em dashes found (use a comma, colon or full stop):\n" + "\n".join(hits)


def test_finds_one(tmp_path):
    (tmp_path / "notes.md").write_text("One thing" + DASH + "then another.\n", encoding="utf-8")
    (tmp_path / "ok.py").write_text('TITLE = "A\\u2014B"\n', encoding="utf-8")
    (tmp_path / "picture.png").write_bytes(DASH.encode("utf-8"))
    hits = em_dashes(str(tmp_path))
    assert len(hits) == 1 and hits[0].startswith("notes.md:1:")
