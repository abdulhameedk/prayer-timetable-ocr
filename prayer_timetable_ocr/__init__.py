"""Parse locally obtained prayer timetable OCR; the result always needs human review."""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from typing import Any

__version__ = "0.1.0"

_PRAYER_ALIASES = {
    "fajr": ("fajr", "fajar", "fajir", "الفجر", "فجر", "फ़ज्र", "फज्र", "फजर"),
    "dhuhr": ("dhuhr", "zuhr", "zuhur", "zohar", "zohur", "johar", "ظهر", "الظهر", "ظہر", "ज़ुहर", "जुहर", "ज़ोहर"),
    "asr": ("asr", "asar", "العصر", "عصر", "असर", "अस्र"),
    "maghrib": ("maghrib", "magrib", "المغرب", "مغرب", "मग़रिब", "मगरिब"),
    "isha": ("isha", "ishaa", "esha", "العشاء", "عشاء", "عشا", "इशा", "ईशा"),
    "jummah": ("jummah", "jumuah", "jumu'ah", "jumma", "juma", "jumu'a", "friday", "الجمعة", "جمعة", "جمعہ", "जुमा", "जुम्मा", "जुमुआ"),
}
_COLUMN_ALIASES = {
    "azan": ("azan", "adhan", "azaan", "athaan", "اذان", "الأذان", "الاذان", "أذان", "अज़ान", "अजान", "अज़ान"),
    "jamaat": ("jamaat", "jamat", "jama'ah", "jamaah", "iqamah", "iqama", "iqamat", "iqamat", "إقامة", "الاقامة", "الإقامة", "اقامة", "اقامت", "جماعت", "الجماعة", "जमाअत", "जमात", "इक़ामत", "इकामत"),
}


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    cleaned = []
    for char in value:
        # Normalize decimal digits across scripts, remove Arabic vocalization only.
        if "\u064b" <= char <= "\u065f" or char == "\u0640":
            continue
        if char in "أإآ":
            char = "ا"
        try:
            char = str(unicodedata.decimal(char))
        except (ValueError, TypeError):
            pass
        cleaned.append(char)
    return "".join(cleaned)


def _aliases(mapping):
    return {key: tuple(sorted({_normalize(a) for a in values}, key=len, reverse=True))
            for key, values in mapping.items()}


_PRAYERS = _aliases(_PRAYER_ALIASES)
_COLUMNS = _aliases(_COLUMN_ALIASES)
_TIME_RE = re.compile(
    r"(?<![\w:./])(?P<hour>[0-9]{1,2})\s*[:.：]\s*(?P<minute>[0-9]{2})"
    r"(?:\s*(?P<meridiem>[ap]\.?\s*m\.?)(?!\w))?(?![\w:./])",
    re.IGNORECASE,
)


def _label_at_start(line: str):
    # Only a prayer label at the beginning of a row is considered.
    # This avoids matching hints, clocks, and explanatory headings.
    stripped = line.lstrip(" |–—-•\t")
    for prayer, aliases in _PRAYERS.items():
        for alias in aliases:
            if stripped.startswith(alias):
                end = len(alias)
                if end == len(stripped) or stripped[end] in " \t:|–—-":
                    return prayer, stripped[end:]
    return None, ""


