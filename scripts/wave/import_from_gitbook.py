"""Wave のユーザーガイドを、GitBook 用の原稿（alphauslabs/wave-docs）から docs/wave/ へ取り込む。

使い方:
    python3 scripts/wave/import_from_gitbook.py <wave-docs を展開したディレクトリ>

例（wave-docs の release ブランチ = いま GitBook で公開している版を取り込む）:
    mkdir /tmp/wave-src && git -C <wave-docs> archive origin/release \\
        README.md getting-started tasks admin assets | tar -x -C /tmp/wave-src
    python3 scripts/wave/import_from_gitbook.py /tmp/wave-src

やること:
  - docs/wave/ を空にして、記事と画像を入れ直す（README.md → index.md、画像は docs/wave/assets/）
  - GitBook の注意書き {% hint style="..." %} を MkDocs の !!! に書き換える
  - 字下げ 2〜3 文字を 4 文字にそろえる（MkDocs は、箇条書きの中身を 4 文字下げないと認識しない）

⚠️ 移行の切り替えが終わり、記事をこのリポジトリで直接書くようになったら、このスクリプトは消す。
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
    """start 行目から始まる「字下げされていない塊」の後に、2 以上の番号の手順が続くか。

    原稿には、手順 3 と手順 4 の間に字下げしない画像・注意書き・段落を置いたものがある。
    GitBook は手順を区切って「4.」から始め直すので正しく見えるが、MkDocs は始める番号を無視して
    「1.」に戻す（番号を守る sane_lists は、WavePro のページの表示が変わるので使えない）。
    そこで、その塊を前の手順の中に入れて、手順を区切らないようにする。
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
    """手順（箇条書き）の中身の字下げを 4 文字にそろえる。

    - 手順の中の、字下げ 1〜3 文字の行 → 4 文字
    - 手順と手順の間にある字下げしない塊 → 前の手順の中に入れる（continues_list）
    - 手順の外の、字下げ 1〜3 文字の行 → 字下げを外す（GitBook でもただの段落として出ていた）
    それより深い字下げは原稿に無いので、出てきたら止める。
    """
    out = []
    in_list = False   # いま手順（箇条書き）の中にいるか
    list_kind = None  # いまの箇条書きの種類（"ol" 番号付き／"ul" 番号なし）
    absorbing = False  # 手順の間の塊を、前の手順に入れているところか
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
                    # MkDocs は、番号付きの手順の直後の「・」の箇条書きを同じ手順としてつなげ、番号を振ってしまう
                    # （逆も同じ）。GitBook では別の箇条書きなので、画面に出ないコメントで区切る
                    if prev:
                        out.append("")
                    out += ["<!-- 箇条書きを分ける -->", ""]
                elif prev and not LIST_ITEM.match(prev.lstrip()):
                    # MkDocs は、段落の直後の行の「4.」を段落の続きとして読む。空行を入れて手順として読ませる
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
    """{% hint %} … {% endhint %} を !!! <種類> "" に書き換える。題（Info・Warning）は付けない（GitBook でも出ていない）。"""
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
