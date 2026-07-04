"""Anchor slug generation (frozen algorithm, TASK.md 'Anchor resolution')."""

import re

_DROP = re.compile(r"[^a-z0-9 -]")


def slugify(text: str) -> str:
    s = text.strip().lower()
    s = _DROP.sub("", s)
    return s.replace(" ", "-")
