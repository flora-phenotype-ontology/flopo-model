"""Clause boundaries in description text, shared by the checks."""

from __future__ import annotations

import re


def _sentence_period(segment: str, position: int) -> bool:
    if (
        position > 0
        and position + 1 < len(segment)
        and segment[position - 1].isdigit()
        and segment[position + 1].isdigit()
    ):
        return False
    following = position + 1
    while following < len(segment) and segment[following].isspace():
        following += 1
    return following >= len(segment) or segment[following].isupper()


def _clause_around(
    segment: str,
    source_text: str,
    source_start: int | None = None,
    source_end: int | None = None,
) -> str:
    if not source_text:
        return segment
    if (
        source_start is not None
        and source_end is not None
        and 0 <= source_start <= source_end <= len(segment)
        and segment[source_start:source_end] == source_text
    ):
        start_at, end_at = source_start, source_end
    else:
        occurrences = [match.start() for match in re.finditer(re.escape(source_text), segment)]
        if len(occurrences) != 1:
            return source_text
        start_at = occurrences[0]
        end_at = start_at + len(source_text)
    boundaries = [
        idx
        for idx, char in enumerate(segment)
        if char == ";"
        or (char == "," and not (
            idx > 0
            and idx + 1 < len(segment)
            and segment[idx - 1].isdigit()
            and segment[idx + 1].isdigit()
        ))
        or (char == "." and _sentence_period(segment, idx))
    ]
    left = max((idx for idx in boundaries if idx < start_at), default=-1) + 1
    right = min((idx for idx in boundaries if idx >= end_at), default=len(segment))
    clause = segment[left:right].strip()
    if not clause:
        return source_text
    return clause


def _is_sentence_period(text: str, position: int) -> bool:
    """Return whether a period is a sentence boundary rather than a decimal/abbreviation."""

    if text[position] != ".":
        return False
    if (
        position > 0
        and position + 1 < len(text)
        and text[position - 1].isdigit()
        and text[position + 1].isdigit()
    ):
        return False
    following = position + 1
    while following < len(text) and text[following].isspace():
        following += 1
    return following >= len(text) or text[following].isupper()


def _clause_at(text: str, position: int) -> tuple[str, int]:
    """Return a semicolon/sentence clause without splitting decimals or ``cm. long``."""

    boundaries = [idx for idx, char in enumerate(text) if char == ";"]
    boundaries.extend(
        idx for idx, char in enumerate(text)
        if char == "." and _is_sentence_period(text, idx)
    )
    left = max((idx for idx in boundaries if idx < position), default=-1) + 1
    right = min((idx for idx in boundaries if idx >= position), default=len(text))
    return text[left:right], left

