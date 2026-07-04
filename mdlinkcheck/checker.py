"""Link classification and validation against the filesystem and anchors."""

from pathlib import Path

from mdlinkcheck.model import Broken, Link, ParsedFile, Report
from mdlinkcheck.parser import parse_file
from mdlinkcheck.slugs import slugify

EXTERNAL_PREFIXES = ("http:", "https:", "mailto:")


class AnchorIndex:
    """Lazy per-file anchor sets, keyed by resolved path.

    Anchor extraction is independent of the scan set: targets may be files
    that were --ignore'd or that live outside the scan root.
    """

    def __init__(self) -> None:
        self._cache: dict[Path, frozenset[str]] = {}

    def anchors_of(self, path: Path) -> frozenset[str]:
        key = path.resolve()
        if key not in self._cache:
            try:
                headings = parse_file(key).headings
            except OSError:
                headings = []
            self._cache[key] = frozenset(slugify(h.text) for h in headings)
        return self._cache[key]


def check(parsed_files: list[ParsedFile]) -> Report:
    report = Report(files_scanned=len(parsed_files))
    anchors = AnchorIndex()
    for pf in parsed_files:
        for link in pf.links:
            _check_link(link, pf, anchors, report)
    report.broken.sort(key=lambda b: (b.file, b.line))
    return report


def _check_link(link: Link, pf: ParsedFile, anchors: AnchorIndex, report: Report) -> None:
    target = link.target
    if link.kind == "reference":
        defn = pf.refdefs.get(link.label or "")
        if defn is None:
            report.links_checked += 1
            report.broken.append(Broken(pf.rel, link.line, link.target, "undefined-reference"))
            return
        target = defn  # validate the definition's target from here on

    if target == "":
        report.links_checked += 1
        report.broken.append(Broken(pf.rel, link.line, target, "empty-target"))
        return

    if target.startswith(EXTERNAL_PREFIXES):
        report.links_skipped += 1
        return

    path_part, sep, fragment = target.partition("#")
    report.links_checked += 1

    if path_part == "":  # "#section": anchor in the same file
        if fragment not in anchors.anchors_of(pf.path):
            report.broken.append(Broken(pf.rel, link.line, target, "missing-anchor"))
        return

    resolved = (pf.path.parent / path_part).resolve()
    if not resolved.exists():  # file OR directory both acceptable
        report.broken.append(Broken(pf.rel, link.line, target, "missing-file"))
        return

    if sep == "#" and fragment not in anchors.anchors_of(resolved):
        report.broken.append(Broken(pf.rel, link.line, target, "missing-anchor"))
