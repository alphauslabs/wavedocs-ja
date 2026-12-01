"""Wave の記事（docs/wave/）について、MkDocs のビルドの警告を検査する。

使い方:
    mkdocs build 2>&1 | python3 scripts/wave/check.py

見るのは docs/wave/ に関わる警告だけ。
WavePro・Aqua などほかのページの警告では落とさない（担当が別で、この検査の対象外のため）。

落とすもの（どれも mkdocs.yml の validation: で警告にしている）:
  - 目次（mkdocs.yml の nav）に載っていない Wave の記事
  - 目次に載っているのに存在しない Wave の記事
  - Wave の記事の中の、存在しない記事・画像・見出しへのリンク
"""

import re
import sys

START = re.compile(r"^(WARNING|ERROR)\s+-\s+")
OMITTED = "are not included in the \"nav\" configuration"
WAVE = "wave/"


def blocks(lines):
    """警告ごとに、続く行（字下げされた一覧など）をまとめて返す。"""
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
        # 一覧のうち Wave の記事だけを拾う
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
