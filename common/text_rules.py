"""
common/text_rules.py — fixed patterns that read a budget and clock times from free text.

Used by Version A (its whole perception is rules) and by Version C only as a fallback when
the LLM's extraction of the request fails. Version C normally lets the LLM read the request
(agentic_ai/request.py) and only validates the numbers in code.

Recognised (Indonesian and English):
  budget  Rp800.000, Rp 1.000.000, Rp1,5 juta, 1 juta, 1,5jt, 700rb, 800 ribu, 750k,
          1 million, 500 thousand
  time    09:00, 9.30, jam 9, jam 9 pagi, jam 2 siang, jam 4 sore, pukul 8.30, setengah 9 (08:30),
          jam 8 lewat 15, 9 pagi, 9am, 3 pm
  deadline  a time right after before/by/sebelum/paling lambat/maksimal/selesai/finish ...

Anything else ("habis subuh", "agak siangan") is not recognised: that is the limit of rules.
"""

import re

NUM = r"\d+(?:[.,]\d+)*"
UNITS = {"juta": 1_000_000, "jt": 1_000_000, "million": 1_000_000, "mio": 1_000_000,
         "ribu": 1_000, "rb": 1_000, "k": 1_000, "thousand": 1_000}
UNIT = r"(juta|jt|million|mio|ribu|rb|k|thousand)"
BUDGET_PATTERNS = (
    re.compile(rf"\bRp\.?\s?({NUM})(?:\s*{UNIT})?\b", re.IGNORECASE),
    re.compile(rf"\b({NUM})\s*{UNIT}\b", re.IGNORECASE),
)

PERIOD = r"(pagi|siang|sore|malam|am|pm|a\.m\.|p\.m\.)(?![a-z])"
TIME_PATTERNS = (
    # setengah 9 = 08:30 (Indonesian: "half to nine")
    re.compile(rf"\bsetengah\s+(?P<h>\d{{1,2}})\b(?:\s*{PERIOD})?", re.IGNORECASE),
    # jam 9 / pukul 8.30 / jam 8 lewat 15 / jam 2 siang
    re.compile(rf"\b(?:jam|pukul|pkl\.?)\s*(?P<h>\d{{1,2}})(?:[:.](?P<m>[0-5]\d))?"
               rf"(?:\s*(?:lewat|lebih)\s*(?P<m2>\d{{1,2}})(?:\s*menit)?)?(?:\s*{PERIOD})?", re.IGNORECASE),
    # 09:00 / 9.30 (optionally followed by pagi/pm ...)
    re.compile(rf"\b(?P<h>[01]?\d|2[0-3])[:.](?P<m>[0-5]\d)\b(?:\s*{PERIOD})?", re.IGNORECASE),
    # 9 pagi / 9am / 3 pm
    re.compile(rf"\b(?P<h>\d{{1,2}})\s*{PERIOD}", re.IGNORECASE),
)
DEADLINE_CUE = re.compile(
    r"\b(before|by|until|sebelum|paling lambat|selambat-lambatnya|selambatnya|maksimal|maks|max|"
    r"selesai|finish(?:es|ed)?|end(?:s)?|pulang)(?:\s+(?:at|jam|pukul|sebelum|before|by))?\s*$",
    re.IGNORECASE)


def _amount(number: str, unit: str | None) -> int | None:
    if unit:
        n = number.replace(",", ".")
        if n.count(".") > 1 or re.fullmatch(r"\d+\.\d{3}", n):   # 1.000 rb: thousands separators
            n = n.replace(".", "")
        try:
            return round(float(n) * UNITS[unit.lower()])
        except ValueError:
            return None
    digits = re.sub(r"[.,]", "", number)
    return int(digits) if digits else None


def find_budget(text: str) -> tuple[int | None, tuple[int, int] | None]:
    """The first money amount in the text and where it is (so callers can remove it)."""
    found = []
    for pattern in BUDGET_PATTERNS:
        for m in pattern.finditer(text):
            unit = m.group(2) if m.lastindex and m.lastindex >= 2 else None
            value = _amount(m.group(1), unit)
            if value:
                found.append((m.start(), value, m.span()))
    if not found:
        return None, None
    _, value, span = min(found)
    return value, span


def remove_budget(text: str) -> str:
    """The text without its money amounts, so "500.000" or "1.5jt" is not read as a time."""
    for pattern in BUDGET_PATTERNS:
        text = pattern.sub(" ", text)
    return text


def _clock(h: int, m: int, period: str | None) -> str | None:
    p = (period or "").lower().replace(".", "")
    if p in ("pagi", "am") and h == 12:
        h = 0
    elif p == "siang" and h < 11:
        h += 12
    elif p in ("sore", "malam", "pm") and h < 12:
        h += 12
    if not (0 <= h <= 23 and 0 <= m <= 59):
        return None
    return f"{h:02d}:{m:02d}"


def find_times(text: str) -> list[tuple[int, str, bool]]:
    """Every clock time in the text as (position, "HH:MM", is_deadline), in reading order."""
    text = remove_budget(text)
    taken: list[tuple[int, int]] = []
    times = []
    for i, pattern in enumerate(TIME_PATTERNS):
        for m in pattern.finditer(text):
            if any(m.start() < end and start < m.end() for start, end in taken):
                continue
            g = m.groupdict()
            h = int(g["h"])
            minutes = int(g.get("m") or g.get("m2") or 0)
            period = m.group(m.lastindex) if m.lastindex and m.group(m.lastindex) and \
                re.fullmatch(PERIOD, m.group(m.lastindex), re.IGNORECASE) else None
            if i == 0:                                   # setengah N = (N-1):30
                h, minutes = h - 1, 30
            clock = _clock(h, minutes, period)
            if clock is None:
                continue
            taken.append(m.span())
            deadline = bool(DEADLINE_CUE.search(text[max(0, m.start() - 40):m.start()].rstrip()))
            times.append((m.start(), clock, deadline))
    return sorted(times)


def first_time(text: str) -> str | None:
    """The first clock time of any kind (Version A reads it as the departure time)."""
    times = find_times(text)
    return times[0][1] if times else None


def start_and_deadline(text: str) -> tuple[str | None, str | None]:
    """First time that is not a deadline, and the first deadline."""
    times = find_times(text)
    start = next((c for _, c, d in times if not d), None)
    deadline = next((c for _, c, d in times if d), None)
    return start, deadline
