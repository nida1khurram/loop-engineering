#!/usr/bin/env python3
"""spine-loop-runner: gather TODO comments, diff against progress.md, append new ones.

Designed to be run repeatedly (manually or via cron) as a scheduled task
with memory across runs. Idempotent-safe: running twice back to back must
not re-log the same TODOs a second time.
"""

import argparse
import datetime
import io
import os
import re
import sys
import tokenize

# --- Configuration ----------------------------------------------------------

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROGRESS_FILE = os.path.join(CURRENT_DIR, "progress.md")
GLOB_PATTERNS = ["*.py"]  # files to scan for TODO comments

TODO_PATTERN = re.compile(r"#\s*TODO\s*:\s*(.+)", re.IGNORECASE)

# --- Memory: read already-seen identifiers from progress.md -----------------


def load_seen_identifiers(progress_path):
    """Parse progress.md and return a set of already-logged item identifiers.

    Each logged TODO item line looks like:
        - sample_todo.py:12 — TODO: handle empty input
    We reconstruct the identifier and add it to the set.
    """
    seen = set()
    if not os.path.exists(progress_path):
        return seen

    line_re = re.compile(r"^\s*-\s*(.+?)\.py:(\d+)\s*[—-]\s*(.+)$")
    text_prefix = re.compile(r"^TODO\s*:\s*", re.IGNORECASE)
    with open(progress_path, "r", encoding="utf-8") as f:
        for raw in f:
            match = line_re.match(raw.strip())
            if match:
                file_name, line_no, text = match.groups()
                # gathered text excludes the "TODO:" prefix — normalize to match
                text = text_prefix.sub("", text).strip()
                identifier = make_identifier(file_name + ".py", int(line_no), text)
                seen.add(identifier)
    return seen

# --- Gather: scan repo for TODO comments ------------------------------------


def gather_todos(glob_patterns):
    """Return a list of (identifier, filepath, line_no, text) tuples for real TODO comments.

    Uses Python's tokenizer so only genuine comment tokens are matched —
    "# TODO:" text inside string literals/docstrings is ignored.
    """
    items = []
    for pattern in glob_patterns:
        for filepath in sorted(glob_files(pattern)):
            with open(filepath, "rb") as f:
                raw = f.read()
            try:
                tokens = tokenize.tokenize(io.BytesIO(raw).readline)
            except (tokenize.TokenError, IndentationError, SyntaxError):
                continue  # skip files that aren't valid Python
            for tok in tokens:
                if tok.type != tokenize.COMMENT:
                    continue
                match = TODO_PATTERN.search(tok.string)
                if match:
                    text = match.group(1).strip()
                    line_no = tok.start[0]
                    base = os.path.basename(filepath)
                    items.append((make_identifier(base, line_no, text),
                                  base, line_no, text))
    return items


def glob_files(pattern):
    """Yield files matching *pattern* recursively, using stdlib glob."""
    for root, _dirs, files in os.walk(CURRENT_DIR):
        if ".opencode" in root or root == os.path.dirname(CURRENT_DIR):
            continue  # skip the skill folder
        for name in files:
            if name.endswith(pattern.lstrip("*")):
                yield os.path.join(root, name)


def make_identifier(filepath, line_no, text):
    """Build the unique identifier: filepath + line number + text."""
    return "{}:{}:{}".format(filepath, line_no, text)

# --- Summarize --------------------------------------------------------------


def summarize_new_items(all_items, seen):
    """Return list of gathered items whose identifier is not in the seen set."""
    return [item for item in all_items if item[0] not in seen]

# --- Format & append --------------------------------------------------------


def format_entry(new_items):
    """Build the human-readable run entry string."""
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = ["## Run: {}".format(now)]
    if new_items:
        lines.append("Found {} new TODO{}:".format(
            len(new_items), "" if len(new_items) == 1 else "s"))
        for _identifier, filepath, line_no, text in new_items:
            lines.append("  - {}:{} — TODO: {}".format(
                os.path.basename(filepath), line_no, text))
    else:
        lines.append("No new items found")
    lines.append("")
    lines.append("---")
    return "\n".join(lines) + "\n"


def append_to_progress(entry, progress_path):
    """Append *entry* to progress.md. Never truncates or overwrites."""
    with open(progress_path, "a", encoding="utf-8") as f:
        f.write("\n" + entry)

# --- Main -------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(
        description="Scan for TODO comments and log new ones in progress.md.")
    parser.add_argument("--dry-run", action="store_true",
                        help="print what would be logged without writing to progress.md")
    args = parser.parse_args()

    seen = load_seen_identifiers(PROGRESS_FILE)
    todos = gather_todos(GLOB_PATTERNS)
    new_items = summarize_new_items(todos, seen)
    entry = format_entry(new_items)

    if args.dry_run:
        print("DRY RUN — would append to {}:".format(PROGRESS_FILE))
        print(entry)
        return

    append_to_progress(entry, PROGRESS_FILE)
    print("Logged to {}:".format(PROGRESS_FILE))
    print(entry)


if __name__ == "__main__":
    sys.exit(main())
