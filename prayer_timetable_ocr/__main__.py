"""CLI for the standalone prayer timetable parser."""
import argparse
import json
import sys
from pathlib import Path

from . import parse_timetable, parse_tesseract_tsv, __version__


def main(argv=None):
    parser = argparse.ArgumentParser(description="Parse timetable OCR text or Tesseract TSV into reviewable JSON.")
    parser.add_argument("file", nargs="?", help="UTF-8 input file (default: stdin)")
    parser.add_argument("--input-format", choices=("text", "tsv"), default="text")
    parser.add_argument("--time-format", choices=("auto", "24h"), default="auto")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    try:
        text = Path(args.file).read_text(encoding="utf-8-sig") if args.file else sys.stdin.read()
        parse = parse_timetable if args.input_format == "text" else parse_tesseract_tsv
        result = parse(text, time_format=args.time_format)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, UnicodeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
