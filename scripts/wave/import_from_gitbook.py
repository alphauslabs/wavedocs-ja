"""Import the Wave user guide from its GitBook sources (alphauslabs/wave-docs) into docs/wave/.

Usage:
    python3 scripts/wave/import_from_gitbook.py <directory with wave-docs extracted>

Example (import wave-docs' release branch, i.e. the version currently published on GitBook):
    mkdir /tmp/wave-src && git -C <wave-docs> archive origin/release \\
        README.md getting-started tasks admin assets | tar -x -C /tmp/wave-src
    python3 scripts/wave/import_from_gitbook.py /tmp/wave-src

What it does:
  - Empties docs/wave/ and copies the articles and images back in
    (README.md -> index.md, images -> docs/wave/assets/)
  - Rewrites GitBook hints {% hint style="..." %} as MkDocs admonitions (!!!)
  - Normalizes list indentation to 4 spaces (MkDocs only treats content indented
    by 4 spaces as part of a list item)

Delete this script once the migration is complete and articles are written in this repository directly.
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "docs" / "wave"
ARTICLE_DIRS = ["getting-started", "tasks", "admin"]

HINT_OPEN = re.compile(r'^(\s*)\{% hint style="(\w+)" %\}\s*$')
HINT_CLOSE = re.compile(r"^\s*\{% endhint %\}\s*$")


LIST_ITEM = re.compile(r"^([-*]|\d+\.)\s")
ORDERED_ITEM = re.compile(r"^(\d+)\.\s")


def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def continues_list(lines: list[str], start: int) -> bool:
    """Whether the unindented block starting at index `start` is followed by an ordered item numbered 2 or more.

    Some sources put an unindented image, hint or paragraph between step 3 and step 4.
    GitBook ends the list there and restarts it at "4.", so it looks right; MkDocs ignores
    the start number and restarts at "1." (the sane_lists extension would keep it, but it
    changes how WavePro pages render, so it is not used).
    Such blocks are therefore moved into the previous step so the list is not split.
    """
    for line in lines[start:]:
        if not line.strip():
            continue
        if line.startswith("#"):
            return False
        if indent_of(line) == 0 and LIST_ITEM.match(line):
            m = ORDERED_ITEM.match(line)
            return bool(m) and m.group(1) != "1"
    return False


def reindent(lines: list[str], path: Path) -> list[str]:
    """Normalize indentation of list item content to 4 spaces.

    - Lines indented by 1-3 spaces inside a list -> 4 spaces
    - Unindented blocks between two steps -> moved into the previous step (see continues_list)
    - Lines indented by 1-3 spaces outside a list -> unindented (GitBook rendered them as plain paragraphs too)
    Deeper indentation does not occur in the sources, so the script stops if it finds any.
    """
    out = []
    in_list = False   # currently inside a list
    list_kind = None  # kind of the current list ("ol" ordered / "ul" unordered)
    absorbing = False  # currently moving a between-steps block into the previous step
    for n, line in enumerate(lines, 1):
        width = indent_of(line)
        if not line.strip():
            out.append("")
            continue
        if width > 3:
            sys.exit(f"{path}:{n}: 字下げが 4 文字以上ある。変換の規則を決めていないので、原稿を確かめて直す")
        if width == 0:
            if LIST_ITEM.match(line):
                kind = "ol" if ORDERED_ITEM.match(line) else "ul"
                prev = out[-1] if out else ""
                if in_list and kind != list_kind:
                    # MkDocs merges a bullet list that directly follows an ordered list into it and numbers
                    # the bullets (and vice versa). GitBook keeps them separate, so split them with an
                    # HTML comment, which is not rendered
                    if prev:
                        out.append("")
                    out += ["<!-- 箇条書きを分ける -->", ""]
                elif prev and not LIST_ITEM.match(prev.lstrip()):
                    # MkDocs reads a "4." right after a paragraph line as part of the paragraph.
                    # Insert a blank line so it is read as a list item
                    out.append("")
                in_list, list_kind, absorbing = True, kind, False
                out.append(line)
                continue
            if in_list and not line.startswith("#") and (absorbing or continues_list(lines, n)):
                absorbing = True
                out.append("    " + line)
                continue
            in_list = absorbing = False
            out.append(line)
            continue
        out.append(("    " if in_list else "") + line[width:])
    return out


def convert_hints(lines: list[str], path: Path) -> list[str]:
    """Rewrite {% hint %} ... {% endhint %} as !!! <type> "". No title (Info, Warning) is shown, as on GitBook."""
    out = []
    indent = None
    for n, line in enumerate(lines, 1):
        m = HINT_OPEN.match(line)
        if m:
            if indent is not None:
                sys.exit(f"{path}:{n}: 注意書きが入れ子になっている")
            indent = m.group(1)
            out.append(f'{indent}!!! {m.group(2)} ""')
            continue
        if HINT_CLOSE.match(line):
            if indent is None:
                sys.exit(f"{path}:{n}: 対応する {{% hint %}} が無い")
            indent = None
            continue
        if indent is not None:
            body = line[len(indent):] if line.startswith(indent) else line.lstrip()
            out.append(f"{indent}    {body}" if body.strip() else "")
            continue
        out.append(line)
    if indent is not None:
        sys.exit(f"{path}: {{% endhint %}} が無い")
    return out


def convert(src: Path, dest: Path) -> None:
    lines = src.read_text(encoding="utf-8").splitlines()
    lines = convert_hints(reindent(lines, src), src)
    text = "\n".join(lines) + "\n"
    if "{%" in text:
        sys.exit(f"{src}: 変換していない GitBook の記法が残っている")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1]).resolve()
    if not (src / "README.md").is_file():
        sys.exit(f"{src} に README.md が無い。wave-docs を展開したディレクトリを渡す")

    if DEST.exists():
        shutil.rmtree(DEST)

    convert(src / "README.md", DEST / "index.md")
    for d in ARTICLE_DIRS:
        for f in sorted((src / d).rglob("*.md")):
            convert(f, DEST / f.relative_to(src))
    for f in sorted((src / "assets").iterdir()):
        if f.name.startswith("."):
            continue
        (DEST / "assets").mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, DEST / "assets" / f.name)

    count = len(list(DEST.rglob("*.md")))
    images = len(list((DEST / "assets").iterdir()))
    print(f"取り込んだ: 記事 {count} 本・画像 {images} 枚 → {DEST.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
