"""Check MkDocs build warnings for the Wave articles (docs/wave/).

Usage:
    mkdocs build 2>&1 | python3 scripts/wave/check.py

Only warnings about docs/wave/ are considered. Warnings from other pages
(WavePro, Aqua, ...) do not fail the check: they are owned by other people and out of its scope.

Fails on (each is turned into a warning by `validation:` in mkdocs.yml):
  - Wave articles missing from the nav in mkdocs.yml
  - Wave articles listed in the nav that do not exist
  - Links in Wave articles to missing pages, images or headings
"""

import re
import sys

START = re.compile(r"^(WARNING|ERROR)\s+-\s+")
OMITTED = "are not included in the \"nav\" configuration"
WAVE = "wave/"


def blocks(lines):
    """Yield each warning together with its continuation lines (e.g. an indented list)."""
    current = None
    for line in lines:
        if START.match(line):
            if current:
                yield current
            current = [line.rstrip("\n")]
        elif current is not None and line.startswith("  "):
            current.append(line.rstrip("\n"))
        else:
            if current:
                yield current
            current = None
    if current:
        yield current


def wave_problems(block):
    head = block[0]
    if OMITTED in head:
        # Keep only the Wave articles from the list
        pages = [l.strip()[2:] for l in block[1:] if l.strip().startswith("- ")]
        return [f"目次に載っていない: docs/{p}" for p in pages if p.startswith(WAVE)]
    text = "\n".join(block)
    if f"'{WAVE}" in text or f"/{WAVE}" in text:
        return [START.sub("", text)]
    return []


def main():
    lines = sys.stdin.readlines()
    sys.stdout.writelines(lines)
    if not any("Documentation built" in l for l in lines):
        print("\n❌ ビルドが最後まで終わっていない（上の出力を見る）")
        sys.exit(1)

    problems = [p for b in blocks(lines) for p in wave_problems(b)]
    print()
    if problems:
        print(f"❌ Wave の記事に {len(problems)} 件の問題がある:")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("✅ Wave の記事に問題は無い（ほかのページの警告は見ていない）")


if __name__ == "__main__":
    main()
