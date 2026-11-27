from __future__ import annotations

from datetime import date
import re

_DIGIT_TRANS = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
    "01234567890123456789",
)

_VALID_GOV_CODES = (
    set(range(1, 5))
    | set(range(11, 20))
    | set(range(21, 30))
    | set(range(31, 36))
    | {88}
)

_NATIONAL_ID_RE = re.compile(r"(?<!\d)([23]\d{13})(?!\d)")

_PHONE_RE = re.compile(
    r"(?<![\d+])"
    r"(?:(?:\+[ -]?2|0[ -]?0[ -]?2|2)[ -]?)?"
    r"0[ -]?1[ -]?[0125](?:[ -]?\d){8}"
    r"(?!\d)"
)


def _is_valid_national_id(digits: str) -> bool:
    century = 1900 if digits[0] == "2" else 2000
    year = century + int(digits[1:3])
    month = int(digits[3:5])
    day = int(digits[5:7])
    gov = int(digits[7:9])

    if gov not in _VALID_GOV_CODES:
        return False

    try:
        date(year, month, day)
    except ValueError:
        return False

    return True


def find_pii(text: str) -> list[dict]:
    if not text:
        return []

    norm = text.translate(_DIGIT_TRANS)
    nid_matches: list[dict] = []

    for m in _NATIONAL_ID_RE.finditer(norm):
        if _is_valid_national_id(m.group(1)):
            nid_matches.append(
                {
                    "type": "NATIONAL_ID",
                    "start": m.start(),
                    "end": m.end(),
                }
            )

    phone_matches: list[dict] = []
    for m in _PHONE_RE.finditer(norm):
        p_start, p_end = m.start(), m.end()
        overlaps_nid = any(
            not (p_end <= n["start"] or p_start >= n["end"])
            for n in nid_matches
        )
        if not overlaps_nid:
            phone_matches.append(
                {
                    "type": "PHONE",
                    "start": p_start,
                    "end": p_end,
                }
            )

    findings = nid_matches + phone_matches
    findings.sort(key=lambda item: item["start"])
    return findings


def redact(text: str) -> tuple[str, list[dict]]:
    findings = find_pii(text)
    if not findings:
        return text, []

    parts: list[str] = []
    cursor = 0
    for f in findings:
        parts.append(text[cursor : f["start"]])
        parts.append(f"[{f['type']}]")
        cursor = f["end"]
    parts.append(text[cursor:])

    return "".join(parts), findings