def _get_header(line: str):
    # Accept only rows with column marker(s) and no time expressions.
    if _TIME_RE.search(line):
        return None
    matches = []
    for key, aliases in _COLUMNS.items():
        for alias in aliases:
            for match in re.finditer(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", line):
                matches.append((match.start(), key))
    if not matches:
        return None
    ordered = []
    for _, key in sorted(matches):
        if key not in ordered:
            ordered.append(key)
    return ordered


def _read_times(line: str, time_format: str):
    times = []
    invalid = False
    for match in _TIME_RE.finditer(line):
        hour, minute = int(match.group("hour")), int(match.group("minute"))
        meridiem = match.group("meridiem")
        if minute > 59 or hour > 23 or (meridiem and not 1 <= hour <= 12):
            invalid = True
            continue
        suffix = meridiem[0].upper() + "M" if meridiem else None
        display = f"{match.group('hour')}:{minute:02d}" + (f" {suffix}" if suffix else "")
        if suffix:
            actual = hour % 12 + (12 if suffix == "PM" else 0)
        elif time_format == "24h" or hour == 0 or hour > 12:
            actual = hour
        else:
            actual = None
        times.append({"display": display,
                      "normalized": None if actual is None else f"{actual:02d}:{minute:02d}"})
    return times, invalid


def _unique_times(values):
    result = []
    identities = set()
    for item in values:
        identity = (item["normalized"], item["display"])
        if identity not in identities:
            result.append(item)
            identities.add(identity)
    return result


def _row_times(row):
    return [row[k] for k in ("azan", "jamaat") if row[k] is not None] + row["unclassified"]


def _merge_rows(first, second):
    if first == second:
        return first
    return {
        "azan": None,
        "jamaat": None,
        "unclassified": _unique_times(_row_times(first) + _row_times(second)),
        "warnings": sorted(set(first["warnings"] + second["warnings"] + ["conflicting_rows"])),
    }


def parse_timetable(text: str, *, time_format: str = "auto") -> dict[str, Any]:
    """Return typed, reviewable candidates from text rows. Never assume a meridiem or column.

    time_format='24h' means the caller explicitly knows unmarked times are 24-hour.
    'auto' only normalizes an unmarked hour of 0 or 13-23, or an explicit AM/PM.
    """
    if time_format not in ("auto", "24h"):
        raise ValueError("time_format must be 'auto' or '24h'")
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    prayers = {}
    header = None
    unparsed = 0
    for raw in text.splitlines():
        line = _normalize(raw).strip()
        prayer, remainder = _label_at_start(line)
        if prayer is None:
            new_header = _get_header(line)
            if new_header:
                header = new_header
            continue
        candidates, invalid = _read_times(remainder, time_format)
        if not candidates:
            unparsed += 1
            continue
        row = {"azan": None, "jamaat": None, "unclassified": [], "warnings": []}
        if invalid:
            row["warnings"].append("invalid_time")
        if any(t["normalized"] is None for t in candidates):
            row["warnings"].append("ambiguous_meridiem")
        if header is None:
            row["warnings"].append("unknown_columns")
            row["unclassified"] = candidates
        elif len(candidates) != len(header) or invalid:
            row["warnings"].append("column_count_mismatch")
            row["unclassified"] = candidates
        else:
            for key, value in zip(header, candidates):
                row[key] = value
        if prayer in prayers:
            prayers[prayer] = _merge_rows(prayers[prayer], row)
        else:
            prayers[prayer] = row
    # The parser cannot verify prayer times; review and local confirmation are always required.
    return {"schema_version": 1, "prayers": prayers,
            "unparsed_prayer_lines": unparsed, "requires_review": True}


def parse_tesseract_tsv(tsv: str, *, time_format: str = "auto") -> dict[str, Any]:
    """Reconstruct approximate horizontal rows from Tesseract word bounding boxes.

    Designed for upright, single-table images. Does not merge pages or infer rotated
    or multitable layouts. Coordinates group nearby word centers, independent of
    Tesseract's block/line IDs. Low-confidence words remain reviewable inputs.
    """
    reader = csv.DictReader(io.StringIO(tsv), delimiter="\t")
    required = {"level", "page_num", "left", "top", "width", "height", "text"}
    if not required.issubset(reader.fieldnames or ()):
        raise ValueError("Missing required Tesseract TSV columns")
    pages = {}
    for item in reader:
        word = (item.get("text") or "").strip()
        if not word or item.get("level") != "5":
            continue
        try:
            page, left, top, width, height = (int(item[k]) for k in ("page_num", "left", "top", "width", "height"))
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError("Invalid Tesseract word coordinates") from exc
        if page < 1 or min(left, top) < 0 or min(width, height) <= 0:
            raise ValueError("Invalid Tesseract word bounds")
        pages.setdefault(page, []).append((top + height / 2, left, height, word))
    if len(pages) > 1:
        raise ValueError("Multiple pages must be parsed separately")
    rows = []
    for words in pages.values():
        grouped = []
        for center, left, height, word in sorted(words):
            if grouped and abs(center - grouped[-1][0]) <= min(height, grouped[-1][1]) * 0.50:
                grouped[-1][2].append((left, word))
            else:
                grouped.append([center, height, [(left, word)]])
        rows.extend(" ".join(word for _, word in sorted(group[2])) for group in grouped)
    return parse_timetable("\n".join(rows), time_format=time_format)
