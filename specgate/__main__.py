"""CLI entrypoint for SpecGate: python -m specgate path/to/spec.md."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .analyzer import analyze_text


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="SpecGate: аудит ТЗ по ГОСТ 34.602-2020 и правилам PRD")
    parser.add_argument("file", help="Путь к файлу ТЗ (.txt, .md)")
    parser.add_argument("--out", help="Сохранить Markdown-отчет в файл")
    args = parser.parse_args(argv)

    p = Path(args.file)
    if not p.exists():
        print(f"ERROR: файл не найден: {p}", file=sys.stderr)
        return 1

    text = p.read_text(encoding="utf-8")
    res = analyze_text(text, title=p.name)
    md = res.to_markdown()
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
        print(f"Отчет сохранен: {args.out}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
