"""Plain data types shared across the pipeline."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Link:
    line: int          # 1-indexed line where the usage occurs
    target: str        # raw target as written ("" for [x](); the label for [x][label])
    kind: str          # "inline" | "reference"
    label: str | None = None  # lowercased label, reference links only


@dataclass(frozen=True)
class Heading:
    line: int
    text: str          # heading text after the '#' marks, stripped


@dataclass
class ParsedFile:
    path: Path                     # path of the scanned file
    rel: str                       # path relative to the scan root, forward slashes
    links: list[Link] = field(default_factory=list)
    refdefs: dict[str, str] = field(default_factory=dict)  # lowercased label -> raw target
    headings: list[Heading] = field(default_factory=list)


@dataclass(frozen=True)
class Broken:
    file: str    # rel path, forward slashes
    line: int
    target: str
    reason: str  # "missing-file" | "missing-anchor" | "undefined-reference" | "empty-target"


@dataclass
class Report:
    files_scanned: int = 0
    links_checked: int = 0
    links_skipped: int = 0
    broken: list[Broken] = field(default_factory=list)
