# Prayer Timetable OCR

An offline Python parser that converts OCR text or Tesseract word-coordinate TSV from mosque prayer noticeboards into structured, reviewable JSON. It is intended as a building block for developers who already have OCR output; it is **not** a prayer-time calculator or a complete OCR engine.

## Why this project?

Mosque noticeboards often include both call-to-prayer (Azan/Adhan) and congregational prayer (Jamaat/Iqamah) columns, clock displays and dates. Generic OCR returns text, not the meaning of those columns. This parser identifies supported prayer labels and preserves uncertain readings instead of guessing missing times. The API is offline, with no runtime dependencies or network requests.

## Quick start

Python 3.9 or newer. Run from a checkout:

```sh
python -m prayer_timetable_ocr examples/board.txt --time-format 24h
```

Or install locally into your own virtual environment:

```sh
python -m pip install .
prayer-timetable-ocr examples/board.txt --time-format 24h
```

For a textual OCR result (UTF-8):

```python
from prayer_timetable_ocr import parse_timetable

result = parse_timetable("""Prayer Azan Jamaat
Fajr 05:12 05:45
Dhuhr 12:34 13:00
""", time_format="24h")

assert result["prayers"]["fajr"]["jamaat"]["normalized"] == "05:45"
assert result["requires_review"]
```

Use `time_format="24h"` only when the board is known to use 24-hour time. With the default `auto`, an unmarked 1–12 hour remains unresolved, whereas explicit AM/PM and the unambiguous 00/13–23 range can be normalized.

### Reading an image locally with Tesseract (optional)

If you already have Tesseract installed, use its official CLI to extract the tab-separated word bounding boxes. Choose installed language packs matching the board (e.g. Arabic/Urdu/Hindi where applicable). The parser itself does not install OCR engines or upload images.

```sh
tesseract board.png stdout --psm 6 tsv > board.tsv
python -m prayer_timetable_ocr board.tsv --input-format tsv
```

The TSV entry point groups nearby word centers into horizontal rows, even when OCR split a row into blocks. It is intended for upright single-table images. For rotated, complex, mixed-direction, or multi-table boards, manually crop/straighten or review the OCR output first. Multiple-page TSV input is rejected rather than silently merging different timetables.

## API contract

Both `parse_timetable(text, time_format="auto")` and `parse_tesseract_tsv(tsv, time_format="auto")` return:
- `schema_version`: integer, currently 1.
- `prayers`: map from recognized canonical names (fajr, dhuhr, asr, maghrib, isha, jummah) to `azan`, `jamaat`, `unclassified`, and `warnings`.
- Each time has `display` and nullable `normalized` (24-hour HH:MM). Columns remain unset when their order/association cannot be established; partial and conflicting rows are returned for review.
- `unparsed_prayer_lines`: count of recognized prayer rows with no valid time candidate.
- `requires_review`: always true. This software does not verify or authorize prayer times. Confirm against the mosque's current schedule before publishing, alarming, or using any value.

Supports selected prayer names/column labels in English, Arabic, Urdu and Hindi; Unicode decimal digits; variable spaces, common spellings, explicit AM/PM, reversed headings, single-column tables and duplicates. No machine-learning model or paid API is required.

## What it deliberately does not do

- It does not compute prayer times, infer AM/PM from the prayer name, fill in missing values, or treat a photo as proof of an accurate timetable.
- Reading photograph pixels requires an independent OCR engine; tests use synthetic OCR text/TSV, not real mosque photos.
- OCR may produce plausible but wrong times. Human confirmation is mandatory. There is no claim that every board or script variation is handled.
- No actual location, account information, user imagery, access tokens, or private application code is included.

## Development

```sh
python -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Synthetic test examples are provided in `examples/`; all times are fictional and intended only for testing.

Current version: 0.1.0 (initial implementation).

## License

[MIT](LICENSE).
